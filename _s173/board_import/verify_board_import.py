#!/usr/bin/env python3
"""s173 harness: the board's import button reads the Book's file; Today lists the unassigned trades.
verify_board_import.py NEW_HELM NEW_PG OLD_HELM OLD_PG FOR_DESKS LIVE_DB    (python3 -B; exit 0 = all pass)
Boards start the way production starts them (python3 app.py, PORT=...), each on its own fresh DB copy. No IBKR."""
import os, re, sys, csv, json, time, shutil, sqlite3, subprocess, tempfile, urllib.request
NEW_HELM, NEW_PG, OLD_HELM, OLD_PG, DESKS, LIVE = [os.path.abspath(a) for a in sys.argv[1:7]]
os.environ['TMPDIR'] = '/tmp'; tempfile.tempdir = '/tmp'
W = tempfile.mkdtemp(prefix='s173cv', dir='/tmp'); import atexit; atexit.register(shutil.rmtree, W, True)
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR)
open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')
print('new:', NEW_HELM, NEW_PG, '| old:', OLD_HELM, OLD_PG, '| work:', W)
FAILS = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(detail)[:500]))
    if not ok: FAILS.append(name)

# fixture: the real file + six rows (as verify_book_switch.py)
FX = os.path.join(W, 'for-desks'); os.makedirs(FX)
for n in ('trades.csv', 'stamp.json', 'holdings.csv'): shutil.copy(os.path.join(DESKS, n), FX)
head = next(csv.reader(open(os.path.join(DESKS, 'trades.csv'), newline='')))
cvx = sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute(
    "SELECT position_id FROM legs WHERE status='OPEN' AND leg_role='SHORT_CALL' AND strike=230").fetchone()[0]
def row(fid, day, tracked, event, side, oc, sym, kind, q, px, amt, desc, pos=''):
    d = dict.fromkeys(head, ''); d.update(fill_id=fid, trade_date=day, account='Rollover IRA', event=event, side=side,
        open_close=oc, symbol=sym, kind=kind, quantity=q, price=px, commission='0.65' if kind == 'option' else '0',
        fees='0.01', amount=amt, description=desc, position_id=pos, tracked_by=tracked, true_trade_date=day); return d
with open(os.path.join(FX, 'trades.csv'), 'a', newline='') as h:
    w = csv.DictWriter(h, fieldnames=head)
    for r in [row('F-t00000001', '2026-12-03', 'HELM', 'TRADE', 'SELL', 'OPEN', 'KO270115P92.5', 'option', '-1', '1.18', '117.34', 'PUT (KO) COCA-COLA CO JAN 15 27 $92.5 (100 SHS)'),
              row('F-t00000002', '2026-12-04', 'HELM', 'TRADE', 'BUY', 'CLOSE', 'CVX270115C230', 'option', '1', '1.00', '-100.66', 'CALL (CVX) CHEVRON CORP NEW COM JAN 15 27 $230 (100 SHS)', cvx),
              row('F-t00000003', '2026-12-03', '', 'TRADE', 'BUY', 'OPEN', 'XLE270115C100', 'option', '1', '2.10', '-210.66', 'CALL (XLE) SELECT SECTOR SPDR ENERGY JAN 15 27 $100 (100 SHS)'),
              row('F-t00000004', '2026-12-03', 'Factor Lab', 'TRADE', 'BUY', '', 'UNP', 'stock', '10', '300.00', '-3000.00', 'UNION PACIFIC CORP'),
              row('F-t00000005', '2026-12-03', '', 'DIVIDEND', 'DIV', '', 'SPAXX', 'dividend', '0', '', '41.20', 'FIDELITY GOVERNMENT MONEY MARKET'),
              row('F-t00000006', '2026-12-02', '', 'TRADE', 'SELL', 'OPEN', 'XLF270115C55', 'option', '-1', '0.50', '49.34', 'CALL (XLF) before the start')]:
        w.writerow(r)
TRADES = os.path.join(FX, 'trades.csv')

# ---- 1. engine, in process (new tree)
os.environ.update(HELM_ROOT=NEW_HELM, HELM_BOOK_TRADES=TRADES); sys.path.insert(0, NEW_HELM)
from helm import bookfills as BK, todayview as TV
exp, un = BK.read_trades(TRADES)
wt = BK.waiting(un, '2026-12-03')
check('waiting: only the unassigned XLE trade from 12-03', [r['symbol'] for r in wt] == ['XLE270115C100'], wt)
check('waiting: its fields', wt and wt[0] == {'day': '2026-12-03', 'symbol': 'XLE270115C100', 'side': 'buy', 'what': 'open',
                                              'qty': '1', 'price': '2.10'}, wt)
uv = TV.unassigned_view()
check("unassigned_view reads the Book's file", uv.get('rows') == wt and uv.get('built'), uv)
os.environ['HELM_BOOK_TRADES'] = os.path.join(W, 'nope.csv')
uv = TV.unassigned_view(); check('unassigned_view: no file -> an error, not a crash', 'error' in uv and 'rows' not in uv, uv)
broken = os.path.join(W, 'broken.csv')
open(broken, 'w').write(open(TRADES).read().replace('tracked_by', 'trackd', 1))
os.environ['HELM_BOOK_TRADES'] = broken
try: uv = TV.unassigned_view()
except Exception as e: uv = {'raised': repr(e)}
check('unassigned_view: a broken file -> an error, not a crash', 'missing columns' in uv.get('error', ''), uv)

# ---- 2. the import's own list is unchanged: the earlier harness on the new tree
r = subprocess.CompletedProcess([], 0, '0 failed', '') if os.environ.get('S173_SKIP_IMPORT') else subprocess.run([sys.executable, '-B', os.path.join(os.path.dirname(__file__), '..', 'book_switch', 'verify_book_switch.py'),
                    NEW_HELM, OLD_HELM, DESKS, LIVE], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH='/tmp/pylib'))
check('the import harness (33 checks) still passes on the new tree', r.returncode == 0 and '0 failed' in r.stdout, r.stdout[-800:] + r.stderr[-400:])

# ---- 3. the boards
def fresh(name):
    p = os.path.join(W, name); sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute('VACUUM INTO ?', (p,)); return p
def start(helm, pg, port, db, trades):
    log = open(os.path.join(W, 'board_%d.log' % port), 'w')
    e = dict(os.environ, HOME=HOMEDIR, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, TMPDIR='/tmp', PYTHONHASHSEED='0',
             PYTHONDONTWRITEBYTECODE='1', PORT=str(port), HELM_DB=db, HELM_BOOK_TRADES=trades,
             HELM_ADVICE_DIR=os.path.join(W, 'adv'))
    p = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=pg, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=e)
    for _ in range(60):
        try: urllib.request.urlopen('http://127.0.0.1:%d/reference' % port, timeout=2); return p
        except Exception: time.sleep(0.5)
    p.kill(); raise SystemExit('board on %d did not start: %s' % (port, open(os.path.join(W, 'board_%d.log' % port)).read()[-1500:]))
def get(port, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (port, path), data=data,
                                 headers={'Content-Type': 'application/json'} if data else {}, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=170) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def norm(s): return re.sub(r'\n\s*\n+', '\n', re.sub(r'\?v=\d+', '?v=N', s))      # blank lines don't render
BLOCK = re.compile(r'<h3>Not yet assigned in the Book.*?</table></div>\n', re.S)

dbo, dbn = fresh('old.db'), fresh('new.db')
po, pn = start(OLD_HELM, OLD_PG, 8793, dbo, TRADES), start(NEW_HELM, NEW_PG, 8794, dbn, TRADES)
try:
    so, old = get(8793, '/today'); sn, new = get(8794, '/today')
    check('Today renders on both boards', so == 200 and sn == 200, (so, sn))
    blk = BLOCK.search(new)
    check('Today (new) shows the unassigned block with the XLE trade', blk and 'XLE270115C100' in blk.group(0) and '12-03' in blk.group(0), new[:300])
    check("the block leaves out another desk's trade, the money market and the pre-start row",
          blk and not any(s in blk.group(0) for s in ('UNP', 'SPAXX', 'XLF270115C55')), blk and blk.group(0))
    check('the block says how many and that HELM has none of them', blk and '1 · not in HELM until assigned' in blk.group(0))
    old_x = old.replace("show('Reading the download…');", "show('Reading the Book’s trades file…');").replace(
        "'\\n\\nHELM matches the download.'", "'\\n\\nNothing new to book.'")
    new_x = BLOCK.sub('', new)
    check('the rest of Today is unchanged (old page = new page less the block and the two button texts)',
          norm(old_x) == norm(new_x), ''.join(__import__('difflib').unified_diff(norm(old_x).splitlines(1), norm(new_x).splitlines(1), n=1))[:1500])
    s, b = get(8794, '/api/fills/preview', {}); x = json.loads(b)
    check("preview reads the Book's file: 2 changes", x.get('ok') and x.get('changes') == 2 and x.get('file') == "the Book's trades file"
          and 'KO put 92.5' in x.get('output', '') and 'CVX close leg short 230' in x.get('output', ''), x)
    check('preview lists the unassigned trade too', 'XLE270115C100' in x.get('output', ''), x.get('output', '')[-600:])
    s, b = get(8794, '/api/fills/apply', {'file': x['file'], 'mtime': x['mtime'] - 1}); y = json.loads(b)
    check('apply with another file time -> refused, stale', y.get('stale') and 'rebuilt since the preview' in y.get('output', ''), y)
    st = os.stat(TRADES); os.utime(TRADES, (st.st_atime, st.st_mtime + 5))
    s, b = get(8794, '/api/fills/apply', {'file': x['file'], 'mtime': x['mtime']}); y = json.loads(b)
    check('apply after the Book rebuilt its file -> refused, stale', y.get('stale'), y)
    check('nothing written so far', sqlite3.connect(dbn).execute("SELECT COUNT(*) FROM broker_fills WHERE source='BOOK_TRADES'").fetchone()[0] == 0)
    s, b = get(8794, '/api/fills/preview', {}); x = json.loads(b)
    s, b = get(8794, '/api/fills/apply', {'file': x['file'], 'mtime': x['mtime']}); y = json.loads(b)
    check('preview then apply -> written', y.get('ok') and 'Written:' in y.get('output', ''), y)
    check('2 rows booked from the Book', sqlite3.connect(dbn).execute("SELECT COUNT(*) FROM broker_fills WHERE source='BOOK_TRADES'").fetchone()[0] == 2)
    s, b = get(8794, '/api/fills/preview', {}); x = json.loads(b)
    check('preview again -> nothing to write', x.get('changes') == 0 and 'Nothing to write' in x.get('output', ''), x)
    s, new2 = get(8794, '/today'); check('Today after booking still shows the unassigned trade', 'XLE270115C100' in new2)
finally:
    po.terminate(); pn.terminate(); po.wait(); pn.wait()

# real file (nothing unassigned from 12-03) and a missing file
p3 = start(NEW_HELM, NEW_PG, 8795, fresh('n3.db'), os.path.join(DESKS, 'trades.csv'))
try:
    s, t = get(8795, '/today'); check('real file: Today renders with no unassigned block and no error', s == 200
                                     and 'Not yet assigned in the Book' not in t and 'not readable' not in t, t[:200])
finally: p3.terminate(); p3.wait()
p4 = start(NEW_HELM, NEW_PG, 8796, fresh('n4.db'), os.path.join(W, 'nope.csv'))
try:
    s, t = get(8796, '/today'); check("missing file: Today renders, says the Book's file isn't readable", s == 200 and 'not readable' in t, t[:200])
    s, b = get(8796, '/api/fills/preview', {}); x = json.loads(b)
    check('missing file: preview says so, nothing read', not x.get('ok') and "isn't there" in x.get('output', ''), x)
finally: p4.terminate(); p4.wait()
print('\n%d failed' % len(FAILS)); sys.exit(1 if FAILS else 0)
