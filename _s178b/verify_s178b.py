"""s178b harness: volatility from the Book's table, on a copy of the database. Usage:
TREE=/tmp/s178b/tree BASE=<unpatched tree> SRCDB=/tmp/s178b/helm.db FORDESKS=<for-desks> python3 -B verify_s178b.py"""
import csv, hashlib, io, os, shutil, sqlite3, subprocess, sys, tempfile, types
from contextlib import redirect_stdout
from datetime import date, datetime
from pathlib import Path
TREE, BASE, SRC, FD = os.environ["TREE"], os.environ["BASE"], os.environ["SRCDB"], os.environ["FORDESKS"]
W = tempfile.mkdtemp(dir="/tmp"); DB = os.path.join(W, "helm.db")
def fresh():
    for x in ("-wal", "-shm", "-journal"):
        try: os.remove(DB + x)
        except FileNotFoundError: pass
    shutil.copy(SRC, DB)
fresh(); os.environ["HELM_DB"] = DB; os.environ["HELM_FOR_DESKS"] = FD
os.environ["HELM_BOOKIV_FROM"] = "2026-12-18"
sys.path.insert(0, TREE)
from helm import bookiv as B
print("loaded:", B.__file__)
TODAY = date(2026, 12, 18)
res = []
def ok(name, cond, info=""):
    res.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + ("  -- " + str(info) if info != "" else ""))
def con(): return sqlite3.connect(DB)
def digest(where="1=1", skip=("bookiv_runs", "iv_history")):
    c = con(); h = hashlib.sha256()
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        if t in skip or t.startswith("sqlite_"): continue
        for r in c.execute("SELECT * FROM %s ORDER BY rowid" % t): h.update(repr(r).encode())
    for r in c.execute("SELECT ticker,date,iv_current,iv_rank,iv_percentile,iv_52wk_high,iv_52wk_low,days_history "
                       "FROM iv_history WHERE %s ORDER BY ticker,date" % where): h.update(repr(r).encode())
    c.close(); return h.hexdigest()
book = {r["ticker"]: r for r in csv.DictReader(open(os.path.join(FD, "iv-rank", "iv-rank.csv"))) if "helm" in r["lists"].split()}
def mk(rows):    # a test table
    d = tempfile.mkdtemp(dir="/tmp"); p = os.path.join(d, "iv-rank.csv")
    cols = ["ticker","asof","fresh","iv_current","iv_rank","iv_percentile","iv_52wk_high","iv_52wk_low","days_history","lists","iv_note"]
    with open(p, "w", newline="") as h:
        w = csv.DictWriter(h, cols, extrasaction="ignore"); w.writeheader(); [w.writerow(r) for r in rows]
    return p

# 1 before its first day: nothing
os.environ["HELM_BOOKIV_FROM"] = "2026-12-21"
d0 = digest(); s = B.sync(why="t", today=TODAY)
ok("1 before the first day: does nothing", not s["active"] and digest() == d0 and s["written"] == 0)
os.environ["HELM_BOOKIV_FROM"] = "2026-12-18"
# 2 active: every HELM name's 12-18 figures become the Book's
old_before = digest("date < '2026-12-18'"); other = digest("0")
s = B.sync(why="t", today=TODAY)
c = con(); got = {r[0]: r[1:] for r in c.execute("SELECT ticker,iv_current,iv_rank,iv_percentile,iv_52wk_high,"
            "iv_52wk_low,days_history FROM iv_history WHERE date='2026-12-18'")}; c.close()
same = sum(1 for t, b in book.items() if t in got and got[t] == (float(b["iv_current"]), float(b["iv_rank"]),
           float(b["iv_percentile"]), float(b["iv_52wk_high"]), float(b["iv_52wk_low"]), int(float(b["days_history"]))))
ok("2 the copy: all %d HELM names hold the Book's figures" % len(book), same == len(book) == s["read"] and not s["error"],
   "written %d, unchanged %d, missing %s" % (s["written"], s["unchanged"], s["missing"]))
print("  ", B.line(s))
ok("3 days before the first day untouched; no other table changed", digest("date < '2026-12-18'") == old_before
   and digest("0") == other)
s2 = B.sync(why="t", today=TODAY)
ok("4 a second copy writes nothing", s2["written"] == 0 and s2["unchanged"] == len(book), (s2["written"], s2["unchanged"]))
c = con(); n = c.execute("SELECT COUNT(*) FROM bookiv_runs").fetchone()[0]; c.close()
ok("5 every copy logged", n == 2, n)
# 6 a name the Book could not read keeps its own earlier date; never stamped as today
fresh()
p = mk([{"ticker": "AAPL", "asof": "2026-12-17", "fresh": "no", "iv_current": "99", "iv_rank": "1", "iv_percentile": "1",
         "iv_52wk_high": "1", "iv_52wk_low": "1", "days_history": "1", "lists": "helm"}])
c = con(); before17 = c.execute("SELECT iv_current FROM iv_history WHERE ticker='AAPL' AND date='2026-12-17'").fetchone()
c.close(); s = B.sync(why="t", today=TODAY, path=p)
c = con(); a18 = c.execute("SELECT iv_current FROM iv_history WHERE ticker='AAPL' AND date='2026-12-18'").fetchone()
a17 = c.execute("SELECT iv_current FROM iv_history WHERE ticker='AAPL' AND date='2026-12-17'").fetchone(); c.close()
ok("6 an old 'asof' is never filed as today (and before the first day, not at all)",
   s["before_from"] == 1 and s["written"] == 0 and a18[0] != 99 and a17 == before17, (a17, a18))
os.environ["HELM_BOOKIV_FROM"] = "2026-12-17"; s = B.sync(why="t", today=TODAY, path=p)
c = con(); a17 = c.execute("SELECT iv_current FROM iv_history WHERE ticker='AAPL' AND date='2026-12-17'").fetchone()[0]
a18b = c.execute("SELECT iv_current FROM iv_history WHERE ticker='AAPL' AND date='2026-12-18'").fetchone(); c.close()
ok("7 ...and from that day on it is filed under its own date", a17 == 99 and a18b == a18, (a17, a18b))
os.environ["HELM_BOOKIV_FROM"] = "2026-12-18"
# 8 last row per name per day; other desks' names left out; a note kept; a missing name listed
fresh()
base = dict(asof="2026-12-18", fresh="yes", iv_rank="10", iv_percentile="10", iv_52wk_high="50", iv_52wk_low="5",
            days_history="250", lists="helm")
p = mk([dict(base, ticker="AAPL", iv_current="30"), dict(base, ticker="AAPL", iv_current="31"),
        dict(base, ticker="ZZZZ", iv_current="40", lists="options-screen"),
        dict(base, ticker="MSFT", iv_current="25", iv_note="suspect today: last good reading kept")])
s = B.sync(why="t", today=TODAY, path=p)
c = con(); aa = c.execute("SELECT iv_current FROM iv_history WHERE ticker='AAPL' AND date='2026-12-18'").fetchone()[0]
zz = c.execute("SELECT COUNT(*) FROM iv_history WHERE ticker='ZZZZ'").fetchone()[0]
nwl = c.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0]; c.close()
ok("8 last row per name per day wins", aa == 31, aa)
ok("9 another desk's name is not copied", zz == 0 and s["read"] == 2)
ok("10 a suspect note is logged", any("MSFT suspect" in x for x in s["noted"]), s["noted"])
ok("11 HELM names missing from the Book's table are listed", len(s["missing"]) == nwl - 2, len(s["missing"]))
# 12 an unreadable table: nothing written, the error logged
fresh(); d0 = digest("1=1", skip=("bookiv_runs",))
s = B.sync(why="t", today=TODAY, path="/tmp/does-not-exist/iv-rank.csv")
c = con(); er = c.execute("SELECT error FROM bookiv_runs").fetchall(); c.close()
ok("12 unreadable table: nothing written, error logged, the last figures stand",
   s["error"] and digest("1=1", skip=("bookiv_runs",)) == d0 and er and er[0][0], s["error"])
print("  ", B.line(s))
# 13 the 9:35 run: report dates only once active; own reading by hand or before the first day
import helm.cli.ivr_cmd as IV
calls = {"own": 0, "mc": 0, "ledger": []}
IV._refresh_pass = lambda tk, today: (calls.__setitem__("own", calls["own"] + 1) or ({'ok': len(tk), 'fail': 0, 'skip': 0}, [], True))
IV._record_market_context = lambda: (calls.__setitem__("mc", calls["mc"] + 1) or "market_context: wrote")
IV._record_ivr_run = lambda st, a, o, f, n: calls["ledger"].append((a, o, f, n))
import helm.market_calendar as MC; MC.agent_should_run = lambda *a, **k: (True, "")
import helm.earnings as EA
import helm.models.iv_history as IH; IH.IVHistory.staleness_days = classmethod(lambda cls, t: 5)
EA._refresh_earnings = lambda c: None; EA.refresh_morning = lambda c: None; EA.morning_line = lambda s: "earnings dates: (test)"
with redirect_stdout(io.StringIO()):
    IV.cmd_refresh([])
ok("13 active scheduled run: report dates + ledger row only", calls["own"] == 0 and calls["mc"] == 0
   and len(calls["ledger"]) == 1 and "report dates only" in calls["ledger"][0][3], calls)
calls.update(own=0, mc=0, ledger=[])
with redirect_stdout(io.StringIO()):
    IV.cmd_refresh(["--own"])
ok("14 --own still takes HELM's own reading", calls["own"] == 1 and calls["mc"] == 1, calls)
calls.update(own=0, mc=0, ledger=[]); os.environ["HELM_BOOKIV_FROM"] = "2099-01-01"
with redirect_stdout(io.StringIO()):
    IV.cmd_refresh([])
ok("15 before the first day: unchanged (own reading, market context)", calls["own"] == 1 and calls["mc"] == 1, calls)
os.environ["HELM_BOOKIV_FROM"] = "2026-12-18"
# 16 the evening self-check
from helm.cli import audit_cmd as AU
for prev, want in (("2026-12-18", "PASS"), ("2026-12-17", None)):
    got = []
    fake = types.SimpleNamespace(_prev_session_day=lambda p=prev: p, add=lambda st, n, d, e="", evidence="": got.append((st, d)),
                                 db=sqlite3.connect(DB))
    AU.Audit.check_market_context(fake); fake.db.close()
    if want:
        ok("16 self-check: from the first day the missing row passes", got and got[0][0] == AU.PASS, got)
    else:
        ok("17 self-check: before it, unchanged (checks the row)", got and "stopped" not in got[0][1], got)
# 18 the reading's hook
fresh()
import helm.cli.check_cmd as CC
with redirect_stdout(io.StringIO()) as buf:
    CC._bookiv_before_snapshot()
c = con(); why = c.execute("SELECT why, written FROM bookiv_runs").fetchall(); c.close()
ok("18 reading hook copies the table", why and why[0][0].endswith("reading") and why[0][1] > 0, (why, buf.getvalue().strip()[:120]))
# 19 list commands: copy first, output unchanged
def run(tree, db, args):
    e = dict(os.environ, HELM_DB=db, HELM_ROOT=tree, PYTHONPATH="/tmp/pylib", COLUMNS="200")
    return subprocess.run([sys.executable, "-B", os.path.join(tree, "helm.py")] + args, capture_output=True, text=True, env=e, cwd=tree)
fresh(); db2 = os.path.join(W, "base.db"); shutil.copy(SRC, db2)
a = run(TREE, DB, ["puts", "--help"]); b = run(BASE, db2, ["puts", "--help"])
c = con(); why = c.execute("SELECT why FROM bookiv_runs").fetchall(); c.close()
ok("19 'helm puts' copies first; its output is unchanged", why == [("puts",)] and a.stdout == b.stdout and a.returncode == b.returncode,
   (why, len(a.stdout), a.stderr[-200:]))
# 20 the readers see the Book's figures
import helm.strikewindow as SW
v = SW.latest_iv("AAPL", today=TODAY, db_path=DB)
ok("20 strike ranges read the Book's figure", v is not None and abs(v - float(book["AAPL"]["iv_current"]) / 100) < 1e-9, (v, book["AAPL"]["iv_current"]))
from helm import puttool as PT
cc = sqlite3.connect(DB); r = PT._iv(cc, "AAPL", PT._latest_ivr_date(cc)); cc.close()
ok("21 the put list reads the Book's figures", r == (float(book["AAPL"]["iv_rank"]), float(book["AAPL"]["iv_percentile"]),
   float(book["AAPL"]["iv_current"])), r)
print("ALL PASS" if all(res) else "FAILURES: %d" % res.count(False))
sys.exit(0 if all(res) else 1)
