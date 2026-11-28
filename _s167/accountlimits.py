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
RULE_VERSION = "account-v1 (s167, Russ 2026-11-27)"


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
               "put_crash_share": float(rates["sold_put_crash_share_of_cash"]),
               "room_ceiling": float(room["under_ceiling"]), "room_crash_budget": float(room["under_crash_budget"])}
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


def cash_cap(A, strategy):
    """(label, dollars): the most one trade may put behind it by the account's limits -- cash for a sold put,
    the most it can lose for a put spread (the Book's how_each_trade_counts)."""
    if strategy == "CSP":
        opts = [("the one-trade ordinary limit", A["one_trade_ordinary"] / A["put_ordinary_rate"]),
                ("the one-trade crash limit", A["one_trade_crash"] / A["put_crash_share"]),
                ("the room under the account's ceiling", A["room_ceiling"]),
                ("the room under the account's crash budget", A["room_crash_budget"] / A["put_crash_share"])]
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


def apply(strategy, per_contract, helm, A=None, now=None):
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
    lab, amt = cash_cap(A, strategy)
    m = max(int(math.floor(amt / float(per_contract) + 1e-9)), 0)
    what = "secures" if strategy == "CSP" else "can lose"
    warn = (" · account limits from the %s download: %s" % (A.get("downloaded"), A["sentence"])
            if A["state"] == "warn" else "")
    if m < n:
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
    print("accountlimits selftest:", ("%d FAIL" % len(F)) if F else "PASS")
    return not F


if __name__ == "__main__":
    import sys
    sys.exit(0 if _selftest() else 1)
