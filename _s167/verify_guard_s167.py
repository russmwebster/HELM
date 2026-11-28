"""s167: the stale-price guard on helm puts / helm spreads. Usage: PYTHONPATH=... python3 -B verify_guard_s167.py ENG DB"""
import os, sys, subprocess, sqlite3, shutil
from datetime import datetime
ENG, DB = sys.argv[1], sys.argv[2]
sys.path.insert(0, ENG)
import helm.cli.puts_cmd as PC
print("code loaded from:", PC.__file__)
F = []
def ok(c, m):
    print("  %s  %s" % ("ok  " if c else "FAIL", m)); c or F.append(m)
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")
def at(s): return datetime.fromisoformat(s).replace(tzinfo=ET)
cases = [("2026-11-27 09:04", "before 10:00"), ("2026-11-27 09:59", "before 10:00"), ("2026-11-27 10:00", None),
         ("2026-11-27 12:59", None), ("2026-11-27 13:05", "isn't open"), ("2026-11-26 11:00", "isn't open"),
         ("2026-11-28 11:00", "isn't open"), ("2026-11-30 09:45", "before 10:00"), ("2026-11-30 10:40", None),
         ("2026-11-30 15:59", None), ("2026-11-30 16:01", "isn't open"), ("2026-12-24 12:00", None), ("2026-12-25 11:00", "isn't open")]
for t, want in cases:
    r = PC._quote_refusal(at(t))
    ok((r is None) if want is None else (r is not None and want in r), "%s -> %s" % (t, r or "runs"))
# the CLI now (Friday night, after the close): refuses, reads nothing, records nothing
for cmd, table in (("puts", "put_runs"), ("spreads", "spread_runs")):
    d = "/tmp/s167/guard_%s.db" % cmd; shutil.copy(DB, d)
    n0 = sqlite3.connect(d).execute("select count(*) from %s" % table).fetchone()[0]
    env = dict(os.environ, HELM_ROOT=ENG, HELM_DB=d, COLUMNS="200")
    out = subprocess.run([sys.executable, "-B", "helm.py", cmd, "--why"], cwd=ENG, env=env, capture_output=True, text=True, timeout=60).stdout
    n1 = sqlite3.connect(d).execute("select count(*) from %s" % table).fetchone()[0]
    ok("Nothing read or recorded" in out and "Reading the live" not in out and n1 == n0,
       "helm %s after the close: refuses, nothing recorded (%d -> %d): %s" % (cmd, n0, n1, out.strip()[:110]))
    out = subprocess.run([sys.executable, "-B", "helm.py", cmd, "--last"], cwd=ENG, env=env, capture_output=True, text=True, timeout=60).stdout
    ok("Nothing read" not in out and len(out) > 200, "helm %s --last still shows the last run" % cmd)
print("verify_guard_s167: %d checks, %d failed" % (len(cases) + 4, len(F)))
sys.exit(1 if F else 0)
