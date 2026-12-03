#!/usr/bin/env python3
"""s173 harness for `helm fills --book`.  verify_book_switch.py NEW_TREE OLD_TREE FOR_DESKS LIVE_DB   (python3 -B)
Runs the real CLI (helm.py) on fresh VACUUM INTO copies of the live database; never writes the live one; no IBKR.
The Book's file is a fixture: the real trades.csv plus six rows dated 2026-12-02..04. Exit 0 = all pass."""
import sys, os, csv, shutil, sqlite3, subprocess, tempfile, json
NEW, OLD, DESKS, LIVE = [os.path.abspath(a) for a in sys.argv[1:5]]
DOWNLOADS = os.path.expanduser('~/mnt/Downloads')     # taken before HOME moves
os.environ['TMPDIR'] = '/tmp'; tempfile.tempdir = '/tmp'
W = tempfile.mkdtemp(prefix='s173bv', dir='/tmp')
import atexit; atexit.register(shutil.rmtree, W, True)        # leave no database copies behind
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR)
open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')   # the active account (lesson: a copy needs it)
print('new tree:', NEW, '| old tree:', OLD, '| work:', W)
FX = os.path.join(W, 'for-desks'); os.makedirs(FX)
for n in ('trades.csv', 'stamp.json', 'holdings.csv'):
    shutil.copy(os.path.join(DESKS, n), FX)
with open(os.path.join(DESKS, 'trades.csv'), newline='') as h:
    head = next(csv.reader(h))
cvx = sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute(
    "SELECT position_id FROM legs WHERE status='OPEN' AND leg_role='SHORT_CALL' AND strike=230").fetchone()[0]
def row(fid, day, tracked, event, side, oc, sym, kind, q, px, amt, desc, pos=''):
    d = dict.fromkeys(head, '')
    d.update(fill_id=fid, trade_date=day, settle_date='', account='Rollover IRA', event=event, side=side, open_close=oc,
             symbol=sym, kind=kind, quantity=q, price=px, commission='0.65' if kind == 'option' else '0', fees='0.01',
             amount=amt, description=desc, position_id=pos, tracked_by=tracked, true_trade_date=day)
    return d
NEWROWS = [
 row('F-t00000001', '2026-12-03', 'HELM', 'TRADE', 'SELL', 'OPEN', 'KO270115P92.5', 'option', '-1', '1.18', '117.34', 'PUT (KO) COCA-COLA CO JAN 15 27 $92.5 (100 SHS)'),
 row('F-t00000002', '2026-12-04', 'HELM', 'TRADE', 'BUY', 'CLOSE', 'CVX270115C230', 'option', '1', '1.00', '-100.66', 'CALL (CVX) CHEVRON CORP NEW COM JAN 15 27 $230 (100 SHS)', cvx),
 row('F-t00000003', '2026-12-03', '', 'TRADE', 'BUY', 'OPEN', 'XLE270115C100', 'option', '1', '2.10', '-210.66', 'CALL (XLE) SELECT SECTOR SPDR ENERGY JAN 15 27 $100 (100 SHS)'),
 row('F-t00000004', '2026-12-03', 'Factor Lab', 'TRADE', 'BUY', '', 'UNP', 'stock', '10', '300.00', '-3000.00', 'UNION PACIFIC CORP'),
 row('F-t00000005', '2026-12-03', '', 'DIVIDEND', 'DIV', '', 'SPAXX', 'dividend', '0', '', '41.20', 'FIDELITY GOVERNMENT MONEY MARKET'),
 row('F-t00000006', '2026-12-02', 'HELM', 'TRADE', 'SELL', 'OPEN', 'NKE270115C40', 'option', '-1', '0.69', '68.34', 'CALL (NKE) NIKE INC CLASS B JAN 15 27 $40 (100 SHS)'),
]
with open(os.path.join(FX, 'trades.csv'), 'a', newline='') as h:
    w = csv.DictWriter(h, fieldnames=head)
    for r in NEWROWS: w.writerow(r)

def fresh(name):
    p = os.path.join(W, name + '.db')
    if os.path.exists(p): os.remove(p)
    sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute('VACUUM INTO ?', (p,))
    return p
def cli(tree, db, *args, trades=None):
    env = dict(os.environ, HOME=HOMEDIR, HELM_ROOT=tree, HELM_DB=db, HELM_DOWNLOADS=DOWNLOADS,
               HELM_BOOK_TRADES=trades or os.path.join(FX, 'trades.csv'), COLUMNS='240', TMPDIR='/tmp',
               PYTHONPATH='/tmp/pylib')
    r = subprocess.run([sys.executable, '-B', os.path.join(tree, 'helm.py'), 'fills'] + list(args), cwd=tree, env=env,
                       capture_output=True, text=True, timeout=170)
    return r.stdout + r.stderr
def tables(db):
    c = sqlite3.connect(db); out = {}
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        out[t] = sorted(map(repr, c.execute('SELECT * FROM "%s"' % t).fetchall()))
    return out
fails = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(detail)[:400]))
    if not ok: fails.append(name)

# A -- dry run
db = fresh('a'); before = tables(db)
o = cli(NEW, db, '--book')
check('A dry run: KO put open planned', '2026-12-03' in o and 'KO' in o and 'To book -- opened at Fidelity' in o, o)
check('A dry run: CVX call close planned', 'To book -- legs closed' in o and 'CVX close leg short 230' in o, o)
check('A dry run: exactly 2 changes', 'Dry run -- nothing written. 2 change(s)' in o, o)
check('A unassigned XLE shown, not booked', 'Not yet assigned in the Book' in o and 'XLE270115C100' in o, o)
check("A another desk's UNP row not shown", 'UNP' not in o, o)
check('A money-market dividend hidden', 'SPAXX' not in o, o)
check('A the 12-02 NKE row (before the start) not booked', 'NKE' not in o, o)
check('A old history hidden by default', 'are not read here' in o and 'difference(s) between HELM' not in o, o)
check('A dry run wrote nothing', tables(db) == before)

# B -- apply, then C -- again
o = cli(NEW, db, '--book', '--apply', '--yes')
check('B apply: 2 written', 'Written:' in o and '2' in o.split('Written:')[1][:20], o)
after = tables(db)
changed = sorted(t for t in set(before) | set(after) if before.get(t) != after.get(t))
print('   tables changed:', changed)
c = sqlite3.connect(db)
check('B broker_fills: 2 new rows, both from the Book', c.execute(
    "SELECT COUNT(*) FROM broker_fills WHERE source='BOOK_TRADES'").fetchone()[0] == 2)
check('B KO put position open', c.execute(
    "SELECT COUNT(*) FROM positions p JOIN legs l ON l.position_id=p.id WHERE p.ticker='KO' AND p.status='OPEN' "
    "AND l.strike=92.5 AND l.direction='SHORT' AND l.open_price=1.18").fetchone()[0] == 1)
check('B CVX short closed at 1.00 on 12-04, position still open', c.execute(
    "SELECT l.status, l.close_price, substr(l.close_date,1,10), p.status FROM legs l JOIN positions p ON p.id=l.position_id "
    "WHERE l.position_id=? AND l.leg_role='SHORT_CALL' AND l.strike=230 AND l.expiration='2027-01-15'", (cvx,)).fetchone()
    == ('CLOSED', 1.0, '2026-12-04', 'OPEN'))
check('B NKE row not booked', c.execute(
    "SELECT COUNT(*) FROM legs WHERE strike=40 AND position_id LIKE 'NKE%' AND expiration='2027-01-15'").fetchone()[0] == 0)
check('B XLE not booked', c.execute("SELECT COUNT(*) FROM positions WHERE ticker='XLE' AND status='OPEN'").fetchone()[0] == 0)
c.close()
o = cli(NEW, db, '--book')
check('C second run: nothing to write', 'Nothing to write.' in o, o)
check('C second run still shows the unassigned XLE', 'XLE270115C100' in o, o)
mid = tables(db)
# D -- a website download after Book bookings is refused (asked for explicitly, and by --file)
o = cli(NEW, db, '--download')
check('D download refused after a Book booking', "would book those trades a second time" in o and 'HELM has booked from' in o, o)
o2 = cli(NEW, db, '--file', os.path.join(DOWNLOADS, 'Accounts_History.csv'))
check('D --file download refused too', 'HELM has booked from' in o2, o2)
check('D and wrote nothing', tables(db) == mid)
# E -- --not-helm with --book refused
o = cli(NEW, db, '--book', '--not-helm', 'KO')
check('E --not-helm refused with --book', '--not-helm is for website downloads' in o, o)

# F -- a download that already booked 12-03 blocks a Book start on 12-03
db = fresh('f'); c = sqlite3.connect(db)
cols = [r[1] for r in c.execute('PRAGMA table_info(broker_fills)')]
vals = {k: None for k in cols}; vals.update(fill_key='s173-test', source='ACCOUNTS_HISTORY', as_of='2026-12-03', action='TEST ROW', imported_at='2026-12-03T07:00', price=1.0, amount=0.0, commission=0.0, fees=0.0,
                                              run_date='2026-12-03', outcome='BOOKED', symbol='-TEST', qty=1)
c.execute('INSERT INTO broker_fills (%s) VALUES (%s)' % (','.join(vals), ','.join('?' * len(vals))), list(vals.values()))
c.commit(); c.close(); before = tables(db)
o = cli(NEW, db, '--book')
check('F overlap with a download refused', 'A website download booked trades up to 2026-12-03' in o, o)
o2 = cli(NEW, db, '--book', '--from', '2026-12-04')
check('F a later --from goes ahead (only the 12-04 CVX close)', 'CVX close leg short 230' in o2 and 'KO' not in o2.split('To book')[1] if 'To book' in o2 else False, o2)
check('F wrote nothing', tables(db) == before)
o = cli(NEW, db, '--book', '--from', '12/04/2026')
check('F a bad --from date refused', 'a date, YYYY-MM-DD' in o, o)

# G -- holdings
sys.path.insert(0, NEW); os.environ['HELM_ROOT'] = NEW
from helm import bookfills as BK
h = BK.read_holdings(DESKS)
check('G holdings read: date and shares', h and h['downloaded'][:4] == '2026' and h['shares'].get('UNP') == 245, h)
check('G holdings: no options, cash or pending lines', h and all(s.isalpha() or '.' in s for s in h['shares'])
      and not any(s.startswith('SPAXX') for s in h['shares']), h and h['shares'])
bad = os.path.join(W, 'nostamp'); os.makedirs(bad); shutil.copy(os.path.join(DESKS, 'holdings.csv'), bad)
check('G no stamp -> None (dividend reported, not guessed)', BK.read_holdings(bad) is None)

# H -- a missing file, a file missing a column
db = fresh('h')
o = cli(NEW, db, '--book', trades=os.path.join(W, 'nope.csv'))
check("H no file -> refused", "isn't at" in o, o)
broken = os.path.join(W, 'broken.csv')
with open(os.path.join(FX, 'trades.csv')) as a, open(broken, 'w') as b:
    for i, line in enumerate(a):
        b.write(line.replace('tracked_by', 'tracked') if i == 0 else line)
o = cli(NEW, db, '--book', trades=broken)
check('H a missing column -> refused', 'could not be read' in o and 'missing columns' in o, o)

# I -- the download path is unchanged: old code and new code, same copy, same output
db1, db2 = fresh('i1'), fresh('i2')
old_args = ['--download'] if '--download' in open(os.path.join(OLD, 'helm/cli/fills_cmd.py')).read() else []
o_old, o_new = cli(OLD, db1, *old_args), cli(NEW, db2, '--download')
check('I download dry run: old and new code print the same', o_old == o_new, '\n--- old\n%s\n--- new\n%s' % (o_old, o_new))
# J -- the Book is the default: plain `helm fills` reads it
db = fresh('j'); o = cli(NEW, db)
check("J plain helm fills reads the Book's file", "the Book of Books' trades file" in o and 'KO' in o, o)
o = cli(NEW, db, '--file', os.path.join(DOWNLOADS, 'Accounts_History.csv'))
check('J --file still reads a download', 'Accounts_History.csv' in o and "Book of Books' trades file" not in o, o)
print('\n%d checks, %d failed' % (len(fails) + sum(1 for _ in []) , len(fails)) if False else '\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
