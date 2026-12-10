"""s173: moved here unchanged from _s169b/bookfills.py, with read_holdings() added.

s169b (Russ, 2026-11-30): read the Book of Books' published trades file into the same shape HELM's Fidelity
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
from datetime import datetime

from helm.brokerfills import Export, Fill

DESK = "HELM"
ACCOUNT = "Rollover IRA"
FMT = "BOOK_TRADES"
SYMBOL = re.compile(r"^-?([A-Z]+)(\d{2})(\d{2})(\d{2})([CP])(\d+(?:\.\d+)?)$")
COLUMNS = ("fill_id", "trade_date", "settle_date", "account", "event", "side", "open_close", "symbol", "kind",
           "quantity", "price", "commission", "fees", "amount", "description", "position_id", "tracked_by")
# Added by the Book on 2026-11-30. Expected, not required: a file without them still reads, dated on the
# posted day, with an assignment's share line matched on its facts -- which is what this reader did before.
TRUE_COLUMNS = ("true_trade_date", "true_date_basis", "arrived_by", "pair_fill_id")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _true_date(row, posted):
    """The day the trade really happened, from the Book's `true_trade_date` -- Fidelity's as-of day where it
    states one, otherwise the posted day. It matters because Fidelity posts an assignment the business day
    AFTER it happens: the November Alphabet put was assigned on the 5th and posted on the 6th, and the day
    the shares arrive is the day the sleeve changes. Unreadable or absent -> the posted day, as before.

    Returns (date, from_true_day). The posted day is kept as the row's run_date either way, so the record
    still shows what Fidelity printed."""
    text = (row.get("true_trade_date") or "").strip()[:10]
    if not ISO_DATE.match(text):
        return posted, False
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return posted, False
    return text, text != posted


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
    posted = (row.get("trade_date") or "")[:10]
    date, from_true = _true_date(row, posted)
    return Fill(row=i, run_date=posted, as_of=date, dated_from_as_of=from_true,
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


def _pair_fault(share, opt):
    """The facts the booker itself checks on an assignment's share line (fillimport._assign_item,
    _call_away_item). Returns a plain-words fault, or None when the pair holds."""
    if opt.strike is None or share.price is None:
        return "no strike, or no price on the shares"
    if opt.as_of != share.as_of:
        return "different days -- shares %s, option %s" % (share.as_of, opt.as_of)
    if abs(abs(share.qty) - 100 * abs(opt.qty)) > 0.5:
        return "%d shares against %d contracts" % (abs(share.qty), abs(opt.qty))
    if abs(share.price - float(opt.strike)) >= 0.005:
        return "shares at %g, strike %g" % (share.price, opt.strike)
    if (opt.option_type == "PUT" and share.qty <= 0) or (opt.option_type == "CALL" and share.qty >= 0):
        return "shares on the wrong side for %s" % (opt.option_type or "?").lower()
    return None


def _relabel(share, opt):
    """The share line, written the way Fidelity writes the share leg of an assignment or a call-away."""
    puts = opt.option_type == "PUT"
    word = "ASSIGNED PUTS" if puts else "ASSIGNED CALLS"
    raw = "YOU %s %s AS OF %s %s" % ("BOUGHT" if puts else "SOLD", word, share.as_of,
                                     re.sub(r"^YOU (BOUGHT|SOLD) ", "", share.raw_action))
    return replace(share, raw_action=raw, action=raw[:40])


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


def _label_from_pairs(fills, rows):
    """Label the share leg of an assignment using the Book's own mark (2026-11-30): `arrived_by` says
    assignment or exercise on BOTH halves, and `pair_fill_id` on each half names the other, so the pair is a
    lookup instead of a guess. The facts the booker checks are still checked, and a pair that fails them is
    reported rather than labelled -- the booker would refuse it anyway, and a wrong label is worse than none.

    An EXERCISE is not labelled: HELM reports an exercise and Russ books it by hand, so dressing its share
    line as an assignment would hand the booker a trade it must not take.

    Returns (fills, notes, faults, unpaired) where unpaired are the share rows the Book did not pair -- they
    go on to the older matching-on-facts path."""
    out, notes, faults, unpaired = list(fills), [], [], []
    by_id = {}
    for idx, row in enumerate(rows):
        fid = (row.get("fill_id") or "").strip()
        if fid:
            by_id[fid] = idx
    for i, share in enumerate(out):
        if share.is_option or share.event != "SHARE" or share.price is None:
            continue
        row = rows[i]
        arrived = (row.get("arrived_by") or "").strip().lower()
        pair = (row.get("pair_fill_id") or "").strip()
        if not arrived:
            unpaired.append(i)
            continue
        if arrived == "exercise":
            notes.append("%s %s x%d: the share leg of an exercise -- left unlabelled, exercises are booked "
                         "by hand" % (share.as_of, share.ticker, abs(share.qty)))
            continue
        target = by_id.get(pair)
        if target is None or not out[target].is_option or out[target].event != "ASSIGNED":
            faults.append("%s %s x%d is marked as arriving by assignment, but its other half (%s) is not an "
                          "assigned option in this file" % (share.as_of, share.ticker, abs(share.qty),
                                                            pair or "not named"))
            unpaired.append(i)
            continue
        opt = out[target]
        fault = _pair_fault(share, opt)
        if fault:
            faults.append("%s %s: the Book pairs these shares with the %s %g %s, but %s -- not labelled"
                          % (share.as_of, share.ticker, opt.option_type, opt.strike, opt.expiration, fault))
            continue
        out[i] = _relabel(share, opt)
        notes.append("%s %s x%d at %g labelled as the share leg of the %s %g %s assignment (paired by the "
                     "Book)" % (share.as_of, share.ticker, abs(share.qty), share.price, opt.option_type,
                                opt.strike, opt.expiration))
    return out, notes, faults, unpaired


def read_trades(path, desk=DESK, account=ACCOUNT):
    """One Export of the desk's rows, plus the rows the journal has not assigned (reported, never booked).
    Returns (Export, unassigned) where unassigned is a list of (row number, dict). The Export carries
    `labelled`: the share rows recognised as the share leg of an assignment or a call-away."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if rows and [c for c in COLUMNS if c not in rows[0]]:
        raise ValueError("the Book's trades file is missing columns: %s"
                         % ", ".join(c for c in COLUMNS if c not in rows[0]))
    fills, keys, mine, unassigned, skipped = [], [], [], [], 0
    for i, row in enumerate(rows, start=2):
        if (row.get("account") or "").strip() != account:
            skipped += 1
            continue
        by = (row.get("tracked_by") or "").strip()
        if by == desk:
            fills.append(_fill(i, row))
            keys.append(_key(row))
            mine.append(row)
        elif by:
            skipped += 1                      # another desk's trade
        else:
            unassigned.append((i, row))
    missing = [c for c in TRUE_COLUMNS if rows and c not in rows[0]]
    faults = []
    if missing:
        fills, labelled = _label_assignment_shares(fills)
        dating = ("the Book's file has none of the %s columns, so trades are dated on the day Fidelity "
                  "posted them and an assignment's share line is matched on its facts"
                  % ", ".join(missing))
    else:
        fills, labelled, faults, unpaired = _label_from_pairs(fills, mine)
        if unpaired:
            spare = [f for i, f in enumerate(fills) if i in set(unpaired)]
            relabelled, more = _label_assignment_shares(spare)
            swap = dict(zip(unpaired, relabelled))
            fills = [swap.get(i, f) for i, f in enumerate(fills)]
            labelled = labelled + ["%s (matched on its facts, not paired by the Book)" % m for m in more]
        dating = None
    moved = [f for f in fills if f.dated_from_as_of]
    e = Export(path, FMT, fills, keys, skipped, False, False)
    e.labelled = labelled
    e.pair_faults = faults
    e.dating = dating
    e.moved_days = ["%s %s %s: happened %s, Fidelity posted it %s"
                    % (f.ticker, f.event.lower(), "%g" % f.strike if f.strike else "", f.as_of, f.run_date)
                    for f in moved]
    e.downloaded = built_at(os.path.join(os.path.dirname(path), "stamp.json"))
    e.rows = mine                           # s176: the Book's rows behind fills/keys, same order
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


def read_holdings(folder, account=ACCOUNT):
    """s173: the account's shares from the Book's holdings.csv, in the shape brokerfills.read_positions gives
    -- HELM's share of a dividend on HELM-held shares is worked from it. None when the file or its download date
    can't be read (the dividend is then reported, as with no Positions download). Options, cash and the pending
    line are left out."""
    path = os.path.join(folder, "holdings.csv")
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    except OSError:
        return None
    try:
        with open(os.path.join(folder, "stamp.json"), encoding="utf-8") as handle:
            when = ((json.load(handle) or {}).get("holdings") or {}).get("downloaded") or ""
    except (OSError, ValueError):
        when = ""
    when = when.strip()[:10]
    if not ISO_DATE.match(when):
        return None
    shares, last = {}, {}
    for row in rows:
        if (row.get("account") or "").strip() != account or (row.get("option") or "").strip():
            continue
        sym = (row.get("symbol") or "").strip().upper()
        if not re.match(r"^[A-Z.]+$", sym):
            continue
        q = _num(row.get("quantity"))
        if q is None:
            continue
        shares[sym] = shares.get(sym, 0) + int(round(q))
        price = _num(row.get("price"))
        if price:
            last[sym] = price
    return {"path": path, "downloaded": when, "shares": shares, "last": last}


def unbooked(exp, known, start):
    """s176 (Russ, 2026-12-10): the trades the Book's journal gives to HELM, dated `start` or later, that the import
    has not yet seen -- their key is in neither broker_fills nor broker_not_helm (`fillimport.known_keys`). Shown at
    the top of Today so a trade Russ made is not missing from HELM's book unnoticed; booked only by `helm fills
    --apply`. A row the import reports and does not book stays here, which is true: it is not in HELM's book.
    `exp` is read_trades' first value."""
    rows = getattr(exp, "rows", None)
    if rows is None or not (len(rows) == len(exp.fills) == len(exp.keys)):
        raise ValueError("the trades file's rows and fills don't line up")
    out = []
    for f, k, row in zip(exp.fills, exp.keys, rows):
        if f.as_of < start or k in known:
            continue
        out.append({"day": f.as_of, "symbol": (row.get("symbol") or "").strip().upper(),
                    "side": (row.get("side") or "").lower(),
                    "what": (row.get("open_close") or row.get("event") or "").lower(),
                    "qty": row.get("quantity"), "price": row.get("price") or "\u2014",
                    "fill_id": row.get("fill_id")})
    out.sort(key=lambda r: (r["day"], r["symbol"]))
    return out


MONEY_MARKET = ("SPAXX", "FDRXX", "FZFXX", "SPRXX", "FCASH", "CORE")


def waiting(unassigned, start):
    """s173: the trades the Book's journal has not given to any desk, dated `start` or later -- what `helm fills`
    lists and Today shows (one rule, two readers). A money-market dividend is the cash's interest, never a desk's
    trade, and is left out. `unassigned` is read_trades' second value."""
    out = []
    for _, row in unassigned:
        day = ((row.get("true_trade_date") or "").strip() or (row.get("trade_date") or ""))[:10]
        sym = (row.get("symbol") or "").strip().upper()
        if day < start or ((row.get("event") or "").upper() == "DIVIDEND" and sym.rstrip("*") in MONEY_MARKET):
            continue
        out.append({"day": day, "symbol": sym, "side": (row.get("side") or "").lower(),
                    "what": (row.get("open_close") or row.get("event") or "").lower(),
                    "qty": row.get("quantity"), "price": row.get("price") or "—"})
    return out
