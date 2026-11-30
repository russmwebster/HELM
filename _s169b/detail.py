import os, sys, sqlite3
sys.path.insert(0, "/tmp/s169b"); sys.path.insert(0, os.path.expanduser("~/mnt/helm"))
import bookfills
from helm import fillimport as FI
e, un = bookfills.read_trades(os.path.expanduser("~/mnt/for-desks/trades.csv"))
conn = sqlite3.connect(sys.argv[1]); conn.row_factory = sqlite3.Row
p = FI.plan(conn, [e], cutoff=(sys.argv[2] if len(sys.argv) > 2 else FI.CUTOFF))
print("-- every item that is not a plain MATCHED")
for i in p.items:
    if getattr(i, "kind", None) == "MATCHED":
        continue
    print("  ", {k: v for k, v in vars(i).items() if v not in (None, "", [], {}) and k not in ("fills", "keys", "rows")})
print("\n-- the fields an Item carries")
print("  ", [k for k in vars(p.items[0])])
print("\n-- MATCHED: does it change anything on apply? the first one in full")
m = next(i for i in p.items if getattr(i, "kind", None) == "MATCHED")
print("  ", {k: v for k, v in vars(m).items() if k not in ("fills", "keys", "rows")})
print("\n-- the Book's rows the plan did NOT turn into an item")
used = set()
for i in p.items:
    for k in (getattr(i, "keys", None) or []):
        used.add(k)
left = [(f, k) for f, k in zip(e.fills, e.keys) if k not in used]
print("   %d of %d rows unused; by month:" % (len(left), len(e.fills)),
      {m: sum(1 for f, _ in left if f.as_of[:7] == m) for m in sorted({f.as_of[:7] for f, _ in left})})
for f, k in left[-6:]:
    print("      %s %-18s %-8s qty=%-4s px=%-7s" % (f.as_of, f.symbol, f.event, f.qty, f.price))
conn.close()
