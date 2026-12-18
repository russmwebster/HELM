"""s178b: the put list's screen on today's figures, HELM's own reading against the Book's table, on two copies of the
database. Reads no broker; writes nothing live. Usage: TREE=... SRCDB=... python3 -B compare_screen.py"""
import os, shutil, sqlite3, sys, tempfile
from datetime import date
W = tempfile.mkdtemp(dir="/tmp"); A, B_ = os.path.join(W, "own.db"), os.path.join(W, "book.db")
shutil.copy(os.environ["SRCDB"], A); shutil.copy(os.environ["SRCDB"], B_)
sys.path.insert(0, os.environ["TREE"])
os.environ["HELM_BOOKIV_FROM"] = date.today().isoformat()
from helm import bookiv as BI, puttool as PT, putscreen as PS
s = BI.sync(conn=sqlite3.connect(B_), why="compare", today=date.today())
print(BI.line(s))
light = None
def run(db):
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    checked, rejects, ivr_date, n = PT.screen(c, date.today(), light=light)
    cnt = PT.premium_count(c)
    c.close()
    return {x["ticker"]: x for x in checked}, rejects, ivr_date, cnt
oa, ra, da, ca = run(A); ob, rb, db_, cb = run(B_)
print("reading date: own %s, Book %s" % (da, db_))
print("pass the screen: own %d, Book %d, both %d" % (len(oa), len(ob), len(set(oa) & set(ob))))
print("rich-names count: own %s | Book %s" % (ca, cb))
for t in sorted(set(oa) ^ set(ob)):
    side = "own only" if t in oa else "Book only"
    print("  %-6s %-9s own: %s | Book: %s" % (t, side, ra.get(t, "passes"), rb.get(t, "passes")))
