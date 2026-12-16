"""s178 harness: the phone alert on a copy of the database, with a fake sender. Usage:
TREE=/tmp/s178/tree SRCDB=/tmp/s178/helm.db python3 -B verify_s178.py   (prints PASS/FAIL per case)"""
import os, sys, shutil, sqlite3, tempfile, hashlib
from datetime import date, datetime, timedelta
from pathlib import Path
TREE, SRC = os.environ["TREE"], os.environ["SRCDB"]
W = tempfile.mkdtemp(dir="/tmp"); DB = os.path.join(W, "helm.db")
shutil.copy(SRC, DB); os.environ["HELM_DB"] = DB; os.environ.pop("HELM_PHONE_ALERT_OFF", None)
sys.path.insert(0, TREE)
from helm import phonealert as PA, advice as A
import helm.cli.check_cmd as CC
print("loaded:", PA.__file__, CC.__file__)
HF = Path(W) / "phone-alert"; HF.write_text("+15555550100\n"); PA.HANDLE_FILE = HF
TODAY = date(2026, 12, 16); NOW = datetime(2026, 12, 16, 12, 31)
res = []
def ok(name, cond, info=""):
    res.append(cond); print(("PASS " if cond else "FAIL ") + name + ("  -- " + str(info) if info else ""))
class Fake:
    def __init__(s, fail=False): s.calls = []; s.fail = fail
    def __call__(s, text, to): s.calls.append((text, to)); return "boom" if s.fail else None
def conn(): return sqlite3.connect(DB)
def digest(skip=("phone_alerts",)):
    c = conn(); h = hashlib.sha256()
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        if t in skip or t.startswith("sqlite_"): continue
        for r in c.execute("SELECT * FROM %s ORDER BY rowid" % t): h.update(repr(r).encode())
    c.close(); return h.hexdigest()
def push(pid, mark, spot=None):
    c = conn()
    c.execute("UPDATE leg_checks SET current_price=? WHERE rowid IN (SELECT lc.rowid FROM leg_checks lc JOIN legs l "
              "ON l.id=lc.leg_id WHERE l.position_id=? AND l.status='OPEN' ORDER BY lc.checked_at DESC LIMIT 1)", (mark, pid))
    c.execute("UPDATE checks SET current_price=?%s WHERE id=(SELECT id FROM checks WHERE position_id=? "
              "ORDER BY checked_at DESC LIMIT 1)" % (", spot_price=%s" % spot if spot else ""), (mark, pid))
    c.commit(); c.close()
def rows(): c = conn(); r = c.execute("SELECT position_id, alert_date, verb, ok, error FROM phone_alerts ORDER BY id").fetchall(); c.close(); return r
before = digest()
# 1 the live book: nothing asks for a close
recs = A.advise(today=TODAY, book_limits=False)
f = Fake(); out = PA.run(today=TODAY, now=NOW, sender=f)
ok("1 live book: no texts", out == [] and not f.calls, [(r["ticker"], r["verb"]) for r in recs if r.get("position_id")])
CVX = "CVX-PMCC-20261104-875FA1"; GDX = "GDX-CSP-20261216-A396CF"
# 2 CVX past its loss limit
push(CVX, 22.50)
f = Fake(); out = PA.run(today=TODAY, now=NOW, sender=f)
ok("2 CVX loss limit -> one text", len(f.calls) == 1 and out == [(CVX, "LOSS_LIMIT", "sent")]
   and "CVX" in f.calls[0][0] and "Loss limit" in f.calls[0][0] and f.calls[0][1] == "+15555550100", out)
if f.calls: print("   text:", f.calls[0][0])
# 3 again the same day: quiet
f = Fake(); out = PA.run(today=TODAY, now=NOW.replace(hour=15, minute=16), sender=f)
ok("3 same day -> no second text", not f.calls and out == [(CVX, "LOSS_LIMIT", "already sent today")], out)
# 4 next day: again
f = Fake(); d2 = TODAY + timedelta(days=1)
out = PA.run(today=d2, now=datetime(2026, 12, 17, 10, 1), sender=f)
ok("4 next day -> texted again", len(f.calls) == 1, out)
# 5 a put with two of three close lines (GDX 71 put sold 1.91: stock 68, buy-back 6.00)
push(GDX, 6.00, spot=68.0)
f = Fake(); out = PA.run(today=TODAY, now=NOW, sender=f)
ok("5 GDX two close lines -> one text", (GDX, "CLOSE", "sent") in out and len(f.calls) == 1, out)
if f.calls: print("   text:", f.calls[0][0])
# 6 a failed send is recorded and retried
c = conn(); c.execute("DELETE FROM phone_alerts"); c.commit(); c.close()
f = Fake(fail=True); out = PA.run(today=TODAY, now=NOW, sender=f)
r1 = rows()
f2 = Fake(); out2 = PA.run(today=TODAY, now=NOW.replace(hour=15), sender=f2)
ok("6 failure recorded, retried next reading", all(r[3] == 0 and r[4] == "boom" for r in r1) and len(r1) == 2
   and len(f2.calls) == 2, (out, out2))
# 7 no handle: nothing sent, nothing recorded
c = conn(); c.execute("DELETE FROM phone_alerts"); c.commit(); c.close()
HF.unlink(); f = Fake(); out = PA.run(today=TODAY, now=NOW, sender=f)
ok("7 no handle -> not sent, said so", not f.calls and not rows() and all("no handle" in o for _, _, o in out), out)
HF.write_text("+15555550100\n")
# 8 switch
os.environ["HELM_PHONE_ALERT_OFF"] = "1"; f = Fake(); out = PA.run(today=TODAY, now=NOW, sender=f)
ok("8 switched off", not f.calls and not rows(), out); del os.environ["HELM_PHONE_ALERT_OFF"]
# 9 the hook's guards in the reading
calls = []
real_run = PA.run
PA.run = lambda *a, **k: calls.append(1) or []
for name, info, err, want in (("stood down", {"stood_down": "holiday"}, None, 0),
                              ("failed reading", {"attempted": 5, "journaled": 4}, "snapshot failed: X", 0),
                              ("read nothing", {"attempted": 5, "journaled": 0}, None, 0),
                              ("normal", {"attempted": 5, "journaled": 5}, None, 1)):
    calls.clear(); CC.SNAPSHOT_INFO.clear(); CC.SNAPSHOT_INFO.update(info); CC._phone_after_snapshot(err)
    ok("9 hook: %s -> %s" % (name, "runs" if want else "skips"), len(calls) == want)
PA.run = real_run
# 10 the hook runs after the advice, in the reading's finally
src = Path(CC.__file__).read_text()
ok("10 hook placed after the advice", src.index("_advice_after_snapshot(_err)\n        _phone_after_snapshot(_err)") > 0)
# 11 nothing but phone_alerts written (the test's own pushes reverted by comparing a fresh copy)
shutil.copy(SRC, DB); f = Fake(); PA.run(today=TODAY, now=NOW, sender=f); push(CVX, 22.5)
d_before = digest(); PA.run(today=TODAY, now=NOW, sender=f); d_after = digest()
ok("11 writes only phone_alerts", d_before == d_after)
print("ALL PASS" if all(res) else "FAILURES: %d" % res.count(False))
sys.exit(0 if all(res) else 1)
