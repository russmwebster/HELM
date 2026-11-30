"""s170 (Russ, 2026-11-30): teach the Book-sourced reader the four columns the Book added on 11/30 --
the true day of a trade, and the assignment mark on both halves of a pair.

Dry run by default; --apply writes. Anchors are counted; a tree that already carries the change is refused.
Usage: patch_truedays.py TARGET.py [--apply]
"""
import hashlib, os, re, shutil, sys, time

SENTINEL = "def _true_date("

A1_OLD = '''COLUMNS = ("fill_id", "trade_date", "settle_date", "account", "event", "side", "open_close", "symbol", "kind",
           "quantity", "price", "commission", "fees", "amount", "description", "position_id", "tracked_by")
'''
A1_NEW = '''COLUMNS = ("fill_id", "trade_date", "settle_date", "account", "event", "side", "open_close", "symbol", "kind",
           "quantity", "price", "commission", "fees", "amount", "description", "position_id", "tracked_by")
# Added by the Book on 2026-11-30. Expected, not required: a file without them still reads, dated on the
# posted day, with an assignment's share line matched on its facts -- which is what this reader did before.
TRUE_COLUMNS = ("true_trade_date", "true_date_basis", "arrived_by", "pair_fill_id")
ISO_DATE = re.compile(r"^\\d{4}-\\d{2}-\\d{2}$")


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
'''

A2_OLD = '''import re

from dataclasses import replace
'''
A2_NEW = '''import re

from dataclasses import replace
from datetime import datetime
'''

A3_OLD = '''    raw = _action(row, option_type, is_option, qty)
    date = (row.get("trade_date") or "")[:10]
    return Fill(row=i, run_date=date, as_of=date, dated_from_as_of=False,
'''
A3_NEW = '''    raw = _action(row, option_type, is_option, qty)
    posted = (row.get("trade_date") or "")[:10]
    date, from_true = _true_date(row, posted)
    return Fill(row=i, run_date=posted, as_of=date, dated_from_as_of=from_true,
'''

A4_OLD = '''def _label_assignment_shares(fills):'''
A4_NEW = '''def _pair_fault(share, opt):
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


def _label_assignment_shares(fills):'''

A5_OLD = '''def read_trades(path, desk=DESK, account=ACCOUNT):'''
A5_NEW = '''def _label_from_pairs(fills, rows):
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


def read_trades(path, desk=DESK, account=ACCOUNT):'''

A6_OLD = '''    fills, keys, unassigned, skipped = [], [], [], 0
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
'''
A6_NEW = '''    fills, keys, mine, unassigned, skipped = [], [], [], [], 0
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
'''

PAIRS = [(A2_OLD, A2_NEW), (A1_OLD, A1_NEW), (A3_OLD, A3_NEW), (A4_OLD, A4_NEW), (A5_OLD, A5_NEW),
         (A6_OLD, A6_NEW)]


def main():
    target = sys.argv[1]
    apply = "--apply" in sys.argv
    text = open(target, encoding="utf-8").read()
    if SENTINEL in text:
        print("REFUSED: %s already carries the change" % target)
        return 1
    for n, (old, new) in enumerate(PAIRS, start=1):
        count = text.count(old)
        if count != 1:
            print("REFUSED: anchor %d appears %d times, expected 1" % (n, count))
            return 1
        text = text.replace(old, new)
    print("%d anchors replaced" % len(PAIRS))
    if not apply:
        print("dry run -- nothing written. new length %d bytes" % len(text))
        return 0
    shutil.copy2(target, target + ".bak-%s-s170" % time.strftime("%Y%m%d"))
    with open(target, "w", encoding="utf-8") as h:
        h.write(text)
    back = open(target, encoding="utf-8").read()
    print("written. sha256 %s" % hashlib.sha256(back.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
