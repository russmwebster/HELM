"""helm/putscreen.py -- the put and spread list redesign, first build (s174, 2026-12-04; Russ: "Go").

The spec is claude/HELM-put-selection-design-2026-11-28.md (decided 11-28, s167; financial health a warning,
s168). This module holds the new rules as pure functions plus the readers of the Book of Books' published
files. Nothing here writes anything. Every figure from the Book is read fresh at every run, never copied.

Screen 1 (names, no chain read) -- gates:
  * company size: a stock's market value at least CAP_MIN_BN (the Book's watchlist, updated about weekly);
  * trading: average daily dollar volume over 20 days at least DOLLAR_VOL_MIN_MN (stocks and funds), from the Book's
    nightly price table (the company file's figure only when the price table has none);
  * options rich: IV percentile at least IVP_MIN (HELM's own morning reading; rank and percentile both shown);
  * extreme volatility: IV percentile at or above EXTREME_IVP AND the stock's IV more than EXTREME_VIX_X x the VIX;
  * earnings: unchanged (puttool.earnings_check).
  The ownership grade is no longer the floor for puts and spreads (it stays for PMCC longs); it is shown.
Shown, never a gate: financial health, trend, the name's own history of falls, implied against actual movement.
Screen 2 (contracts): hard to borrow -- IB's shares available to borrow under BORROW_MIN_SHARES -> off (not read -> no
  rule); open interest at the strike at least OI_MIN, and the suggested size cut so open interest is
  at least OI_X_SIZE times it -- applied only when the chain reader actually returned open interest.
Ranking: premium per dollar of crash budget = yearly return on cash / the name's crash share (the Book's
  crash_figure_pct: worst 21-day fall in ten years, Covid left out, never under 25%; a third when under ten years).
Sizing: after HELM's and the account's limits, the market light cuts new put sizes: the Book's near-term over
  longer-term fear (vix_vs_3m) under 0.90 normal; 0.90 to 1.00 amber, a quarter smaller; above 1.00 red, half.
  One contract is never cut to none (a quarter of one contract cannot be sold) -- a choice made s174, open to Russ.
Every threshold here is a starting convention (evidence tier B), on the Reference page.
"""
from __future__ import annotations

import csv
import json
import math
import os
from datetime import date, datetime

RULE_VERSION = "screen-v1 (s174: size, trading, IV percentile, extreme-vol gates; crash-budget ranking; market light)"

CAP_MIN_BN = 10.0
DOLLAR_VOL_MIN_MN = 50.0
IVP_MIN = 40.0
EXTREME_IVP = 95.0
EXTREME_VIX_X = 2.5
OI_MIN = 500
OI_X_SIZE = 5
BORROW_MIN_SHARES = 1000           # IB's own line: fewer shares available than this is "hard to borrow"
WATCHLIST_NOTE_DAYS = 7            # Russ refreshes the company figures by hand about weekly: older -> a note, never a fallback
NO_FIGURE_CRASH = 1.0 / 3.0        # the Book's stock_crash_when_no_figure
LIGHT_AMBER, LIGHT_RED = 0.90, 1.00
LIGHT_FACTOR = {"normal": 1.0, "amber": 0.75, "red": 0.5}
Z_DISTRESS, Z_GREY = 1.81, 2.99
BORROW_BY_DESIGN = {"Wireless telecommunications", "Cable/Satellite TV", "Real estate investment trusts",
                    "Finance/Rental/Leasing", "Investment banks/Brokers", "Investment managers",
                    "Electric utilities", "Gas distributors", "Alternative power generation", "Water utilities"}


def root():
    return os.environ.get("HELM_FOR_DESKS") or os.path.expanduser("~/Projects/book_of_books/for-desks")


def _f(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def _d(x):
    try:
        return date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- the Book's files (read-only)
def read_watchlist(p=None, today=None):
    """{"rows": {T: row}, "as_of": fundamentals day, "note": None or the refresh reminder} or {"error": why}.
    Russ, 2026-12-04: old company figures are never thrown out -- past WATCHLIST_NOTE_DAYS the list says they are
    due a refresh and carries on. Only a missing or unreadable file is an error."""
    p = p or os.path.join(root(), "watchlist", "watchlist.csv")
    try:
        with open(p, newline="", encoding="utf-8-sig") as h:
            rows = list(csv.DictReader(h))
    except OSError as e:
        return {"error": "the Book's watchlist could not be read (%s)" % type(e).__name__}
    need = {"ticker", "type", "market_cap_bn", "avg_dollar_volume_20d_mn"}
    if not rows or not need <= set(rows[0]):
        return {"error": "the Book's watchlist is missing columns"}
    out = {r["ticker"].strip().upper(): r for r in rows if r.get("ticker")}
    asof = max((r.get("fundamentals_asof") or "" for r in rows), default="") or None
    today = today or date.today()
    note = None
    if asof and _d(asof) and (today - _d(asof)).days > WATCHLIST_NOTE_DAYS:
        note = "company figures from %s -- due a refresh" % asof
    return {"rows": out, "as_of": asof, "note": note}


def read_figures(p=None):
    """{T: {crash, vs50, vs200, rv20, fell}} from the Book's daily price table, or {} if unreadable."""
    p = p or os.path.join(root(), "prices", "figures.csv")
    try:
        with open(p, newline="", encoding="utf-8-sig") as h:
            rows = list(csv.DictReader(h))
    except OSError:
        return {}
    out = {}
    for r in rows:
        t = (r.get("ticker") or "").strip().upper()
        if not t:
            continue
        out[t] = {"crash": _f(r.get("crash_figure_pct")), "vs50": _f(r.get("pct_vs_ma_50")),
                  "vs200": _f(r.get("pct_vs_ma_200")), "rv20": _f(r.get("realized_vol_20d")),
                  "as_of": (r.get("as_of") or "")[:10], "dvol": _f(r.get("avg_dollar_volume_20d_mn")),
                  "fell": {(n, w): _f(r.get("fell_%dpct_in_%dd" % (n, w))) for n in (10, 15, 20) for w in (30, 60)}}
    return out


def read_light(p=None):
    """The market light from the Book's market read: {colour, factor, ratio, vix, call, day} or {"error"}."""
    d = p or os.path.join(root(), "market-read")
    try:
        with open(os.path.join(d, "numbers.json")) as h:
            n = json.load(h)
        r = n.get("reading") or {}
        ratio, vix = _f(r.get("vix_vs_3m")), _f(r.get("vix"))
    except (OSError, ValueError) as e:
        return {"error": "the Book's market read could not be read (%s)" % type(e).__name__}
    call = None
    try:
        with open(os.path.join(d, "call.json")) as h:
            call = json.load(h).get("kind")
    except (OSError, ValueError):
        pass
    if ratio is None:
        return {"error": "the Book's market read has no near-term over longer-term fear figure"}
    c = light_colour(ratio)
    return {"colour": c, "factor": LIGHT_FACTOR[c], "ratio": ratio, "vix": vix, "call": call,
            "day": n.get("date") or r.get("date")}


# ---------------------------------------------------------------- pure rules
def light_colour(ratio):
    if ratio is None:
        return "normal"
    if ratio < LIGHT_AMBER:
        return "normal"
    if ratio <= LIGHT_RED:
        return "amber"
    return "red"


def light_size(n, factor):
    """Contracts after the light: rounded down, but one contract is never cut to none."""
    if not n or factor >= 1.0:
        return n
    return max(1, int(math.floor(n * factor + 1e-9)))


def screen1(is_fund, wl, ivp, iv, vix, dvol=None):
    """None if the name passes the name gates, else the reason. `wl` is its Book watchlist row (or None); `dvol` the
    nightly price table's dollar volume (the company file's is used only when it is None)."""
    if wl is None:
        return "not in the Book's watchlist"
    if not is_fund:
        cap = _f(wl.get("market_cap_bn"))
        if cap is None:
            return "no company size in the Book's watchlist"
        if cap < CAP_MIN_BN:
            return "company size $%.1f billion, under $%.0f billion" % (cap, CAP_MIN_BN)
    dv = dvol if dvol is not None else _f(wl.get("avg_dollar_volume_20d_mn"))
    if dv is None:
        return "no trading volume in the Book's watchlist"
    if dv < DOLLAR_VOL_MIN_MN:
        return "trades $%.0f million a day, under $%.0f million" % (dv, DOLLAR_VOL_MIN_MN)
    if ivp is None:
        return "no IV percentile"
    if ivp < IVP_MIN:
        return "IV percentile %s, below %d" % (_n(ivp), IVP_MIN)
    if ivp >= EXTREME_IVP and iv is not None and vix and iv > EXTREME_VIX_X * vix:
        return "extreme volatility (IV %.0f%%, %.1f times the VIX, at its %s percentile)" % (iv, iv / vix, _n(ivp))
    return None


def _n(x):
    w = "%.0f" % x
    return w if (float(w) >= IVP_MIN) == (x >= IVP_MIN) else "%.1f" % x


def health(wl):
    """(warning or None, the figure shown). A warning only -- never takes a name off (Russ, 11-28)."""
    if wl is None or (wl.get("type") or "") == "fund":
        return None, ""
    note = wl.get("distress_note") or ""
    lev = _f(wl.get("net_debt_to_ebitda"))
    lev_t = ("net debt %.1fx EBITDA" % lev) if lev is not None else (
        ("debt %.1fx operating income" % _f(wl.get("debt_to_operating_income")))
        if _f(wl.get("debt_to_operating_income")) is not None else "")
    if "bank test" in note:
        bt = (wl.get("bank_test") or "").strip()
        eq = _f(wl.get("equity_to_assets"))
        txt = "bank test %s" % (bt or "not read") + (" (equity %.0f%% of assets)" % (eq * 100) if eq is not None else "")
        return (None if bt == "passes" else "bank test %s" % (bt or "not read")), txt
    if (wl.get("industry") or "") in BORROW_BY_DESIGN or (wl.get("sector") or "") == "Utilities":
        ic = _f(wl.get("interest_cover"))
        return None, ("interest covered %.1fx" % ic if ic is not None else "debt cover not read") + (
            " · " + lev_t if lev_t else "")
    z = _f(wl.get("distress_score_ttm"))
    if z is None:
        return None, "no health reading" + (" · " + lev_t if lev_t else "")
    zt = "Z %.2f" % z + (" · " + lev_t if lev_t else "")
    if z < Z_DISTRESS:
        return "distress zone", zt
    if z < Z_GREY:
        return "grey zone", zt
    return None, zt


def history(fig, spot, strike, dte):
    """How often the name fell at least as far as the strike in the trade's span: (pct, text) or (None, "")."""
    if not fig or not spot or not strike or strike >= spot:
        return None, ""
    dist = (spot - strike) / spot * 100.0
    w = 30 if (dte or 0) <= 45 else 60
    buckets = [n for n in (10, 15, 20) if n <= dist + 1e-9]
    n = buckets[-1] if buckets else 10
    p = fig["fell"].get((n, w))
    if p is None:
        return None, ""
    lead = "%d%%+ fall" % n if buckets else "10%%+ fall (strike %.0f%% out)" % dist
    return p, "%s in %d days: %.0f%% of the time" % (lead, w, p)


def crash_share(fig):
    c = (fig or {}).get("crash")
    return (c / 100.0) if c else NO_FIGURE_CRASH


def score(ann_return, share):
    return ann_return / share if share else None


def oi_cut(n, oi, oi_read):
    """(contracts, note). Open interest at the strike must be at least OI_X_SIZE times the size."""
    if not oi_read or not n:
        return n, None
    cap = int(oi // OI_X_SIZE)
    if cap < n:
        return cap, "open interest %d allows %d" % (oi, cap)
    return n, None


def oi_reason(oi, oi_read):
    if oi_read and (oi or 0) < OI_MIN:
        return "open interest %d, under %d" % (oi or 0, OI_MIN)
    return None


def borrow_reason(shares):
    """None, or the reason a name is hard to borrow. Not read (None) -> no rule."""
    if shares is not None and shares < BORROW_MIN_SHARES:
        return "hard to borrow (%s shares available, under %s)" % ("{:,}".format(shares), "{:,}".format(BORROW_MIN_SHARES))
    return None


def trend_text(fig):
    if not fig or fig.get("vs200") is None:
        return ""
    return "%+.0f%% vs 50-day · %+.0f%% vs 200-day" % (fig.get("vs50") or 0, fig["vs200"])


def iv_vs_rv(iv, fig):
    rv = (fig or {}).get("rv20")
    if iv is None or rv is None:
        return None
    return iv - rv


# ---------------------------------------------------------------- self-test
def _selftest():
    F = []

    def ok(c, m):
        print(("  ok   " if c else "  FAIL ") + m)
        if not c:
            F.append(m)

    ok(light_colour(0.899) == "normal" and light_colour(0.90) == "amber" and light_colour(1.00) == "amber"
       and light_colour(1.001) == "red", "light: under 0.90 normal, 0.90-1.00 amber, above 1.00 red")
    ok(light_size(4, .75) == 3 and light_size(4, .5) == 2 and light_size(1, .5) == 1 and light_size(0, .5) == 0
       and light_size(3, .75) == 2 and light_size(5, 1.0) == 5, "light size: rounded down, one never cut to none")
    wl = {"type": "stock", "market_cap_bn": "50", "avg_dollar_volume_20d_mn": "500"}
    ok(screen1(False, wl, 60, 30, 18) is None, "a big liquid rich name passes")
    ok("under $10 billion" in screen1(False, dict(wl, market_cap_bn="9.99"), 60, 30, 18), "9.99bn fails size")
    ok(screen1(False, dict(wl, market_cap_bn="10.0"), 60, 30, 18) is None, "10.0bn passes size")
    ok(screen1(True, dict(wl, market_cap_bn=""), 60, 30, 18) is None, "a fund has no size gate")
    ok("$49 million" in screen1(False, dict(wl, avg_dollar_volume_20d_mn="49"), 60, 30, 18), "49mn a day fails")
    ok(screen1(False, dict(wl, avg_dollar_volume_20d_mn="50"), 60, 30, 18) is None, "50mn a day passes")
    ok(screen1(False, wl, 39.6, 30, 18) == "IV percentile 39.6, below 40", "39.6 fails and keeps its decimal")
    ok(screen1(False, wl, 40, 30, 18) is None, "40 passes")
    ok("extreme" in screen1(False, wl, 95, 46, 18), "95th percentile and 2.56x the VIX is extreme")
    ok(screen1(False, wl, 95, 45, 18) is None, "exactly 2.5x the VIX is not extreme")
    ok(screen1(False, wl, 94.9, 90, 18) is None, "under the 95th percentile is never extreme")
    ok(screen1(False, None, 60, 30, 18) == "not in the Book's watchlist", "a name the Book does not list fails closed")
    ok("$40 million" in screen1(False, wl, 60, 30, 18, dvol=40.0) and screen1(False, dict(wl, avg_dollar_volume_20d_mn="10"), 60, 30, 18, dvol=60.0) is None,
       "the nightly price table's trading figure wins over the company file's")
    ok(health({"type": "stock", "distress_score_ttm": "1.5"})[0] == "distress zone", "Z 1.5 distress")
    ok(health({"type": "stock", "distress_score_ttm": "2.5"})[0] == "grey zone", "Z 2.5 grey")
    ok(health({"type": "stock", "distress_score_ttm": "3.5"})[0] is None, "Z 3.5 nothing")
    ok(health({"type": "stock", "industry": "Electric utilities", "distress_score_ttm": "0.9", "interest_cover": "3"})
       == (None, "interest covered 3.0x"), "a utility shows debt cover, no Z warning")
    ok(health({"type": "stock", "distress_note": "bank or capital-markets firm: bank test applies",
               "bank_test": "fails", "equity_to_assets": "0.04"})[0] == "bank test fails", "a failed bank test warns")
    ok(health({"type": "fund"}) == (None, ""), "a fund has no health line")
    fig = {"crash": 40.0, "fell": {(10, 30): 38.0, (15, 30): 20.0, (20, 30): 9.0, (10, 60): 55.0, (15, 60): 38.0,
                                   (20, 60): 25.0}, "rv20": 50.0, "vs50": -5, "vs200": -30}
    ok(history(fig, 100, 84, 35)[0] == 20.0, "16% out in 35 days -> the 15% fall in 30 days")
    ok(history(fig, 100, 84, 50)[0] == 38.0, "16% out in 50 days -> the 15% fall in 60 days")
    ok(history(fig, 100, 94, 35)[0] == 38.0 and "strike 6% out" in history(fig, 100, 94, 35)[1],
       "closer than 10% -> the 10% figure, saying the strike is closer")
    ok(abs(crash_share(fig) - .40) < 1e-12 and abs(crash_share({}) - 1 / 3) < 1e-12, "crash share; none -> a third")
    ok(abs(score(.20, .25) - .80) < 1e-12, "score = yearly return / crash share")
    ok(oi_cut(4, 20, True) == (4, None) and oi_cut(4, 19, True) == (3, "open interest 19 allows 3")
       and oi_cut(4, 0, False) == (4, None), "open interest cuts size to a fifth of it, only when read")
    ok(oi_reason(499, True) == "open interest 499, under 500" and oi_reason(500, True) is None
       and oi_reason(0, False) is None, "open interest under 500 fails, only when read")
    ok(borrow_reason(999) == "hard to borrow (999 shares available, under 1,000)" and borrow_reason(1000) is None
       and borrow_reason(0) is not None and borrow_reason(None) is None, "under 1,000 shares to borrow is off; not read is no rule")
    print("putscreen self-test: %d failed of the checks above, %s" % (len(F), ("%d FAIL" % len(F)) if F else "all passed"))
    return not F


if __name__ == "__main__":
    import sys
    sys.exit(0 if _selftest() else 1)
