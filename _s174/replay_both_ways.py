#!/usr/bin/env python3
"""_s174/replay_both_ways.py -- READ-ONLY preview: the put list under the old screen and the new one, today.

No chain is read. Each name's contract is the best one HELM recorded for it in the last week of put lists
(newest first), with its days re-counted to today; open interest is not in those records, so the open-interest
rule cannot act here. Names the old grade floor kept off have no recorded contract -- they show as
"no contract on record", which is the limit of a replay; the live run on the Mac is the real comparison.
Run on a copy:  HELM_DB=<copy> HELM_FOR_DESKS=<for-desks> python3 _s174/replay_both_ways.py [YYYY-MM-DD]
"""
import os, sys, sqlite3
from datetime import date, timedelta

os.environ.setdefault("COLUMNS", "200")
today = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
from helm import puttool as P, pricecond as PC
from helm.config import DB_PATH
print("code:", P.__file__, "| db:", DB_PATH, "| today:", today)
conn = sqlite3.connect(str(DB_PATH)); conn.row_factory = sqlite3.Row
since = (today - timedelta(days=7)).isoformat()
rec = {}
for r in conn.execute("""SELECT c.ticker, c.expiry, c.strike, c.spot, c.bid, c.ask, c.mid, c.spread_pct, c.delta, c.iv
                         FROM put_candidates c JOIN put_runs r ON r.id=c.run_id WHERE r.run_at>=? ORDER BY r.run_at DESC""",
                      (since,)):
    rec.setdefault(r[0], tuple(r))


def fetch(t):
    r = rec.get(t)
    if not r:
        return [], None, "no contract on record"
    _, exp, k, spot, bid, ask, mid, sp, d, iv = r
    dte = (date.fromisoformat(exp) - today).days
    return [{"source": "ibkr", "expiration": exp, "dte": dte, "strike": k, "bid": bid, "ask": ask, "mid": mid,
             "spread_pct": sp, "delta": d, "iv": iv, "oi": 0, "oi_read": False}], spot, None


runs = {}
for ver in ("v2", "v3"):
    if ver == "v2":
        os.environ["HELM_PUTS_V2"] = "1"
    else:
        os.environ.pop("HELM_PUTS_V2", None)
    runs[ver] = P.build(conn, today, fetch=fetch)


def show(run, ver):
    c = run["candidates"]
    print("\n==== %s  universe %s  passed the screen %s  with a contract %s  light %s %s" % (
        ver, run["n_universe"], run["n_checked"], run["n_found"], run.get("light"), run.get("light_problem") or ""))
    if run.get("screen_problem"):
        print("  screen problem:", run["screen_problem"])
    print("  %-3s %-5s %-5s %-8s %7s %6s %6s %6s %5s %5s  %-8s %-14s %s" % (
        "#", "name", "grade", "group", "strike", "yr%", "crash", "score", "size", "light", "IVpct", "health", "history"))
    for x in c[:20]:
        print("  %-3s %-5s %-5s %-8s %7.1f %6.1f %6s %6s %5s %5s  %-8s %-14s %s" % (
            x["rank"], x["ticker"], x["grade"], (x.get("price_condition") or "")[:8], x["strike"], x["ann_return"] * 100,
            ("%.0f%%" % (x["crash_share"] * 100)) if x.get("crash_share") else "",
            ("%.2f" % x["score"]) if x.get("score") else "", x["size_n"],
            x.get("size_before_light") if x.get("size_before_light") is not None else "",
            ("%.0f" % x["iv_pct"]) if x.get("iv_pct") is not None else "",
            (x.get("health_warn") or "")[:14], (x.get("history_text") or "")[:44]))


for v in ("v2", "v3"):
    show(runs[v], v)
a = {x["ticker"] for x in runs["v2"]["candidates"]}
b = {x["ticker"] for x in runs["v3"]["candidates"]}
print("\nonly under the old screen:", sorted(a - b))
for t in sorted(a - b):
    print("   %-5s %s" % (t, runs["v3"]["rejects"].get(t)))
print("only under the new screen:", sorted(b - a))
from collections import Counter
def kind(w):
    for k in ("grade", "company size", "trades $", "IV percentile", "IV rank", "extreme", "earnings", "reliable",
              "no contract on record", "spread", "delta", "same company", "not in the Book"):
        if k in w:
            return k
    return w[:30]
for v in ("v2", "v3"):
    print("reasons left off, %s:" % v, dict(Counter(kind(w) for w in runs[v]["rejects"].values()).most_common()))
print("\nnames the new screen passes that no recent list priced (need a live run):",
      sorted(t for t, w in runs["v3"]["rejects"].items() if w == "no contract on record"))
