"""s169b: the dry run -- what the Book-sourced reader would book, against a copy of the book. Read-only on the
live database (it plans, never applies). Usage: dryrun.py COPY.db [CUTOFF]"""
import os, sys, sqlite3, collections
sys.path.insert(0, "/tmp/s169b"); sys.path.insert(0, os.path.expanduser("~/mnt/helm"))
import bookfills
from helm import fillimport as FI
db, cutoff = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else FI.CUTOFF)
e, un = bookfills.read_trades(os.path.expanduser("~/mnt/for-desks/trades.csv"))
conn = sqlite3.connect(db); conn.row_factory = sqlite3.Row
p = FI.plan(conn, [e], cutoff=cutoff)
items = getattr(p, "items", [])
print("cutoff %s · the Book's file: %d HELM rows, %d unassigned" % (cutoff, len(e.fills), len(un)))
print("the plan proposes %d items, %d notes" % (len(items), len(getattr(p, "notes", []) or [])))
kinds = collections.Counter(getattr(i, "kind", None) or getattr(i, "note", "?") for i in items)
print("  by kind:", dict(kinds))
for i in items[:14]:
    bits = {k: getattr(i, k, None) for k in ("kind", "note", "ticker", "as_of", "qty", "price", "position_id")}
    print("   ", {k: v for k, v in bits.items() if v is not None})
for n in (getattr(p, "notes", []) or [])[:10]:
    print("   note:", str(n)[:150])
conn.close()
