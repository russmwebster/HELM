#!/usr/bin/env python3
"""_s174/probe_oi_borrow.py -- READ-ONLY probe (s174, 2026-12-04).

Question: does IB Gateway give HELM (a) open interest on single put strikes and (b) whether a stock is
easy or hard to borrow? HELM's chain reader asks for open interest (generic tick 101) but reads the
attribute `openInterest`, which ib_insync never fills for an option -- it fills `putOpenInterest` /
`callOpenInterest`. So every recorded open interest has been 0 (s108's probe saw the same under
frozen data, and values under delayed data).

Writes nothing. Client 15 (the chain reader's own number) -- do not run while a put list, the
covered-call check or the PMCC search is running. Run on the Mac:
    cd ~/Projects/helm && python3 _s174/probe_oi_borrow.py
"""
import math
from datetime import date, datetime
from ib_insync import IB, Option, Stock

NAMES = ["AAPL", "LLY", "XOM", "SMCI", "XLE"]


def num(v):
    try:
        f = float(v)
        return None if math.isnan(f) else f
    except Exception:
        return None


ib = IB()
ib.connect("127.0.0.1", 4002, clientId=15, readonly=True, timeout=15)
ib.RequestTimeout = 45
print("connected %s" % datetime.now().strftime("%H:%M:%S"))
for mdt in (2,):                 # s174b: the reader's own type; run inside market hours
    ib.reqMarketDataType(mdt)
    print("\n=== market data type %d (%s) ===" % (mdt, {2: "frozen/live", 3: "delayed"}[mdt]))
    for t in NAMES:
        stk = Stock(t, "SMART", "USD")
        ib.qualifyContracts(stk)
        st = ib.reqMktData(stk, "236", False, False)
        ib.sleep(3)
        spot = num(st.last) or num(st.close) or num(st.marketPrice())
        params = ib.reqSecDefOptParams(t, "", "STK", stk.conId)
        p = next((x for x in params if x.exchange == "SMART"), params[0] if params else None)
        exps = sorted(e for e in (p.expirations if p else []) if 30 <= (datetime.strptime(e, "%Y%m%d").date() - date.today()).days <= 60)
        if not exps or not spot:
            print("%-5s no expiry or price (spot %s)" % (t, spot))
            continue
        mon = [e for e in exps if 15 <= int(e[6:]) <= 21 and datetime.strptime(e, "%Y%m%d").weekday() == 4]
        exp = (mon or exps)[0]                       # s174b: the monthly expiry -- where the open interest sits
        ks = sorted((k for k in p.strikes if 0.85 * spot <= k <= 0.97 * spot and float(k).is_integer()), key=lambda k: -k)[:3]
        opts = [Option(t, exp, k, "P", "SMART") for k in ks]
        ib.qualifyContracts(*opts)
        tk = [(o.strike, ib.reqMktData(o, "101,106", False, False)) for o in opts if o.conId]
        ib.sleep(15)
        print("%-5s spot %.2f  shortable %s  shortableShares %s" % (t, spot, num(getattr(st, "shortable", None)),
                                                                   num(getattr(st, "shortableShares", None))))
        for k, x in tk:
            print("      %s %7.1f P  bid %s ask %s  putOI %s  callOI %s  openInterest %s" % (
                exp, k, num(x.bid), num(x.ask), num(getattr(x, "putOpenInterest", None)),
                num(getattr(x, "callOpenInterest", None)), num(getattr(x, "openInterest", None))))
        for _, x in tk:
            ib.cancelMktData(x.contract)
        ib.cancelMktData(stk)
ib.disconnect()
print("\ndone -- paste the output back to the session")
