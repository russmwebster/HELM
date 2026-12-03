"""helm/accountlimits.py -- the account's per-trade limits, read fresh from the Book's desk folder (s167).

Russ, 2026-11-27 (standing rules, "Russ's confirmations, evening of 2026-11-27"):
  * HELM's suggested size is the smaller of its own and the account's, and the account's is shown beside it;
  * one spread trade's worst case is capped at the account's crash limit -- no separate HELM number;
  * a stale limits file: one trading session behind -> size, with the Book's sentence as a warning;
    older -> no size suggested, the sentence shown.
The figures are the Book's (`account-limits.json`, its `how_each_trade_counts`): read every time, never copied into
HELM. A file that can't be read suggests no size and says why. Nothing here writes anything.
HELM_ACCOUNT_LIMITS=<path> points elsewhere; =off leaves HELM's own sizing alone (old test harnesses only)."""
from __future__ import annotations

import json
import math
import os
import re
from datetime import datetime

PATH = os.path.expanduser("~/Projects/book_of_books/for-desks/account-limits.json")
FIGURES = os.path.expanduser("~/Projects/book_of_books/for-desks/prices/figures.csv")
RULE_VERSION = "account-v3 (s173, Russ 2026-11-30/12-01: a sold put's ordinary rate is by calm / middle / wild)"

# s169c: the Book publishes its rule for a sold put's crash loss as WORDS, so HELM cannot run it -- it
# implements the arithmetic and keeps the clause it was built against. If that clause stops appearing in the
# Book's text, HELM says so on the line rather than carrying on with arithmetic that may no longer be the
# account's. The Book's field also explains where the inputs come from and what happens with no figure, both
# of which HELM does; added explanation is not a change, a changed formula is.
RULE_AS_BUILT = ("per share: max(0, strike - price x (1 - crash_figure_pct/100)); x 100 x contracts; "
                 "the premium taken in is NOT subtracted.")


def figures_path():
    return os.environ.get("HELM_CRASH_FIGURES") or FIGURES


_FIG = {}


def _figrows(p=None):
    """{TICKER: the Book's price-table row}. Read fresh -- cached only while the file's timestamp is unchanged, like
    the limits themselves. {} when the file can't be read."""
    import csv
    p = p or figures_path()
    try:
        key = (p, os.path.getmtime(p))
    except OSError:
        return {}
    if key not in _FIG:
        rows = {}
        try:
            with open(p, newline="", encoding="utf-8-sig") as handle:
                for r in csv.DictReader(handle):
                    if r.get("ticker"):
                        rows[r["ticker"].strip().upper()] = r
        except OSError:
            return {}
        _FIG.clear()
        _FIG[key] = rows
    return _FIG[key]


def crash_figure(ticker, p=None):
    """The name's crash figure as a fraction (0.25 = a 25% fall), or None when the Book has no row for it."""
    v = ((_figrows(p).get((ticker or "").strip().upper()) or {}).get("crash_figure_pct") or "").strip()
    try:
        return float(v) / 100.0 if v else None
    except ValueError:
        return None


def put_ordinary_rate(A, ticker, p=None):
    """(rate, group or None): the account's ordinary-loss rate for one sold put, by the name's calm / middle / wild
    group in the Book's price table (`ordinary_group`, from its ten years of falls) and the account's
    `sold_put_ordinary_by_group` (Russ, 2026-11-30; "go your lean", 2026-12-01). A name with no group, or a group the
    account has no rate for -> the single rate, which is what that number means from 2026-11-30 (s173)."""
    by = A.get("put_ordinary_by_group") or {}
    g = ((_figrows(p).get((ticker or "").strip().upper()) or {}).get("ordinary_group") or "").strip().lower()
    if g and g in by:
        return by[g], g
    return A["put_ordinary_rate"], None


def put_crash_share(A, ticker, strike, spot):
    """(share of the cash, how it was reached) for one sold put, by the Book's rule: the stock falls by its own
    crash figure, and what the put loses down there is the strike less the crashed price, never below zero. The
    premium taken in is not subtracted (Russ, 2026-11-30). No figure for the name -> the account's flat share,
    which is what that number means from 2026-11-30."""
    flat = A.get("put_crash_share")
    f = crash_figure(ticker) if (ticker and strike and spot) else None
    if f is None:
        return flat, ("no crash figure for %s, so %g%% of the cash" % (ticker or "the name", (flat or 0) * 100))
    loss = max(0.0, float(strike) - float(spot) * (1.0 - f))
    share = loss / float(strike)
    return share, ("crash %.1f%%: %s falls to %s, the put loses %s of %s a share"
                   % (f * 100, ticker, _money(float(spot) * (1.0 - f)), _money(loss), _money(float(strike))))


def path():
    return os.environ.get("HELM_ACCOUNT_LIMITS") or PATH


def _money(x):
    return "$" + format(int(round(float(x))), ",d")


def _sessions_closed_since(when, now):
    """How many trading sessions closed after `when` and by `now`; None if the calendar can't say."""
    from helm import market_calendar as MC
    cal = MC._calendar()
    if cal is None:
        return None
    try:
        import pandas as pd
        n = 0
        for s in cal.sessions_in_range(pd.Timestamp(when.date()), pd.Timestamp(now.date())):
            c = cal.session_close(s).tz_convert(MC.ET)
            if when < c <= now:
                n += 1
        return n
    except Exception:                          # noqa: BLE001 -- said in the warning
        return None


def read(now=None, p=None):
    """{state: fresh|warn|refuse|missing|off, sentence, downloaded, figures...}."""
    from helm import market_calendar as MC
    p = p or path()
    if p == "off":
        return {"state": "off", "sentence": None}
    now = MC._as_et(now)
    try:
        with open(p) as f:
            d = json.load(f)
        lim, rates, room = d["limits"], d["rates"], d.get("room") or {}
        out = {"state": "fresh", "sentence": None, "downloaded": d.get("downloaded"), "built": d.get("built"),
               "managed_book": float(d["managed_book"]),
               "one_trade_ordinary": float(lim["one_trade_ordinary"]), "one_trade_crash": float(lim["one_trade_crash"]),
               "put_ordinary_rate": float(rates["sold_put_ordinary_per_dollar_of_cash"]),
               "put_ordinary_by_group": {str(k).strip().lower(): float(v) for k, v in      # s173
                                         (rates.get("sold_put_ordinary_by_group") or {}).items()},
               "put_crash_share": float(rates["sold_put_crash_share_of_cash"]),
               "room_ceiling": float(room["under_ceiling"]), "room_crash_budget": float(room["under_crash_budget"]),
               "put_crash_rule": (rates.get("sold_put_crash_rule") or "").strip()}
        said = " ".join(out["put_crash_rule"].split())
        mine = " ".join(RULE_AS_BUILT.split()).rstrip(".")
        # the arithmetic is what HELM implements; the Book may explain as much as it likes around it, so a
        # changed FORMULA is a change and added prose is not
        out["rule_changed"] = bool(said) and mine not in said
    except FileNotFoundError:
        return {"state": "missing", "sentence": "the account's limits file was not found"}
    except Exception as e:                     # noqa: BLE001 -- said, never swallowed
        return {"state": "missing", "sentence": "the account's limits file could not be read (%s)" % type(e).__name__}
    stale = (d.get("stale") or "").strip()
    if stale:
        out["sentence"] = stale
        try:
            dl = datetime.fromisoformat(str(d["downloaded"])[:16]).replace(tzinfo=MC.ET)
            n = _sessions_closed_since(dl, now)
        except Exception:                      # noqa: BLE001
            n = None
        if n is None:
            out["state"] = "warn"
            out["sentence"] += " (HELM could not count the sessions since)"
        else:
            out["state"] = "warn" if n <= 1 else "refuse"
            out["sessions_behind"] = n
    return out


def cash_cap(A, strategy, share=None, rate=None):
    """(label, dollars): the most one trade may put behind it by the account's limits -- cash for a sold put,
    the most it can lose for a put spread (the Book's how_each_trade_counts). `share` is the put's crash loss
    as a share of its cash (s169c, put_crash_share); without it the account's flat share is used. `rate` is the put's
    ordinary-loss rate (s173, put_ordinary_rate); without it the account's single rate is used."""
    if strategy == "CSP":
        sh = A["put_crash_share"] if share is None else share
        big = float("inf")
        opts = [("the one-trade ordinary limit", A["one_trade_ordinary"] / (rate or A["put_ordinary_rate"])),
                ("the one-trade crash limit", (A["one_trade_crash"] / sh) if sh else big),
                ("the room under the account's ceiling", A["room_ceiling"]),
                ("the room under the account's crash budget", (A["room_crash_budget"] / sh) if sh else big)]
    else:
        opts = [("the one-trade crash limit", A["one_trade_crash"]),
                ("the room under the account's ceiling", A["room_ceiling"]),
                ("the room under the account's crash budget", A["room_crash_budget"])]
    return min(opts, key=lambda x: x[1])


_CACHE = {}


def _cached(now=None):
    p = path()
    try:
        key = (p, os.path.getmtime(p))
    except OSError:
        key = (p, None)
    if now is None and key in _CACHE:
        return _CACHE[key]
    A = read(now, p)
    if now is None:
        _CACHE.clear(); _CACHE[key] = A
    return A


def apply(strategy, per_contract, helm, A=None, now=None, ticker=None, strike=None, spot=None):
    """(n, binding, note): HELM's own sizing (sleeve.size's result) and the account's -- the smaller wins.
    strategy: "CSP" (per_contract = the cash one contract secures) or "BULL_PUT_SPREAD" (the most it can lose)."""
    n, binding, note = helm
    if n is None or not per_contract:
        return helm
    A = A or _cached(now)
    if A["state"] == "off":
        return helm
    if A["state"] in ("missing", "refuse"):
        b = "account_missing" if A["state"] == "missing" else "account_stale"
        return 0, b, "HELM %d · account none -- %s -- no size suggested" % (n, A["sentence"].rstrip(". "))
    share, how, rate, grp = (None, None, None, None)
    if strategy == "CSP" and ticker and strike and spot:
        share, how = put_crash_share(A, ticker, strike, spot)      # s169c: per name, and per strike
    if strategy == "CSP" and ticker:
        rate, grp = put_ordinary_rate(A, ticker)                   # s173: calm / middle / wild
    lab, amt = cash_cap(A, strategy, share, rate)
    m = max(int(math.floor(amt / float(per_contract) + 1e-9)), 0)
    what = "secures" if strategy == "CSP" else "can lose"
    warn = (" · account limits from the %s download: %s" % (A.get("downloaded"), A["sentence"])
            if A["state"] == "warn" else "")
    if A.get("rule_changed"):
        warn += " · the account has rewritten its crash rule for a sold put: HELM still counts it the way it was built"
    if how and "crash" in lab:
        warn = " · " + how + warn            # say which figure decided it, only where the crash test bound
    if grp and "ordinary" in lab:
        warn = " · %s name: ordinary rate %.1f%% of the cash" % (grp, rate * 100) + warn      # s173
    if m < n:
        if m == 0 and share and lab.endswith("crash limit"):
            # s169c: its own binding, so the one-line cells can say it is the STRIKE and not the name
            return 0, "account_strike", ("HELM %d · account none -- no size at this strike: one contract would lose %s "
                                  "in a crash, over %s of %s%s"
                                  % (n, _money(float(per_contract) * share), lab, _money(A["one_trade_crash"]), warn))
        return m, "account", "HELM %d · account %d -- one contract %s %s; %s allows %s%s" % (
            n, m, what, _money(per_contract), lab, _money(amt), warn)
    return n, binding, "HELM %d · account %d -- %s%s" % (n, m, note, warn)


def both(c):
    """(helm, account) from a candidate's size_note, or (None, None) for a run sized before s167."""
    m = re.match(r"HELM (\d+) · account (\d+|none)", c.get("size_note") or "")
    if not m:
        return None, None
    return int(m.group(1)), (None if m.group(2) == "none" else int(m.group(2)))


# ---------------------------------------------------------------- self-test
def _selftest():
    import tempfile
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
    F = []

    def ok(c, m):
        print("  %s  %s" % ("ok  " if c else "FAIL", m)); c or F.append(m)

    base = {"managed_book": 606559.23, "downloaded": "2026-11-26 10:57", "built": "2026-11-27 22:31",
            "stale": "STALE: the Fidelity download (Thu Nov 26, 10:57 AM) is older than the last close (Fri Nov 27).",
            "limits": {"one_trade_ordinary": 6065.59, "one_trade_crash": 15163.98, "one_group_crash": 30327.96,
                       "account_crash_budget": 72787.11, "ceiling": 121311.85},
            "room": {"under_ceiling": 34618.77, "under_crash_budget": 34829.43},
            "rates": {"sold_put_ordinary_per_dollar_of_cash": 0.1361, "sold_put_crash_share_of_cash": 0.3}}
    d = tempfile.mkdtemp()

    def wr(o):
        p = os.path.join(d, "a%d.json" % len(os.listdir(d)))
        json.dump(o, open(p, "w")); return p

    fri = _dt(2026, 11, 27, 22, 40, tzinfo=ET); mon_am = _dt(2026, 11, 30, 10, 40, tzinfo=ET)
    mon_pm = _dt(2026, 11, 30, 16, 30, tzinfo=ET)
    pst = wr(base); pfresh = wr(dict(base, stale=""))
    A = read(fri, pst)
    ok(A["state"] == "warn" and A.get("sessions_behind") == 1, "Thursday's download on Friday night: one session behind, warn")
    ok(read(mon_am, pst)["state"] == "warn", "still one session behind Monday morning")
    ok(read(mon_pm, pst)["state"] == "refuse", "two sessions behind Monday after the close: refuse")
    ok(read(fri, pfresh)["state"] == "fresh", "stale empty: fresh")
    ok(read(fri, os.path.join(d, "nope.json"))["state"] == "missing", "no file: missing")
    ok(read(fri, wr({"limits": {}}))["state"] == "missing", "a file without the figures: missing")
    ok(read(fri, "off")["state"] == "off", "off")
    F0 = read(fri, pfresh)
    lab, amt = cash_cap(F0, "CSP")
    ok(lab == "the room under the account's ceiling" and abs(amt - 34618.77) < 0.01, "put cash cap: the ceiling room binds today (%s %s)" % (lab, amt))
    lab, amt = cash_cap(F0, "BULL_PUT_SPREAD")
    ok(lab == "the one-trade crash limit" and abs(amt - 15163.98) < 0.01, "spread cap: the crash limit (%s %s)" % (lab, amt))
    big = dict(base, stale="", room={"under_ceiling": 999999, "under_crash_budget": 999999})
    lab, amt = cash_cap(read(fri, wr(big)), "CSP")
    ok(lab == "the one-trade ordinary limit" and abs(amt - 6065.59 / 0.1361) < 0.01, "with room to spare the ordinary limit binds a put (%s %s)" % (lab, amt))
    # 11-27 09:04 put list (HELM's own n) -> the account's
    cases = [("LRCX", 16500, 3, 2), ("ARM", 14000, 4, 2), ("DELL", 26000, 2, 1), ("NOW", 8500, 6, 4),
             ("IBIT", 3100, 18, 11), ("QCOM", 15000, 3, 2), ("GDX", 6700, 8, 5), ("BMY", 5750, 9, 6),
             ("QQQ", 60000, 0, 0), ("GLD", 31000, 1, 1), ("IWM", 25700, 2, 1), ("SPY", 68900, 0, 0)]
    for t, cash, hn, want in cases:
        r = apply("CSP", cash, (hn, "sleeve_name", "sized by the name limit"), A=F0)
        ok(r[0] == min(hn, want), "%s put: HELM %d, account %d -> %s" % (t, hn, want, r))
    r = apply("CSP", 16500, (3, "sleeve_name", "x"), A=F0)
    ok(r[1] == "account" and both({"size_note": r[2]}) == (3, 2), "the account binds: binding and both numbers %s" % (r,))
    r = apply("CSP", 3100, (2, "sleeve_name", "x"), A=F0)
    ok(r[1] == "sleeve_name" and both({"size_note": r[2]}) == (2, 11), "HELM binds: its binding kept, both numbers %s" % (r,))
    # spreads (11-24 13:55): QQQ 2479, SPY 2993, IWM 1087, XLP 412; HELM 20/18/20/20
    for t, ml, hn, want in (("QQQ", 2479, 20, 6), ("SPY", 2993, 18, 5), ("IWM", 1087, 20, 13), ("XLP", 412, 20, 20)):
        r = apply("BULL_PUT_SPREAD", ml, (hn, "ceiling", "x"), A=F0)
        ok(r[0] == want and r[0] * ml <= 15163.98, "%s spread: HELM %d -> %d (worst case %s)" % (t, hn, r[0], _money(r[0] * ml)))
    r = apply("BULL_PUT_SPREAD", 15164, (1, "ceiling", "x"), A=F0)
    ok(r[0] == 0, "a spread that could lose a cent over the crash limit: none (%s)" % (r,))
    r = apply("BULL_PUT_SPREAD", 15163.98, (1, "ceiling", "x"), A=F0)
    ok(r[0] == 1, "exactly at the crash limit: one")
    Aw = read(fri, pst)
    r = apply("CSP", 16500, (3, "sleeve_name", "x"), A=Aw)
    ok(r[0] == 2 and "STALE" in r[2], "one session stale: sized, the sentence carried")
    r = apply("CSP", 16500, (3, "sleeve_name", "x"), A=read(mon_pm, pst))
    ok(r[0] == 0 and r[1] == "account_stale" and both({"size_note": r[2]}) == (3, None), "older: no size, binding account_stale %s" % (r,))
    r = apply("CSP", 16500, (3, "sleeve_name", "x"), A=read(fri, os.path.join(d, "nope.json")))
    ok(r[0] == 0 and r[1] == "account_missing", "no file: no size")
    ok(apply("CSP", 16500, (3, "sleeve_name", "x"), A={"state": "off"}) == (3, "sleeve_name", "x"), "off: HELM's own unchanged")
    ok(apply("CSP", 16500, (None, None, None), A=F0) == (None, None, None), "nothing to size: unchanged")

    # s169c (Russ, 2026-11-30): a sold put's crash count, per name and per strike
    figs = os.path.join(d, "figures.csv")
    with open(figs, "w", encoding="utf-8") as handle:
        for line in ("ticker,close,crash_figure_pct", "KO,97.40,25.0", "VRT,178.71,52.2",
                     "UNH,351.41,53.0"):
            print(line, file=handle)
    os.environ["HELM_CRASH_FIGURES"] = figs
    _FIG.clear()
    ok(abs(crash_figure("KO") - 0.25) < 1e-9 and abs(crash_figure("vrt") - 0.522) < 1e-9
       and crash_figure("ZZZZ") is None, "the figure is read per name, case-blind, and missing names say so")
    sh, how = put_crash_share(F0, "KO", 93.0, 97.40)
    ok(abs(sh - (93.0 - 97.40 * 0.75) / 93.0) < 1e-9 and "crash 25.0%" in how,
       "a floor name 5%% out: the share is the strike less the crashed price, over the strike (%.4f)" % sh)
    sh_v, _ = put_crash_share(F0, "VRT", 170.0, 178.71)
    ok(abs(sh_v - (170.0 - 178.71 * 0.478) / 170.0) < 1e-9 and sh_v > F0["put_crash_share"],
       "a 52%% name is charged MORE than the account's flat share (%.4f vs %.4f)" % (sh_v, F0["put_crash_share"]))
    sh_n, how_n = put_crash_share(F0, "ZZZZ", 100.0, 105.0)
    ok(sh_n == F0["put_crash_share"] and "no crash figure" in how_n,
       "no figure for the name: the account's flat share, and the line says why")
    sh_far, _ = put_crash_share(F0, "KO", 60.0, 97.40)
    ok(sh_far == 0.0, "a strike below the crashed price loses nothing in the crash: share 0 (%.4f)" % sh_far)
    lab_far, amt_far = cash_cap(F0, "CSP", sh_far)
    ok("crash" not in lab_far, "with nothing to lose in a crash the crash tests stop binding: %s" % lab_far)
    ok(abs(put_crash_share(F0, "VRT", 170.0, 178.71)[0]
           - put_crash_share(F0, "VRT", 170.0, 178.71)[0]) < 1e-12
       and "premium" not in put_crash_share(F0, "VRT", 170.0, 178.71)[1],
       "the premium taken in is not in the arithmetic (Russ, 2026-11-30)")
    # Vertiv, the one real name the change moves: HELM 2, the account 1
    r_flat = apply("CSP", 17000.0, (2, "sleeve_name", "x"), A=F0)
    r_name = apply("CSP", 17000.0, (2, "sleeve_name", "x"), A=F0, ticker="VRT", strike=170.0, spot=178.71)
    ok(r_flat[0] == 2 and r_name[0] == 1 and "crash 52.2%" in r_name[2],
       "VRT put: flat %d, per name %d, and the note names the figure" % (r_flat[0], r_name[0]))
    # UnitedHealth near the money: one contract alone is over the crash limit -> no size AT THIS STRIKE
    r_unh = apply("CSP", 33400.0, (1, "sleeve_name", "x"), A=F0, ticker="UNH", strike=334.0, spot=351.41)
    ok(r_unh[0] == 0 and r_unh[1] == "account_strike" and "no size at this strike" in r_unh[2],
       "a put whose single contract breaks the crash limit says it is the strike, not the name: %s" % r_unh[2])
    r_out = apply("CSP", 30000.0, (1, "sleeve_name", "x"), A=F0, ticker="UNH", strike=300.0, spot=351.41)
    ok(r_out[0] == 1, "the same name further out fits one contract (%s)" % (r_out[0],))
    # the Book rewriting its own rule
    moved = dict(base, stale="")
    moved["rates"] = dict(base["rates"], sold_put_crash_rule="something else entirely")
    Am = read(fri, wr(moved))
    ok(Am.get("rule_changed") is True, "the account rewriting its crash rule is noticed")
    ok("rewritten its crash rule" in apply("CSP", 17000.0, (2, "x", "y"), A=Am, ticker="VRT",
                                           strike=170.0, spot=178.71)[2],
       "and it is said on the line")
    same = dict(base, stale="")
    same["rates"] = dict(base["rates"], sold_put_crash_rule=RULE_AS_BUILT)
    ok(read(fri, wr(same)).get("rule_changed") is False, "the rule it was built against is not a change")
    longer = dict(base, stale="")
    longer["rates"] = dict(base["rates"], sold_put_crash_rule=(
        RULE_AS_BUILT + " price and crash_figure_pct: for-desks/prices/figures.csv, columns close and "
        "crash_figure_pct (or a fresher price of your own). A name with no crash figure: cash x "
        "sold_put_crash_share_of_cash."))
    ok(read(fri, wr(longer)).get("rule_changed") is False,
       "the Book explaining more around the same arithmetic is not a change")
    shorter = dict(base, stale="")
    shorter["rates"] = dict(base["rates"], sold_put_crash_rule=(
        "per share: max(0, strike - price x (1 - crash_figure_pct/100)); x 100 x contracts; "
        "the premium taken in IS subtracted."))
    ok(read(fri, wr(shorter)).get("rule_changed") is True,
       "the premium rule being reversed IS a change")
    del os.environ["HELM_CRASH_FIGURES"]
    _FIG.clear()
    print("accountlimits selftest:", ("%d FAIL" % len(F)) if F else "PASS")
    return not F


if __name__ == "__main__":
    import sys
    sys.exit(0 if _selftest() else 1)
