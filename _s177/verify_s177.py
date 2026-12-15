"""s177 verification: the batched put-list reader against the one-name-at-a-time reader, on a fake broker.
Usage (device VM): python3 -B verify_s177.py OLD_TREE NEW_TREE MASTER_DB [label]
Exit 0 = every check passed. Each case runs in its own child process on a fresh database copy."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = os.path.join(HERE, "fake")
OLD, NEW, MASTER = sys.argv[1], sys.argv[2], sys.argv[3]
LABEL = sys.argv[4] if len(sys.argv) > 4 else "control"
REAL_HOME = os.environ["HOME"]
PYLIB = os.environ.get("PYLIB", "/tmp/pylib")

CHILD = r'''
import json, os, sys, datetime as dt
tree, mode, out = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path[:0] = [tree, os.environ["FAKE_DIR"]]
import sqlite3
from helm import puttool as P
print("loaded", P.__file__, file=sys.stderr)
today = dt.date.today()
res = {}
if mode == "single":
    from helm.cli import open_cmd as oc
    import fakemkt as M
    exps = [(e, (dt.date.fromisoformat(e) - today).days) for e in M.expiries()[2:5]]
    cases = []
    for t in ("AAPL", "IWM", "XOM", "KO", "NVDA"):
        s = M.spot(t)
        cases += [(t, "PUT", dict(strike_range=(s * 0.8, s * 0.98), report_errors=True, borrow=True)),
                  (t, "PUT", dict(strike_range=None, report_errors=True, borrow=False)),
                  (t, "CALL", dict(strike_range=(s * 1.0, s * 1.12), report_errors=False)),
                  (t, "PUT", dict(pin=(M.strikes(t)[3], exps[1][0]), report_errors=True))]
    for i, (t, ot, kw) in enumerate(cases):
        rows = oc.fetch_chain_from_ibkr(t, ot, exps, M.spot(t), M.spot(t) * 0.02, 0.2, 0.35, (0.25, 0.3),
                                        spread_threshold=10.0 if ot == "PUT" else 0.25, **kw)
        res["%02d %s %s %s" % (i, t, ot, sorted(kw))] = rows
else:
    if mode == "serial":
        os.environ["HELM_PUTS_SERIAL"] = "1"
    conn = sqlite3.connect(os.environ["HELM_DB"])
    conn.row_factory = sqlite3.Row
    run = P.build(conn, today)
    for k in ("id", "run_at"):
        run.pop(k, None)
    res = run
json.dump(res, open(out, "w"), sort_keys=True, default=str, indent=0)
'''


def child(tree, mode, extra=None):
    d = tempfile.mkdtemp(dir="/tmp")
    home = os.path.join(d, "home")
    os.makedirs(os.path.join(home, "Projects", "book_of_books"))
    os.symlink(os.path.join(REAL_HOME, "mnt", "for-desks"), os.path.join(home, "Projects", "book_of_books", "for-desks"))
    open(os.path.join(home, ".helm_profile"), "w").write("fidelity_9e60c8")
    db = os.path.join(d, "helm.db")
    shutil.copy(MASTER, db)
    env = dict(os.environ, HOME=home, TMPDIR="/tmp", HELM_ROOT=tree, HELM_DB=db, FAKE_DIR=FAKE,
               FAKE_IB_STATS=os.path.join(d, "stats.json"), PYTHONPATH=PYLIB, PYTHONHASHSEED="0", COLUMNS="200")
    env.pop("HELM_PUTS_SERIAL", None)
    env.update(extra or {})
    out = os.path.join(d, "out.json")
    script = os.path.join(d, "child.py")
    open(script, "w").write(CHILD)
    p = subprocess.run([sys.executable, "-B", script, tree, mode, out], env=env, capture_output=True, text=True,
                       timeout=600)
    if p.returncode != 0:
        print(p.stderr[-2000:])
        shutil.rmtree(d, ignore_errors=True)
        raise SystemExit("child failed: %s %s" % (tree, mode))
    loaded = [l for l in p.stderr.splitlines() if l.startswith("loaded")]
    stats = json.load(open(env["FAKE_IB_STATS"])) if os.path.exists(env["FAKE_IB_STATS"]) else {}
    res = json.load(open(out))
    shutil.rmtree(d, ignore_errors=True)       # the VM's disk is small: one database copy at a time
    return res, stats, loaded


fails, passes = [], 0


def check(name, ok, detail=""):
    global passes
    if ok:
        passes += 1
        print("PASS", name)
    else:
        fails.append(name)
        print("FAIL", name, detail)


new_env = {}
if LABEL == "no-cancel":
    new_env = {"FAKE_NO_CANCEL": "1"}
if LABEL == "no-borrow-new":
    new_env = {"FAKE_NO_BORROW": "1"}

# 1. the one-name reader is unchanged by pulling its pieces out
o1, _, lo = child(OLD, "single")
n1, _, ln = child(NEW, "single", new_env)
print(" ", lo, ln)
check("one-name reader: identical rows on %d cases" % len(o1), o1 == n1,
      [k for k in o1 if o1[k] != n1.get(k)][:3])
check("one-name reader: cases have rows", sum(len(v) for v in o1.values()) > 50)

# 2. the put list: old code, new code read one at a time, new code batched
o2, os_, _ = child(OLD, "serial")
s2, ss, _ = child(NEW, "serial", new_env)
b2, bs, lb = child(NEW, "batched", new_env)
print(" ", lb, "checked", o2.get("n_checked"), "found", o2.get("n_found"))
check("put list has names read and found", (o2.get("n_checked") or 0) > 20 and (o2.get("n_found") or 0) > 3,
      (o2.get("n_checked"), o2.get("n_found")))
check("put list: new code one-at-a-time == old code", s2 == o2,
      [k for k in o2 if o2[k] != s2.get(k)])
check("put list: batched == old code (every candidate, reject, index line, size)", b2 == o2,
      [k for k in o2 if o2[k] != b2.get(k)])
check("batched: one connection for the whole run", bs.get("connects") == 1, bs)
check("old code: one connection per name", os_.get("connects", 0) >= (o2.get("n_checked") or 0), os_)
W = bs.get("waits") or []
big = [w for w in W if w[0] > 40]
check("batched: every quote wait holds 40 lines or fewer, or one name alone (%d waits, largest %s, %d over 40 -- all one name)"
      % (len(W), max(W)[0] if W else None, len(big)), bool(W) and all(w[1] == 1 for w in big))
check("batched: waits hold several names (packing works: most names in one wait %s)" % (max((w[1] for w in W), default=0)),
      max((w[1] for w in W), default=0) >= 3)
check("batched: waiting cut (old %.0fs, batched %.0fs of fixed waits)" % (os_.get("sleeps", 0), bs.get("sleeps", 0)),
      bs.get("sleeps", 1e9) * 3 < os_.get("sleeps", 0))

# 3. IB Gateway down: the run stops the same way
og, _, _ = child(OLD, "serial", {"FAKE_GW_DOWN": "1"})
bg, _, _ = child(NEW, "batched", dict(new_env, FAKE_GW_DOWN="1"))
check("gateway down: the run is marked stopped", bool(og.get("stopped")), og.get("stopped"))
check("gateway down: batched == old (stopped, every reason)", bg == og, [k for k in og if og[k] != bg.get(k)])

print("\n%s: %d passed, %d failed %s" % (LABEL, passes, len(fails), fails))
sys.exit(1 if fails else 0)
