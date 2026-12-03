"""helm/pricecond.py -- the condition of a name's price: the Book of Books' sorting, on HELM's put list (s173).

Russ, 2026-11-30 (standing rules, "Decided 2026-11-30 evening"): the Book owns how a name is sorted -- steady / mixed /
fallen / too new, published per name in for-desks/prices/figures.csv (`price_condition`) -- and HELM owns the list.
HELM groups its put list by it and keeps no copy of the lines: read fresh at every run, like every figure from that
folder. Shown, never a gate: no name comes off and nothing is re-ranked for its group; every run records the group.
A stale table never sorts a list: more than one trading day behind the last close -> the list ungrouped, with a
warning; one name's row behind the rest -> that name alone, under "price table behind".
The same-bet line is HELM's own count (the watchlist's exposure group) until the Book publishes `same_bet_group`.
Read-only. Nothing here writes anything."""
from __future__ import annotations

import csv
from collections import Counter

GROUPS = ("steady", "mixed", "fallen", "too new")
BEHIND = "price table behind"
MISSING = "not in the Book's table"
STALE = "table stale"
UNREAD = "table not read"
ORDER = GROUPS + (BEHIND, MISSING)
PER_GROUP = 3                  # the best three that fit, in each group (Russ, 2026-11-30)
SAME_BET_TOP = 12              # the same-bet count looks at the top 12 on the list
SAME_BET_MIN = 3               # below three of a kind it says nothing
LABELS = {"AI_SEMI": "chips and AI hardware", "SOFTWARE_PLATFORM": "software and platforms", "ENERGY": "energy",
          "MATERIALS": "materials", "CONSUMER_DISC": "consumer discretionary", "BANKS_PAYMENTS": "banks and payments",
          "CONSUMER_STAPLES": "consumer staples", "PHARMA": "pharma", "HEALTH_SERVICES": "health services",
          "AEROSPACE_DEFENCE": "aerospace and defence", "INDUSTRIAL_TRANSPORT": "industrials and transport",
          "UTILITIES_POWER": "utilities and power", "REAL_ESTATE": "real estate", "HOUSING": "housing"}
WARN = {STALE: "the Book's price table was more than a trading day old at this run, so the list is not grouped",
        UNREAD: "the Book's price table could not be read at this run, so the list is not grouped"}


def path():
    from helm import accountlimits as AL
    return AL.figures_path()


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_table(p=None):
    """{"rows": {TICKER: {condition, vs200, as_of}}, "as_of": the newest row's day} or {"error": why}."""
    p = p or path()
    try:
        with open(p, newline="", encoding="utf-8-sig") as handle:
            rd = csv.DictReader(handle)
            cols, rows = rd.fieldnames or [], list(rd)
    except OSError as e:
        return {"error": "the Book's price table could not be read (%s)" % type(e).__name__}
    if "price_condition" not in cols:
        return {"error": "the Book's price table has no price_condition column"}
    out = {}
    for r in rows:
        t = (r.get("ticker") or "").strip().upper()
        if t:
            out[t] = {"condition": (r.get("price_condition") or "").strip().lower() or None,
                      "vs200": _f(r.get("pct_vs_ma_200")), "as_of": (r.get("as_of") or "").strip()[:10] or None}
    return {"rows": out, "as_of": max((v["as_of"] for v in out.values() if v["as_of"]), default=None)}


def sessions_behind(day, now=None):
    """Trading sessions that closed after `day` and by `now` -- 0 when `day` is the last close. None if the calendar
    can't say (then the table is used, as the other tools run when the calendar can't answer)."""
    from helm import market_calendar as MC
    cal = MC._calendar()
    if cal is None or not day:
        return None
    try:
        import pandas as pd
        now = MC._as_et(now)
        start = pd.Timestamp(day) + pd.Timedelta(days=1)
        if start.date() > now.date():
            return 0
        return sum(1 for s in cal.sessions_in_range(start, pd.Timestamp(now.date()))
                   if cal.session_close(s).tz_convert(MC.ET) <= now)
    except Exception:                          # noqa: BLE001
        return None


def conditions(tickers, now=None, p=None):
    """({ticker: (condition, distance from the 200-day in %)}, problem) for one run. Every name gets a value, so every
    run records one; `problem` is None when the table was fresh enough to group by."""
    T = read_table(p)
    if "error" in T:
        return {t: (UNREAD, None) for t in tickers}, T["error"]
    n = sessions_behind(T["as_of"], now)
    if n is not None and n > 1:
        return ({t: (STALE, (T["rows"].get(t.upper()) or {}).get("vs200")) for t in tickers},
                "the Book's price table is from %s, %d trading days behind the last close" % (T["as_of"], n))
    out = {}
    for t in tickers:
        r = T["rows"].get(t.upper())
        if not r or not r["condition"]:
            out[t] = (MISSING, r["vs200"] if r else None)
        elif r["as_of"] and T["as_of"] and r["as_of"] < T["as_of"]:
            out[t] = (BEHIND, r["vs200"])
        else:
            out[t] = (r["condition"], r["vs200"])
    return out, None


def _groups_of(tickers, conn=None):
    import sqlite3
    if not tickers:
        return {}
    own = conn is None
    if own:
        from helm.config import DB_PATH
        conn = sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True)
    try:
        q = "SELECT ticker, exposure_group FROM watchlist WHERE ticker IN (%s)" % ",".join("?" * len(tickers))
        return {t: g for t, g in conn.execute(q, list(tickers)) if g}
    finally:
        if own:
            conn.close()


def same_bet(cands, conn=None, top=SAME_BET_TOP):
    """HELM's own same-bet count until the Book publishes its groups: the biggest exposure group among the top `top`
    names on the list, e.g. "8 of the top 12 are chips and AI hardware". None under SAME_BET_MIN of a kind, or if
    the watchlist can't be read."""
    head = [c["ticker"] for c in cands[:top]]
    try:
        g = _groups_of(head, conn)
    except Exception:                          # noqa: BLE001 -- display only
        return None
    cnt = Counter(g[t] for t in head if t in g)
    if not cnt:
        return None
    grp, n = cnt.most_common(1)[0]
    if n < SAME_BET_MIN:
        return None
    return "%d of the top %d are %s" % (n, len(head), LABELS.get(grp, grp.lower().replace("_", " ")))


def grouped(cands, conn=None, per_group=PER_GROUP):
    """The list as Russ reads it (s173), from a recorded run's candidates in rank order:
      None -- a run recorded before the grouping (show the old layout);
      {"state": "ungrouped", "warning"} -- the table was stale or unread at the run;
      {"state": "grouped", "counts": [(group, n)], "same_bet", "groups": [{"name", "n", "n_fit", "rows"}]}
    where rows are the group's best `per_group` that fit the limits, in rank order."""
    if not cands or any(c.get("price_condition") is None for c in cands):
        return None
    conds = [c["price_condition"] for c in cands]
    for bad in (STALE, UNREAD):
        if all(x == bad for x in conds):
            return {"state": "ungrouped", "warning": WARN[bad]}
    names = [g for g in ORDER if g in conds] + sorted({x for x in conds if x not in ORDER})
    groups = []
    for g in names:
        mem = [c for c in cands if c["price_condition"] == g]
        fit = [c for c in mem if c.get("size_n")]
        groups.append({"name": g, "n": len(mem), "n_fit": len(fit), "rows": fit[:per_group]})
    return {"state": "grouped", "counts": [(g["name"], g["n"]) for g in groups],
            "same_bet": same_bet(cands, conn), "groups": groups}
