#!/usr/bin/env python3
"""s174 harness: the put and spread list redesign, first build (helm/putscreen.py and its readers).
verify_s174.py engine|board NEW_HELM NEW_PG OLD_HELM OLD_PG FOR_DESKS LIVE_DB      (python3 -B; exit 0 = all pass)
The live database is read only, copied fresh with VACUUM INTO; no IBKR (chains come from the contracts HELM recorded
in the last week of lists); boards start the way production starts them."""
import os, re, sys, json, time, shutil, sqlite3, subprocess, tempfile, urllib.request, hashlib, difflib
PART = sys.argv[1]
NEW_HELM, NEW_PG, OLD_HELM, OLD_PG, DESKS, LIVE = [os.path.abspath(a) for a in sys.argv[2:8]]
os.environ['TMPDIR'] = '/tmp'; tempfile.tempdir = '/tmp'
W = tempfile.mkdtemp(prefix='s174v', dir='/tmp'); import atexit; atexit.register(shutil.rmtree, W, True)
HOMEDIR = os.path.join(W, 'home'); os.makedirs(HOMEDIR); open(os.path.join(HOMEDIR, '.helm_profile'), 'w').write('fidelity_9e60c8')
FIG = os.path.join(DESKS, 'prices', 'figures.csv'); LIM = os.path.join(DESKS, 'account-limits.json')
os.environ.update(HELM_ROOT=NEW_HELM, HELM_CRASH_FIGURES=FIG, HELM_ACCOUNT_LIMITS=LIM, HELM_FOR_DESKS=DESKS, COLUMNS='260')
os.environ.pop('HELM_PUTS_V2', None)
HERE = os.path.dirname(os.path.abspath(__file__))
print('part', PART, '| new', NEW_HELM, NEW_PG, '| old', OLD_HELM, OLD_PG)
FAILS = []; N = [0]


def check(name, ok, detail=''):
    N[0] += 1
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '   ' + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def fresh(name):
    p = os.path.join(W, name)
    k = 1
    while os.path.exists(p):
        p = os.path.join(W, '%d_%s' % (k, name)); k += 1
    sqlite3.connect('file:%s?mode=ro' % LIVE, uri=True).execute('VACUUM INTO ?', (p,))
    return p


from datetime import date
TODAY = date(2026, 12, 4)

FETCH_SRC = r'''
import sqlite3
from datetime import date, timedelta
def make_fetch(db, today, oi=None, borrow=None):
    c = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    rec = {}
    for r in c.execute("""SELECT c.ticker, c.expiry, c.strike, c.spot, c.bid, c.ask, c.mid, c.spread_pct, c.delta, c.iv
                          FROM put_candidates c JOIN put_runs r ON r.id=c.run_id WHERE r.run_at>=? AND r.run_at<?
                          ORDER BY r.run_at DESC, c.ticker""", ((today - timedelta(days=7)).isoformat(), today.isoformat())):
        rec.setdefault(r[0], tuple(r))
    c.close()
    def fetch(t):
        r = rec.get(t)
        if not r:
            return [], None, "no contract on record"
        _, exp, k, spot, bid, ask, mid, sp, d, iv = r
        o = (oi or {}).get(t)
        return [{"source": "ibkr", "expiration": exp, "dte": (date.fromisoformat(exp) - today).days, "strike": k,
                 "bid": bid, "ask": ask, "mid": mid, "spread_pct": sp, "delta": d, "iv": iv,
                 "oi": o or 0, "oi_read": o is not None, "shortable_shares": (borrow or {}).get(t)}], spot, None
    return fetch
'''
FX = os.path.join(W, 'fx'); os.makedirs(FX); open(os.path.join(FX, 's174fetch.py'), 'w').write(FETCH_SRC)


def desks_copy(name, ratio=None, drop=()):
    d = os.path.join(W, name)
    shutil.copytree(DESKS, d, ignore=shutil.ignore_patterns('daily', 'trades.csv'))
    if ratio is not None:
        p = os.path.join(d, 'market-read', 'numbers.json'); n = json.load(open(p))
        n['reading']['vix_vs_3m'] = ratio; json.dump(n, open(p, 'w'))
    for x in drop:
        os.remove(os.path.join(d, x))
    return d


def build_in(helm, db, env_extra=None, oi=None, record=False, borrow=None):
    """Run puttool.build in a child (the tree's own code); return the run as JSON."""
    code = ('import sys, json, sqlite3; sys.path[:0]=[%r, %r]\n' % (helm, FX) +
            'from datetime import date\nfrom helm import puttool as P\nfrom s174fetch import make_fetch\n'
            'c=sqlite3.connect(%r); c.row_factory=sqlite3.Row\n' % db +
            'r=P.build(c, date(2026,12,4), fetch=make_fetch(%r, date(2026,12,4), %r, %r))\n' % (db, oi, borrow) +
            ('P.record(c, r)\n' if record else '') +
            'print("JSON" + json.dumps(r, default=str))\n')
    e = dict(os.environ, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, HELM_DB=db, HOME=HOMEDIR, **(env_extra or {}))
    out = subprocess.run([sys.executable, '-B', '-c', code], cwd=helm, capture_output=True, text=True, env=e)
    line = [l for l in out.stdout.splitlines() if l.startswith('JSON')]
    if not line:
        raise SystemExit('build failed in %s:\n%s' % (helm, (out.stdout + out.stderr)[-2000:]))
    return json.loads(line[-1][4:])


def tables_hash(db, skip=('put_runs', 'put_candidates', 'put_index', 'spread_runs', 'spread_candidates', 'spread_index')):
    c = sqlite3.connect('file:%s?mode=ro' % db, uri=True); out = {}
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        if t in skip or t.startswith('sqlite_'):
            continue
        h = hashlib.sha256()
        for r in c.execute('SELECT * FROM "%s" ORDER BY 1' % t):
            h.update(repr(r).encode())
        out[t] = h.hexdigest()[:16]
    c.close()
    return out


def diff(a, b, n=1500):
    return ''.join(difflib.unified_diff(a.splitlines(1), b.splitlines(1), n=0))[:n]


if PART == 'engine':
    # ---- self-tests
    for mod in ('helm.putscreen', 'helm.puttool', 'helm.spreadtool', 'helm.todayview', 'helm.boardview'):
        r = subprocess.run([sys.executable, '-B', '-m', mod], cwd=NEW_HELM, capture_output=True, text=True,
                           env=dict(os.environ, PYTHONPATH='/tmp/pylib:' + NEW_HELM, HELM_DB=fresh('st.db'),
                                    HELM_ACCOUNT_LIMITS='off' if mod.endswith('puttool') else LIM))
        txt = r.stdout + r.stderr
        check('self-test %s passes' % mod, r.returncode == 0 and 'FAIL' not in txt, txt[-500:])
    sys.path.insert(0, NEW_HELM)
    from helm import putscreen as PS
    # ---- the v2 path is the code installed today, item by item
    db = fresh('v2.db')
    old = build_in(OLD_HELM, db)
    new2 = build_in(NEW_HELM, db, {'HELM_PUTS_V2': '1'})
    key = lambda r: [(c['ticker'], c['rank'], c['strike'], c['size_n'], c['size_binding']) for c in r['candidates']]
    check('HELM_PUTS_V2=1: the same list, ranks and sizes as the code installed today', key(old) == key(new2), (key(old)[:5], key(new2)[:5]))
    check('HELM_PUTS_V2=1: the same reasons left off', old['rejects'] == new2['rejects'],
          {k: (old['rejects'].get(k), new2['rejects'].get(k)) for k in set(old['rejects']) | set(new2['rejects'])
           if old['rejects'].get(k) != new2['rejects'].get(k)})
    check('HELM_PUTS_V2=1: the same index-fund line',
          [(x['ticker'], x.get('strike'), x.get('note')) for x in old['index']] ==
          [(x['ticker'], x.get('strike'), x.get('note')) for x in new2['index']])
    # ---- v3 on today's real Book files
    db = fresh('v3.db'); h0 = tables_hash(db)
    r = build_in(NEW_HELM, db, record=True)
    check('v3: the run says which rules it used', r['rule_version'].startswith('puts-v3') and r['screen_version'] == 'v3', r['rule_version'])
    n_names = len(sqlite3.connect(db).execute(
        "SELECT ticker FROM watchlist WHERE COALESCE(active,0)=1 UNION SELECT ticker FROM approved_funds").fetchall())
    check('v3: every watchlist name and fund is looked at (no grade floor)', r['n_universe'] == n_names, (r['n_universe'], n_names))
    check('v3: no name is left off for its grade', not any('grade' in w for w in r['rejects'].values()))
    W2 = PS.read_watchlist(today=TODAY)['rows']
    small = [t for t, x in W2.items() if x['type'] == 'stock' and float(x['market_cap_bn'] or 0) < 10 and t in r['rejects']]
    check('v3: a stock under $10 billion is left off for its size (unless an earlier gate took it)',
          small and all('company size' in r['rejects'][t] or 'IV ' in r['rejects'][t] for t in small)
          and any('company size' in r['rejects'][t] for t in small), {t: r['rejects'][t] for t in small})
    sc = [c['score'] for c in r['candidates']]
    check('v3: ranked by premium per dollar of crash budget', sc == sorted(sc, reverse=True) and all(s is not None for s in sc), sc[:8])
    check('v3: score = yearly return / crash share', all(abs(c['score'] - c['ann_return'] / c['crash_share']) < 1e-9 for c in r['candidates']))
    L = PS.read_light()
    check('v3: the light is read and recorded', r['light'] and r['light'].split()[0] == L['colour'], (r['light'], L))
    check('v3: every size is the size before the light, cut by it',
          all(c['size_n'] == PS.light_size(c['size_before_light'], L['factor']) for c in r['candidates']),
          [(c['ticker'], c['size_before_light'], c['size_n']) for c in r['candidates']][:6])
    lower = [c for c in r['candidates'] if c['size_before_light'] and c['size_n'] < c['size_before_light']]
    check('v3: a cut size names the light', all(c['size_binding'] == 'market_light' and 'market light' in c['size_note'] for c in lower), lower[:2])
    print('     (names on the v3 list the grade floor kept off: %s)' % [c['ticker'] for c in r['candidates'] if c['grade'] not in ('A', 'B', 'C', 'FUND')])
    check('v3: every row carries its shown measures', all(c.get('iv_pct') is not None and c.get('crash_share') for c in r['candidates']))
    check('v3: no table but the put tables changed', tables_hash(db) == h0)
    c = sqlite3.connect(db)
    rr = c.execute("SELECT screen_version, light, rule_version FROM put_runs WHERE id=?", (r['id'],)).fetchone()
    check('v3: put_runs records the screen and the light', rr[0] == 'v3' and rr[1] == r['light'] and rr[2].startswith('puts-v3'), rr)
    got = c.execute("SELECT ticker, score FROM put_candidates WHERE run_id=? ORDER BY rank", (r['id'],)).fetchall()
    check('v3: put_candidates records the new measures',
          [(g[0], round(g[1], 9)) for g in got] == [(x['ticker'], round(x['score'], 9)) for x in r['candidates']], got[:3])
    from helm import puttool as P
    c.row_factory = sqlite3.Row
    back = P.latest(c)
    check('v3: latest() reads the run back with its light and measures',
          back['id'] == r['id'] and back['light'] == r['light'] and back['candidates'][0]['score'] == r['candidates'][0]['score'])
    c.close()
    # ---- the light: three colours and an unreadable read
    for ratio, col, f in ((0.85, 'normal', 1.0), (0.95, 'amber', .75), (1.05, 'red', .5)):
        d = desks_copy('d%s' % col, ratio=ratio)
        rx = build_in(NEW_HELM, fresh('l%s.db' % col), {'HELM_FOR_DESKS': d})
        check('light %s at %.2f: sizes x%g' % (col, ratio, f), rx['light'].startswith(col) and
              all(x['size_n'] == PS.light_size(x['size_before_light'], f) for x in rx['candidates']) and
              (f == 1.0 or any(x['size_n'] < x['size_before_light'] for x in rx['candidates'])),
              (rx['light'], [(x['size_before_light'], x['size_n']) for x in rx['candidates']][:6]))
    d = desks_copy('dnolight', drop=('market-read/numbers.json',)); dbx = fresh('nl.db')
    build_in(NEW_HELM, dbx, {'HELM_FOR_DESKS': desks_copy('dred_kept', ratio=1.2)}, record=True)
    rx = build_in(NEW_HELM, dbx, {'HELM_FOR_DESKS': d})
    check('light unreadable: the last recorded colour is kept, and said',
          rx['light'].startswith('red') and 'last colour kept' in (rx['light_problem'] or ''), (rx['light'], rx['light_problem']))
    rx = build_in(NEW_HELM, fresh('nl2.db'), {'HELM_FOR_DESKS': d})
    check('light unreadable and none recorded: normal, and said',
          rx['light'].startswith('normal') and 'no light applied' in (rx['light_problem'] or ''), (rx['light'], rx['light_problem']))
    # ---- the Book's watchlist unreadable or stale -> the old screen, said
    d = desks_copy('dnowl', drop=('watchlist/watchlist.csv',))
    rx = build_in(NEW_HELM, fresh('nw.db'), {'HELM_FOR_DESKS': d})
    check('watchlist unreadable: the old screen ran, and the run says so',
          rx['screen_version'] == 'v2' and rx['rule_version'].startswith('puts-v2') and 'old screen ran' in (rx['screen_problem'] or '')
          and any('grade' in w for w in rx['rejects'].values()), rx.get('screen_problem'))
    d = desks_copy('dstale'); p = os.path.join(d, 'watchlist', 'watchlist.csv')
    src_wl = open(os.path.join(DESKS, 'watchlist', 'watchlist.csv')).read()
    asof = max(re.findall(r'(\d{4}-\d\d-\d\d)\s*$', src_wl, re.M) or ['2026-12-04'])
    open(p, 'w').write(src_wl.replace(asof, '2026-11-01'))
    rx = build_in(NEW_HELM, fresh('sw.db'), {'HELM_FOR_DESKS': d})
    check('company figures a month old: the new screen still runs, with the refresh reminder',
          rx['screen_version'] == 'v3' and rx['screen_problem'] == 'company figures from 2026-11-01 -- due a refresh'
          and key(rx) == key(build_in(NEW_HELM, fresh('sw2.db'))), rx.get('screen_problem'))
    dbn = fresh('swn.db')
    rn = build_in(NEW_HELM, dbn)
    check('fresh company figures: no reminder', rn['screen_problem'] is None, rn['screen_problem'])
    # ---- daily trading comes from the nightly price table
    d = desks_copy('ddv'); p = os.path.join(d, 'prices', 'figures.csv')
    rows = list(__import__('csv').DictReader(open(p))); cols = list(rows[0])
    for x in rows:
        if x['ticker'] == r['candidates'][0]['ticker']:
            x['avg_dollar_volume_20d_mn'] = '49'
    w = __import__('csv').DictWriter(open(p, 'w', newline=''), fieldnames=cols); w.writeheader(); w.writerows(rows)
    rx = build_in(NEW_HELM, fresh('dv.db'), {'HELM_FOR_DESKS': d, 'HELM_CRASH_FIGURES': p})
    check('trading under $50 million a day in the nightly price table: left off with the reason',
          'trades $49 million a day, under $50 million' == rx['rejects'].get(r['candidates'][0]['ticker']), rx['rejects'].get(r['candidates'][0]['ticker']))
    # ---- open interest, when the reader returns it
    top, sec = r['candidates'][0]['ticker'], r['candidates'][1]['ticker']
    rx = build_in(NEW_HELM, fresh('oi.db'), oi={top: 499, sec: 500})
    check('open interest 499 at the only passing strike: left off with the reason',
          rx['rejects'].get(top) == 'open interest under 500 at every strike that passes', rx['rejects'].get(top))
    check('open interest 500: kept, and recorded', any(x['ticker'] == sec and x['oi'] == 500 for x in rx['candidates']))
    check('open interest not read: no rule, recorded as none', all(x['oi'] is None for x in rx['candidates'] if x['ticker'] != sec))
    rx = build_in(NEW_HELM, fresh('bw.db'), borrow={top: 999, sec: 1000})
    check('hard to borrow: 999 shares available -> left off with the reason',
          rx['rejects'].get(top) == 'hard to borrow (999 shares available, under 1,000)', rx['rejects'].get(top))
    check('1,000 shares available: kept, and recorded', any(x['ticker'] == sec and x['shortable_shares'] == 1000 for x in rx['candidates']))
    check('borrow not read: no rule, recorded as none', all(x['shortable_shares'] is None for x in rx['candidates'] if x['ticker'] != sec))
    src = open(os.path.join(NEW_HELM, 'helm', 'cli', 'open_cmd.py')).read()
    check('chain reader: shares to borrow asked for only when the lists ask (borrow=True), once a name',
          'borrow=False):' in src and src.count('reqMktData(_bs, "236"') == 1
          and 'report_errors=True, borrow=v3())' in open(os.path.join(NEW_HELM, 'helm', 'puttool.py')).read()
          and 'report_errors=True, borrow=P.v3())' in open(os.path.join(NEW_HELM, 'helm', 'spreadtool.py')).read())
    check('chain reader: putOpenInterest for puts, callOpenInterest for calls, and says when read',
          '"putOpenInterest" if opt_type == "PUT" else "callOpenInterest"' in src and '"oi_read": oi_read' in src)
    # ---- Terminal
    env = dict(os.environ, HOME=HOMEDIR, PYTHONPATH='/tmp/pylib', TMPDIR='/tmp')
    o = subprocess.run([sys.executable, '-B', 'helm.py', 'puts', '--last'], cwd=NEW_HELM,
                       env=dict(env, HELM_DB=db, HELM_ROOT=NEW_HELM), capture_output=True, text=True).stdout
    open(os.path.join(HERE, 'sample_puts_v3.txt'), 'w').write(o)
    check('Terminal v3: no refresh reminder when the figures are fresh', 'due a refresh' not in o, o[:600])
    check('Terminal v3: the light line, the new columns, grouped', 'Market light: ' in o and 'Per crash $' in o and 'Fell that far' in o
          and 'Price condition:' in o and 'premium per dollar of crash budget' in o, o[-1500:])
    dbo = fresh('cliold.db')
    oo = subprocess.run([sys.executable, '-B', 'helm.py', 'puts', '--last'], cwd=OLD_HELM,
                        env=dict(env, HELM_DB=dbo, HELM_ROOT=OLD_HELM), capture_output=True, text=True).stdout
    on = subprocess.run([sys.executable, '-B', 'helm.py', 'puts', '--last'], cwd=NEW_HELM,
                        env=dict(env, HELM_DB=dbo, HELM_ROOT=NEW_HELM), capture_output=True, text=True).stdout
    strip = lambda s: re.sub(r'IV (ranks|readings) of', 'IV of', s)
    check('Terminal: an old run reads as before (only the header word changes)', strip(oo) == strip(on) and len(on) > 200, diff(oo, on))
    so = subprocess.run([sys.executable, '-B', 'helm.py', 'spreads', '--last'], cwd=OLD_HELM,
                        env=dict(env, HELM_DB=dbo, HELM_ROOT=OLD_HELM), capture_output=True, text=True)
    sn = subprocess.run([sys.executable, '-B', 'helm.py', 'spreads', '--last'], cwd=NEW_HELM,
                        env=dict(env, HELM_DB=dbo, HELM_ROOT=NEW_HELM), capture_output=True, text=True)
    check('Terminal: an old spread run reads as before', so.stdout == sn.stdout and sn.returncode == 0 and len(sn.stdout) > 100,
          (sn.stderr[-400:], diff(so.stdout, sn.stdout)))
    # ---- spreads: grouping recorded and shown, on a copy
    from helm import spreadtool as SP, pricecond as PC
    dbsp = fresh('sp.db'); cs = sqlite3.connect(dbsp); cs.row_factory = sqlite3.Row
    SP.ensure_tables(cs)
    have = {x[1] for x in cs.execute("PRAGMA table_info(spread_candidates)")}
    check('spreads: the condition columns are added to the table', {'price_condition', 'pct_vs_200'} <= have)
    rid = cs.execute("SELECT id FROM spread_runs ORDER BY run_at DESC LIMIT 1").fetchone()
    check('spreads: a recorded spread run exists to group', rid is not None)
    if rid:
        rid = rid[0]
        tbl = PC.read_table(FIG)['rows']
        for (t,) in cs.execute("SELECT ticker FROM spread_candidates WHERE run_id=?", (rid,)).fetchall():
            x = tbl.get(t) or {}
            cs.execute("UPDATE spread_candidates SET price_condition=?, pct_vs_200=? WHERE run_id=? AND ticker=?",
                       (x.get('condition') or PC.MISSING, x.get('vs200'), rid, t))
        cs.commit()
        back = SP.latest(cs)
        check('spreads: latest() reads the condition', all(c.get('price_condition') for c in back['candidates']))
        o = subprocess.run([sys.executable, '-B', 'helm.py', 'spreads', '--last'], cwd=NEW_HELM,
                           env=dict(env, HELM_DB=dbsp, HELM_ROOT=NEW_HELM), capture_output=True, text=True).stdout
        open(os.path.join(HERE, 'sample_spreads_grouped.txt'), 'w').write(o)
        check('Terminal: the spread list grouped by price condition', 'Price condition:' in o, o[-1200:])
    cs.close()

elif PART == 'board':
    def start(helm, pg, port, db):
        log = open(os.path.join(W, 'board_%d.log' % port), 'w')
        e = dict(os.environ, HOME=HOMEDIR, PYTHONPATH='/tmp/pylib', HELM_ROOT=helm, TMPDIR='/tmp', PYTHONHASHSEED='0',
                 PYTHONDONTWRITEBYTECODE='1', PORT=str(port), HELM_DB=db, HELM_ADVICE_DIR=os.path.join(W, 'adv'),
                 HELM_BOOK_TRADES=os.path.join(DESKS, 'trades.csv'))
        p = subprocess.Popen([sys.executable, '-B', 'app.py'], cwd=pg, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=e)
        for _ in range(60):
            try:
                urllib.request.urlopen('http://127.0.0.1:%d/reference' % port, timeout=2)
                return p
            except Exception:
                time.sleep(0.5)
        p.kill()
        raise SystemExit('board %d did not start: %s' % (port, open(os.path.join(W, 'board_%d.log' % port)).read()[-1200:]))

    def get(port, path):
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d%s' % (port, path), timeout=120) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def norm(s):
        return re.sub(r'\n\s*\n+', '\n', re.sub(r'\?v=\d+', '?v=N', s))

    po, pn = start(OLD_HELM, OLD_PG, 8811, fresh('o.db')), start(NEW_HELM, NEW_PG, 8812, fresh('n.db'))
    try:
        so, a = get(8811, '/today'); sn, b = get(8812, '/today')
        check('a database with only old runs: Today renders on both', so == 200 and sn == 200, (so, sn))
        check('a database with only old runs: the new Today is the old Today', norm(a) == norm(b), diff(norm(a), norm(b)))
        so, a = get(8811, '/reference'); sn, b = get(8812, '/reference')
        cut = lambda s: norm(re.sub(r'<dt id="(put-list|per-crash|fell|health|market-light|offered)">.*?</dd>\n?', '', s, flags=re.S))
        check('Reference: the new and changed entries, nothing else changed',
              sn == 200 and all('id="%s"' % i in b for i in ('per-crash', 'fell', 'health', 'market-light')) and cut(a) == cut(b),
              diff(cut(a), cut(b)))
        m = re.search(r'<dt id="put-list">.*?</dd>', b, re.S)
        check('Reference: the numbers come from the engine', m and '$10 billion' in m.group(0) and 'IV percentile 40 or more' in m.group(0)
              and '1/5 share' in m.group(0) and '1,000 or more shares' in m.group(0) and '×0.75' in b, m.group(0)[:900] if m else b[:300])
    finally:
        po.terminate(); pn.terminate(); po.wait(); pn.wait()
    dbv = fresh('v.db')
    code = ('import sys,sqlite3; sys.path[:0]=[%r]\nfrom datetime import date\nfrom helm import puttool as P\n' % NEW_HELM +
            'c=sqlite3.connect(%r); c.row_factory=sqlite3.Row\nrec={}\n' % dbv +
            'for r in c.execute("SELECT c.ticker,c.expiry,c.strike,c.spot,c.bid,c.ask,c.mid,c.spread_pct,c.delta,c.iv FROM put_candidates c '
            'JOIN put_runs r ON r.id=c.run_id WHERE r.run_at>=\'2026-11-27\' ORDER BY r.run_at DESC"): rec.setdefault(r[0], tuple(r))\n'
            'def f(t):\n  r=rec.get(t)\n  if not r: return [],None,"no contract on record"\n'
            '  return [dict(source="ibkr",expiration=r[1],dte=(date.fromisoformat(r[1])-date(2026,12,4)).days,strike=r[2],bid=r[4],'
            'ask=r[5],mid=r[6],spread_pct=r[7],delta=r[8],iv=r[9],oi=0,oi_read=False)],r[3],None\n'
            'run=P.build(c,date(2026,12,4),fetch=f); P.record(c,run); print("OK", run["n_found"])\n')
    o = subprocess.run([sys.executable, '-B', '-c', code], cwd=NEW_HELM, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH='/tmp/pylib', HELM_DB=dbv, HOME=HOMEDIR))
    check('a v3 run recorded on a copy', o.stdout.startswith('OK'), (o.stdout + o.stderr)[-800:])
    pv = start(NEW_HELM, NEW_PG, 8813, dbv)
    try:
        s, t = get(8813, '/today')
        open(os.path.join(HERE, 'sample_today_v3.html'), 'w').write(t)
        sec = t.split('<h3>New puts')[1].split('<h3>New PMCCs')[0]
        check('Today v3: the market light line, amber',
              re.search(r'class="amber">Market light <a class="q" href="/reference#market-light"[^>]*>\?</a> amber · 0\.909 · new put size ×0\.75', sec), sec[:900])
        check('Today v3: the three new columns with their "?"',
              all(x in sec for x in ('Per crash $ <a class="q" href="/reference#per-crash"', 'Fell that far <a class="q" href="/reference#fell"',
                                     'Health <a class="q" href="/reference#health"')), sec[:1500])
        th_row = re.search(r'<tr><th>#</th>.*?</tr>', sec, re.S)
        n_th = len(re.findall(r'<th', th_row.group(0))) if th_row else -1
        rows = re.findall(r'<tr><td>[^<]*</td><td class="tk">.*?</tr>', sec, re.S)
        check('Today v3: every put row has as many cells as the header', rows and all(len(re.findall(r'<td', r)) == n_th for r in rows),
              (n_th, [len(re.findall(r'<td', r)) for r in rows][:6]))
        sub = re.findall(r'class="sub"><td colspan="(\d+)"', sec)
        check('Today v3: the group rows span the whole table', sub and all(int(x) == n_th for x in sub), (sub, n_th))
        check('Today v3: a score shown on every row', rows and all(re.search(r'<td>\d+\.\d\d</td><td title=', r) for r in rows), rows[:1])
        check('Today v3: no refresh reminder when the company figures are fresh', 'due a refresh' not in sec)
    finally:
        pv.terminate(); pv.wait()
    d = desks_copy('dstale_b'); p = os.path.join(d, 'watchlist', 'watchlist.csv')
    src_wl = open(os.path.join(DESKS, 'watchlist', 'watchlist.csv')).read()
    asof = max(re.findall(r'(\d{4}-\d\d-\d\d)\s*$', src_wl, re.M) or ['2026-12-04'])
    open(p, 'w').write(src_wl.replace(asof, '2026-11-01'))
    os.environ['HELM_FOR_DESKS'] = d
    pv = start(NEW_HELM, NEW_PG, 8814, dbv)
    try:
        s, t = get(8814, '/today')
        sec = t.split('<h3>New puts')[1].split('<h3>New PMCCs')[0]
        check('Today v3: old company figures -> the amber refresh reminder, the list still shown',
              '<div class="amber">Company figures from 2026-11-01 -- due a refresh</div>' in sec and 'Per crash $' in sec, sec[:700])
    finally:
        pv.terminate(); pv.wait(); os.environ['HELM_FOR_DESKS'] = DESKS
print('\n%d checks, %d failed' % (N[0], len(FAILS)))
sys.exit(1 if FAILS else 0)
