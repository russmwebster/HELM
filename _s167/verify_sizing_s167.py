"""s167: the put and spread lines sized end to end through puttool._row / spreadtool._row on a DB copy, old tree vs new.
Usage: HELM_DB=COPY HELM_ACCOUNT_LIMITS=FILE python3 -B verify_sizing_s167.py ENG"""
import os, sys
ENG = sys.argv[1]; sys.path.insert(0, ENG)
from helm import puttool as P, spreadtool as SP, sleeve as S, todayview as TV
from helm.db import get_conn
print("code loaded from:", P.__file__, "| limits:", os.environ.get("HELM_ACCOUNT_LIMITS"))
conn = get_conn(); db = os.environ["HELM_DB"]; b = S.book()
# the 11-27 09:04 put list's contracts, re-sized now
for t, k in (("LRCX", 165), ("ARM", 140), ("DELL", 260), ("NOW", 85), ("IBIT", 31), ("IWM", 257), ("SPY", 689), ("GLD", 310)):
    ch = {"ticker": t, "grade": "A", "earn_line": "x", "upcoming": None, "iv_rank": 60}
    best = {"strike": float(k), "expiration": "2026-12-31", "dte": 34, "bid": 1.0, "ask": 1.1, "mid": 1.05, "spread_pct": 9}
    r = P._row(conn, ch, best, k * 1.1, b, db)
    print("  put %-5s %4g  size %-3s %-14s %-60s | %s" % (t, k, r["size_n"], r["size_binding"], P.decision_text(r), TV.put_limits(r)))
for t, ml, k in (("QQQ", 2479.0, 605), ("SPY", 2993.0, 690), ("IWM", 1087.0, 256), ("XLP", 412.0, 88)):
    ch = {"ticker": t, "grade": "FUND", "earn_line": "fund", "upcoming": None, "iv_rank": 60}
    s = {"expiry": "2026-12-24", "dte": 27, "spot": k * 1.05, "width_pct": 5, "width": 30, "credit": 5, "max_loss": ml,
         "gap": 0.2, "gap_pct": 4, "credit_frac": 0.17, "ann_return": 0.5,
         "short": {"strike": k, "bid": 1, "ask": 1.1, "mid": 1.05}, "long": {"strike": k - 30, "bid": 1, "ask": 1.1, "mid": 1.05}}
    r = SP._row(conn, ch, s, b, db)
    print("  spread %-4s worst %6s  size %-3s %-12s worst at size %7s  %s" % (t, int(ml), r["size_n"], r["size_binding"],
          int(ml * (r["size_n"] or 0)), SP.decision_text(r)))
