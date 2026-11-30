"""s170: does the Book-sourced reader hand the booker the right DAY, and label an assignment's share line
only when it should? Fixtures only -- no database, nothing booked, nothing of the live book read.

Usage: verify_truedays.py [MODULE.py]     (default ./bookfills.py)
"""
import csv, os, sys, tempfile
from importlib.machinery import SourceFileLoader

HELM = os.path.expanduser("~/mnt/helm")
os.environ.setdefault("HELM_ROOT", HELM)
sys.path.insert(0, HELM)
MOD = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "bookfills.py")
B = SourceFileLoader("bookfills_under_test", MOD).load_module()

COLS = list(B.COLUMNS) + list(B.TRUE_COLUMNS)
PASS, FAIL = [], []


def check(name, got, want):
    (PASS if got == want else FAIL).append((name, got, want))


def row(fill_id, trade_date, event, side, open_close, symbol, kind, quantity, price,
        description="", position_id="", tracked_by="HELM", account="Rollover IRA",
        true_trade_date=None, true_date_basis="", arrived_by="", pair_fill_id="",
        commission="0", fees="0", amount="0"):
    return {"fill_id": fill_id, "trade_date": trade_date, "settle_date": trade_date, "account": account,
            "event": event, "side": side, "open_close": open_close, "symbol": symbol, "kind": kind,
            "quantity": quantity, "price": price, "commission": commission, "fees": fees, "amount": amount,
            "description": description or symbol, "position_id": position_id, "tracked_by": tracked_by,
            "true_trade_date": trade_date if true_trade_date is None else true_trade_date,
            "true_date_basis": true_date_basis, "arrived_by": arrived_by, "pair_fill_id": pair_fill_id}


def write(rows, drop_true=False):
    cols = list(B.COLUMNS) if drop_true else COLS
    path = tempfile.mkstemp(suffix=".csv", prefix="book_")[1]
    with open(path, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return path


def read(rows, drop_true=False):
    return B.read_trades(write(rows, drop_true))


def find(e, ticker, option=None, event=None):
    out = [f for f in e.fills if f.ticker == ticker
           and (option is None or f.is_option == option) and (event is None or f.event == event)]
    return out[0] if len(out) == 1 else None


# ---------------------------------------------------------------- the Alphabet case, as the Book describes it
ALPHA_OPT = row("B1", "2026-11-06", "ASSIGNED", "", "CLOSE", "GOOGL261106P335", "option", "1", "",
                description="GOOGL NOV 06 26 335 PUT", true_trade_date="2026-11-05",
                true_date_basis="fidelity as-of", arrived_by="assignment", pair_fill_id="B2")
ALPHA_SH = row("B2", "2026-11-06", "BOUGHT", "BUY", "", "GOOGL", "stock", "100", "335",
               description="ALPHABET INC", true_trade_date="2026-11-05",
               true_date_basis="fidelity as-of", arrived_by="assignment", pair_fill_id="B1")

e, un = read([ALPHA_OPT, ALPHA_SH])
opt, sh = find(e, "GOOGL", True), find(e, "GOOGL", False)
check("1a assigned option is dated the day it happened", opt.as_of, "2026-11-05")
check("1b the share line is dated the same day", sh.as_of, "2026-11-05")
check("1c the posted day is kept as the run date", (opt.run_date, sh.run_date), ("2026-11-06", "2026-11-06"))
check("1d both halves are flagged as moved off the posted day", (opt.dated_from_as_of, sh.dated_from_as_of),
      (True, True))
check("1e the share line reads the way the booker looks for it",
      sh.raw_action.upper().startswith("YOU BOUGHT ASSIGNED PUTS AS OF 2026-11-05"), True)
check("1f the booker's own text test passes", "ASSIGNED PUTS" in sh.raw_action.upper(), True)
check("1g the pair is reported as paired by the Book",
      any("paired by the Book" in m for m in e.labelled), True)
check("1h no faults", e.pair_faults, [])
check("1i the day it moved is reported", len(e.moved_days), 2)
check("1j nothing unassigned", len(un), 0)

# ------------------------------------------------------- the same file without the Book's four new columns
e2, _ = read([ALPHA_OPT, ALPHA_SH], drop_true=True)
opt2, sh2 = find(e2, "GOOGL", True), find(e2, "GOOGL", False)
check("2a without the columns it falls back to the posted day", (opt2.as_of, sh2.as_of),
      ("2026-11-06", "2026-11-06"))
check("2b and says so", bool(e2.dating) and "posted" in e2.dating, True)
check("2c the share line is still labelled, on its facts",
      "ASSIGNED PUTS" in sh2.raw_action.upper(), True)
check("2d nothing claims to have been paired by the Book",
      any("paired by the Book" in m for m in e2.labelled), False)
check("2e no day is reported as moved", e2.moved_days, [])
check("2f with the columns there is no dating warning", e.dating, None)

# --------------------------------------------------------------------------------- a call away (shares out)
CALL_OPT = row("C1", "2026-11-26", "ASSIGNED", "", "CLOSE", "ABBV261120C230", "option", "1", "",
               description="ABBV NOV 20 26 230 CALL", true_trade_date="2026-11-25",
               true_date_basis="fidelity as-of", arrived_by="assignment", pair_fill_id="C2")
CALL_SH = row("C2", "2026-11-26", "SOLD", "SELL", "", "ABBV", "stock", "-100", "230",
              description="ABBVIE INC", true_trade_date="2026-11-25",
              true_date_basis="fidelity as-of", arrived_by="assignment", pair_fill_id="C1")
e3, _ = read([CALL_OPT, CALL_SH])
sh3 = find(e3, "ABBV", False)
check("3a a called-away share line reads as the booker looks for it",
      "ASSIGNED CALLS" in sh3.raw_action.upper(), True)
check("3b and sells", sh3.raw_action.upper().startswith("YOU SOLD ASSIGNED CALLS"), True)
check("3c dated the day it happened", sh3.as_of, "2026-11-25")

# ----------------------------------------------------------------------- an exercise is NOT dressed up as one
EX_OPT = row("E1", "2026-08-24", "EXERCISED", "", "CLOSE", "LRCX260821P350", "option", "13", "",
             description="LRCX AUG 21 26 350 PUT", true_trade_date="2026-08-21",
             true_date_basis="fidelity as-of", arrived_by="exercise", pair_fill_id="E2")
EX_SH = row("E2", "2026-08-24", "SOLD", "SELL", "", "LRCX", "stock", "-1300", "350",
            description="LAM RESEARCH", true_trade_date="2026-08-21",
            true_date_basis="fidelity as-of", arrived_by="exercise", pair_fill_id="E1")
e4, _ = read([EX_OPT, EX_SH])
sh4 = find(e4, "LRCX", False)
check("4a an exercise's share line is not labelled as an assignment",
      "ASSIGNED" in sh4.raw_action.upper(), False)
check("4b it is reported as left for the desk",
      any("exercise" in m for m in e4.labelled), True)
check("4c but it is still dated the day it happened", sh4.as_of, "2026-08-21")

# ------------------------------------------------- the Book pairs two rows whose facts do not hold (price)
BAD_OPT = row("F1", "2026-11-06", "ASSIGNED", "", "CLOSE", "NOW261106P900", "option", "1", "",
              true_trade_date="2026-11-05", arrived_by="assignment", pair_fill_id="F2")
BAD_SH = row("F2", "2026-11-06", "BOUGHT", "BUY", "", "NOW", "stock", "100", "905",
             true_trade_date="2026-11-05", arrived_by="assignment", pair_fill_id="F1")
e5, _ = read([BAD_OPT, BAD_SH])
sh5 = find(e5, "NOW", False)
check("5a a pair whose shares came in off the strike is not labelled",
      "ASSIGNED" in sh5.raw_action.upper(), False)
check("5b and the fault is reported in plain words",
      any("strike" in f for f in e5.pair_faults), True)

# ------------------------------------------- the Book's two halves disagree on the day (protect the booker)
SPLIT_OPT = row("G1", "2026-11-06", "ASSIGNED", "", "CLOSE", "DELL261106P345", "option", "1", "",
                true_trade_date="2026-11-05", arrived_by="assignment", pair_fill_id="G2")
SPLIT_SH = row("G2", "2026-11-06", "BOUGHT", "BUY", "", "DELL", "stock", "100", "345",
               true_trade_date="2026-11-06", arrived_by="assignment", pair_fill_id="G1")
e6, _ = read([SPLIT_OPT, SPLIT_SH])
sh6 = find(e6, "DELL", False)
check("6a halves dated differently are not labelled", "ASSIGNED" in sh6.raw_action.upper(), False)
check("6b the different days are reported", any("different days" in f for f in e6.pair_faults), True)

# --------------------------------------- marked as an assignment, but the other half is not in the file
ORPHAN_SH = row("H1", "2026-11-06", "BOUGHT", "BUY", "", "PFE", "stock", "100", "28",
                true_trade_date="2026-11-05", arrived_by="assignment", pair_fill_id="H9")
e7, _ = read([ORPHAN_SH])
check("7a an orphan mark is reported", any("other half" in f for f in e7.pair_faults), True)
check("7b and the shares are left unlabelled", "ASSIGNED" in find(e7, "PFE", False).raw_action.upper(), False)

# ----------------------- a plain share purchase on an assignment's day is never mistaken for the assignment
PLAIN_OPT = row("I1", "2026-11-06", "ASSIGNED", "", "CLOSE", "CVX261106P150", "option", "1", "",
                true_trade_date="2026-11-05", arrived_by="assignment", pair_fill_id="I2")
PLAIN_SH = row("I2", "2026-11-06", "BOUGHT", "BUY", "", "CVX", "stock", "100", "150",
               true_trade_date="2026-11-05", arrived_by="assignment", pair_fill_id="I1")
EXTRA_SH = row("I3", "2026-11-05", "BOUGHT", "BUY", "", "CVX", "stock", "40", "151.20")
e8, _ = read([PLAIN_OPT, PLAIN_SH, EXTRA_SH])
extra = [f for f in e8.fills if f.ticker == "CVX" and not f.is_option and abs(f.qty) == 40][0]
paired = [f for f in e8.fills if f.ticker == "CVX" and not f.is_option and abs(f.qty) == 100][0]
check("8a the ordinary purchase is left alone", "ASSIGNED" in extra.raw_action.upper(), False)
check("8b the assignment's own shares are labelled", "ASSIGNED PUTS" in paired.raw_action.upper(), True)

# ------------------------------------------------------------ the row's key does not move with the true day
k_posted = B._key(dict(ALPHA_SH, true_trade_date="2026-11-06"))
k_true = B._key(ALPHA_SH)
k_none = B._key({k: v for k, v in ALPHA_SH.items() if k not in B.TRUE_COLUMNS})
check("9a a true day filled in later cannot re-book a trade", k_posted == k_true == k_none, True)

# ------------------------------------------------------------------------------ unreadable true-day values
for i, bad in enumerate(("", "   ", "n/a", "2026-13-40", "11/05/2026", "2026-11-5", "posted day")):
    r = row("J%d" % i, "2026-11-06", "OPEN", "SELL", "OPEN", "AVGO261218P330", "option", "-1", "9.10",
            true_trade_date=bad)
    ej, _ = read([r])
    f = ej.fills[0]
    check("10.%d an unreadable true day (%r) falls back to the posted day" % (i, bad),
          (f.as_of, f.dated_from_as_of), ("2026-11-06", False))

# ------------------------------------------------------------------- an ordinary trade is dated as before
ORD = row("K1", "2026-11-25", "TRADE", "SELL", "OPEN", "AVGO261218P330", "option", "-2", "9.10",
          description="AVGO DEC 18 26 330 PUT", true_date_basis="posted day (as-of wording not in any "
          "download on hand)")
e11, _ = read([ORD])
f11 = e11.fills[0]
check("11a an ordinary sale keeps its day", (f11.as_of, f11.run_date), ("2026-11-25", "2026-11-25"))
check("11b and is not flagged as moved", f11.dated_from_as_of, False)
check("11c it opens a short", (f11.event, f11.leg_direction, f11.open_close), ("OPEN", "SHORT", "OPENING"))
check("11d strike and expiry still read", (f11.strike, f11.expiration, f11.option_type),
      (330.0, "2026-12-18", "PUT"))

# ----------------------------------------------------- another desk's row, and one the journal has not given
OTHER = row("L1", "2026-11-25", "TRADE", "BUY", "OPEN", "MSFT", "stock", "10", "500", tracked_by="FACTOR LAB")
BLANK = row("L2", "2026-11-25", "TRADE", "BUY", "OPEN", "KO", "stock", "10", "70", tracked_by="")
e12, un12 = read([ORD, OTHER, BLANK])
check("12a another desk's trade is not HELM's", [f.ticker for f in e12.fills], ["AVGO"])
check("12b an unassigned row is reported, never booked", [r.get("fill_id") for _, r in un12], ["L2"])

# ------------------------------------------------- a partial assignment: 13 of 20 contracts, 1,300 shares
PART_OPT = row("M1", "2026-08-20", "ASSIGNED", "", "CLOSE", "LRCX260821P360", "option", "13", "",
               true_trade_date="2026-08-19", arrived_by="assignment", pair_fill_id="M2")
PART_SH = row("M2", "2026-08-20", "BOUGHT", "BUY", "", "LRCX", "stock", "1300", "360",
              true_trade_date="2026-08-19", arrived_by="assignment", pair_fill_id="M1")
e13, _ = read([PART_OPT, PART_SH])
sh13 = find(e13, "LRCX", False)
check("13a 1,300 shares against 13 contracts is a pair", "ASSIGNED PUTS" in sh13.raw_action.upper(), True)
check("13b dated the day it happened", sh13.as_of, "2026-08-19")

print("module under test: %s" % MOD)
print("PASS %d   FAIL %d" % (len(PASS), len(FAIL)))
for name, got, want in FAIL:
    print("  FAIL %-58s got %r want %r" % (name, got, want))
sys.exit(1 if FAIL else 0)
