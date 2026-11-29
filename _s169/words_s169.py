"""s169: what the new advice READS on real puts. Takes a copy of the book, reopens three closed November puts
(in the copy only), and prints the recommendation each would carry on its last stored reading. Read-only on the
live book: run it on a VACUUM INTO copy. Usage: ENG=<engine tree> words_s169.py COPY.db [YYYY-MM-DD]"""
import os
import sqlite3
import sys
from datetime import date

sys.path.insert(0, os.environ["ENG"])
from helm import advice as A      # noqa: E402

db, when = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "2026-11-24")
IDS = ("AVGO-CSP-20261111-4FD1CC", "DELL-CSP-20261111-376D99", "PFE-CSP-20261110-F23856")
c = sqlite3.connect(db)
for pid in IDS:
    c.execute("UPDATE positions SET status='OPEN', closed_at=NULL, exit_reason=NULL WHERE id=?", (pid,))
    c.execute("UPDATE legs SET status='OPEN', close_price=NULL, close_date=NULL WHERE position_id=?", (pid,))
c.commit()
print("engine %s · reopened %d puts in the COPY · reading as of %s\n" % (os.environ["ENG"], len(IDS), when))
y, m, d = (int(x) for x in when.split("-"))
for r in A.advise(db=db, today=date(y, m, d), book_limits=False):
    if r.get("position_id") not in IDS:
        continue
    n = r["numbers"]
    print("%s  [%s]" % (r["headline"], r["verb"]))
    print("   why : %s" % r["reason"])
    if r.get("act"):
        print("   act : %s" % r["act"].split(" -- `")[0])
    if r.get("lean"):
        print("   lean: %s" % r["lean"])
    print("   rows: %s" % " | ".join("%s %s %s" % (x["rule"], x["state"], x["reading"])
                                     for x in r["rules"] if x["key"] in ("close_count",) + A.CLOSE_LINE_KEYS))
    print("   nums: break-even %s, lines reached %s, buy-back line %s, reading %s\n"
          % (n.get("breakeven"), n.get("close_lines"), n.get("premium_line"), r["as_of"]))
