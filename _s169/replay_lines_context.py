"""s169: context for the close-line replay -- WHEN the lines fire relative to the 21-day rule, how much of the
aggregate comes from a few trades, and what the trade looked like at the firing. Read-only; a DB copy.
Usage: ENG=<engine tree> replay_lines_context.py COPY.db"""
import os
import sqlite3
import sys
from datetime import date

sys.path.insert(0, os.environ.get("ENG", "/tmp/s169/helm"))
from helm import advice as A      # noqa: E402

db = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
db.row_factory = sqlite3.Row
rows = db.execute(
    "SELECT p.id,p.ticker,p.opened_at,p.closed_at,p.exit_reason,l.strike,l.open_price,l.close_price,l.contracts,"
    "l.multiplier,l.expiration FROM positions p JOIN legs l ON l.position_id=p.id WHERE p.book='REAL' "
    "AND p.strategy='CSP' AND p.status='CLOSED' AND l.leg_role='SHORT_PUT' AND l.close_price IS NOT NULL").fetchall()
fired, held = [], []
for r in rows:
    if db.execute("SELECT count(*) FROM legs WHERE position_id=?", (r["id"],)).fetchone()[0] != 1:
        continue
    cks = db.execute("SELECT checked_at,spot_price,current_price,data_quality FROM checks WHERE position_id=? "
                     "AND checked_at<=? AND spot_price IS NOT NULL AND current_price IS NOT NULL "
                     "ORDER BY checked_at", (r["id"], r["closed_at"])).fetchall()
    if not cks:
        continue
    k, prem, n, m = r["strike"], r["open_price"], r["contracts"], r["multiplier"] or 100
    actual = (prem - r["close_price"]) * n * m
    exp = date.fromisoformat(str(r["expiration"])[:10])
    hit = None
    for c in cks:
        if (c["data_quality"] or "GOOD") != "GOOD":
            continue
        rs = {x["key"]: x for x in A.put_close_rows(c["spot_price"], k, prem, c["current_price"])}
        if rs["close_count"]["state"] == "fired":
            hit = c
            break
    if hit is None:
        held.append(actual)
        continue
    dte = (exp - date.fromisoformat(hit["checked_at"][:10])).days
    rule = (prem - hit["current_price"]) * n * m
    band = (prem / k) * 100.0                       # the premium as % of the strike = the width of the hold band
    fired.append(dict(t=r["ticker"], opened=r["opened_at"][:10], dte=dte, rule=rule, actual=actual,
                      diff=rule - actual, cash=k * n * m, band=band,
                      exp_days=(exp - date.fromisoformat(r["opened_at"][:10])).days))
print("closed by the lines: %d; untouched: %d" % (len(fired), len(held)))
print("\n-- when the lines fire, against the 21-day rule")
for lo, hi, lab in ((22, 999, "more than 21 days left (the lines act FIRST)"), (0, 21, "21 days or fewer left"),
                    (-999, -1, "after expiry (should be none)")):
    g = [f for f in fired if lo <= f["dte"] <= hi]
    print("   %-42s %2d trades, net of the rule vs booked $%+8.0f" % (lab, len(g), sum(x["diff"] for x in g)))
print("\n-- how concentrated is the aggregate gain")
by = sorted(fired, key=lambda f: -abs(f["diff"]))
tot = sum(f["diff"] for f in fired)
for n_top in (1, 2, 3, 5):
    print("   top %d trades by size of difference: $%+8.0f of $%+8.0f (%.0f%%)"
          % (n_top, sum(f["diff"] for f in by[:n_top]), tot,
             100.0 * sum(f["diff"] for f in by[:n_top]) / tot if tot else 0))
print("   median difference per firing: $%+.0f" % sorted(f["diff"] for f in fired)[len(fired) // 2])
print("   the five largest:")
for f in by[:5]:
    print("      %-5s opened %s  %2d days left at the firing, %d-day trade, cash $%6.0f, premium %.1f%% of "
          "the strike, rule $%+7.0f vs booked $%+7.0f" % (f["t"], f["opened"], f["dte"], f["exp_days"],
                                                          f["cash"], f["band"], f["rule"], f["actual"]))
print("\n-- the hold band (between the strike and break-even) = the premium as %% of the strike")
bands = sorted(f["band"] for f in fired)
print("   across the firings: narrowest %.1f%%, median %.1f%%, widest %.1f%%" % (bands[0], bands[len(bands) // 2], bands[-1]))
