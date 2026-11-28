"""s167: render board pages on a DB copy for one engine tree; save each page's text. Usage: PG=.. HELM_ROOT=ENG pages.py DB OUTDIR"""
import os, sys, re, site
db, outd = sys.argv[1], sys.argv[2]; os.makedirs(outd, exist_ok=True)
home = "/tmp/s167/home"; os.makedirs(home, exist_ok=True)
open(os.path.join(home, ".helm_profile"), "w").write("fidelity_9e60c8")
os.environ.update(HOME=home, HELM_DB=db, PORT="8791", PYTHONHASHSEED="0")
sys.path[:0] = [os.environ["PG"], os.environ["HELM_ROOT"]]
os.chdir(os.environ["PG"])
import app as A
c = A.app.test_client()
for path in ("/today", "/book", "/positions", "/reference", "/thesis/NKE-PMCC-20261103-32E036",
             "/thesis/ABBV-PMCC-20261111-7CE56D", "/thesis/CVX-PMCC-20261104-875FA1"):
    r = c.get(path); body = r.get_data(as_text=True)
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", "", body, flags=re.S)
    txt = re.sub(r"<[^>]+>", " ", txt); txt = re.sub(r"[ \t]+", " ", txt); txt = "\n".join(l.strip() for l in txt.splitlines() if l.strip())
    open(os.path.join(outd, path.strip("/").replace("/", "_") + ".txt"), "w").write(txt)
    print("%-44s %s %7d err=%d" % (path, r.status_code, len(body), len(re.findall(r"Traceback|Internal Server Error|could not be built", body))))
