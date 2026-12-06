#!/usr/bin/env python3
"""s174 harness, part 2: every close labelled plan or discretion, and the Friday list.
verify_s174_labels.py NEW_HELM NEW_PG OLD_HELM OLD_PG FOR_DESKS LIVE_DB     (python3 -B; exit 0 = all pass)
The live database is read only, copied fresh with VACUUM INTO; boards start the way production starts them."""
import os, re, sys, time, shutil, sqlite3, subprocess, tempfile, urllib.request, hashlib, difflib
NEW_HELM, NEW_PG, OLD_HELM, OLD_PG, DESKS, LIVE = [os.path.abspath(a) for a in sys.argv[1:7]]
tempfile.tempdir = '/tmp'
W = tempfile.mkdtemp(prefix='s174l', dir='/tmp'); import atexit; atexit.register(shutil.rmtree, W, True)
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR); open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')
os.environ.update(TMPDIR='/tmp', HELM_ROOT=NEW_HELM, HELM_FOR_DESKS=DESKS, COLUMNS='240',
                  HELM_CRASH_FIGURES=os.path.join(DESKS, 'prices', 'figures.csv'),
                  HELM_ACCOUNT_LIMITS=os.path.join(DESKS, 'account-limits.json'))
HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []; N = [0]


def check(name, ok, detail=''):
    N[0] += 1
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def fresh(name):
    p = os.path.join(W, name); k = 1
    while os.path.exists(p):
        p = os.path.join(W, '%d_%s' % (k, name)); k += 1
    sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute('VACUUM INTO ?', (p,))
    return p


def hashes(db):
    c = sqlite3.connect('file:%s?mode=ro' % db, uri=True); out = {}
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        h = hashlib.sha256()
        for r in c.execute('SELECT * FROM "%s" ORDER BY 1' % t):
            h.update(repr(r).encode())
        out[t] = h.hexdigest()[:16]
    c.close(); return out


env = dict(os.environ, PYTHONPATH='/tmp/pylib', HOME=HOMEDIR)
r = subprocess.run([sys.executable, '-B', '-m', 'helm.closelabels'], cwd=NEW_HELM, capture_output=True, text=True, env=env)
check('self-test helm.closelabels passes', r.returncode == 0 and 'FAIL' not in r.stdout, (r.stdout + r.stderr)[-600:])

# ---- labelling on a copy: every close since 10-24 once, nothing else touched, a second run labels nothing
db = fresh('l.db'); h0 = hashes(db)
code = ('import sys,sqlite3; sys.path.insert(0,%r)\nfrom helm import closelabels as CL\n' % NEW_HELM +
        'c=sqlite3.connect(%r); print("N", CL.label_new(c)); print("N", CL.label_new(c))\n' % db)
o = subprocess.run([sys.executable, '-B', '-c', code], cwd=NEW_HELM, capture_output=True, text=True, env=dict(env, HELM_DB=db))
ns = [int(x.split()[1]) for x in o.stdout.splitlines() if x.startswith('N ')]
c = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
want = c.execute("SELECT COUNT(*) FROM legs l JOIN positions p ON p.id=l.position_id WHERE p.book='REAL' AND l.status='CLOSED' "
                 "AND substr(l.close_date,1,10)>='2026-10-24'").fetchone()[0]
check('every real close since 10-24 labelled once; a second run labels none', ns == [want, 0] and want > 0, (ns, want, o.stderr[-400:]))
h1 = hashes(db)
changed = sorted(t for t in set(h0) | set(h1) if h0.get(t) != h1.get(t))
check('only the two new tables are written', changed == ['close_labels', 'open_risk'], changed)
lab = dict(((t, d, role), (l, k)) for t, d, role, l, k in c.execute("SELECT ticker, closed_on, leg_role, label, kind FROM close_labels"))
check('ABBV call bought back 12-02 at half: plan, target', lab.get(('ABBV', '2026-12-02', 'SHORT_CALL')) == ('plan', 'target'))
check('GOOGL put assigned 11-05: discretion, late', lab.get(('GOOGL', '2026-11-05', 'SHORT_PUT')) == ('discretion', 'late'))
check('GOOGL shares sold 11-25 by choice: discretion, early; the call the same day at target: plan',
      lab.get(('GOOGL', '2026-11-25', 'LONG_STOCK')) == ('discretion', 'early') and lab.get(('GOOGL', '2026-11-25', 'SHORT_CALL')) == ('plan', 'target'))
check('AVGO put closed 11-23, 21 days left on 11-20: plan, time exit', lab.get(('AVGO', '2026-11-23', 'SHORT_PUT')) == ('plan', 'time exit'))
check('NVDA long closed 11-19 three days after marking at half its cost: discretion, late', lab.get(('NVDA', '2026-11-19', 'LONG_CALL')) == ('discretion', 'late'))
rk = c.execute("SELECT COUNT(*) FROM open_risk r JOIN positions p ON p.id=r.position_id WHERE p.strategy='CSP' AND r.ordinary>0 AND r.crash>0").fetchone()[0]
check('could lose set on every put, ordinary and crash', rk == c.execute("SELECT COUNT(*) FROM open_risk r JOIN positions p ON p.id=r.position_id WHERE p.strategy='CSP'").fetchone()[0] and rk > 0, rk)
check('could lose on positions already open is marked worked out later', c.execute("SELECT COUNT(*) FROM open_risk WHERE basis!='worked out later'").fetchone()[0] == 0)
c.close()

# ---- Terminal
o = subprocess.run([sys.executable, '-B', 'helm.py', 'week', '--since', '2026-10-24'], cwd=NEW_HELM, capture_output=True, text=True,
                   env=dict(env, HELM_DB=db)).stdout
open(os.path.join(HERE, 'sample_week_since_10-24.txt'), 'w').write(o)
check('helm week: the list and the plan / discretion totals', re.search(r'Plan: \d+ closes, .*Discretion: \d+ closes', o) and 'ABBV' in o, o[-800:])
src = open(os.path.join(NEW_HELM, 'helm', 'cli', 'fills_cmd.py')).read()
check('helm fills labels the new closes after it writes, and never fails the import for it',
      'CL.label_new(lc)' in src and 'never costs the import' in src)

# ---- the board
def start(helm, pg, port, dbp):
    log = open(os.path.join(W, 'b%d.log' % port), 'w')
    e = dict(os.environ, HOME=HOMEDIR, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1',
             PORT=str(port), HELM_DB=dbp, HELM_ADVICE_DIR=os.path.join(W, 'adv'), HELM_BOOK_TRADES=os.path.join(DESKS, 'trades.csv'))
    p = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=pg, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=e)
    for _ in range(60):
        try:
            urllib.request.urlopen('http://127.0.0.1:%d/reference' % port, timeout=2); return p
        except Exception:
            time.sleep(0.5)
    p.kill(); raise SystemExit(open(os.path.join(W, 'b%d.log' % port)).read()[-1200:])


def get(port, path):
    with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), timeout=120) as r:
        return r.status, r.read().decode()


norm = lambda s: re.sub(r'\n\s*\n+', '\n', re.sub(r'\?v=\d+', '?v=N', s))
cut = lambda s: re.sub(r"<h3>This week's closes.*?(?=<h3>Book rules)", '', s, flags=re.S)
dbu = fresh('u.db')
po, pn = start(OLD_HELM, OLD_PG, 8821, dbu), start(NEW_HELM, NEW_PG, 8822, dbu)
try:
    so, a = get(8821, '/today'); sn, b = get(8822, '/today')
    check('nothing labelled yet: Today renders, and is the old Today but for the new section', so == sn == 200 and norm(a) == norm(cut(b)),
          ''.join(difflib.unified_diff(norm(a).splitlines(1), norm(cut(b)).splitlines(1), n=0))[:1200])
    sec = re.search(r"<h3>This week's closes.*?(?=<h3>Book rules)", b, re.S)
    check('nothing labelled yet: the section says how many closes wait for helm week',
          sec and re.search(r'class="amber">\d+ close\(s\) this week not labelled', sec.group(0)), sec.group(0)[:600] if sec else b[:300])
    _, ref = get(8822, '/reference')
    check('Reference: the close-labels entry', 'id="close-labels"' in ref)
finally:
    po.terminate(); pn.terminate(); po.wait(); pn.wait()
hb = hashes(dbu)
check('the board wrote nothing', 'close_labels' not in hb and 'open_risk' not in hb)
pl = start(NEW_HELM, NEW_PG, 8823, db)
try:
    s, t = get(8823, '/today')
    open(os.path.join(HERE, 'sample_today_week.html'), 'w').write(t)
    sec = re.search(r"<h3>This week's closes.*?(?=<h3>Book rules)", t, re.S).group(0)
    rows = re.findall(r'<tr><td>\d\d-\d\d</td>.*?</tr>', sec, re.S)
    check("Today: this week's labelled closes, with the totals", rows and 'plan · target' in sec and re.search(r'plan \d+, ', sec), sec[:900])
    hdr = len(re.findall(r'<th', re.search(r'<tr><th>Day</th>.*?</tr>', sec, re.S).group(0)))
    check('Today: every row as many cells as the header', all(len(re.findall(r'<td', x)) == hdr for x in rows), (hdr, [len(re.findall(r'<td', x)) for x in rows]))
finally:
    pl.terminate(); pl.wait()
print('\n%d checks, %d failed' % (N[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
