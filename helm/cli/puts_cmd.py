"""helm puts -- today's cash-secured puts under the settled rules (s138).

    helm puts                 read the live chains, rank, record, show the top 5
    helm puts --last          show the latest recorded run (no IBKR)
    helm puts AAPL,XLV        only these names (recorded, marked partial)
    helm puts --all           show every name that had a contract, not just the top 5
    helm puts --why           list every name left off and why
    helm puts --no-record     run without recording
    helm puts --force         run inside a snapshot window anyway
    helm puts --stale-ok      run on a closed day or in the first half hour anyway (prices not live)
    helm puts --selftest      the rules' self-test (no network, no database)

Offered: names graded A-C or approved funds, IV rank >= 50, no report within 10
days (a stock with no reliable date is left off), 0.25-0.30 delta, 30-60 days,
spread under 10% of mid. One contract per name -- the highest annualized return on
collateral -- ranked. Each line is sized by the sleeve and its limits; HELM never
places anything. The rules are helm/puttool.py.
"""
from __future__ import annotations

import sys
from datetime import date, datetime
from collections import Counter

from rich.console import Console
from rich.table import Table
from rich import box

console = Console()

# Snapshot windows (standing rule): a run here competes with the snapshot for IBKR.
WINDOWS = (("10:00", "10:35"), ("12:30", "13:05"), ("15:15", "15:50"))


def _clock_window(now=None):
    hm = (now or datetime.now()).strftime("%H:%M")
    for a, b in WINDOWS:
        if a <= hm < b:
            return "%s-%s" % (a, b)
    return None


def _reading_done(slot, now=None):
    """s173: unlock when the reading is in (Russ, 2026-12-01). True only when advice-status.json says TODAY's
    scheduled snapshot for this slot finished ok. Anything else -- no file, another day, another slot, failed or
    skipped, written by something other than the snapshot, unreadable -- is False, and the clock rule stands.
    Reads the file only; the snapshot, its retry timing and the file's layout are untouched."""
    try:
        import json
        from helm import advice as A
        st = json.loads((A.out_dir() / A.STATUS_FILE).read_text(encoding="utf-8"))
        today = (now or datetime.now()).strftime("%Y-%m-%d")
        return bool(st.get("ok") is True and st.get("status") == "ok"
                    and st.get("slot") == slot
                    and str(st.get("source") or "").startswith("helm snapshot")
                    and (st.get("snapshot") or {}).get("finished")
                    and str(st.get("run_at") or "")[:10] == today)
    except Exception:                          # noqa: BLE001 -- any doubt keeps the clock rule
        return False


def _in_window(now=None):
    """The snapshot window we are in, or None. From s173 a window ends early once its reading is in."""
    w = _clock_window(now)
    if w and _reading_done(w.split("-")[0], now):
        return None
    return w


# s167 (Russ, 2026-11-27): a ranked list read on stale prices looks real and isn't (11-27 09:04: Wednesday's quotes,
# 23 names with no live quote, 38 failed on width). Refuse on a closed day, after the close, and in the first half
# hour after the open (s149: the spreads are wide then). The trading calendar decides; if it can't answer, run (as
# the scheduled agents do), and say so.
OPEN_SETTLE_MIN = 30


def _quote_refusal(now=None):
    """None when the chains carry live, settled quotes; otherwise the sentence saying why not."""
    from datetime import timedelta
    from helm import market_calendar as MC
    now = MC._as_et(now)
    st = MC.session_state(now)
    if st.get("degraded"):
        return None
    if not st["run"]:
        return ("The market isn't open (%s), so the chains would carry the last session's prices and the list would "
                "not be real." % st["reason"])
    try:
        import pandas as pd
        opened = MC._calendar().session_open(pd.Timestamp(now.date())).tz_convert(MC.ET)
    except Exception:                          # noqa: BLE001 -- the calendar answered above; run if it can't now
        return None
    settled = opened + timedelta(minutes=OPEN_SETTLE_MIN)
    if now < settled:
        return ("It's before %s -- the open is at %s and quotes are wide for the first half hour, so the list would "
                "not be real. Try after %s." % (settled.strftime("%H:%M"), opened.strftime("%H:%M"),
                                                 settled.strftime("%H:%M")))
    return None


def _usd(x):
    return "—" if x is None else "$" + format(int(round(float(x))), ",d")


def _show(run, show_all=False, why=False):
    from helm.puttool import decision_text, earnings_short, TOP_N
    when = run["run_at"]
    mk = {1: "market open", 0: "market closed -- last quotes"}.get(run.get("market_open"), "")
    console.print()
    v3 = run.get("screen_version") == "v3" or str(run.get("rule_version", "")).startswith("puts-v3")
    console.print("[bold]New puts[/bold]  %s  %s  ·  IV readings of %s  ·  sleeve free %s" % (
        when, ("(" + mk + ")") if mk else "", run.get("ivr_date"), _usd(run.get("sleeve_free"))))
    if v3:                                       # s174: the redesign's screen
        from helm import putscreen as PS
        console.print("[dim]%d names looked at · %d passed size, trading, IV percentile %g+ and earnings · "
                      "%d had a contract inside every rule · ranked by premium per dollar of crash budget[/dim]" % (
                          run["n_universe"], run["n_checked"], PS.IVP_MIN, run["n_found"]))
        cn = run.get("screen_problem")           # Russ 2026-12-04: old company figures -> a reminder, never a fallback
        if cn and "due a refresh" in cn:
            console.print("[yellow]%s[/yellow]" % (cn[:1].upper() + cn[1:]))
        lt = run.get("light")
        if lt:
            col = lt.split()[0]
            cut = {"amber": "new put sizes a quarter smaller", "red": "new put sizes halved"}.get(col, "sizes as the limits allow")
            style = {"amber": "yellow", "red": "red"}.get(col)
            line = "Market light: %s -- %s" % (lt, cut)
            console.print(("[%s]%s[/%s]" % (style, line, style)) if style else line)
    else:
        console.print("[dim]%d names offerable (A-C or fund) · %d passed IV rank and earnings · "
                      "%d had a contract inside every rule[/dim]" % (
                          run["n_universe"], run["n_checked"], run["n_found"]))
    if run.get("note"):
        console.print("[dim]%s[/dim]" % run["note"])
    cands = run["candidates"] if show_all else run["candidates"][:TOP_N]

    try:                                         # s157b: what HELM holds open on each name now (display only)
        from helm.todayview import held_on, _held_conn
        hc = _held_conn()
        try:
            held = {(c["ticker"], c["expiry"], c["strike"]): held_on(hc, c["ticker"], c["expiry"], c["strike"])
                    for c in run["candidates"]}
        finally:
            hc.close()
    except Exception as e:
        held = {}
        console.print("[dim]Held not read (%s)[/dim]" % str(e)[:60])

    def _table(rows):
        t = Table(box=box.SIMPLE_HEAD, pad_edge=False)
        heads = [("#", "right"), ("Name", "left"), ("Held", "left"), ("Grade", "left"), ("Put", "left"),
                 ("Days", "right"), ("Delta", "right"), ("Premium", "right"), ("A year", "right"),
                 ("Secures", "right"), ("50% buy-back", "right"), ("IVR", "right")]
        if v3:                                   # s174
            heads += [("IV pct", "right"), ("Crash", "right"), ("Per crash $", "right"), ("Fell that far", "right"),
                      ("Health", "left")]
        heads += [("vs 200d", "right"), ("Earnings", "left"), ("Size", "left")]
        for h, j in heads:
            t.add_column(h, justify=j, no_wrap=True)
        for c in rows:
            cells = [str(c["rank"]) if c.get("rank") is not None else "—", c["ticker"], held.get((c["ticker"], c["expiry"], c["strike"])) or "",
                     c["grade"] or "",
                     "%s %g" % (c["expiry"], c["strike"]), str(c["dte"]),
                     "%.2f" % c["delta"] if c["delta"] is not None else "",
                     "$%.2f" % c["mid"], "%.0f%%" % (100 * c["ann_return"]),
                     _usd(c["collateral"]), "$%.2f" % c["rest_price"],
                     "%.0f" % c["iv_rank"] if c["iv_rank"] is not None else ""]
            if v3:
                cells += ["%.0f" % c["iv_pct"] if c.get("iv_pct") is not None else "",
                          "%.0f%%" % (100 * c["crash_share"]) if c.get("crash_share") else "",
                          "%.2f" % c["score"] if c.get("score") is not None else "",
                          "%.0f%%" % c["history_pct"] if c.get("history_pct") is not None else "",
                          c.get("health_warn") or ""]
            cells += ["%+.0f%%" % c["pct_vs_200"] if c.get("pct_vs_200") is not None else "",
                      earnings_short(c["earnings"]), decision_text(c).replace("would be declined", "declined")]
            t.add_row(*cells)
        console.print(t)

    G = None
    if not show_all and cands:                   # s173: grouped by the Book's price condition (display only)
        try:
            from helm.pricecond import grouped
            G = grouped(run["candidates"])
        except Exception as e:                   # noqa: BLE001
            console.print("[dim]Price condition not read (%s) -- the list is shown ungrouped[/dim]" % str(e)[:60])
    if G and G["state"] == "ungrouped":
        console.print("[yellow]%s.[/yellow]" % G["warning"].capitalize())
    if not cands:
        console.print("\n  No put passes every rule today.")
    elif G and G["state"] == "grouped":
        console.print("Price condition: %s%s   [dim](the Book's sorting; shown, never a gate)[/dim]" % (
            ", ".join("%d %s" % (n, g) for g, n in G["counts"]),
            ("  ·  Same bet: " + G["same_bet"]) if G["same_bet"] else ""))
        for g in G["groups"]:
            console.print()
            console.print("[bold]%s[/bold]  [dim]%d on the list · %d fit the limits%s[/dim]" % (
                g["name"][:1].upper() + g["name"][1:], g["n"], g["n_fit"],
                (" · the best %d that fit" % len(g["rows"])) if g["n_fit"] > len(g["rows"]) else ""))
            if g["rows"]:
                _table(g["rows"])
            else:
                console.print("  none fit the limits")
        from helm.puttool import declined_summary
        summ = declined_summary(run["candidates"])
        if summ:
            console.print("[dim]%s   (--all for the whole list, ranked)[/dim]" % summ)
    else:
        _table(cands)
        if any(not c.get("size_n") for c in cands):
            note = next(c["size_note"] for c in cands if not c.get("size_n"))
            console.print("[dim]Declined = would be declined today, because %s. Shown so the list builds a record.[/dim]" % (note.split("; ", 1)[-1] if note else "no room"))
        if not show_all:                         # s153 (Russ 2026-11-06): the best that fit, below the top 5
            from helm.puttool import fitting, declined_summary
            fit = fitting(run["candidates"])
            if any(not c.get("size_n") for c in cands):
                console.print()
                if fit:
                    console.print("[bold]Best that fit your limits[/bold]  [dim](the highest-ranked names below the top 5 "
                                  "that size at one contract or more; # is the rank on the full list)[/dim]")
                    _table(fit)
                else:
                    console.print("[bold]Best that fit your limits[/bold]  none -- no name below the top 5 fits the limits.")
                summ = declined_summary(run["candidates"])
                if summ:
                    console.print("[dim]%s   (--all for the whole list)[/dim]" % summ)
    idx = run.get("index") or []                 # s163 (Russ 2026-11-20): display only
    if idx:
        from helm.puttool import index_best, IVR_MIN
        have = sorted((x for x in idx if x.get("strike") is not None), key=lambda x: -x["ann_return"])
        shown = have if show_all else have[:1]
        console.print()
        bar = ("IV percentile", __import__("helm.putscreen", fromlist=["x"]).IVP_MIN) if v3 else ("IV rank", IVR_MIN)
        console.print("[bold]Index fund[/bold]  [dim](read whatever its %s -- the bar is %.0f; not part of the "
                      "ranking, # only when it also passed every rule%s)[/dim]"
                      % (bar[0], bar[1], "" if show_all or len(have) < 2 else "; --all for all %d" % len(have)))
        if shown:
            _table(shown)
        else:
            console.print("  no index fund had a contract inside the delta, days and spread rules")
        if show_all or why or not shown:
            for x in idx:
                if x.get("strike") is None:
                    console.print("  %-6s %s" % (x["ticker"], x.get("note") or ""))
    rej = run.get("rejects") or {}
    if rej:
        def bucket(r):
            for k in ("IB Gateway", "grade", "IV rank", "IV percentile", "IV reading", "company size", "trades $",
                      "extreme volatility", "Book's watchlist", "open interest", "no entry within", "reliable", "spread",
                      "delta band", "no expiry", "chain", "IBKR returned", "no contract"):
                if k in r:
                    return k
            return "other"
        cnt = Counter(bucket(r) for r in rej.values())
        lab = {"grade": "grade below C or none", "IV rank": "IV rank under 50 or missing",
               "no entry within": "earnings within 10 days", "reliable": "no reliable earnings date",
               "spread": "spread too wide", "delta band": "no put in the delta band",
               "no expiry": "no expiry in 30-60 days", "IBKR returned": "no IBKR quotes",
               "IB Gateway": "not read: IB Gateway unreachable", "chain": "chain not read", "no contract": "no contract in the window",
               "IV percentile": "IV percentile under the bar", "IV reading": "no fresh IV reading",
               "company size": "company under $10 billion", "trades $": "too little trading",
               "extreme volatility": "extreme volatility", "Book's watchlist": "not in the Book's watchlist",
               "open interest": "too little open interest", "other": "other"}
        console.print("[dim]Left off: " + " · ".join("%d %s" % (n, lab[k]) for k, n in cnt.most_common())
                      + ("" if why else "   (--why for each name)") + "[/dim]")
        if why:
            for tk in sorted(rej):
                console.print("  %-6s %s" % (tk, rej[tk]))
    console.print()


def run():
    args = sys.argv[2:] if len(sys.argv) > 1 and sys.argv[1] == "puts" else sys.argv[1:]
    if "-h" in args or "--help" in args:
        console.print(__doc__)
        return
    from helm import puttool as P
    if "--selftest" in args:
        sys.exit(0 if P._selftest() else 1)
    from helm.db import get_conn
    flags = {a for a in args if a.startswith("--")}
    names = [a for a in args if not a.startswith("--")]
    tickers = [t.strip().upper() for n in names for t in n.split(",") if t.strip()] or None

    conn = get_conn()
    try:
        if "--last" in flags:
            r = P.latest(conn)
            if not r:
                console.print("No run recorded yet. Run [bold]helm puts[/bold].")
                return
            _show(r, "--all" in flags, "--why" in flags)
            return
        w = _in_window()
        if w and "--force" not in flags:
            console.print("[yellow]It's inside the %s snapshot window -- the run would compete with the "
                          "snapshot for IBKR. Try after it, or add --force.[/yellow]" % w)
            return
        q = _quote_refusal()
        if q and "--stale-ok" not in flags:              # s167
            console.print("[yellow]%s Nothing read or recorded; add --stale-ok to run anyway.[/yellow]" % q)
            return
        console.print("[dim]Reading the live put chains from IBKR (%s)...[/dim]"
                      % ("in batches, a few minutes" if P.batched() else "about 10-15 seconds a name"))
        r = P.build(conn, date.today(), tickers)
        note = ("partial run: " + ",".join(tickers)) if tickers else None
        if r.get("stopped"):                     # s149: the gateway went away mid-run
            note = ((note + "; ") if note else "") + (
                "stopped: IB Gateway unreachable, %d names not read" % len(r["stopped"]))
        if r.get("cond_problem"):                # s173: why the list could not be grouped
            note = ((note + "; ") if note else "") + "price table: " + r["cond_problem"]
        for k in ("screen_problem", "light_problem"):     # s174
            if r.get(k):
                note = ((note + "; ") if note else "") + r[k]
        r["note"] = note
        if "--no-record" not in flags:
            P.record(conn, r, note)
        _show(r, "--all" in flags, "--why" in flags)
        if "--no-record" in flags:
            console.print("[dim]Not recorded (--no-record).[/dim]")
        if r.get("stopped"):                     # s149
            console.print("\n[bold yellow]Stopped early: IB Gateway could not be reached for %d names in a row, "
                          "so %d names were not read.[/bold yellow] Check IB Gateway, then rerun just those:"
                          % (P.GATEWAY_STOP_AFTER, len(r["stopped"])))
            console.print("  cd ~/Projects/helm && helm puts %s --why" % ",".join(r["stopped"]), soft_wrap=True)
    finally:
        conn.close()
