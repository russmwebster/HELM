"""s168 (2026-11-28) read-only: HELM's real closed puts on the 22 names the Book found under
Altman Z 1.81 (TradingView export 11-28), against every other name.
Usage: python3 health_names_record.py DB   (DB = a VACUUM INTO copy; opened read-only)"""
import sqlite3, sys, statistics as st
LOW = {'SCHW':0.59,'DUK':0.69,'APLD':0.74,'T':0.83,'O':0.84,'NEE':0.95,'SO':0.96,'AMT':1.06,'GM':1.17,
       'AXP':1.20,'VZ':1.22,'CMCSA':1.31,'BA':1.33,'IP':1.33,'CLF':1.36,'DAL':1.52,'TMUS':1.58,'VST':1.61,
       'DOW':1.64,'ORCL':1.68,'BLK':1.73,'MOS':1.73}
FAIR = {'BA','CLF','APLD','DAL','DOW','IP','MOS','ORCL'}   # not a borrow-by-design kind of business: the score is shown
ARGUABLE = {'GM','VST'}
NEG_EQ = {'ABBV','BKNG','LOW','MCD','MO','PM','SBUX'}
NO_SCORE_BANKS = {'BAC','BK','C','COF','GS','JPM','MS','PNC','USB','WFC','UNH'}
NO_SCORE_LAG = {'AMAT','DE','DELL','MDT','NVDA','ROST','WMT','FDX','FRVO'}
UNDER_10B = {'AA','ALB','APLD','CLF','CTVA','FRVO','MOD','MOS','VAL'}
assert len(LOW)==22
d = sqlite3.connect('file:%s?mode=ro' % sys.argv[1], uri=True)
rows = d.execute("""select p.id,p.ticker,date(p.opened_at),date(p.closed_at),p.realized_pnl,p.exit_reason,
   (select sum(l.strike*l.contracts*l.multiplier) from legs l where l.position_id=p.id and l.option_type='PUT' and l.direction='SHORT') coll,
   p.tags from positions p where p.book='REAL' and p.strategy='CSP' and p.status='CLOSED' order by p.closed_at""").fetchall()
print('real closed puts:', len(rows), ' null pnl:', sum(1 for r in rows if r[4] is None), ' null collateral:', sum(1 for r in rows if not r[6]))
def summ(label, rs):
    p = [r[4] or 0 for r in rs]
    if not p: print(f'{label:34s} none'); return
    wins = sum(1 for x in p if x > 0); coll = sum(r[6] or 0 for r in rs)
    worst = min(p); top = max(p)
    print(f'{label:34s} n={len(p):3d} names={len(set(r[1] for r in rs)):2d} sum={sum(p):9.0f} median={st.median(p):7.0f} '
          f'wins={wins}/{len(p)} ({100*wins/len(p):.0f}%) worst={worst:8.0f} sum-less-best={sum(p)-top:9.0f} sum-less-worst={sum(p)-worst:9.0f} '
          f'on collateral={100*sum(p)/coll if coll else float("nan"):.2f}%')
low = [r for r in rows if r[1] in LOW]; rest = [r for r in rows if r[1] not in LOW]
summ('ALL', rows); summ('22 under 1.81', low); summ('everything else', rest)
summ('  score applies (industrial)', [r for r in low if r[1] in FAIR])
summ('  arguable (GM, VST)', [r for r in low if r[1] in ARGUABLE])
summ('  borrow-by-design', [r for r in low if r[1] not in FAIR|ARGUABLE])
summ('negative equity (7)', [r for r in rows if r[1] in NEG_EQ])
summ('banks + UNH (no score)', [r for r in rows if r[1] in NO_SCORE_BANKS])
summ('no score, fresh report', [r for r in rows if r[1] in NO_SCORE_LAG])
summ('under $10B', [r for r in rows if r[1] in UNDER_10B])
summ('22: sold before 2026-08-17', [r for r in low if r[2] < '2026-08-17']); summ('22: sold 08-17 on', [r for r in low if r[2] >= '2026-08-17'])
summ('rest: sold before 2026-08-17', [r for r in rest if r[2] < '2026-08-17']); summ('rest: sold 08-17 on', [r for r in rest if r[2] >= '2026-08-17'])
print('\nthe puts on the 22:')
for r in low: print(f'  {r[1]:5s} z={LOW[r[1]]:.2f} {r[2]} -> {r[3]} pnl={r[4]:8.0f} coll={r[6] or 0:8.0f} {r[5]} {r[7] or ""}')
print('\nby ticker, all real closed puts:')
by = {}
for r in rows: by.setdefault(r[1], []).append(r[4] or 0)
for t,p in sorted(by.items(), key=lambda kv: sum(kv[1])): print(f'  {t:6s} n={len(p)} sum={sum(p):8.0f}', '<-- under 1.81' if t in LOW else ('neg equity' if t in NEG_EQ else ('no score' if t in NO_SCORE_BANKS|NO_SCORE_LAG else '')), '(<$10B)' if t in UNDER_10B else '')
big=['RKLB','IONQ','IREN','OKLO','SMR','DELL','XLE','HON','INTC']
print('\nlargest losers, on the active watchlist today:', {t:bool(d.execute('select 1 from watchlist where ticker=? and active=1',(t,)).fetchone()) for t in big})
print('\nwatchlist: active names', d.execute('select count(*) from watchlist where active=1').fetchone()[0],
      ' of the 22 on it:', sorted(r[0] for r in d.execute('select ticker from watchlist where active=1') if r[0] in LOW))
