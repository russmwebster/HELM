"""s169b (Russ, 2026-11-30): read the Book of Books' published trades file into the same shape HELM's Fidelity
reader produces, so the booking logic in helm/fillimport.py books it unchanged.

Russ decided on 2026-11-27 that the Book of Books is the only reader of his Fidelity files; it publishes what it
reads for every desk in `for-desks/trades.csv`. This module replaces the FRONT END of the import only -- the
reader -- and nothing else: `fillimport.plan` and `apply` keep doing the booking, so opens, closes, partial
closes, expiries, assignments, call-aways, dividends, add-ons and fee revisions all behave exactly as they do
from a website download.

HELM books only the rows the Book's journal has given to HELM (`tracked_by`). A row the journal has not yet
assigned is REPORTED, never booked (Russ, 2026-11-27).

Read-only on the Book's folder. Nothing here writes outside HELM.
"""
import csv
import hashlib
import json
import os
import re

from dataclasses import replace

from helm.brokerfills import Export, Fill

DESK = "HELM"
ACCOUNT = "Rollover IRA"
FMT = "BOOK_TRADES"
SYMBOL = re.compile(r"^-?([A-Z]+)(\d{2})(\d{2})(\d{2})([CP])(\d+(?:\.\d+)?)$")
COLUMNS = ("fill_id", "trade_date", "settle_date", "account", "event", "side", "open_close", "symbol", "kind",
           "quantity", "price", "commission", "fees", "amount", "description", "position_id", "tracked_by")


def _num(value, default=None):
    text = (value or "").strip().replace(",", "").replace("$", "")
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        return default


def _parse_symbol(symbol):
    """EQT261016C57.5 -> (EQT, 2026-10-16, CALL, 57.5, True). A share symbol -> ticker only.
    The Book writes the contract without Fidelity's leading hyphen; both forms are read."""
    text = (symbol or "").strip().upper()
    hit = SYMBOL.match(text)
    if not hit:
        return text, None, None, None, False
    ticker, yy, mm, dd, right, strike = hit.groups()
    return ticker, "20%s-%s-%s" % (yy, mm, dd), ("PUT" if right == "P" else "CALL"), float(strike), True


def _action(row, option_type, is_option, qty):
    """The action text Fidelity would have written. The booker reads this text in three places -- an assigned
    put, an assigned call and a dividend -- so the wording matters and is not decoration."""
    desc = re.sub(r"\s+", " ", (row.get("description") or "")).strip()
    event, side = (row.get("event") or "").upper(), (row.get("side") or "").upper()
    if event == "DIVIDEND":
        return "DIVIDEND RECEIVED %s" % desc
    if event == "ASSIGNED":
        return "ASSIGNED %s %s" % ("PUTS" if option_type == "PUT" else "CALLS", desc)
    if event == "EXERCISED":
        return "EXERCISED %s" % desc
    if event == "EXPIRED":
        return "EXPIRED %s" % desc
    if not is_option:
        return "YOU %s %s" % ("BOUGHT" if qty > 0 else "SOLD", desc)
    opening = (row.get("open_close") or "").upper() == "OPEN"
    return "YOU %s %s TRANSACTION %s" % ("BOUGHT" if side == "BUY" else "SOLD",
                                         "OPENING" if opening else "CLOSING", desc)


def _event(row, is_option):
    event = (row.get("event") or "").upper()
    if not is_option:
        return "SHARE"
    if event in ("ASSIGNED", "EXERCISED", "EXPIRED"):
        return event
    return "OPEN" if (row.get("open_close") or "").upper() == "OPEN" else "CLOSE"


def _fill(i, row):
    ticker, expiration, option_type, strike, is_option = _parse_symbol(row.get("symbol"))
    qty = int(_num(row.get("quantity"), 0) or 0)
    event = _event(row, is_option)
    side = (row.get("side") or "").upper()
    opening = (row.get("open_close") or "").upper() == "OPEN"
    direction = close_label = None
    if event in ("OPEN", "CLOSE"):
        if opening:
            direction, close_label = ("LONG" if side == "BUY" else "SHORT"), "OPENING"
        else:
            # a bought close closes a SHORT leg; a sold close closes a LONG leg (brokerfills._classify)
            direction, close_label = ("SHORT" if side == "BUY" else "LONG"), "CLOSING"
    raw = _action(row, option_type, is_option, qty)
    date = (row.get("trade_date") or "")[:10]
    return Fill(row=i, run_date=date, as_of=date, dated_from_as_of=False,
                action=raw[:40], event=event, is_option=is_option,
                symbol=(row.get("symbol") or "").strip(), ticker=ticker, option_type=option_type,
                strike=strike, expiration=expiration, leg_direction=direction, open_close=close_label,
                qty=qty, price=_num(row.get("price")), commission=_num(row.get("commission"), 0.0) or 0.0,
                fees=_num(row.get("fees"), 0.0) or 0.0, amount=_num(row.get("amount"), 0.0) or 0.0,
                raw_action=raw)


def _key(row):
    """The Book's own fill_id is the stable key. Prefixed, so a row read from the Book can never be mistaken
    for the same trade read from a website download -- the two sources are told apart on purpose."""
    base = "book|%s|%s|%s|%s|%s" % (row.get("fill_id"), (row.get("trade_date") or "")[:10],
                                    (row.get("symbol") or "").strip(), row.get("quantity"), row.get("price"))
    return hashlib.sha256(base.encode()).hexdigest()[:24]


def _label_assignment_shares(fills):
    """Fidelity writes the share leg of an assignment as "YOU BOUGHT ASSIGNED PUTS AS OF ..." and of a
    call-away as "YOU SOLD ASSIGNED CALLS ...", and the booker finds the share row by that text
    (fillimport._assign_item, _call_away_item). The Book's file does not label it, so the label is derived
    from the same facts the booker itself checks: a share row on the same day, in the same ticker, whose
    price is the option's strike and whose size is 100 contracts. Anything short of that is left alone, so a
    plain share purchase is never mistaken for an assignment.

    Returns the fills, with the matched share rows relabelled, and a list of what was relabelled."""
    out, notes = list(fills), []
    for i, share in enumerate(out):
        if share.is_option or share.event != "SHARE" or share.price is None:
            continue
        for opt in out:
            if not opt.is_option or opt.event != "ASSIGNED" or opt.ticker != share.ticker:
                continue
            if opt.as_of != share.as_of or opt.strike is None:
                continue
            if abs(abs(share.qty) - 100 * abs(opt.qty)) > 0.5:
                continue
            if abs(share.price - float(opt.strike)) >= 0.005:
                continue
            puts = opt.option_type == "PUT"
            if (puts and share.qty <= 0) or (not puts and share.qty >= 0):
                continue            # a put is assigned shares IN, a call away sends them OUT
            word = "ASSIGNED PUTS" if puts else "ASSIGNED CALLS"
            raw = "YOU %s %s AS OF %s %s" % ("BOUGHT" if puts else "SOLD", word, share.as_of,
                                             re.sub(r"^YOU (BOUGHT|SOLD) ", "", share.raw_action))
            out[i] = replace(share, raw_action=raw, action=raw[:40])
            notes.append("%s %s x%d at %g labelled as the share leg of the %s %g %s assignment"
                         % (share.as_of, share.ticker, abs(share.qty), share.price, opt.option_type,
                            opt.strike, opt.expiration))
            break
    return out, notes


def read_trades(path, desk=DESK, account=ACCOUNT):
    """One Export of the desk's rows, plus the rows the journal has not assigned (reported, never booked).
    Returns (Export, unassigned) where unassigned is a list of (row number, dict). The Export carries
    `labelled`: the share rows recognised as the share leg of an assignment or a call-away."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if rows and [c for c in COLUMNS if c not in rows[0]]:
        raise ValueError("the Book's trades file is missing columns: %s"
                         % ", ".join(c for c in COLUMNS if c not in rows[0]))
    fills, keys, unassigned, skipped = [], [], [], 0
    for i, row in enumerate(rows, start=2):
        if (row.get("account") or "").strip() != account:
            skipped += 1
            continue
        by = (row.get("tracked_by") or "").strip()
        if by == desk:
            fills.append(_fill(i, row))
            keys.append(_key(row))
        elif by:
            skipped += 1                      # another desk's trade
        else:
            unassigned.append((i, row))
    fills, labelled = _label_assignment_shares(fills)
    e = Export(path, FMT, fills, keys, skipped, False, False)
    e.labelled = labelled
    e.downloaded = built_at(os.path.join(os.path.dirname(path), "stamp.json"))
    return e, unassigned


def built_at(stamp_path):
    """When the Book last rebuilt the file, from its stamp. A fee the Book re-states later is told apart by
    this time, the way a Fidelity download's footer time is."""
    try:
        with open(stamp_path, encoding="utf-8") as handle:
            built = (json.load(handle) or {}).get("built")
    except (OSError, ValueError):
        return None
    if not built:
        return None
    built = built.strip().replace(" ", "T")
    return built if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", built) else None
