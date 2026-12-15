"""s177 test double for yfinance."""
import fakemkt as M

class _F:
    def __init__(self, t): self.last_price = M.spot(t)

class Ticker:
    def __init__(self, t):
        self.t = t; self.fast_info = _F(t); self.options = M.expiries()
    def history(self, **k):
        import pandas as pd
        s = M.spot(self.t)
        return pd.DataFrame({"High": [s * 1.01] * 20, "Low": [s * 0.99] * 20})
