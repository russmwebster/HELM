"""s167: do the six put-screening measures traders use sort HELM's REAL closed puts into better and worse?
Read-only. Usage: python3 csp_measures.py DB PXDIR"""
import sqlite3, sys, csv, os, math, statistics as st
from datetime import date, datetime
DB, PX = sys.argv[1], sys.argv[2]
c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
lcols = [r[1] for r in c.execute("pragma table_info(legs)")]
expc = "expiration" if "expiration" in lcols else "expiry"
q = f"""select p.id,p.ticker,p.opened_at,p.realized_pnl pnl,p.net_premium prem, l.strike, l.contracts, l.{expc} exp,
 e.iv_current iv, e.iv_rank ivr, e.iv_percentile ivp, e.hv_30d hv, e.open_interest oi, e.bid_ask_spread_pct spr,
 e.days_to_earnings dte_e, e.spot_price spot, e.delta
 from positions p join legs l on l.position_id=p.id and l.leg_role='SHORT_PUT'
 left join entry_snapshots e on e.position_id=p.id
 where p.strategy='CSP' and p.book='REAL' and p.status='CLOSED' and p.realized_pnl is not null"""
rows = [dict(r) for r in c.execute(q)]
_px = {}
def px(t):
    if t not in _px:
        f = os.path.join(PX, t + ".csv"); d = []
        if os.path.exists(f):
            for r in csv.DictReader(open(f)):
                try: d.append((r["Date"][:10], float(r["Close"])))
                except Exception: pass
        _px[t] = d
    return _px[t]
def hist(t, d0, n):
    s = [p for dd, p in px(t) if dd < d0]
    return s[-n:] if len(s) >= n else None
def rv(t, d0, n=20):
    s = hist(t, d0, n + 1)
    if not s: return None
    r = [math.log(s[i + 1] / s[i]) for i in range(len(s) - 1)]
    return st.pstdev(r) * math.sqrt(252) * 100
def ivh(t, d0):
    r = c.execute("select iv_current, iv_rank, iv_percentile from iv_history where ticker=? and date<=? order by date desc limit 1", (t, d0)).fetchone()
    return dict(r) if r else {}
def grade(t, d0):
    r = c.execute("select grade from ownership_quality where ticker=? and date<=? order by date desc limit 1", (t, d0)).fetchone()
    return r[0] if r else None
def earn_inside(t, d0, exp):
    r = c.execute("select count(*) from earnings_history where ticker=? and earn_date>? and earn_date<=?", (t, d0, str(exp)[:10])).fetchone()
    return r[0] > 0
for r in rows:
    d0 = r["opened_at"][:10]; r["d0"] = d0
    col = r["strike"] * 100 * (r["contracts"] or 1); r["ret"] = r["pnl"] / col * 100
    r["win"] = r["pnl"] > 0; r["big"] = r["pnl"] < -(r["prem"] or 0)
    h = ivh(r["ticker"], d0)
    r["iv"] = r["iv"] or h.get("iv_current"); r["ivr"] = r["ivr"] if r["ivr"] is not None else h.get("iv_rank")
    r["ivp"] = r["ivp"] if r["ivp"] is not None else h.get("iv_percentile")
    v = rv(r["ticker"], d0)
    if v is None and r["hv"]: v = r["hv"] * (100 if r["hv"] < 3 else 1)
    iv = r["iv"]; iv = iv * (100 if iv and iv < 3 else 1) if iv else None
    r["ivrv"] = iv / v if (iv and v) else None
    s200 = hist(r["ticker"], d0, 200)
    r["trend"] = (s200[-1] / (sum(s200) / 200) - 1) * 100 if s200 else None
    r["grade"] = grade(r["ticker"], d0)
    r["earn_in"] = earn_inside(r["ticker"], d0, r["exp"])
    prior = [x for x in rows if x["ticker"] == r["ticker"] and x["opened_at"] < r["opened_at"]]
    r["prior"] = (sum(1 for x in prior if x["pnl"] > 0) / len(prior)) if prior else None

def summ(g):
    if not g: return "n=0"
    return "n=%-3d win %3.0f%%  avg %+5.2f%% of cash  total %+8s  lost>premium %d" % (
        len(g), 100 * sum(x["win"] for x in g) / len(g), st.mean(x["ret"] for x in g),
        "${:,.0f}".format(sum(x["pnl"] for x in g)), sum(x["big"] for x in g))
def split(name, key, cut=None, labels=("low", "high")):
    g = [r for r in rows if r.get(key) is not None]
    if not g: print(name, ": no data"); return
    cut = cut if cut is not None else st.median(r[key] for r in g)
    lo = [r for r in g if r[key] < cut]; hi = [r for r in g if r[key] >= cut]
    print("%s (cut %.2f, %d of %d trades have it)" % (name, cut, len(g), len(rows)))
    print("   %-5s %s" % (labels[0], summ(lo))); print("   %-5s %s" % (labels[1], summ(hi)))
    for era, f in (("to 08-10", lambda r: r["d0"] < "2026-08-11"), ("08-11 on", lambda r: r["d0"] >= "2026-08-11")):
        a = [r for r in lo if f(r)]; b = [r for r in hi if f(r)]
        print("     %s: %s %s  |  %s %s" % (era, labels[0], summ(a)[:40], labels[1], summ(b)[:40]))
print("ALL", summ(rows), "\n")
split("1. LIQUIDITY bid-ask % of mid", "spr", labels=("tight", "wide"))
split("1b. LIQUIDITY open interest", "oi", labels=("thin", "deep"))
split("2. IV RANK", "ivr")
split("2b. IV PERCENTILE", "ivp")
split("3. IMPLIED / REALIZED (20-day)", "ivrv", labels=("cheap", "rich"))
split("3b. IMPLIED / REALIZED at 1.25", "ivrv", cut=1.25, labels=("<1.25", ">=1.25"))
ev = [r for r in rows]
print("4. EARNINGS inside the trade"); print("   no    ", summ([r for r in ev if not r["earn_in"]])); print("   yes   ", summ([r for r in ev if r["earn_in"]]))
split("5. TREND vs 200-day average (%)", "trend", cut=0.0, labels=("below", "above"))
print("5b. GRADE at entry (grades kept from 07-13)")
for gset, lab in ((("A", "B"), "A-B"), (("C",), "C"), (("D", "F", "N"), "D-F/N"), ((None,), "none yet")):
    print("   %-8s %s" % (lab, summ([r for r in rows if r["grade"] in gset])))
split("6. NAME'S OWN PRIOR PUT WIN RATE", "prior", cut=0.75, labels=("<75%", ">=75%"))
