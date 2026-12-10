"""s176b verification: HELM books its trades from the Book's file by itself. Database copies only; IBKR blocked.
Usage: python3 -B verify_s176b.py NEW_HELM NEW_PG OLD_HELM OLD_PG DB_COPY DESKS"""
import os, sys, json, shutil, sqlite3, subprocess, tempfile, time, urllib.request, urllib.error, re
NEW_HELM, NEW_PG, OLD_HELM, OLD_PG, DB, DESKS = sys.argv[1:7]
W = tempfile.mkdtemp(prefix='v176b_', dir='/tmp')
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR); open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')
TRADES = os.path.join(DESKS, 'trades.csv')
fails = []
def check(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('' if ok else '  -- %s' % str(detail)[:500]))
    if not ok: fails.append(name)
def fresh(name):
    d = os.path.join(W, name); os.makedirs(d); p = os.path.join(d, 'helm.db'); shutil.copy(DB, p); return p
def env(helm, db, **kw):
    e = dict(os.environ, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, HELM_DB=db, HOME=HOMEDIR, HELM_BOOK_TRADES=TRADES,
             HELM_FOR_DESKS=DESKS, TMPDIR='/tmp', PYTHONDONTWRITEBYTECODE='1', COLUMNS='260')
    e.update(kw); return e
BLOCK = ("import helm.ibkr as _I\ndef _no(*a, **k): raise RuntimeError('IBKR blocked by the harness')\n"
         "_I.get_ib = _no\n")
def py(helm, db, body, **kw):
    code = "import sys, json; sys.path.insert(0, %r)\n%s%s" % (helm, BLOCK, body)
    return subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, env=env(helm, db, **kw), cwd=W)
def lastjson(r):
    try: return json.loads([l for l in r.stdout.splitlines() if l.startswith('{') or l.startswith('[')][-1])
    except Exception: return None
def q(db, sql, a=()):
    c = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    try: return c.execute(sql, a).fetchall()
    finally: c.close()
LEG = "SELECT status, close_price, substr(close_date,1,10) FROM legs WHERE id = 'CVX-PMCC-20261104-875FA1-SH-4DF8'"
POS = "SELECT status FROM positions WHERE id = 'CVX-PMCC-20261104-875FA1'"
def tables(db):
    return [r[0] for r in q(db, "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
def rows(db, t):
    cols = [r[1] for r in q(db, 'PRAGMA table_info("%s")' % t)]
    keep = [c for c in cols if not re.search(r'(_at|_ts|stamp|created|updated|time)$', c) and c not in ('id',) or c in ('leg_id', 'position_id')]
    keep = [c for c in cols if not re.search(r'(_at|_ts|stamp|created|updated|time)$', c)]
    if t in ('helm_events', 'lifecycle_events'):
        keep = [c for c in keep if c != 'id']        # random or time-stamped ids
    return sorted(map(repr, q(db, 'SELECT %s FROM "%s"' % (','.join('"%s"' % c for c in keep), t))))

print('the import, run by itself')
a = fresh('a')
check('start: the Chevron short is open in the copy', q(a, LEG) == [('OPEN', None, None)], q(a, LEG))
r = py(NEW_HELM, a, "from helm import autofills as AF\nprint('LOADED', AF.__file__)\nprint(json.dumps(AF.run('evening')))")
st = lastjson(r)
check('the new code was loaded', ('LOADED ' + NEW_HELM) in r.stdout, r.stdout[:300] + r.stderr[-300:])
check('the run reports ok', st is not None and st['ok'] and st['error'] is None, (st, r.stderr[-600:]))
check('it booked the Chevron buy-back, and only that',
      st and [(b['day'], b['symbol'], b['qty'], b['price']) for b in st['booked']] == [('2026-12-09', 'CVX270115C230', 1, 1.32)], st)
check('the Chevron short is closed at 1.32 on 12-09', q(a, LEG) == [('CLOSED', 1.32, '2026-12-09')], q(a, LEG))
check('the Chevron position stays open (the long call)', q(a, POS) == [('OPEN',)], q(a, POS))
check('a backup was taken before writing', any(f.startswith('helm.db.bak-fills-') for f in os.listdir(os.path.dirname(a))), os.listdir(os.path.dirname(a)))
sf = os.path.join(os.path.dirname(a), 'autofills-status.json')
check('the status file is beside the database', os.path.exists(sf) and json.load(open(sf))['booked'] == st['booked'])
before = {t: rows(a, t) for t in tables(a)}
time.sleep(1.2)
r2 = py(NEW_HELM, a, "from helm import autofills as AF\nprint(json.dumps(AF.run('evening')))")
st2 = lastjson(r2)
check('a second run books nothing', st2 and st2['ok'] and st2['booked'] == [], (st2, r2.stderr[-400:]))
check('a second run keeps the last booking for Today', st2 and st2['last_booked'] == {'at': st['ran_at'], 'items': st['booked']}, st2)
after = {t: rows(a, t) for t in tables(a)}
check('a second run changes no table', before == after, [t for t in before if before[t] != after.get(t)])

print('the same as booking by hand')
b = fresh('b')
r = subprocess.run([sys.executable, '-B', '-c', "import sys; sys.path.insert(0,%r)\n%ssys.argv=['helm.py','fills','--apply','--yes']\n"
                    "import runpy; runpy.run_path(%r, run_name='__main__')" % (NEW_HELM, BLOCK, os.path.join(NEW_HELM, 'helm.py'))],
                   capture_output=True, text=True, env=env(NEW_HELM, b), cwd=W)
check('by hand: the short closed', q(b, LEG) == [('CLOSED', 1.32, '2026-12-09')], (q(b, LEG), r.stdout[-500:], r.stderr[-500:]))
ta, tb = {t: rows(a, t) for t in tables(a)}, {t: rows(b, t) for t in tables(b)}
check('every table matches booking by hand', ta == tb, [t for t in ta if ta[t] != tb.get(t)])

print('the evening command')
e = fresh('e')
r = subprocess.run([sys.executable, '-B', '-c', "import sys; sys.path.insert(0,%r)\n%ssys.argv=['helm.py','fills','--auto']\n"
                    "import runpy; runpy.run_path(%r, run_name='__main__')" % (NEW_HELM, BLOCK, os.path.join(NEW_HELM, 'helm.py'))],
                   capture_output=True, text=True, env=env(NEW_HELM, e), cwd=W)
check('helm fills --auto books it', q(e, LEG) == [('CLOSED', 1.32, '2026-12-09')], (r.stdout[-600:], r.stderr[-600:]))
check('and says so in its log', 'trades from the Book (evening): booked 1' in r.stdout, r.stdout[-400:])

print('inside the reading')
c = fresh('c')
r = py(NEW_HELM, c, "from helm.cli import check_cmd as C\nC._autofills_before_snapshot()", HELM_AUTOFILLS_OFF='1')
check('switched off: nothing booked, no status file', q(c, LEG) == [('OPEN', None, None)] and not os.path.exists(os.path.join(os.path.dirname(c), 'autofills-status.json')), r.stdout[-300:])
r = py(NEW_HELM, c, "from helm.cli import check_cmd as C\nC._autofills_before_snapshot()")
check('the reading books it first', q(c, LEG) == [('CLOSED', 1.32, '2026-12-09')], (r.stdout[-400:], r.stderr[-400:]))
check('labelled with the reading time', re.search(r'trades from the Book \(\d\d:\d\d reading\): booked 1', r.stdout), r.stdout[-300:])
src = open(os.path.join(NEW_HELM, 'helm/cli/check_cmd.py')).read()
body = src[src.index('def run_snapshot():'):src.index('def _autofills_before_snapshot')]
check('run_snapshot imports before the reading, after the account check',
      body.index('_autofills_before_snapshot()') < body.index('cmd_snapshot(args)') and body.index('get_active_account()') < body.index('_autofills_before_snapshot()'))
d = fresh('d'); bad = os.path.join(W, 'bad.csv'); open(bad, 'w').write('fill_id,trade_date\nX,2026-12-09\n')
r = py(NEW_HELM, d, "from helm.cli import check_cmd as C\nC._autofills_before_snapshot()\nprint('CARRIED ON')", HELM_BOOK_TRADES=bad)
sd = json.load(open(os.path.join(os.path.dirname(d), 'autofills-status.json')))
check('an unreadable Book file: the reading carries on, the status says why', 'CARRIED ON' in r.stdout and not sd['ok'] and sd['error'] and q(d, LEG) == [('OPEN', None, None)], (sd, r.stdout[-300:]))

r = py(NEW_HELM, fresh('h'), "import helm.autofills as AF\ndef _boom(*a, **k): raise RuntimeError('boom')\nAF.run = _boom\n"
      "from helm.cli import check_cmd as C\nC._autofills_before_snapshot()\nprint('CARRIED ON')")
check('the import itself crashing: the reading carries on', 'CARRIED ON' in r.stdout and 'FAILED: RuntimeError: boom' in r.stdout, (r.stdout[-300:], r.stderr[-300:]))

print('board')
def start(helm, pg, port, db):
    log = open(os.path.join(W, 'board_%d.log' % port), 'w')
    pgc = os.path.join(W, 'pg_%d' % port); shutil.copytree(pg, pgc)
    p = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=pgc, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                         env=env(helm, db, PORT=str(port), PYTHONHASHSEED='0', HELM_ADVICE_DIR=os.path.join(W, 'adv')))
    for _ in range(80):
        try: urllib.request.urlopen('http://127.0.0.1:%d/reference' % port, timeout=2); return p
        except Exception: time.sleep(0.5)
    p.kill(); raise SystemExit('board did not start: ' + open(os.path.join(W, 'board_%d.log' % port)).read()[-1500:])
def get(port, path):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), timeout=150) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
f = fresh('f')
procs = [start(OLD_HELM, OLD_PG, 8831, fresh('g')), start(NEW_HELM, NEW_PG, 8832, f), start(NEW_HELM, NEW_PG, 8833, a), start(NEW_HELM, NEW_PG, 8834, d)]
try:
    so, x = get(8831, '/today'); sn, y = get(8832, '/today'); sa, z = get(8833, '/today'); sd_, w = get(8834, '/today')
    check('Today renders on all four', (so, sn, sa, sd_) == (200, 200, 200, 200), (so, sn, sa, sd_))
    norm = lambda s: re.sub(r'\n\s*\n+', '\n', re.sub(r'\d{1,2}:\d{2}(:\d{2})?', 'T', re.sub(r'\?v=\d+', '?v=N', s)))
    check('no import run yet: Today is as before', norm(x) == norm(y), [l for l in set(norm(x).splitlines()) ^ set(norm(y).splitlines())][:6])
    check('after the import: the line says what was booked', 'Trades from the Book · checked' in z and re.search(r'last booked 12-10 \d\d:\d\d: 12-09 CVX270115C230 1 @ 1.32', z), re.findall(r'Trades from the Book[^<]*', z))
    check('after the import: nothing on the not-booked list', "HELM's trades not booked" not in z)
    check('a failed import: the line says it did not run', 'Trades from the Book' in w and 'not run:' in w, re.findall(r'Trades from the Book[^<]*', w))
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sample_today_auto.html'), 'w').write(z)
finally:
    for p in procs: p.kill()
check('the copy the harness started from is unchanged', q(DB, LEG) == [('OPEN', None, None)])
print('\n%d failed' % len(fails) if fails else '\nALL PASS')
shutil.rmtree(W, ignore_errors=True)
sys.exit(1 if fails else 0)
