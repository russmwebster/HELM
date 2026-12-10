"""s176 verification: Today's "HELM's trades not booked" line. Runs on database copies only; never touches the live DB.
Usage: python3 -B verify_s176.py NEW_HELM NEW_PG OLD_HELM OLD_PG DB_COPY DESKS"""
import os, sys, json, shutil, sqlite3, subprocess, tempfile, time, urllib.request, urllib.error, re

NEW_HELM, NEW_PG, OLD_HELM, OLD_PG, DB, DESKS = sys.argv[1:7]
W = tempfile.mkdtemp(prefix='v176_', dir='/tmp')
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR); open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')
TRADES = os.path.join(DESKS, 'trades.csv')
fails = []

def check(name, ok, detail=''):
    print(('  ok   ' if ok else '  FAIL ') + name + ('' if ok else '  -- %s' % str(detail)[:400]))
    if not ok:
        fails.append(name)

def fresh(name):
    p = os.path.join(W, name); shutil.copy(DB, p); return p

def engine(helm, db, trades=TRADES, code=None):
    """Run unassigned_view in a child with the given tree and DB; returns its JSON."""
    code = code or ("import json,sys; sys.path.insert(0,%r); from helm import todayview as T; "
                    "import helm.bookfills as B; print('LOADED', B.__file__); print(json.dumps(T.unassigned_view()))" % helm)
    e = dict(os.environ, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, HELM_DB=db, HOME=HOMEDIR, HELM_BOOK_TRADES=trades,
             TMPDIR='/tmp', PYTHONDONTWRITEBYTECODE='1')
    r = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, env=e, cwd=W)
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    loaded = [l for l in lines if l.startswith('LOADED')]
    try:
        return json.loads(lines[-1]), (loaded[0] if loaded else '?'), r.stderr
    except Exception:
        return None, (loaded[0] if loaded else '?'), r.stdout[-400:] + r.stderr[-800:]

def key_of(fill_id):
    code = ("import sys,json; sys.path.insert(0,%r); import helm.bookfills as B\n"
            "e,_=B.read_trades(%r)\nprint(json.dumps([k for k,r in zip(e.keys,e.rows) if r['fill_id']==%r]))"
            % (NEW_HELM, TRADES, fill_id))
    r = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True,
                       env=dict(os.environ, HELM_ROOT=NEW_HELM, PYTHONDONTWRITEBYTECODE='1'))
    return json.loads(r.stdout.strip().splitlines()[-1])

# ---- engine
print('engine')
db = fresh('a.db')
new, loaded, err = engine(NEW_HELM, db)
print('  ' + loaded)
check('the new code was loaded', loaded.startswith('LOADED ' + NEW_HELM), loaded)
old, oloaded, _ = engine(OLD_HELM, db)
check('the old code was loaded for the baseline', oloaded.startswith('LOADED ' + OLD_HELM), oloaded)
check('Today reads the Book file on the new code', new is not None and 'rows' in new, err)
ub = (new or {}).get('unbooked')
check('one HELM trade not booked: the Chevron Jan-15 230 call bought back 12-09 at 1.32',
      ub == [{'day': '2026-12-09', 'symbol': 'CVX270115C230', 'side': 'buy', 'what': 'close', 'qty': '1',
              'price': '1.32', 'fill_id': 'F-bcbe40fce1'}], ub)
check("the AbbVie buy-back of 12-02 (before HELM booked from the Book) is not listed",
      not any(r['symbol'].startswith('ABBV') for r in (ub or [])), ub)
check('the not-assigned rows are exactly what the old code shows',
      (new or {}).get('rows') == (old or {}).get('rows') and (new or {}).get('built') == (old or {}).get('built'),
      (new, old))
check('the old code has no unbooked line', 'unbooked' not in (old or {}), old)

ks = key_of('F-bcbe40fce1')
check('the Chevron row has one key', len(ks) == 1, ks)
db2 = fresh('b.db'); c = sqlite3.connect(db2)
c.execute("INSERT INTO broker_fills (fill_key, source, as_of, run_date, action, symbol, qty, price, commission, fees, "
          "amount, outcome, imported_at) VALUES (?, 'BOOK_TRADES', '2026-12-09', '2026-12-09', 'test', "
          "'CVX270115C230', 1, 1.32, 0.65, 0.01, -132.66, 'BOOKED', '2026-12-10T08:00')", (ks[0],)); c.commit(); c.close()
v, _, err = engine(NEW_HELM, db2)
check('once the import has booked it, nothing is listed', v is not None and v.get('unbooked') == [], (v, err))

db3 = fresh('c.db'); c = sqlite3.connect(db3)
cols = [r[1] for r in c.execute('PRAGMA table_info(broker_not_helm)')]
if cols:
    vals = {'fill_key': ks[0], 'as_of': '2026-12-09', 'action': 't', 'symbol': 'CVX270115C230', 'qty': 1, 'price': 1.32,
            'amount': -132.66, 'marked_at': '2026-12-10T08:00', 'note': 't'}
    use = [k for k in cols if k in vals]
    c.execute('INSERT INTO broker_not_helm (%s) VALUES (%s)' % (','.join(use), ','.join('?' * len(use))), [vals[k] for k in use])
    c.commit()
c.close()
v, _, err = engine(NEW_HELM, db3)
check('a row marked not HELM\'s is not listed', bool(cols) and v is not None and v.get('unbooked') == [], (cols, v, err))

bad = os.path.join(W, 'bad.csv'); open(bad, 'w').write('fill_id,trade_date\nX,2026-12-09\n')
v, _, err = engine(NEW_HELM, db, trades=bad)
check('an unreadable Book file: an error, no unbooked line, nothing raised', v is not None and 'error' in v and 'unbooked' not in v, (v, err))

code = ("import sys,json; sys.path.insert(0,%r); import helm.bookfills as B\ne,_=B.read_trades(%r)\ne.rows=e.rows[:-1]\n"
        "try:\n  B.unbooked(e,set(),'2026-12-03'); print('NORAISE')\nexcept ValueError as x: print('RAISED', x)") % (NEW_HELM, TRADES)
r = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, env=dict(os.environ, HELM_ROOT=NEW_HELM))
check('rows and fills out of line: refused, not guessed', 'RAISED' in r.stdout, r.stdout + r.stderr)

lock = sqlite3.connect(db); before = lock.execute('SELECT COUNT(*), MAX(imported_at) FROM broker_fills').fetchone(); lock.close()
check('the database copy is unchanged by the reads', before == sqlite3.connect(DB).execute('SELECT COUNT(*), MAX(imported_at) FROM broker_fills').fetchone(), before)

# ---- board
print('board')
def start(helm, pg, port, db):
    log = open(os.path.join(W, 'board_%d.log' % port), 'w')
    pgc = os.path.join(W, 'pg_%d' % port); shutil.copytree(pg, pgc)       # a copy: the board writes its caches here
    e = dict(os.environ, HOME=HOMEDIR, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, TMPDIR='/tmp', PYTHONHASHSEED='0',
             PYTHONDONTWRITEBYTECODE='1', PORT=str(port), HELM_DB=db, HELM_ADVICE_DIR=os.path.join(W, 'adv'),
             HELM_BOOK_TRADES=TRADES, HELM_FOR_DESKS=DESKS)
    p = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=pgc, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=e)
    for _ in range(80):
        try:
            urllib.request.urlopen('http://127.0.0.1:%d/reference' % port, timeout=2); return p
        except Exception:
            time.sleep(0.5)
    p.kill(); raise SystemExit('board did not start: ' + open(os.path.join(W, 'board_%d.log' % port)).read()[-1500:])

def get(port, path):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), timeout=150) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

HEAD = "HELM's trades not booked"
procs = [start(OLD_HELM, OLD_PG, 8821, fresh('bo.db')), start(NEW_HELM, NEW_PG, 8822, fresh('bn.db')),
         start(NEW_HELM, NEW_PG, 8823, fresh('bb.db') if False else db2)]
try:
    so, a = get(8821, '/today'); sn, b = get(8822, '/today'); sb, cbk = get(8823, '/today')
    check('Today renders on old, new, and new-after-booking', (so, sn, sb) == (200, 200, 200) and len(b) > 2000, (so, sn, sb))
    open(os.path.join(os.path.dirname(__file__), 'sample_today_unbooked.html'), 'w').write(b)
    hit = b.count(HEAD)
    check("the new Today shows the line once, with the Chevron row and the command",
          hit == 1 and 'CVX270115C230' in b and 'buy close' in b and 'helm fills' in b.split(HEAD)[1][:400], hit)
    check('the old Today has no such line', HEAD not in a and "HELM's trades not booked" not in a)
    check('after booking, the line is gone', HEAD not in cbk and "HELM's trades not booked" not in cbk)
    strip = lambda s: re.sub(r'\n\s*\n+', '\n', re.sub(r"<h3>HELM's trades not booked.*?</table></div>\n?", '', s, flags=re.S))
    norm = lambda s: re.sub(r'\d{1,2}:\d{2}(:\d{2})?', 'T', re.sub(r'\?v=\d+', '?v=N', s))
    check('apart from the line, the new Today is the old Today', norm(strip(a)) == norm(strip(b)),
          [l for l in set(norm(strip(b)).splitlines()) ^ set(norm(strip(a)).splitlines())][:6])
finally:
    for p in procs:
        p.kill()

print('\n%d failed' % len(fails) if fails else '\nALL PASS')
sys.exit(1 if fails else 0)
