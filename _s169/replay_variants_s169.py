"""s169: the close-line rule against three alternatives, on HELM's closed real puts, split by whether the name
would still be offered (grade A-C or an approved fund). Marks, not fills, so every variant is flattered equally
-- an exit at the mid is better than a real fill. Read-only; a DB copy. Usage: replay_variants_s169.py COPY.db"""
import sqlite3
import sys

db = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
db.row_factory = sqlite3.Row
P = {"A", "B", "C", "FUND"}
rows = db.execute(
    "SELECT p.id,p.ticker,p.opened_at,p.closed_at,l.strike,l.open_price,l.close_price,l.contracts,l.multiplier "
    "FROM positions p JOIN legs l ON l.position_id=p.id WHERE p.book='REAL' AND p.strategy='CSP' "
    "AND p.status='CLOSED' AND l.leg_role='SHORT_PUT' AND l.close_price IS NOT NULL").fetchall()


def lines(spot, k, prem, mark, x):
    return (spot <= k, mark >= x * prem, spot <= k - prem)


VARIANTS = (
    ("as built: any 2 of 3, buy-back at 2x", lambda s, k, p, m: sum(lines(s, k, p, m, 2.0)) >= 2),
    ("any 2 of 3, buy-back at 3x", lambda s, k, p, m: sum(lines(s, k, p, m, 3.0)) >= 2),
    ("below break-even alone (price only)", lambda s, k, p, m: s <= k - p),
    ("buy-back at 2x alone (a plain stop)", lambda s, k, p, m: m >= 2.0 * p),
    ("buy-back at 3x alone (the convention)", lambda s, k, p, m: m >= 3.0 * p),
)
book = {}
for r in rows:
    if db.execute("SELECT count(*) FROM legs WHERE position_id=?", (r["id"],)).fetchone()[0] != 1:
        continue
    cks = db.execute("SELECT checked_at,spot_price,current_price,data_quality FROM checks WHERE position_id=? "
                     "AND checked_at<=? AND spot_price IS NOT NULL AND current_price IS NOT NULL "
                     "ORDER BY checked_at", (r["id"], r["closed_at"])).fetchall()
    cks = [c for c in cks if (c["data_quality"] or "GOOD") == "GOOD"]
    if not cks:
        continue
    g = db.execute("SELECT grade FROM ownership_quality WHERE ticker=? ORDER BY date DESC LIMIT 1",
                   (r["ticker"],)).fetchone()
    book[r["id"]] = (r, cks, (g["grade"] if g else None) in P)
for label, test in VARIANTS:
    print("\n%s" % label)
    for only, lab in ((True, "names HELM offers today "), (False, "names it no longer offers"), (None, "all closed puts     "
                                                                                                      "    ")):
        n = f = better = worse = 0
        diff = 0.0
        ds = []
        for r, cks, offered in book.values():
            if only is not None and offered != only:
                continue
            k, prem, c_n, m = r["strike"], r["open_price"], r["contracts"], r["multiplier"] or 100
            actual = (prem - r["close_price"]) * c_n * m
            hit = next((c for c in cks if test(c["spot_price"], k, prem, c["current_price"])), None)
            rule = actual if hit is None else (prem - hit["current_price"]) * c_n * m
            n += 1
            diff += rule - actual
            if hit:
                f += 1
                better += rule > actual + 1
                worse += rule < actual - 1
                ds.append(rule - actual)
        med = sorted(ds)[len(ds) // 2] if ds else 0
        print("   %s  puts %2d  fired %2d (better %2d, worse %2d)  net $%+8.0f  median per firing $%+6.0f"
              % (lab, n, f, better, worse, diff, med))
