"""s169: render the board's pages from a given engine + board tree on a database copy (test client).
Prints per page: status, size, a hash of the body with the random clip ids and the board-cache nav stripped,
and a count of error markers. Usage: ENG=... PG=... pages_s169.py DB [OUTFILE]"""
import hashlib
import os
import re
import sys

db = sys.argv[1]
eng, pg = os.environ["ENG"], os.environ["PG"]
home = "/tmp/s169/home"
os.makedirs(home, exist_ok=True)
open(os.path.join(home, ".helm_profile"), "w").write("fidelity_9e60c8")
os.environ.update(HOME=home, HELM_DB=db, HELM_ROOT=eng, PORT="8792", PYTHONHASHSEED="0",
                  HELM_ACCOUNT_LIMITS="off")
sys.path[:0] = [pg, eng]
os.chdir(pg)
import app as A      # noqa: E402

print("engine %s" % os.path.join(eng, "helm"))
c = A.app.test_client()
PATHS = ("/today", "/book", "/positions", "/outcomes", "/reference",
         "/thesis/DELL-CSP-20261111-376D99",          # a closed put: the rules at the close
         "/thesis/AVGO-CSP-20261111-4FD1CC",          # another closed put
         "/thesis/PFE-CSP-20261110-F23856",           # a third, closed 11-24
         "/thesis/ABBV-PMCC-20261111-7CE56D")         # an open PMCC: untouched by this change
lines = []
for path in PATHS:
    r = c.get(path)
    body = r.get_data(as_text=True)
    norm = re.sub(r'clip[\w-]*-?\w+|id="c[0-9a-f]+"|url\(#[^)]+\)|\d+ of \d+ on the board', "", body)
    lines.append("%-46s %s %7d %s err=%d"
                 % (path, r.status_code, len(body), hashlib.sha256(norm.encode()).hexdigest()[:10],
                    len(re.findall(r"Traceback|Internal Server Error|could not be built", body))))
    print(lines[-1])
if len(sys.argv) > 2:          # a directory: each page's body, for a line-by-line comparison of two trees
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for path in PATHS:
        body = c.get(path).get_data(as_text=True)
        body = re.sub(r'clip[\w-]*-?\w+|id="c[0-9a-f]+"|url\(#[^)]+\)|\d+ of \d+ on the board', "", body)
        open(os.path.join(out, path.strip("/").replace("/", "_") + ".html"), "w").write(body)
    print("bodies written to %s" % out)
