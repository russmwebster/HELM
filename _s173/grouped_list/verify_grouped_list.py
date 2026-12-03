#!/usr/bin/env python3
"""s173 harness: the grouped put list and the calm / middle / wild rate.
verify_grouped_list.py engine|board NEW_HELM NEW_PG OLD_HELM OLD_PG FOR_DESKS LIVE_DB     (python3 -B; exit 0 = all pass)
The live database is read only, copied fresh with VACUUM INTO; no IBKR; boards start the way production starts them."""
import os, re, sys, json, time, shutil, sqlite3, subprocess, tempfile, urllib.request
PART = sys.argv[1]
NEW_HELM, NEW_PG, OLD_HELM, OLD_PG, DESKS, LIVE = [os.path.abspath(a) for a in sys.argv[2:8]]
os.environ['TMPDIR'] = '/tmp'; tempfile.tempdir = '/tmp'
W = tempfile.mkdtemp(prefix='s173dv', dir='/tmp'); import atexit; atexit.register(shutil.rmtree, W, True)
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR); open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')
FIG = os.path.join(DESKS, 'prices', 'figures.csv'); LIM = os.path.join(DESKS, 'account-limits.json')
os.environ.update(HELM_ROOT=NEW_HELM, HELM_CRASH_FIGURES=FIG, HELM_ACCOUNT_LIMITS=LIM)
print('part', PART, '| new', NEW_HELM, NEW_PG, '| old', OLD_HELM, OLD_PG)
FAILS = []; N = [0]
def check(name, ok, detail=''):
    N[0] += 1
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(detail)[:600]))
    if not ok: FAILS.append(name)
def fresh(name):
    p = os.path.join(W, name); sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute('VACUUM INTO ?', (p,)); return p
REAL_RUN = 'puts_81f868183709'          # 12-01 15:32, 15 offered -- a real list to group

def seed(db, cond_for, stamp='2026-12-03 09:00:00', rid='puts_s173_test'):
    """Copy the real 12-01 run as the newest run on a database COPY, its names given a condition by cond_for(ticker)."""
    sys.path.insert(0, NEW_HELM)
    from helm import puttool as P
    c = sqlite3.connect(db); c.row_factory = sqlite3.Row
    P.ensure_tables(c)
    r = dict(c.execute("SELECT * FROM put_runs WHERE id=?", (REAL_RUN,)).fetchone())
    r.update(id=rid, run_at=stamp)
    c.execute("INSERT INTO put_runs (%s) VALUES (%s)" % (",".join(r), ",".join("?" * len(r))), list(r.values()))
    for x in c.execute("SELECT * FROM put_candidates WHERE run_id=?", (REAL_RUN,)).fetchall():
        x = dict(x); x['run_id'] = rid
        x['price_condition'], x['pct_vs_200'] = cond_for(x['ticker'])
        c.execute("INSERT INTO put_candidates (%s) VALUES (%s)" % (",".join(x), ",".join("?" * len(x))), list(x.values()))
    c.commit(); c.close()

if PART == 'engine':
    sys.path.insert(0, NEW_HELM)
    from helm import accountlimits as AL, pricecond as PC, puttool as P
    from datetime import datetime
    from helm import market_calendar as MC
    # ---- self-tests of the two modules the change touches
    for mod in ('helm.accountlimits', 'helm.puttool'):
        r = subprocess.run([sys.executable, '-B', '-m', mod], cwd=NEW_HELM, capture_output=True, text=True,
                           env=dict(os.environ, PYTHONPATH='/tmp/pylib:' + NEW_HELM, HELM_ACCOUNT_LIMITS='off' if mod.endswith('puttool') else LIM))
        check('self-test %s passes' % mod, r.returncode == 0, (r.stdout + r.stderr)[-500:])
    # ---- the rate by group
    A = AL.read()
    check('limits read with the group rates', A['state'] in ('fresh', 'warn') and A['put_ordinary_by_group'] == {'calm': 0.0821, 'middle': 0.1153, 'wild': 0.1734}, A.get('put_ordinary_by_group'))
    check('calm name -> 8.21%', AL.put_ordinary_rate(A, 'KO') == (0.0821, 'calm'))
    check('middle name -> 11.53%', AL.put_ordinary_rate(A, 'smh') == (0.1153, 'middle'))
    check('wild name -> 17.34%', AL.put_ordinary_rate(A, 'NVDA') == (0.1734, 'wild'))
    check('no row -> the single rate', AL.put_ordinary_rate(A, 'ZZZZ') == (0.1361, None))
    B = dict(A, put_ordinary_by_group={'calm': 0.0821})
    check('a group the account has no rate for -> the single rate', AL.put_ordinary_rate(B, 'NVDA') == (0.1361, None))
    big = dict(A, room_ceiling=1e9, room_crash_budget=1e9)
    lab, amt = AL.cash_cap(big, 'CSP', 0.0, AL.put_ordinary_rate(big, 'KO')[0])
    check('ordinary cap for a calm name = limit / 8.21%', lab == 'the one-trade ordinary limit' and abs(amt - A['one_trade_ordinary'] / 0.0821) < 0.01, (lab, amt))
    lab, amt = AL.cash_cap(big, 'CSP', 0.0)
    check('cash_cap without a rate still uses the single rate', abs(amt - A['one_trade_ordinary'] / 0.1361) < 0.01, amt)
    n, b, note = AL.apply('CSP', 3800.0, (20, None, 'HELM 20'), A=big, ticker='NVDA', strike=38.0, spot=60.0)
    check('a wild name sized by the ordinary test says so', 'wild name: ordinary rate 17.3% of the cash' in note and n == int(A['one_trade_ordinary'] / 0.1734 // 3800), (n, note))
    n2, b2, note2 = AL.apply('CSP', 3800.0, (20, None, 'HELM 20'), A=big, ticker='KO', strike=38.0, spot=60.0)
    check('a calm name gets a bigger ordinary allowance than a wild one', n2 > n and 'calm name' in note2, (n2, note2))
    # ---- what it changes on the record: every recorded put candidate, old single rate vs the group rate
    c = sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True)
    rows = c.execute("SELECT ticker, strike, spot FROM put_candidates").fetchall()
    for label, AA in (('with today\'s room', A), ('with the room untouched', big)):
        moved = []
        for t, k, s in rows:
            old = AL.apply('CSP', k * 100, (99, None, 'x'), A=dict(AA, put_ordinary_by_group={}), ticker=t, strike=k, spot=s)[0]
            new = AL.apply('CSP', k * 100, (99, None, 'x'), A=AA, ticker=t, strike=k, spot=s)[0]
            if old != new: moved.append((t, old, new))
        print('   MEASURE %s: %d of %d recorded candidates change size; %s' % (label, len(moved), len(rows), sorted(set(moved))[:12]))
    # ---- the condition of the price
    now = datetime(2026, 12, 3, 9, 0, tzinfo=MC.ET)
    cond, prob = PC.conditions(['KO', 'NVDA', 'SMH', 'VAL', 'ZZZZ'], now=now, p=FIG)
    check('fresh table: groups read', prob is None and cond['KO'][0] == 'steady' and cond['NVDA'][0] == 'fallen' and cond['SMH'][0] == 'fallen', (cond, prob))
    check('fresh table: distance from the 200-day', abs(cond['KO'][1] - 11.9) < 1e-9 and abs(cond['NVDA'][1] + 25.0) < 1e-9, cond)
    check("a row behind the rest -> that name alone (VAL, 11-30)", cond['VAL'][0] == PC.BEHIND, cond['VAL'])
    check('a name not in the table', cond['ZZZZ'] == (PC.MISSING, None), cond['ZZZZ'])
    cond, prob = PC.conditions(['KO'], now=datetime(2026, 12, 4, 15, 0, tzinfo=MC.ET), p=FIG)
    check('one trading day behind is fresh enough (12-02 table on 12-04)', prob is None and cond['KO'][0] == 'steady', (cond, prob))
    cond, prob = PC.conditions(['KO', 'NVDA'], now=datetime(2026, 12, 4, 16, 30, tzinfo=MC.ET), p=FIG)
    check('two closes behind -> stale, every name marked', prob and 'behind the last close' in prob and cond['KO'][0] == PC.STALE and cond['NVDA'][0] == PC.STALE, (cond, prob))
    cond, prob = PC.conditions(['KO'], now=now, p=os.path.join(W, 'nope.csv'))
    check('no table -> not read, every name marked', cond['KO'] == (PC.UNREAD, None) and prob, (cond, prob))
    nocol = os.path.join(W, 'nocol.csv'); open(nocol, 'w').write('ticker,as_of\nKO,2026-12-02\n')
    cond, prob = PC.conditions(['KO'], now=now, p=nocol)
    check('a table with no price_condition column -> not read', cond['KO'][0] == PC.UNREAD and 'price_condition' in prob, prob)
    # ---- grouped()
    cands = [dict(ticker=t, rank=i + 1, size_n=s, price_condition=g, pct_vs_200=0.0) for i, (t, s, g) in enumerate(
        [('A', 0, 'fallen'), ('B', 2, 'steady'), ('C', 1, 'fallen'), ('D', 3, 'mixed'), ('E', 1, 'fallen'), ('F', 1, 'fallen'),
         ('G', 1, 'fallen'), ('H', 0, 'steady'), ('I', 1, 'too new'), ('J', 1, PC.BEHIND)])]
    G = PC.grouped(cands, conn=sqlite3.connect(':memory:'))
    check('grouped: the groups in order', [g['name'] for g in G['groups']] == ['steady', 'mixed', 'fallen', 'too new', PC.BEHIND], G)
    fl = next(g for g in G['groups'] if g['name'] == 'fallen')
    check('grouped: the best three that fit, in rank order', [c['ticker'] for c in fl['rows']] == ['C', 'E', 'F'] and fl['n'] == 5 and fl['n_fit'] == 4, fl)
    check('grouped: counts', dict(G['counts']) == {'steady': 2, 'mixed': 1, 'fallen': 5, 'too new': 1, PC.BEHIND: 1}, G['counts'])
    check('grouped: an old run (no condition) -> None', PC.grouped([dict(c, price_condition=None) for c in cands]) is None)
    check('grouped: a stale run -> ungrouped with a warning', PC.grouped([dict(c, price_condition=PC.STALE) for c in cands])['state'] == 'ungrouped')
    real = [dict(zip(('ticker',), r)) for r in c.execute("SELECT ticker FROM put_candidates WHERE run_id='puts_4ac86f50f527' ORDER BY rank")]
    sb = PC.same_bet(real, conn=c)
    check("same bet on 11-30's list: chips and AI hardware", sb and sb.endswith('of the top 12 are chips and AI hardware'), sb)
    print('   same bet, 11-30:', sb)
    # ---- the table: migration, record, read back
    db = fresh('mig.db'); cc = sqlite3.connect(db)
    check('the live table has no condition columns yet', 'price_condition' not in {r[1] for r in cc.execute('PRAGMA table_info(put_candidates)')})
    cc.row_factory = sqlite3.Row
    try: old = P.latest(cc)
    except Exception as e: old = {'raised': repr(e)}
    check('latest() on an unmigrated table reads the old way', old.get('candidates') and 'price_condition' not in old['candidates'][0], old)
    P.ensure_tables(cc); P.ensure_tables(cc)
    check('ensure_tables adds the two columns, once', [r[1] for r in cc.execute('PRAGMA table_info(put_candidates)')][-2:] == ['price_condition', 'pct_vs_200'])
    cc.close()
    seed(db, lambda t: (('steady' if t in ('BMY', 'XLP', 'XLV', 'PFE') else 'fallen'), 1.5))
    cc = sqlite3.connect(db); cc.row_factory = sqlite3.Row
    run = P.latest(cc)
    check('a recorded run reads back with its conditions', run['id'] == 'puts_s173_test' and all(x.get('price_condition') for x in run['candidates']), run['candidates'][:2])
    # build + record with a fake chain, conditions from the real table
    fake = {'id': 'puts_s173_build', 'run_at': '2026-12-03 09:10:00', 'rule_version': 'x', 'ivr_date': '2026-12-03', 'market_open': 1,
            'n_universe': 1, 'n_checked': 1, 'n_found': 1, 'sleeve_free': 1.0, 'rejects': {}, 'index': [],
            'candidates': [dict(dict.fromkeys(P.CAND_COLS), ticker='KO', rank=1, expiry='2027-01-15', strike=92.5,
                                price_condition='steady', pct_vs_200=11.9)]}
    P.record(cc, fake)
    got = cc.execute("SELECT price_condition, pct_vs_200 FROM put_candidates WHERE run_id='puts_s173_build'").fetchone()
    check('record() writes the condition columns', tuple(got) == ('steady', 11.9), tuple(got))
    cc.close()
    # ---- Terminal: the grouped list on a real run (12-01), the stale run, and --all
    env = dict(os.environ, HOME=HOMEDIR, HELM_DB=db, PYTHONPATH='/tmp/pylib', COLUMNS='240', TMPDIR='/tmp')
    db2 = fresh('cli.db')
    tbl = PC.read_table(FIG)['rows']
    seed(db2, lambda t: ((tbl.get(t) or {}).get('condition') or PC.MISSING, (tbl.get(t) or {}).get('vs200')))
    env['HELM_DB'] = db2
    o = subprocess.run([sys.executable, '-B', 'helm.py', 'puts', '--last'], cwd=NEW_HELM, env=env, capture_output=True, text=True).stdout
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sample_12-01_grouped.txt'), 'w').write(o)
    check('Terminal: the grouped list prints', 'Price condition:' in o and 'Steady' in o and 'Fallen' in o and 'vs 200d' in o, o[-1500:])
    check('Terminal: no "Best that fit" section when grouped', 'Best that fit your limits' not in o, o[-800:])
    o2 = subprocess.run([sys.executable, '-B', 'helm.py', 'puts', '--last', '--all'], cwd=NEW_HELM, env=env, capture_output=True, text=True).stdout
    tick = [r[0] for r in sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute("SELECT ticker FROM put_candidates WHERE run_id=?", (REAL_RUN,))]
    check('Terminal --all: the whole list, ranked, ungrouped', 'Price condition:' not in o2 and all(re.search(r'\b%s\b' % x, o2) for x in tick), o2[-600:])
    db3 = fresh('cli3.db'); seed(db3, lambda t: (PC.STALE, None)); env['HELM_DB'] = db3
    o3 = subprocess.run([sys.executable, '-B', 'helm.py', 'puts', '--last'], cwd=NEW_HELM, env=env, capture_output=True, text=True).stdout
    check('Terminal: a stale run is shown ungrouped, with the warning', 'more than a trading day old' in o3 and 'Price condition:' not in o3 and 'Best that fit your limits' in o3, o3[-900:])

elif PART == 'board':
    def start(helm, pg, port, db):
        log = open(os.path.join(W, 'board_%d.log' % port), 'w')
        e = dict(os.environ, HOME=HOMEDIR, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, TMPDIR='/tmp', PYTHONHASHSEED='0',
                 PYTHONDONTWRITEBYTECODE='1', PORT=str(port), HELM_DB=db, HELM_ADVICE_DIR=os.path.join(W, 'adv'),
                 HELM_BOOK_TRADES=os.path.join(DESKS, 'trades.csv'))
        p = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=pg, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=e)
        for _ in range(60):
            try: urllib.request.urlopen('http://127.0.0.1:%d/reference' % port, timeout=2); return p
            except Exception: time.sleep(0.5)
        p.kill(); raise SystemExit('board %d did not start: %s' % (port, open(os.path.join(W, 'board_%d.log' % port)).read()[-1200:]))
    def get(port, path):
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), timeout=120) as r: return r.status, r.read().decode()
        except urllib.error.HTTPError as e: return e.code, e.read().decode()
    def norm(s): return re.sub(r'\n\s*\n+', '\n', re.sub(r'\?v=\d+', '?v=N', s))
    sys.path.insert(0, NEW_HELM)
    from helm import pricecond as PC
    tbl = PC.read_table(FIG)['rows']
    po, pn = start(OLD_HELM, OLD_PG, 8801, fresh('o.db')), start(NEW_HELM, NEW_PG, 8802, fresh('n.db'))
    try:
        so, a = get(8801, '/today'); sn, b = get(8802, '/today')
        check('unmigrated database: Today renders on both', so == 200 and sn == 200, (so, sn))
        check('unmigrated database: the new Today is the old Today', norm(a) == norm(b),
              ''.join(__import__('difflib').unified_diff(norm(a).splitlines(1), norm(b).splitlines(1), n=1))[:1200])
        so, a = get(8801, '/reference'); sn, b = get(8802, '/reference')
        check('Reference: the new entry, and nothing else changed', 'id="price-condition"' in b and
              norm(re.sub(r'<dt id="price-condition">.*?</dd>\n', '', b, flags=re.S)) == norm(a), 'differs')
    finally:
        po.terminate(); pn.terminate(); po.wait(); pn.wait()
    dbg = fresh('g.db'); seed(dbg, lambda t: ((tbl.get(t) or {}).get('condition') or PC.MISSING, (tbl.get(t) or {}).get('vs200')))
    dbs = fresh('s.db'); seed(dbs, lambda t: (PC.STALE, None))
    pg_, ps = start(NEW_HELM, NEW_PG, 8803, dbg), start(NEW_HELM, NEW_PG, 8804, dbs)
    try:
        s, t = get(8803, '/today')
        open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sample_today_grouped.html'), 'w').write(t)
        sec = t.split('<h3>New puts')[1].split('<h3>New PMCCs')[0]
        check('grouped Today: the price-condition line', 'Price condition' in sec and 'steady' in sec and 'fallen' in sec, sec[:800])
        check('grouped Today: a vs 200-day column', '<th>vs 200-day</th>' in sec and re.search(r'<td>[+-]\d+%</td>', sec), sec[:1500])
        check('grouped Today: group rows', re.search(r'class="sub"><td colspan="16">Steady · \d+ on the list · \d+ fit', sec) and 'Fallen ·' in sec, sec[:1500])
        check('grouped Today: no "Best that fit" row', 'Best that fit' not in sec)
        s, t = get(8804, '/today'); sec = t.split('<h3>New puts')[1].split('<h3>New PMCCs')[0]
        check('stale run on Today: the amber warning and the old layout', 'class="amber">the Book' in sec and 'more than a trading day old' in sec
              and 'vs 200-day' not in sec and 'Price condition' not in sec, sec[:900])
    finally:
        pg_.terminate(); ps.terminate(); pg_.wait(); ps.wait()
print('\n%d checks, %d failed' % (N[0], len(FAILS))); sys.exit(1 if FAILS else 0)
