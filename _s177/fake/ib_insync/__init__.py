"""s177 test double for ib_insync -- counts the quote lines held at once."""
import os, json, datetime as dt
import fakemkt as M

STATS = {"connects": 0, "lines": 0, "max_lines": 0, "sleeps": 0.0, "reqs": 0, "waits": []}
_LIVE = []

def _dump():
    p = os.environ.get("FAKE_IB_STATS")
    if p:
        json.dump(STATS, open(p, "w"))

class Stock:
    def __init__(self, symbol, exchange="SMART", currency="USD"):
        self.symbol, self.conId, self.secType = symbol, 0, "STK"

class Option:
    def __init__(self, symbol, exp, strike, right, exchange="SMART", tc="", currency="USD"):
        self.symbol, self.exp, self.strike, self.right, self.conId, self.secType = symbol, exp, strike, right, 0, "OPT"

class _G:
    def __init__(self, d, iv):
        self.delta, self.theta, self.gamma, self.vega, self.impliedVol = -d, -0.03, 0.01, 0.12, iv

class _T:
    def __init__(self, c):
        nan = float("nan")
        self.bid = self.ask = nan; self.modelGreeks = None; self.lastGreeks = None
        self.putOpenInterest = nan; self.shortableShares = nan
        if c.secType == "STK":
            if os.environ.get("FAKE_NO_BORROW") != "1":
                self.shortableShares = float(M.shortable(c.symbol))
        else:
            q = M.quote(c.symbol, c.exp, c.strike)
            if q:
                self.bid, self.ask, d, iv, oi = q
                self.modelGreeks = _G(d, iv); self.putOpenInterest = float(oi)

class _P:
    def __init__(self, t):
        self.exchange = "SMART"; self.tradingClass = t
        self.expirations = {e.replace("-", "") for e in M.expiries()}
        self.strikes = M.strikes(t)

class IB:
    RequestTimeout = 0
    def __init__(self):
        self._held, self._conn = {}, False
    def connect(self, host, port, clientId=0, readonly=False, timeout=0):
        if os.environ.get("FAKE_GW_DOWN") == "1":
            raise ConnectionRefusedError("refused")
        STATS["connects"] += 1; self._conn = True
        _LIVE[:] = [self]
    def isConnected(self):
        return self._conn
    def reqMarketDataType(self, n): pass
    def qualifyContracts(self, *cs):
        for c in cs:
            c.conId = 0 if (c.secType == "OPT" and M.h("q", c.symbol, c.exp, c.strike) % 17 == 0) else 1 + M.h(c.symbol) % 9999
        return list(cs)
    def reqSecDefOptParams(self, sym, fut, sec, con):
        return [_P(sym)]
    def reqMktData(self, c, ticks="", snap=False, reg=False):
        STATS["reqs"] += 1
        self._held[id(c)] = c
        STATS["lines"] = len(self._held)
        STATS["max_lines"] = max(STATS["max_lines"], STATS["lines"]); _dump()
        return _T(c)
    def cancelMktData(self, c):
        if os.environ.get("FAKE_NO_CANCEL") == "1":
            return
        self._held.pop(id(c), None)
    @staticmethod
    def sleep(s=0):
        STATS["sleeps"] += s
        if s >= 3 and _LIVE:                       # what is held during each quote wait: [lines, names]
            held = _LIVE[0]._held.values()
            STATS["waits"].append([len(held), len({c.symbol for c in held})])
        _dump()
    def disconnect(self):
        self._held.clear(); self._conn = False; _dump()
