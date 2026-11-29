"""s169 (Russ, 2026-11-29) -- read-only replay of the BUILT close lines over HELM's closed real puts.

Calls helm.advice.put_close_rows itself, so what is replayed is the code that was installed, not a second copy
of the rule. Rough: it prices the exit at the reading's stored mid, not at a fill, and the first reading where
the count reaches CLOSE_LINES is the close. The proper replay (fills, each line on its own) is separate.

Usage: python3 replay_close_lines.py DB   (DB: a VACUUM INTO copy; opened read-only)
"""
import sqlite3
import sys

sys.path.insert(0, __import__("os").environ.get("HELM_REPO", "/tmp/s169/helm"))
from helm import advice as A           # noqa: E402

print("loaded %s (CLOSE_LINES=%d, PREMIUM_CLOSE_X=%g)" % (A.__file__, A.CLOSE_LINES, A.PREMIUM_CLOSE_X))
db = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
db.row_factory = sqlite3.Row
rows = db.execute(
    "SELECT p.id,p.ticker,p.opened_at,p.closed_at,p.exit_reason,l.strike,l.open_price,l.close_price,l.contracts,"
    "l.multiplier FROM positions p JOIN legs l ON l.position_id=p.id WHERE p.book='REAL' AND p.strategy='CSP' "
    "AND p.status='CLOSED' AND l.leg_role='SHORT_PUT' AND l.close_price IS NOT NULL").fetchall()


def per(d):
    return ("1 before 08-17" if d < "2026-08-17" else "2 08-17..09-25" if d < "2026-09-26"
            else "3 09-26..10-23" if d < "2026-10-24" else "4 since 10-24")


out, detail, skipped = {}, [], 0
for r in rows:
    if db.execute("SELECT count(*) FROM legs WHERE position_id=?", (r["id"],)).fetchone()[0] != 1:
        skipped += 1
        continue
    cks = db.execute("SELECT checked_at,spot_price,current_price,data_quality FROM checks WHERE position_id=? "
                     "AND checked_at<=? AND spot_price IS NOT NULL AND current_price IS NOT NULL "
                     "ORDER BY checked_at", (r["id"], r["closed_at"])).fetchall()
    if not cks:
        skipped += 1
        continue
    k, prem, n, m = r["strike"], r["open_price"], r["contracts"], r["multiplier"] or 100
    actual = (prem - r["close_price"]) * n * m
    hit = None
    for c in cks:
        if (c["data_quality"] or "GOOD") != "GOOD":
            continue
        rs = {x["key"]: x for x in A.put_close_rows(c["spot_price"], k, prem, c["current_price"])}
        if rs["close_count"]["state"] == "fired":
            hit = (c, [key for key in A.CLOSE_LINE_KEYS if rs[key]["state"] == "fired"])
            break
    rule = actual if hit is None else (prem - hit[0]["current_price"]) * n * m
    g = out.setdefault(per(r["opened_at"][:10]),
                       dict(n=0, fired=0, actual=0.0, rule=0.0, better=0, worse=0, same=0))
    g["n"] += 1
    g["actual"] += actual
    g["rule"] += rule
    if hit:
        g["fired"] += 1
        g["better"] += rule > actual + 1
        g["worse"] += rule < actual - 1
        g["same"] += abs(rule - actual) <= 1
        detail.append((r["opened_at"][:10], r["ticker"], n, k, prem, hit[0]["checked_at"][:16],
                       round(hit[0]["spot_price"], 2), hit[0]["current_price"], "+".join(hit[1]),
                       round(rule), round(actual), round(rule - actual), r["exit_reason"]))
T = dict(n=0, fired=0, actual=0.0, rule=0.0, better=0, worse=0, same=0)
for key in sorted(out):
    g = out[key]
    for f in T:
        T[f] += g[f]
    print("%-16s puts %3d  closed by the lines %2d (better %2d, worse %2d, same %d)  booked $%9.0f  "
          "with the lines $%9.0f  diff $%8.0f"
          % (key, g["n"], g["fired"], g["better"], g["worse"], g["same"], g["actual"], g["rule"],
             g["rule"] - g["actual"]))
print("%-16s puts %3d  closed by the lines %2d (better %2d, worse %2d, same %d)  booked $%9.0f  "
      "with the lines $%9.0f  diff $%8.0f"
      % ("ALL", T["n"], T["fired"], T["better"], T["worse"], T["same"], T["actual"], T["rule"],
         T["rule"] - T["actual"]))
print("skipped (multi-leg or no readings): %d of %d" % (skipped, len(rows)))
print("\nopened     ticker  n strike  prem  first reading      spot   mid  lines                 rule  booked  "
      "diff  booked exit")
for d in sorted(detail):
    print("%-10s %-6s %2d %6g %5.2f  %-16s %7.2f %5.2f  %-18s %6d %7d %6d  %s" % d)
