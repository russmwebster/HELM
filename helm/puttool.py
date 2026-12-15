"""helm/puttool.py -- the put tool (s138, 2026-10-28): the settled cash-secured-put
rules, run on demand (`helm puts`), ranked, recorded.

The rules (rulebook v0.2; Russ 2026-10-24, 10-27, 10-28):
  * universe -- the name's latest ownership grade is A, B or C, or it is an approved
    fund (grade FUND). Ungraded, D, F and N are not offered.
  * IV rank >= 50, from today's (or the latest, at most IVR_STALE_DAYS old) iv_history.
  * earnings -- no entry within 10 days of a report; a report later in the trade is
    allowed and shown. FAILS CLOSED (Russ, 2026-10-28): a stock with no upcoming
    date is offered only when it reported within the last LAST_REPORT_OK_DAYS days
    (so it cannot report again inside 10); otherwise it is left off with the reason.
    Funds have no earnings.
  * contract -- 0.25-0.30 delta (0.30 included), 30-60 DTE, bid-ask spread < 10% of
    mid, a live IBKR two-sided quote. The contract per name is the one with the
    highest annualized return on collateral (mid / strike x 365 / DTE).
  * the list -- one contract per name, ranked by that return, top 5 shown. Every
    name's best contract is recorded, so the record is wider than the list.
  * sizing -- helm.sleeve.size: the room left under the sleeve, the 20% name and the
    30% sector limits. 0 = "would be declined", with the limit named. Shown, never
    acted on: Russ places every trade.

HELM informs, never acts. This module reads the database and IBKR, and writes only
its own two tables (put_runs, put_candidates). Nothing else reads them with SELECT *.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime, timedelta

RULE_VERSION_V2 = "puts-v2 (rulebook v0.2; band 0.25-0.30 incl.; earnings fail closed; 30-60 days, Russ 2026-11-03)"
RULE_VERSION = "puts-v3 (s174: the selection redesign's first build -- helm/putscreen.py)"


def v3():
    """s174: the redesign is on unless HELM_PUTS_V2=1 (kept to show a list both ways, and to go back)."""
    import os
    return os.environ.get("HELM_PUTS_V2") != "1"

PASSING = ("A", "B", "C", "FUND")
IVR_MIN = 50.0
IVR_STALE_DAYS = 3
DELTA_MIN, DELTA_MAX = 0.25, 0.30
DTE_MIN, DTE_MAX = 30, 60       # s149 (Russ 2026-11-03): was 30 to 45; widened so a monthly expiry is nearly always inside
DTE_REASON = "outside %d-%d days" % (DTE_MIN, DTE_MAX)   # every tool's reason text reads this
SPREAD_MAX_PCT = 10.0            # strictly below; 10.0% is refused, as everywhere else
EARN_VETO_DAYS = 10
LAST_REPORT_OK_DAYS = 60         # a quarterly reporter that printed <= 60 days ago
GATEWAY_STOP_AFTER = 3           # s149: this many names in a row unreadable -> the run stops
QUARTER_DAYS = 91                # is not due again inside 10 (next ~ last + 91)
TOP_N = 5
FIT_N = 5                        # s153 (Russ 2026-11-06): also show the best 5 that fit the limits
PROFIT_TAKE = 0.50

TABLES_SQL = """
CREATE TABLE IF NOT EXISTS put_runs (
    id            TEXT PRIMARY KEY,
    run_at        TEXT NOT NULL,              -- local time
    rule_version  TEXT NOT NULL,
    ivr_date      TEXT,                       -- the iv_history date the run read
    market_open   INTEGER,                    -- 0 = frozen (last) quotes
    n_universe    INTEGER,                    -- graded A-C or FUND
    n_checked     INTEGER,                    -- passed grade, IV rank and earnings
    n_found       INTEGER,                    -- had a contract inside every rule
    sleeve_free   REAL,
    rejects_json  TEXT,                       -- {ticker: reason} for every name left off
    note          TEXT
);
CREATE TABLE IF NOT EXISTS put_candidates (
    run_id        TEXT NOT NULL REFERENCES put_runs(id),
    ticker        TEXT NOT NULL,
    rank          INTEGER NOT NULL,           -- 1 = best; the list shows the top 5
    grade         TEXT,
    sector        TEXT,
    expiry        TEXT NOT NULL,
    dte           INTEGER,
    strike        REAL NOT NULL,
    spot          REAL,
    bid REAL, ask REAL, mid REAL,
    spread_pct    REAL,
    delta REAL, gamma REAL, theta REAL, vega REAL,
    iv            REAL,
    iv_rank       REAL,
    ann_return    REAL,                       -- fraction per year on collateral
    collateral    REAL,                       -- strike x 100, one contract
    earnings      TEXT,                       -- plain-words earnings line
    rest_price    REAL,                       -- the 50% buy-to-close price
    size_n        INTEGER,                    -- contracts the limits allow (0 = declined)
    size_binding  TEXT,
    size_note     TEXT,
    price_condition TEXT,                     -- s173: the Book's sorting at the run (helm/pricecond)
    pct_vs_200    REAL,                       -- s173: the close against its 200-day average, %
    iv_pct        REAL,                       -- s174 (helm/putscreen): the rest are the redesign's shown measures
    crash_share   REAL,
    score         REAL,                       -- yearly return / crash share: the v3 ranking
    health_warn   TEXT,
    health_text   TEXT,
    history_pct   REAL,
    history_text  TEXT,
    trend_text    TEXT,
    iv_minus_rv   REAL,
    oi            INTEGER,
    size_before_light INTEGER,
    shortable_shares INTEGER,                 -- s174: IB's shares available to borrow; NULL = not read
    PRIMARY KEY (run_id, ticker)
);
CREATE TABLE IF NOT EXISTS put_index (            -- s163: the broad index funds, read whatever their IV rank
    run_id        TEXT NOT NULL REFERENCES put_runs(id),
    ticker        TEXT NOT NULL,
    bar_met       INTEGER,                    -- 1 = IV rank at or above the bar; 0 = below; NULL = no reading
    note          TEXT,                       -- why no contract is stored, when none is
    rank          INTEGER,                    -- its rank on the list when it passed every rule, else NULL
    grade         TEXT,
    sector        TEXT,
    expiry        TEXT,
    dte           INTEGER,
    strike        REAL,
    spot          REAL,
    bid REAL, ask REAL, mid REAL,
    spread_pct    REAL,
    delta REAL, gamma REAL, theta REAL, vega REAL,
    iv            REAL,
    iv_rank       REAL,
    ann_return    REAL,
    collateral    REAL,
    earnings      TEXT,
    rest_price    REAL,
    size_n        INTEGER,
    size_binding  TEXT,
    size_note     TEXT,
    PRIMARY KEY (run_id, ticker)
);
"""


# ---------------------------------------------------------------- pure rules
def _d(x):
    return date.fromisoformat(str(x)[:10]) if x else None


def earnings_check(is_fund, next_date, last_report, today):
    """(ok, line, upcoming_date_or_None). Pure. Fails closed for stocks."""
    if is_fund:
        return True, "fund -- no earnings", None
    nd, lr = _d(next_date), _d(last_report)
    if nd is not None and nd >= today:
        days = (nd - today).days
        if days <= EARN_VETO_DAYS:
            return False, "earnings %s, in %d day%s (no entry within %d)" % (
                nd, days, "" if days == 1 else "s", EARN_VETO_DAYS), nd
        return True, "earnings %s (%d days)" % (nd, days), nd
    if lr is not None and lr <= today and (today - lr).days <= LAST_REPORT_OK_DAYS:
        return True, "last reported %s; next not known (about %s)" % (
            lr, lr + timedelta(days=QUARTER_DAYS)), None
    if lr is not None:
        return False, "no reliable earnings date (last known %s, %d days ago)" % (lr, (today - lr).days), None
    return False, "no reliable earnings date", None


def contract_reason(c):
    """None if the contract meets every contract rule, else the first one it breaks."""
    d, dte, sp = c.get("delta"), c.get("dte"), c.get("spread_pct")
    if c.get("source") not in ("ibkr", "ibkr-live"):
        return "no live IBKR quote"
    if not c.get("bid") or not c.get("ask") or c["bid"] <= 0 or c["ask"] <= 0:
        return "no two-sided market"
    if d is None or not (DELTA_MIN - 1e-9 <= abs(d) <= DELTA_MAX + 1e-9):
        return "delta outside 0.25-0.30"
    if dte is None or not (DTE_MIN <= dte <= DTE_MAX):
        return DTE_REASON
    if sp is None or sp >= SPREAD_MAX_PCT:
        return "spread 10% of mid or wider"
    return None


def ann_return(c):
    return c["mid"] / c["strike"] * 365.0 / c["dte"]


def best_contract(contracts):
    """(best, why_none). The passing contract with the highest annualized return;
    ties go to the nearer expiry, then the lower strike (less collateral).
    `contracts` may be a wider net than the rules (s138: 0.20-0.35 delta, any
    spread), so the reason for an empty result is the true one."""
    ok = [c for c in contracts if contract_reason(c) is None]
    if ok:
        ok.sort(key=lambda c: (-ann_return(c), c["dte"], c["strike"]))
        return ok[0], None
    if not contracts:
        return None, "IBKR returned no two-sided put quotes near 0.25-0.30 delta"
    live = [c for c in contracts if contract_reason(c) not in ("no live IBKR quote", "no two-sided market")]
    if not live:
        return None, "no contract passes: " + "; ".join(sorted({contract_reason(c) for c in contracts}))
    inband = [c for c in live if contract_reason(c) not in ("delta outside 0.25-0.30", DTE_REASON)]
    if not inband:
        ds = sorted(abs(c["delta"]) for c in live if c.get("delta") is not None)
        lo = max((d for d in ds if d < DELTA_MIN), default=None)
        hi = min((d for d in ds if d > DELTA_MAX), default=None)
        near = " / ".join("%.2f" % d for d in (lo, hi) if d is not None)
        return None, "no put in the 0.25-0.30 delta band" + (" (nearest %s)" % near if near else "")
    narrow = min(c["spread_pct"] for c in inband if c.get("spread_pct") is not None)
    return None, "spread 10%% of mid or wider (narrowest in the band %.0f%%)" % narrow


def target_expiries(expirations, today):
    """[(expiry, dte)] inside 30-60 days, and a reason when there are none."""
    out = []
    for e in expirations or ():
        d = (_d(e) - today).days
        if DTE_MIN <= d <= DTE_MAX:
            out.append((str(e)[:10], d))
    if out:
        return out, None
    near = sorted(((_d(e) - today).days, str(e)[:10]) for e in (expirations or ()) if (_d(e) - today).days > 0)
    before = [x for x in near if x[0] < DTE_MIN][-1:]
    after = [x for x in near if x[0] > DTE_MAX][:1]
    nb = ", ".join("%s is %d days" % (e[5:], d) for d, e in before + after)
    return [], "no expiry between %d and %d days" % (DTE_MIN, DTE_MAX) + (" (%s)" % nb if nb else "")


def rank(bests):
    """One per name, highest annualized return first."""
    return sorted(bests, key=lambda b: (-b["ann_return"], b["ticker"]))


def earnings_in_trade(upcoming, expiry):
    e = _d(expiry)
    return bool(upcoming and e and upcoming <= e)


# ---------------------------------------------------------------- database
def ensure_tables(conn):
    conn.executescript(TABLES_SQL)
    have = {r[1] for r in conn.execute("PRAGMA table_info(put_candidates)")}       # s173: tables made before
    for col, typ in (("price_condition", "TEXT"), ("pct_vs_200", "REAL")) + V3_TYPES:
        if col not in have:
            conn.execute("ALTER TABLE put_candidates ADD COLUMN %s %s" % (col, typ))
    have = {r[1] for r in conn.execute("PRAGMA table_info(put_runs)")}               # s174
    for col in ("screen_version", "light"):
        if col not in have:
            conn.execute("ALTER TABLE put_runs ADD COLUMN %s TEXT" % col)


def _latest_ivr_date(conn):
    r = conn.execute("SELECT MAX(date) FROM iv_history").fetchone()
    return r[0] if r else None


def _last_report(conn, ticker, today):
    """Latest known report date on or before today, from both stores."""
    cands = []
    r = conn.execute("SELECT next_earnings FROM watchlist WHERE ticker=?", (ticker,)).fetchone()
    if r and r[0] and _d(r[0]) and _d(r[0]) <= today:
        cands.append(_d(r[0]))
    r = conn.execute("SELECT MAX(earn_date) FROM earnings_history WHERE ticker=? AND earn_date<=?",
                     (ticker, today.isoformat())).fetchone()
    if r and r[0]:
        cands.append(_d(r[0]))
    return max(cands) if cands else None


def _next_report(conn, ticker, today):
    cands = []
    r = conn.execute("SELECT next_earnings FROM watchlist WHERE ticker=?", (ticker,)).fetchone()
    if r and r[0] and _d(r[0]) and _d(r[0]) >= today:
        cands.append(_d(r[0]))
    r = conn.execute("SELECT MIN(earn_date) FROM earnings_history WHERE ticker=? AND earn_date>=?",
                     (ticker, today.isoformat())).fetchone()
    if r and r[0]:
        cands.append(_d(r[0]))
    return min(cands) if cands else None      # the nearer of two disagreeing dates


def _ivr_text(ivr):
    """Whole number, unless rounding would hide which side of the 50 bar it is on
    (QQQ 49.5 printed "50, below 50", 2026-10-28)."""
    w = "%.0f" % ivr
    return w if (float(w) >= IVR_MIN) == (ivr >= IVR_MIN) else "%.1f" % ivr


def _names(conn):
    """(every name the list looks at, the approved funds): the active watchlist plus the funds."""
    names = [r[0] for r in conn.execute(
        "SELECT ticker FROM watchlist WHERE COALESCE(active,0)=1 ORDER BY ticker")]
    funds = {r[0] for r in conn.execute("SELECT ticker FROM approved_funds")}
    return sorted(set(names) | funds), funds


def premium_count(conn):
    """s163 (Russ 2026-11-20, for the Book's daily market read): of the names the desk may sell --
    graded A-C or an approved fund, the list's own universe -- how many have an IV rank at or above
    the bar on the latest morning reading, split into stocks and funds. Read-only, no network."""
    from helm import advice as A
    ivr_date = _latest_ivr_date(conn)
    names, _funds = _names(conn)
    out = {"as_of": ivr_date, "bar": IVR_MIN, "checked": 0, "rich": 0, "no_reading": 0,
           "stocks": {"checked": 0, "rich": 0}, "funds": {"checked": 0, "rich": 0}}
    for t in names:
        g = A._grade(conn, t)
        if g not in PASSING:
            continue
        r = conn.execute("SELECT iv_rank FROM iv_history WHERE ticker=? AND date=?",
                         (t, ivr_date)).fetchone() if ivr_date else None
        ivr = r[0] if r else None
        if ivr is None:
            out["no_reading"] += 1
            continue
        for d in (out, out["funds" if g == "FUND" else "stocks"]):
            d["checked"] += 1
            d["rich"] += int(ivr >= IVR_MIN)
    return out


def _iv(conn, t, ivr_date):
    """(iv_rank, iv_percentile, iv_current) of the morning reading, Nones when absent."""
    if not ivr_date:
        return None, None, None
    import sqlite3
    try:
        r = conn.execute("SELECT iv_rank, iv_percentile, iv_current FROM iv_history WHERE ticker=? AND date=?",
                         (t, ivr_date)).fetchone()
    except sqlite3.OperationalError:                   # a table with the rank alone (old self-test fixtures)
        r = conn.execute("SELECT iv_rank FROM iv_history WHERE ticker=? AND date=?", (t, ivr_date)).fetchone()
        r = (r[0], None, None) if r else None
    return tuple(r) if r else (None, None, None)


def bar_met(conn, t, ivr_date):
    """1/0/None: the name's options at or above the run's 'rich' bar (v3: IV percentile; v2: IV rank)."""
    ivr, ivp, _ = _iv(conn, t, ivr_date)
    if v3():
        return None if ivp is None else int(ivp >= _PS().IVP_MIN)
    return None if ivr is None else int(ivr >= IVR_MIN)


def below_bar(why):
    """True when a reject reason is the 'rich' bar alone (the index line reads such funds anyway)."""
    return bool(why) and why.startswith(("IV rank ", "IV percentile ")) and ", below " in why


def _PS():
    from helm import putscreen
    return putscreen


def screen(conn, today, tickers=None, light=None):
    """s174: the v3 screen (helm/putscreen) unless HELM_PUTS_V2=1 or the Book's watchlist can't be read,
    in which case the v2 screen below runs and the reason is returned in `problem`.
    Returns (checked, rejects, ivr_date, n_universe[, problem]) -- the 5th only from screen_run()."""
    return screen_run(conn, today, tickers, light)[:4]


def screen_run(conn, today, tickers=None, light=None):
    if not v3():
        return screen_v2(conn, today, tickers) + (None, "v2")
    PS = _PS()
    W = PS.read_watchlist(today=today)
    if "error" in W:
        return screen_v2(conn, today, tickers) + (W["error"] + " -- the old screen ran", "v2")
    from helm import advice as A
    vix = (light or {}).get("vix")
    ivr_date = _latest_ivr_date(conn)
    stale = (ivr_date is None) or ((today - _d(ivr_date)).days > IVR_STALE_DAYS)
    names, funds = _names(conn)
    if tickers:
        want = {t.upper() for t in tickers}
        names = [t for t in names if t in want] + sorted(want - set(names))
    checked, rejects = [], {}
    figs = PS.read_figures()
    for t in names:
        g = A._grade(conn, t)
        ivr, ivp, ivc = _iv(conn, t, ivr_date)
        if stale:
            rejects[t] = "IV reading is stale (latest %s)" % ivr_date
            continue
        if ivp is None:
            rejects[t] = "no IV reading on %s" % ivr_date
            continue
        wl = W["rows"].get(t)
        is_fund = t in funds or (wl or {}).get("type") == "fund"
        why = PS.screen1(is_fund, wl, ivp, ivc, vix, (figs.get(t) or {}).get("dvol"))
        if why:
            rejects[t] = why
            continue
        ok, line, upcoming = earnings_check(is_fund, _next_report(conn, t, today),
                                            _last_report(conn, t, today), today)
        if not ok:
            rejects[t] = line
            continue
        checked.append({"ticker": t, "grade": g, "iv_rank": ivr, "iv_pct": ivp, "iv_cur": ivc, "wl": wl,
                        "earn_line": line, "upcoming": upcoming})
    return checked, rejects, ivr_date, len(names), W.get("note"), "v3"


def screen_v2(conn, today, tickers=None):
    """(checked, rejects, ivr_date, n_universe). No network.
    checked: [{ticker, grade, iv_rank, earn_line, upcoming}]."""
    from helm import advice as A
    ivr_date = _latest_ivr_date(conn)
    stale = (ivr_date is None) or ((today - _d(ivr_date)).days > IVR_STALE_DAYS)
    names, funds = _names(conn)
    if tickers:
        want = {t.upper() for t in tickers}
        names = [t for t in names if t in want] + sorted(want - set(names))
    checked, rejects, n_universe = [], {}, 0
    for t in names:
        g = A._grade(conn, t)
        if g not in PASSING:
            rejects[t] = "grade %s -- not offered" % (g or "none")
            continue
        n_universe += 1
        r = conn.execute("SELECT iv_rank FROM iv_history WHERE ticker=? AND date=?",
                         (t, ivr_date)).fetchone() if ivr_date else None
        ivr = r[0] if r else None
        if stale:
            rejects[t] = "IV rank is stale (latest %s)" % ivr_date
            continue
        if ivr is None:
            rejects[t] = "no IV rank on %s" % ivr_date
            continue
        if ivr < IVR_MIN:
            rejects[t] = "IV rank %s, below 50" % _ivr_text(ivr)
            continue
        ok, line, upcoming = earnings_check(g == "FUND", _next_report(conn, t, today),
                                            _last_report(conn, t, today), today)
        if not ok:
            rejects[t] = line
            continue
        checked.append({"ticker": t, "grade": g, "iv_rank": ivr, "earn_line": line, "upcoming": upcoming})
    return checked, rejects, ivr_date, n_universe


NET_DELTA = (0.20, 0.35)          # the net cast before the rules, so reasons are true
NET_SPREAD = 10.0                 # fetch_chain_from_ibkr's threshold x100 = 1000%: keep every spread


def fetch_contracts(ticker, today=None):
    """Live puts straight from IBKR -- no Yahoo quotes (s138). Yahoo gives only
    the spot, the 14-day range and the listed expiries. (contracts, spot, err)."""
    from helm.cli import open_cmd as oc
    req, spot, err = _prepare(ticker, today)
    if req is None:
        return [], spot, err
    try:
        rows = oc.fetch_chain_from_ibkr(ticker, "PUT", req["target_exps"], spot, req["atr"], NET_DELTA[0],
                                        NET_DELTA[1], (DELTA_MIN, DELTA_MAX), spread_threshold=NET_SPREAD,
                                        strike_range=req["strike_range"], report_errors=True, borrow=req["borrow"])
    except oc.ChainReadError as e:                 # s149: say so, never "no quotes"
        return [], spot, str(e)
    return rows, spot, None


def batched():
    """s177: the put list reads its chains in batches; HELM_PUTS_SERIAL=1 reads one name at a time, as before."""
    return os.environ.get("HELM_PUTS_SERIAL") != "1"


def fetch_many(tickers, today=None):
    """s177: fetch_contracts for many names -- the same Yahoo look-ups one name at a time, then every
    chain on one IB Gateway connection in waves (open_cmd.fetch_chains_batched). {ticker: (rows, spot, err)}."""
    from helm.cli import open_cmd as oc
    out, reqs, spots = {}, [], {}
    for t in tickers:
        if t in out or t in spots:
            continue
        req, spot, err = _prepare(t, today)
        if req is None:
            out[t] = ([], spot, err)
        else:
            reqs.append(req)
            spots[t] = spot
    if reqs:
        got = oc.fetch_chains_batched(reqs)
        for r in reqs:
            rows, err = got[r["ticker"]]
            out[r["ticker"]] = (rows, spots[r["ticker"]], err)
    return out


def _prepare(ticker, today=None):
    """(request, spot, err): everything fetch_contracts works out before it asks IB Gateway. request is
    None when the name stops here (err says why)."""
    today = today or date.today()
    try:
        import yfinance as yf
        tk = yf.Ticker(ticker)
        spot = float(tk.fast_info.last_price)
        exps = tuple(tk.options)
    except Exception as e:
        return None, None, "price or expiries not read: %s" % str(e)[:80]
    exps_in, why = target_expiries(exps, today)
    if not exps_in:
        return None, spot, why
    atr = spot * 0.05
    try:
        h = tk.history(period="30d", interval="1d")
        if not h.empty and len(h) >= 14:
            a = float((h["High"] - h["Low"]).rolling(14).mean().iloc[-1])
            if a == a and a > 0:
                atr = a
    except Exception:
        pass
    from helm import strikewindow as SW   # s148: strikes from the stock's IV, not 3 x ATR
    rng = SW.delta_range(spot, SW.latest_iv(ticker, today), [d for _, d in exps_in], "PUT", SW.PUT_NET)
    return ({"ticker": ticker, "opt_type": "PUT", "target_exps": exps_in, "spot": spot, "atr": atr,
             "delta_min": NET_DELTA[0], "delta_max": NET_DELTA[1], "spread_threshold": NET_SPREAD,
             "strike_range": rng, "borrow": v3()}, spot, None)


def gateway_down(err):
    """s149: True when a fetch error means IB Gateway could not be read (not a market reason)."""
    return bool(err) and ("IB Gateway not reachable" in err or "IB Gateway connection lost" in err
                          or "chain read failed after connecting" in err)


def stop_rest(rejects, names_left, streak):
    """s149: mark the names after a stop. Returns the names the rerun should cover (the
    unreadable streak plus the rest), in order."""
    why = "not read: run stopped -- IB Gateway unreachable (%d names in a row)" % len(streak)
    for t in names_left:
        rejects[t] = why
    return list(streak) + list(names_left)


def _row(conn, ch, best, spot, b, db, figs=None, light=None):
    """One name's line from its chosen contract: sector, sizing against the limits, earnings, the 50% price."""
    from helm import sleeve as S
    from helm.bookview import _half_up
    t = ch["ticker"]
    sec, _ = S.sector_of(conn, t)
    n, binding, note = S.size("CSP", t, best["strike"] * 100.0, db=db, b=b)
    from helm import accountlimits as AL                        # s167: the smaller of HELM's and the account's
    n, binding, note = AL.apply("CSP", best["strike"] * 100.0, (n, binding, note),      # s169c: per name
                                ticker=t, strike=best["strike"], spot=spot)
    extra = {}
    if v3() and "wl" in ch:                                     # s174: the redesign's measures and size cuts
        PS = _PS()
        fig = (figs or {}).get(t.upper())
        oi, oi_read = best.get("oi"), bool(best.get("oi_read"))
        n2, oi_note = PS.oi_cut(n, oi or 0, oi_read)
        if n2 != n:
            n, binding, note = n2, "open_interest", oi_note
        before = n
        factor = (light or {}).get("factor", 1.0)
        n = PS.light_size(n, factor)
        if n != before:
            binding, note = "market_light", "market light %s: %d cut to %d" % (light["colour"], before, n)
        share = PS.crash_share(fig)
        hw, ht = PS.health(ch.get("wl"))
        hp, htx = PS.history(fig, spot, best["strike"], best["dte"])
        extra = {"iv_pct": ch.get("iv_pct"), "crash_share": share, "score": PS.score(ann_return(best), share),
                 "health_warn": hw, "health_text": ht, "history_pct": hp, "history_text": htx,
                 "trend_text": PS.trend_text(fig), "iv_minus_rv": PS.iv_vs_rv(ch.get("iv_cur"), fig),
                 "oi": oi if oi_read else None, "size_before_light": before,
                 "shortable_shares": best.get("shortable_shares")}
    earn = ch["earn_line"]
    if earnings_in_trade(ch["upcoming"], best["expiration"]):
        earn += " -- inside the trade"
    return {
        "ticker": t, "grade": ch["grade"], "sector": sec,
        "expiry": best["expiration"], "dte": best["dte"], "strike": best["strike"],
        "spot": spot, "bid": best["bid"], "ask": best["ask"], "mid": best["mid"],
        "spread_pct": best["spread_pct"], "delta": best.get("delta"),
        "gamma": best.get("gamma"), "theta": best.get("theta"), "vega": best.get("vega"),
        "iv": best.get("iv"), "iv_rank": ch["iv_rank"], "ann_return": ann_return(best),
        "collateral": best["strike"] * 100.0, "earnings": earn,
        "rest_price": _half_up(best["mid"] * (1 - PROFIT_TAKE)),
        "size_n": n, "size_binding": binding, "size_note": note, **extra,
    }


# ---------------------------------------------------------------- the index funds (s163)
# Russ, 2026-11-20: the broad index funds are read on every run WHATEVER their IV rank and the best
# is shown beside the list -- display only, to put a month of quoted index-put prices next to the
# stocks'. Nothing here changes the screen, the rejects, the ranking or the sizing of the list.
INDEX_BUCKET = "US equity index"


def index_names(conn):
    try:
        return [r[0] for r in conn.execute(
            "SELECT ticker FROM approved_funds WHERE bucket=? ORDER BY ticker", (INDEX_BUCKET,))]
    except Exception:
        return []


def index_rows(conn, today, rejects, bests, fetch, b, db, ivr_date, tickers=None, stopped=None, figs=None, light=None):
    """One entry per broad index fund. A fund already on the list is copied (never read twice); one the
    IV-rank bar left off is read now, under the same contract rules (delta, days, spread); any other
    reason it was left off is kept as its note. Reads `rejects` and `bests`, changes neither."""
    from helm import advice as A
    want = {t.upper() for t in tickers} if tickers else None
    on_list = {r["ticker"]: r for r in bests}
    out = []
    for t in index_names(conn):
        if want is not None and t not in want:
            continue
        if t in on_list:
            out.append(dict(on_list[t], bar_met=1, note=None))
            continue
        ivr = _iv(conn, t, ivr_date)[0]
        base = {"ticker": t, "iv_rank": ivr, "bar_met": bar_met(conn, t, ivr_date)}
        why = rejects.get(t) or "not on the run"
        if not below_bar(why):
            out.append(dict(base, note=why))        # stale or missing IV rank, grade, spread, chain not read ...
            continue
        if stopped:
            out.append(dict(base, note="not read: run stopped -- IB Gateway unreachable"))
            continue
        rows, spot, err = fetch(t)
        if err:
            out.append(dict(base, note=err if err.startswith("no expiry") else "chain not read: %s" % err))
            continue
        best, w = best_contract_oi(rows) if light is not None else best_contract(rows)
        if best is None:
            out.append(dict(base, note=w))
            continue
        _ok, line, upcoming = earnings_check(True, None, None, today)
        ch = {"ticker": t, "grade": A._grade(conn, t), "iv_rank": ivr, "earn_line": line, "upcoming": upcoming}
        out.append(dict(_row(conn, ch, best, spot, b, db), bar_met=0, note=None))
    return out


def index_best(rows):
    """The index fund shown: the one with a contract and the highest yearly return, or None."""
    have = [x for x in (rows or []) if x.get("strike") is not None and x.get("ann_return") is not None]
    return max(have, key=lambda x: x["ann_return"]) if have else None


def build(conn, today, tickers=None, fetch=fetch_contracts, book=None, db=None):
    """Run the rules. Returns the run dict (not yet recorded)."""
    from helm import sleeve as S
    from helm.bookview import _half_up
    light, light_problem, figs = None, None, None
    if v3():
        light, light_problem = _light(conn)
        figs = _PS().read_figures()
    checked, rejects, ivr_date, n_universe, screen_problem, screen_ver = screen_run(conn, today, tickers, light)
    if screen_ver != "v3":
        light, figs = None, None
    b = book if book is not None else S.book()
    if fetch is fetch_contracts and batched():  # s177: every chain this run reads, read up front in batches
        want = {t.upper() for t in tickers} if tickers else None
        names = [c["ticker"] for c in checked]
        names += [t for t in index_names(conn) if t not in names and (want is None or t in want)
                  and below_bar(rejects.get(t) or "not on the run")]
        pre = fetch_many(names, today)
        fetch = lambda t: pre[t] if t in pre else fetch_contracts(t, today)
    bests = []
    streak, stopped = [], None
    for i, ch in enumerate(checked):
        t = ch["ticker"]
        rows, spot, err = fetch(t)
        if err:
            rejects[t] = err if err.startswith("no expiry") else "chain not read: %s" % err
            streak = streak + [t] if gateway_down(err) else []
            if len(streak) >= GATEWAY_STOP_AFTER:
                stopped = stop_rest(rejects, [c["ticker"] for c in checked[i + 1:]], streak)
                break
            continue
        streak = []
        best, why = best_contract_oi(rows) if screen_ver == "v3" else best_contract(rows)
        if best is None:
            rejects[t] = why
            continue
        if screen_ver == "v3":                  # s174: hard to borrow -> off (IB's shares available)
            why = _PS().borrow_reason(best.get("shortable_shares"))
            if why:
                rejects[t] = why
                continue
        bests.append(_row(conn, ch, best, spot, b, db, figs, light))
    ranked, firsts = [], {}
    for r in (rank_v3(bests) if screen_ver == "v3" else rank(bests)):   # one per COMPANY (s140)
        k = S.name_key(r["ticker"])
        if k in firsts:
            rejects[r["ticker"]] = ("same company as %s, which ranks higher -- one put per company"
                                    % firsts[k])
            continue
        firsts[k] = r["ticker"]
        ranked.append(r)
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    cond_problem = None
    try:                                        # s173: the Book's price condition on every line -- display only
        from helm import pricecond as PC
        cond, cond_problem = PC.conditions([r["ticker"] for r in ranked])
    except Exception as e:                      # noqa: BLE001 -- never costs the list
        cond, cond_problem = {}, "the price condition was not read (%s)" % str(e)[:80]
    for r in ranked:
        r["price_condition"], r["pct_vs_200"] = cond.get(r["ticker"], ("table not read", None))
    try:                                        # s163: display only -- never costs the list
        index = index_rows(conn, today, rejects, bests, fetch, b, db, ivr_date, tickers, stopped, figs, light)
        rk = {r["ticker"]: r["rank"] for r in ranked}
        for x in index:
            x["rank"] = rk.get(x["ticker"])
    except Exception as e:
        index = [{"ticker": "INDEX", "bar_met": None, "note": "index funds not read: %s" % str(e)[:80]}]
    return {"id": "puts_" + uuid.uuid4().hex[:12],
            "run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "rule_version": RULE_VERSION if screen_ver == "v3" else RULE_VERSION_V2, "ivr_date": ivr_date,
            "market_open": _market_open(), "n_universe": n_universe,
            "n_checked": len(checked), "n_found": len(ranked),
            "sleeve_free": b["share"] - b["used"], "rejects": rejects,
            "candidates": ranked, "stopped": stopped, "index": index, "cond_problem": cond_problem,
            "screen_version": screen_ver, "screen_problem": screen_problem,
            "light": _light_text(light) if screen_ver == "v3" else None, "light_problem": light_problem}


def _light(conn):
    """(light, problem): the Book's market light now; if unreadable, the last recorded run's colour
    (a stale light keeps its last colour); none recorded -> normal, with the problem said."""
    PS = _PS()
    L = PS.read_light()
    if "error" not in L:
        return L, None
    try:
        r = conn.execute("SELECT light FROM put_runs WHERE light IS NOT NULL ORDER BY run_at DESC LIMIT 1").fetchone()
    except Exception:                                  # noqa: BLE001 -- an unmigrated table
        r = None
    if r and r[0]:
        c = r[0].split()[0]
        if c in PS.LIGHT_FACTOR:
            return {"colour": c, "factor": PS.LIGHT_FACTOR[c], "ratio": None, "vix": None, "call": None,
                    "day": None}, L["error"] + " -- the last colour kept"
    return {"colour": "normal", "factor": 1.0, "ratio": None, "vix": None, "call": None, "day": None}, \
        L["error"] + " -- no light applied"


def _light_text(L):
    if not L:
        return None
    t = L["colour"]
    if L.get("ratio") is not None:
        t += " %.3f" % L["ratio"]
    if L.get("day"):
        t += " (%s)" % L["day"]
    return t


def best_contract_oi(contracts):
    """v3: best_contract among contracts with enough open interest (when the reader returned it)."""
    PS = _PS()
    keep = [c for c in contracts if PS.oi_reason(c.get("oi"), c.get("oi_read")) is None]
    best, why = best_contract(keep)
    if best is None and len(keep) < len(contracts):
        b2, _ = best_contract(contracts)
        if b2 is not None:
            return None, "open interest under %d at every strike that passes" % PS.OI_MIN
    return best, why


def rank_v3(bests):
    """s174: premium per dollar of crash budget, highest first."""
    return sorted(bests, key=lambda b: (-(b.get("score") or 0), -b["ann_return"], b["ticker"]))


def _market_open():
    try:
        from helm.cli.check_cmd import is_market_open
        return 1 if is_market_open() else 0
    except Exception:
        return None


CAND_COLS = ("ticker", "rank", "grade", "sector", "expiry", "dte", "strike", "spot", "bid", "ask",
             "mid", "spread_pct", "delta", "gamma", "theta", "vega", "iv", "iv_rank", "ann_return",
             "collateral", "earnings", "rest_price", "size_n", "size_binding", "size_note")
INDEX_COLS = ("ticker", "bar_met", "note") + CAND_COLS[1:]      # s163: put_index's columns
COND_COLS = ("price_condition", "pct_vs_200")                    # s173: put_candidates only
V3_TYPES = (("iv_pct", "REAL"), ("crash_share", "REAL"), ("score", "REAL"), ("health_warn", "TEXT"),
            ("health_text", "TEXT"), ("history_pct", "REAL"), ("history_text", "TEXT"), ("trend_text", "TEXT"),
            ("iv_minus_rv", "REAL"), ("oi", "INTEGER"), ("size_before_light", "INTEGER"),
            ("shortable_shares", "INTEGER"))
V3_COLS = tuple(c for c, _ in V3_TYPES)                          # s174: put_candidates only


def record(conn, run, note=None):
    ensure_tables(conn)
    conn.execute("INSERT INTO put_runs (id, run_at, rule_version, ivr_date, market_open, n_universe, "
                 "n_checked, n_found, sleeve_free, rejects_json, note, screen_version, light) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (run["id"], run["run_at"], run["rule_version"], run["ivr_date"], run["market_open"],
                  run["n_universe"], run["n_checked"], run["n_found"], run["sleeve_free"],
                  json.dumps(run["rejects"], sort_keys=True), note, run.get("screen_version"), run.get("light")))
    cols = CAND_COLS + COND_COLS + V3_COLS
    for c in run["candidates"]:
        conn.execute("INSERT INTO put_candidates (run_id, %s) VALUES (?, %s)" % (
            ", ".join(cols), ", ".join("?" * len(cols))),
            (run["id"],) + tuple(c.get(k) for k in cols))
    for x in run.get("index") or []:             # s163
        conn.execute("INSERT INTO put_index (run_id, %s) VALUES (?, %s)" % (
            ", ".join(INDEX_COLS), ", ".join("?" * len(INDEX_COLS))),
            (run["id"],) + tuple(x.get(k) for k in INDEX_COLS))
    conn.commit()


def latest(conn):
    """The newest recorded run with its candidates, or None. Read-only (the board's reader)."""
    has = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='put_runs'").fetchone()
    if not has:
        return None
    rh = {x[1] for x in conn.execute("PRAGMA table_info(put_runs)")}                 # s174
    extra = tuple(k for k in ("screen_version", "light") if k in rh)
    keys = ("id", "run_at", "rule_version", "ivr_date", "market_open", "n_universe", "n_checked",
            "n_found", "sleeve_free", "rejects_json", "note") + extra
    r = conn.execute("SELECT %s FROM put_runs ORDER BY run_at DESC, rowid DESC LIMIT 1" % ", ".join(keys)).fetchone()
    if not r:
        return None
    run = dict(zip(keys, tuple(r)))
    run["rejects"] = json.loads(run.pop("rejects_json") or "{}")
    have = {x[1] for x in conn.execute("PRAGMA table_info(put_candidates)")}        # s173: read-only readers
    cols = CAND_COLS + tuple(k for k in COND_COLS + V3_COLS if k in have)             # of an unmigrated table
    run["candidates"] = [dict(zip(cols, tuple(x))) for x in conn.execute(
        "SELECT %s FROM put_candidates WHERE run_id=? ORDER BY rank" % ", ".join(cols), (run["id"],))]
    run["index"] = []                            # s163: runs before the index line have none
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='put_index'").fetchone():
        run["index"] = [dict(zip(INDEX_COLS, tuple(x))) for x in conn.execute(
            "SELECT %s FROM put_index WHERE run_id=? ORDER BY ticker" % ", ".join(INDEX_COLS), (run["id"],))]
    return run


def earnings_short(line):
    """The table's compact form of the stored earnings line."""
    import re
    if not line:
        return ""
    if line.startswith("fund"):
        return "fund"
    inside = line.endswith("inside the trade")
    m = re.match(r"earnings (\d{4}-(\d\d-\d\d)) \((\d+) days\)", line)
    if m:
        return "%s (%sd)%s" % (m.group(2), m.group(3), " in trade" if inside else "")
    m = re.match(r"last reported \d{4}-(\d\d-\d\d)", line)
    if m:
        return "reported %s" % m.group(1)
    return line


def decision_text(c):
    from helm.accountlimits import both              # s167: HELM's and the account's sizes, side by side
    h, a = both(c)
    pair = "" if h is None else " (HELM %d, account %s)" % (h, "none" if a is None else a)
    if c.get("size_n"):
        return "%d contract%s fit the limits%s" % (c["size_n"], "" if c["size_n"] == 1 else "s", pair)
    lab = {"sleeve_total": "sleeve full", "sleeve_name": "name over 20%",
           "sleeve_sector": "sector over 30%", "account": "over the account's limits",
           "account_strike": "no size at this strike -- the crash loss is over the account's limit",   # s169c
           "account_stale": "account limits stale", "account_missing": "account limits not readable"
           }.get(c.get("size_binding"), "no room")
    return "would be declined: " + lab


def fitting(cands, n=FIT_N):
    """s153 (Russ 2026-11-06): the highest-ranked names BELOW the top 5 that the limits size at
    one contract or more, up to n, in rank order -- shown only when some of the top 5 are declined
    (otherwise the top 5 already is the list). Display only: ranking, rules and sizing unchanged.
    `cands` is a run's candidates in rank order (as `latest` and `run` return them)."""
    top = cands[:TOP_N]
    if all(c.get("size_n") for c in top):
        return []
    return [c for c in cands[TOP_N:] if c.get("size_n")][:n]


def declined_summary(cands):
    """s153: how many ranked names the limits declined, by limit -- e.g.
    "26 declined by the limits: 24 sector over 30%, 2 name over 20%". "" when none."""
    from collections import Counter
    cnt = Counter(decision_text(c).replace("would be declined: ", "")
                  for c in cands if not c.get("size_n"))
    if not cnt:
        return ""
    return "%d declined by the limits: %s" % (
        sum(cnt.values()), ", ".join("%d %s" % (k, lab) for lab, k in cnt.most_common()))


# ---------------------------------------------------------------- self-test
def _selftest():
    import sqlite3, tempfile, os
    os.environ.setdefault("HELM_ACCOUNT_LIMITS", "off")   # s167: this self-test is HELM's own sizing
    _v2_was = os.environ.get("HELM_PUTS_V2")
    os.environ["HELM_PUTS_V2"] = "1"                      # s174: these checks are the v2 rules; v3's are _selftest_v3
    fails = []

    def ok(cond, msg):
        print(("  ok   " if cond else "  FAIL ") + msg)
        if not cond:
            fails.append(msg)

    T = date(2026, 10, 28)
    # s153: fitting() / declined_summary()
    _c = lambda r, n, b=None: {"rank": r, "size_n": n, "size_binding": b}
    _all = [_c(1, 0, "sleeve_sector"), _c(2, 2), _c(3, 0, "sleeve_name"), _c(4, 0, "sleeve_sector"),
            _c(5, 1), _c(6, 0, "sleeve_sector"), _c(7, 3), _c(8, 1), _c(9, 0, "sleeve_total"),
            _c(10, 1), _c(11, 1), _c(12, 1), _c(13, 4)]
    ok([c["rank"] for c in fitting(_all)] == [7, 8, 10, 11, 12], "fitting: the 5 fitting names below the top 5, in rank order")
    ok(fitting([_c(i, 1) for i in range(1, 9)]) == [], "fitting: none shown when the whole top 5 fits")
    ok([c["rank"] for c in fitting(_all[:8])] == [7, 8], "fitting: fewer than 5 available -> all of them")
    ok(fitting([_c(1, 0, "sleeve_sector")]) == [], "fitting: nothing below the top 5 -> empty")
    ok(declined_summary(_all) == "5 declined by the limits: 3 sector over 30%, 1 name over 20%, 1 sleeve full",
       "declined_summary counts every declined name by limit")
    ok(declined_summary([_c(1, 1)]) == "", "declined_summary empty when nothing is declined")
    # earnings
    ok(earnings_check(True, None, None, T)[0], "a fund passes with no earnings date")
    ok(not earnings_check(False, "2026-11-07", None, T)[0], "earnings in 10 days vetoes (10 counts)")
    ok(earnings_check(False, "2026-11-08", None, T)[0], "earnings in 11 days passes")
    ok(not earnings_check(False, None, None, T)[0], "no date at all fails closed")
    ok(earnings_check(False, None, "2026-08-29", T)[0], "reported 60 days ago passes")
    ok(not earnings_check(False, None, "2026-08-28", T)[0], "reported 61 days ago fails closed")
    ok(earnings_check(False, "2026-10-21", "2026-10-21", T)[0] is True, "a passed 'next' date reads as last reported")
    ok("reliable" in earnings_check(False, None, "2026-07-01", T)[1], "the fail-closed reason names the problem")
    # contract rules
    base = {"source": "ibkr", "bid": 1.0, "ask": 1.05, "delta": 0.27, "dte": 35, "spread_pct": 4.9,
            "mid": 1.03, "strike": 100.0, "expiration": "2026-12-04"}
    ok(contract_reason(base) is None, "a contract inside every rule passes")
    ok(contract_reason({**base, "delta": 0.30}) is None, "0.30 delta is included")
    ok(contract_reason({**base, "delta": 0.25}) is None, "0.25 delta is included")
    ok(contract_reason({**base, "delta": 0.301}) is not None, "0.301 delta fails")
    ok(contract_reason({**base, "delta": 0.249}) is not None, "0.249 delta fails")
    ok(contract_reason({**base, "spread_pct": 10.0}) is not None, "a 10.0% spread fails")
    ok(contract_reason({**base, "spread_pct": 9.9}) is None, "a 9.9% spread passes")
    ok(contract_reason({**base, "dte": 29}) is not None and contract_reason({**base, "dte": 61}) is not None
       and contract_reason({**base, "dte": 46}) is None, "29 and 61 days fail; 46 passes (s149: 30-60)")
    ok(contract_reason({**base, "source": "yfinance"}) is not None, "a Yahoo-only quote fails")
    ok(contract_reason({**base, "delta": None}) is not None, "no delta fails closed")
    # choice and ranking
    a = {**base, "mid": 1.00, "strike": 100.0, "dte": 35}
    b2 = {**base, "mid": 1.30, "strike": 100.0, "dte": 42}
    bad = {**base, "mid": 5.0, "spread_pct": 15.0}
    best, _ = best_contract([a, b2, bad])
    ok(best is b2, "the highest annualized return wins; a wider-spread richer one is skipped")
    ok(abs(ann_return(b2) - 1.30 / 100 * 365 / 42) < 1e-12, "annualized return = mid/strike x 365/DTE")
    ok(best_contract([bad])[0] is None and "spread" in best_contract([bad])[1], "no passing contract says why")
    ok("narrowest in the band 15%" in best_contract([bad, {**bad, "spread_pct": 22.0}])[1],
       "too-wide names give the narrowest spread in the band")
    why = best_contract([{**base, "delta": 0.20}, {**base, "delta": 0.22}, {**base, "delta": 0.33}, {**base, "delta": 0.35}])[1]
    ok(why == "no put in the 0.25-0.30 delta band (nearest 0.22 / 0.33)", "an empty band names the nearest deltas: %s" % why)
    ok(best_contract([])[1].startswith("IBKR returned no"), "an empty chain says IBKR returned nothing")
    ok(best_contract([{**base, "source": "yfinance"}])[1] == "no contract passes: no live IBKR quote",
       "a Yahoo-only chain still fails closed")
    ex, why = target_expiries(["2026-11-20", "2026-12-18"], T)
    ok([e for e, _ in ex] == ["2026-12-18"] and why is None,
       "s149: a monthly 51 days out is now inside the window: %s %s" % (ex, why))
    ex, why = target_expiries(["2026-11-20", "2027-01-15"], T)
    ok(ex == [] and why == "no expiry between 30 and 60 days (11-20 is 23 days, 01-15 is 79 days)",
       "monthly-only names say which expiries miss: %s" % why)
    ex, _ = target_expiries(["2026-11-26", "2026-11-27", "2026-12-12", "2026-12-27", "2026-12-28"], T)
    ok([d for _, d in ex] == [30, 45, 60], "29 days out, 30 and 60 in, 61 out: %s" % [d for _, d in ex])
    ok(contract_reason({**base, "dte": 60}) is None and contract_reason({**base, "dte": 61}) == "outside 30-60 days"
       and contract_reason({**base, "dte": 29}) == "outside 30-60 days", "a contract at 60 days passes; 29 and 61 fail")
    r = rank([{"ticker": "X", "ann_return": .1}, {"ticker": "Y", "ann_return": .3}, {"ticker": "Z", "ann_return": .2}])
    ok([x["ticker"] for x in r] == ["Y", "Z", "X"], "ranked by annualized return")
    ok(earnings_in_trade(date(2026, 12, 1), "2026-12-04") and not earnings_in_trade(date(2026, 12, 5), "2026-12-04"),
       "earnings inside the trade is spotted")

    # end to end on a tiny database, no network
    tmp = os.path.join(tempfile.mkdtemp(), "t.db")
    conn = sqlite3.connect(tmp)
    conn.executescript("""
      CREATE TABLE watchlist (ticker TEXT, active INTEGER, next_earnings TEXT, sector TEXT, exposure_group TEXT);
      CREATE TABLE approved_funds (ticker TEXT, bucket TEXT);
      CREATE TABLE ownership_quality (ticker TEXT, date TEXT, grade TEXT, updated_at TEXT);
      CREATE TABLE iv_history (ticker TEXT, date TEXT, iv_rank REAL);
      CREATE TABLE earnings_history (ticker TEXT, earn_date TEXT);
    """)
    for t, ne, g, ivr in [("AAA", "2026-12-20", "B", 60), ("BBB", "2026-11-03", "A", 70),
                          ("CCC", None, "C", 80), ("DDD", "2026-12-20", "D", 90),
                          ("EEE", "2026-12-20", "B", 40), ("FFF", "2026-10-21", "B", 55),
                          ("GGG", "2026-12-20", "A", 65)]:
        conn.execute("INSERT INTO watchlist VALUES (?,1,?,'Tech',NULL)", (t, ne))
        conn.execute("INSERT INTO ownership_quality VALUES (?,'2026-10-24',?,'x')", (t, g))
        conn.execute("INSERT INTO iv_history VALUES (?,'2026-10-28',?)", (t, ivr))
    conn.execute("INSERT INTO approved_funds VALUES ('XLV','Healthcare')")
    conn.execute("INSERT INTO iv_history VALUES ('XLV','2026-10-28',63)")
    checked, rej, ivd, nu = screen(conn, T)
    names = sorted(c["ticker"] for c in checked)
    ok(names == ["AAA", "FFF", "GGG", "XLV"], "screen keeps A-C/FUND, IVR>=50, earnings ok: %s" % names)
    ok("in 6 days" in rej["BBB"] and "reliable" in rej["CCC"] and "grade D" in rej["DDD"] and "below 50" in rej["EEE"],
       "each left-off name carries its reason")
    ok(nu == 7, "universe counts graded A-C and funds (7)")

    chains = {"AAA": [{**base, "mid": 1.0}], "FFF": [{**base, "mid": 2.0}], "GGG": [{**base, "spread_pct": 12.0}],
              "XLV": [{**base, "mid": 1.5, "strike": 140.0}]}
    import helm.sleeve as S
    _nk = S.name_key
    S.name_key = lambda t: "AAA + FFF" if t in ("AAA", "FFF") else t      # a pretend share-class pair
    try:
        _so0 = S.sector_of
        S.sector_of = lambda c, t: ("Tech", "test")
        fb0 = {"share": 300000.0, "used": 0.0, "name_cap": 60000.0, "sector_cap": 90000.0,
               "by_name": {}, "by_sector": {}}
        run0 = build(conn, T, fetch=lambda t: (chains.get(t, []), 100.0, None), book=fb0, db=tmp)
    finally:
        S.name_key = _nk
        S.sector_of = _so0
    ok([c["ticker"] for c in run0["candidates"]] == ["FFF", "XLV"]
       and run0["rejects"].get("AAA") == "same company as FFF, which ranks higher -- one put per company",
       "one put per company: the lower share class is left off with the reason: %s %s"
       % ([c["ticker"] for c in run0["candidates"]], run0["rejects"].get("AAA")))
    fake_book = {"share": 300000.0, "used": 298000.0, "name_cap": 60000.0, "sector_cap": 90000.0,
                 "by_name": {}, "by_sector": {}}
    import helm.sleeve as S
    _so = S.sector_of
    S.sector_of = lambda c, t: ("Tech", "test")
    try:
        run = build(conn, T, fetch=lambda t: (chains.get(t, []), 100.0, None), book=fake_book, db=tmp)
    finally:
        S.sector_of = _so
    tick = [c["ticker"] for c in run["candidates"]]
    ok(tick == ["FFF", "XLV", "AAA"], "end to end: ranked one per name: %s" % tick)
    ok("spread" in run["rejects"]["GGG"], "a name with no passing contract is left off with the reason")
    ok(all(c["size_n"] == 0 and decision_text(c) == "would be declined: sleeve full" for c in run["candidates"]),
       "a full sleeve marks every line 'would be declined: sleeve full'")
    ok(run["candidates"][0]["rest_price"] == 1.0, "the 50% resting price is half the mid")
    record(conn, run)
    back = latest(conn)
    ok(back["id"] == run["id"] and [c["ticker"] for c in back["candidates"]] == tick
       and back["rejects"] == run["rejects"], "recorded and read back unchanged")
    ok(earnings_short("earnings 2026-12-02 (35 days) -- inside the trade") == "12-02 (35d) in trade"
       and earnings_short("last reported 2026-10-27; next not known (about 2027-01-26)") == "reported 10-27"
       and earnings_short("fund -- no earnings") == "fund", "the compact earnings column")
    # s163: the index funds and the premium count
    ok(run["index"] == [] and back["index"] == [], "no broad index fund approved -> no index rows, recorded and read back")
    pc = premium_count(conn)
    ok(pc == {"as_of": "2026-10-28", "bar": 50.0, "checked": 7, "rich": 6, "no_reading": 0,
              "stocks": {"checked": 6, "rich": 5}, "funds": {"checked": 1, "rich": 1}},
       "premium count: 7 sellable names read, 6 at or above the bar (grade D left out): %s" % pc)
    for t, ivr in (("SPY", 35), ("QQQ", 61), ("DIA", 50), ("IWM", None)):
        conn.execute("INSERT INTO approved_funds VALUES (?, 'US equity index')", (t,))
        if ivr is not None:
            conn.execute("INSERT INTO iv_history VALUES (?,'2026-10-28',?)", (t, ivr))
    pc = premium_count(conn)
    ok((pc["checked"], pc["rich"], pc["no_reading"], pc["funds"]) == (10, 8, 1, {"checked": 4, "rich": 3}),
       "premium count: 50 counts as rich, 35 does not, a fund with no reading is counted apart: %s" % pc)
    chains2 = dict(chains, SPY=[{**base, "mid": 0.9, "strike": 650.0}], QQQ=[{**base, "mid": 9.0, "strike": 600.0}],
                   DIA=[{**base, "spread_pct": 12.0}])
    calls = []
    def _f(t):
        calls.append(t)
        return (chains2.get(t, []), 100.0, None)
    S.sector_of = lambda c, t: ("Tech", "test")
    try:
        run2 = build(conn, T, fetch=_f, book=dict(fake_book, used=0.0), db=tmp)
        run_old = build(conn, T, fetch=lambda t: (chains2.get(t, []), 100.0, None), book=dict(fake_book, used=0.0), db=tmp)
    finally:
        S.sector_of = _so
    ix = {x["ticker"]: x for x in run2["index"]}
    ok(sorted(ix) == ["DIA", "IWM", "QQQ", "SPY"], "one index row per broad index fund: %s" % sorted(ix))
    ok(ix["SPY"]["bar_met"] == 0 and ix["SPY"]["strike"] == 650.0 and ix["SPY"]["rank"] is None
       and run2["rejects"]["SPY"] == "IV rank 35, below 50" and "SPY" not in [c["ticker"] for c in run2["candidates"]],
       "a fund under the bar is read and shown, and stays off the list with its reason")
    ok(ix["QQQ"]["bar_met"] == 1 and ix["QQQ"]["rank"] == [c["rank"] for c in run2["candidates"] if c["ticker"] == "QQQ"][0],
       "a fund over the bar is copied from the list with its rank")
    ok(calls.count("QQQ") == 1 and calls.count("SPY") == 1, "no chain is read twice: %s" % calls)
    ok(ix["DIA"].get("strike") is None and "spread" in ix["DIA"]["note"] and ix["DIA"]["bar_met"] == 1,
       "a fund the list left off for its spread keeps that reason, no contract")
    ok(ix["IWM"].get("strike") is None and ix["IWM"]["bar_met"] is None and "no IV rank" in ix["IWM"]["note"],
       "a fund with no IV rank is not read: %s" % ix["IWM"]["note"])
    ok(index_best(run2["index"])["ticker"] == "QQQ" and index_best([ix["DIA"], ix["IWM"]]) is None,
       "the fund shown is the one with the highest yearly return; none when no contract")
    ok([(c["ticker"], c["rank"], c["size_n"]) for c in run2["candidates"]] ==
       [(c["ticker"], c["rank"], c["size_n"]) for c in run_old["candidates"]] and run2["rejects"] == run_old["rejects"]
       and (run2["n_universe"], run2["n_checked"], run2["n_found"]) == (run_old["n_universe"], run_old["n_checked"], run_old["n_found"]),
       "the list, its ranks, sizes, rejects and counts are the same on a second run")
    record(conn, run2)
    back2 = latest(conn)
    ok(back2["index"] == sorted(({k: x.get(k) for k in INDEX_COLS} for x in run2["index"]), key=lambda x: x["ticker"]),
       "index rows recorded and read back unchanged")
    S.sector_of = lambda c, t: ("Tech", "test")
    try:
        run3 = build(conn, T, tickers=["AAA"], fetch=_f, book=dict(fake_book, used=0.0), db=tmp)
        def _boom(t):
            if t == "SPY":
                raise RuntimeError("boom")
            return (chains2.get(t, []), 100.0, None)
        run4 = build(conn, T, fetch=_boom, book=dict(fake_book, used=0.0), db=tmp)
    finally:
        S.sector_of = _so
    ok(run3["index"] == [], "a partial run that names no index fund has no index rows")
    ok([c["ticker"] for c in run4["candidates"]] == [c["ticker"] for c in run2["candidates"]]
       and len(run4["index"]) == 1 and "not read" in run4["index"][0]["note"],
       "a failure reading an index fund never costs the list: %s" % run4["index"])
    ok(_ivr_text(49.5) == "49.5" and _ivr_text(49.4) == "49" and _ivr_text(38.0) == "38",
       "an IV rank that rounds up to the bar keeps its decimal (49.5, not 50)")
    if _v2_was is None:
        del os.environ["HELM_PUTS_V2"]
    else:
        os.environ["HELM_PUTS_V2"] = _v2_was
    print("\n%d failed" % len(fails) if fails else "\nall passed")
    return not fails


if __name__ == "__main__":
    import sys
    sys.exit(0 if _selftest() else 1)
