"""s177 test double: a deterministic market for the put list's reader. Not used by HELM."""
import hashlib, math, os, datetime as dt

def h(*a):
    return int(hashlib.md5("|".join(map(str, a)).encode()).hexdigest()[:8], 16)

FUNDS = {"SPY", "QQQ", "IWM", "DIA"}

def spot(t):
    return 40.0 + h("spot", t) % 400

def expiries():
    today = dt.date.today()
    return tuple((today + dt.timedelta(days=d)).isoformat() for d in (9, 24, 33, 40, 47, 61, 75))

def strikes(t):
    s = spot(t)
    step = 1.0 if t in FUNDS else (5.0 if s > 150 else 2.5)
    lo, hi = s * 0.6, s * 1.15
    k, out = math.floor(lo), []
    while k <= hi:
        out.append(round(k, 2)); k += step
    return out

def quote(t, exp_fmt, strike):
    """(bid, ask, delta, iv, oi) or None for no two-sided market."""
    s = spot(t)
    if h("noq", t, exp_fmt, strike) % 9 == 0:
        return None
    days = (dt.datetime.strptime(exp_fmt, "%Y%m%d").date() - dt.date.today()).days
    iv = 0.18 + (h("iv", t) % 40) / 100.0
    sd = s * iv * math.sqrt(max(days, 1) / 365.0)
    z = (strike - s) / sd
    delta = 0.5 * math.erfc(-z / math.sqrt(2))          # put delta magnitude
    mid = max(0.05, sd * 0.4 * math.exp(-0.5 * z * z) + max(0.0, strike - s))
    w = mid * (0.005 + (h("spr", t, exp_fmt, strike) % 25) / 100.0)
    return round(mid - w / 2, 2), round(mid + w / 2, 2), delta, iv, 100 + h("oi", t, strike) % 3000

def shortable(t):
    return [500, 20000, 5_000_000][h("bor", t) % 3]
