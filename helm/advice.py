"""helm/advice.py -- one plain recommendation per real position (Russ, 2026-10-24, s135).

Standing rule: HELM advises in plain words -- each real position gets one
recommendation (hold, take the profit, close or roll, decide on assignment,
heads-up), with its reason and the number behind it. Russ decides and places
every trade; HELM never acts. A recommendation without its reason is a defect.

The rules are rulebook v0.2 (claude/HELM-rulebook-v0.2.md, sections 4-6) for
CSPs, covered calls and PMCCs; the three run-off diagonals keep the rules they
were opened under (helm/exit_flags.py: loss limit, short breach / harvest, the
long's own rules, open flags). HELM leans only where a rule gives a lean;
otherwise it says "decide" and shows both choices.

Rule flags (Russ, s135): whenever a position or the book oversteps one of
Russ's rules, HELM flags it in Needs you with the rule, the number and the
choices, and never resolves it: the sleeve over its share, a name over 20%, a
sector over 30% (helm/sleeve.py's own lists), a held name whose latest grade
is below C, and earnings inside a covered call. Earnings on a put or diagonal
are a mark on the holding line, not an item (Russ, s135: no rule asks for
anything then).

READ-ONLY, from the readings the snapshot stored (leg_checks, checks), like
helm/bookview.py. Nothing is fetched live. A position whose latest reading is
old or not GOOD says so instead of advising from it.

Not yet possible: the covered-call ex-dividend flag (HELM stores no ex-dividend
dates). Said in the output, never guessed.

    helm advise                       python3 -m helm.advice --selftest
    helm advise --json                (s143) writes Claude outputs/advice.json + advice-status.json
"""
import os
import sqlite3
from datetime import date, datetime

from helm import sleeve as S

PROFIT_TAKE = 0.50          # rulebook 4/5/6: 50% resting order
TIME_EXIT_DTE = 21          # rulebook 4/5/6: 21 DTE
TESTED_DELTA = 0.50         # rulebook 4: delta >= 0.50 inside 21 days
PMCC_LONG_REVIEW_DTE = 90   # rulebook 6
LOSS_LIMIT_FRAC = 0.50      # rulebook 6 / exit_flags pos_stop: half the long's cost
EARNINGS_SOON_DAYS = 7      # Russ, s135: inside 7 days the mark is highlighted ("in N days")
SHORT_EXPIRY_SOON_DAYS = 7  # a run-off diagonal's short expiring this week
STALE_DAYS = 4              # a reading older than this (calendar days) is not advised from
PASSING = ("A", "B", "C", "FUND")
NEAR_FRAC = 0.90            # s155 (Russ, 2026-11-08): "near a limit" = 90% of it, shown amber on the board
PREMIUM_CLOSE_X = 3.0       # s169 (Russ, 2026-11-29): one of a sold put's three close lines -- its buy-back (mid)
                            # at this many times the premium taken in, which is a LOSS of twice the credit: the
                            # level the published premium-selling research points to, and what the account's own
                            # loss rule means. It was read as 2x (a loss of one times the credit) when the rule was
                            # adopted on 11-27; at 2x the line also fired with the stock between the strike and
                            # break-even -- a trade still winning at expiry (s164 showed it amber only)
CLOSE_LINES = 2             # s169 (Russ, 2026-11-29): a sold put's advice is CLOSE once any two of its three close
                            # lines are reached -- the stock through the strike, the buy-back at PREMIUM_CLOSE_X
                            # times the premium, the stock below break-even. Break-even sits below the strike, so
                            # it never lights alone: in practice the stock below break-even, or through the strike
                            # with the buy-back at PREMIUM_CLOSE_X times the premium. One line alone is amber and
                            # the put holds. Covered calls
                            # and PMCC shorts keep their own rules.
CLOSE_LINE_KEYS = ("tested", "premium_2x", "breakeven")

# verb -> (needs_you, priority; lower = more urgent)
VERBS = {
    "STALE":       (True, 0, "No fresh reading"),
    "LOSS_LIMIT":  (True, 1, "Loss limit reached"),
    "CLOSE":       (True, 2, "Close -- two of three close lines"),
    "TESTED":      (True, 2, "Tested -- roll or take the shares?"),
    "DECIDE":      (True, 2, "Decide"),
    "OVER_RULE":   (True, 2, "Over one of your rules -- you decide"),
    "TAKE_PROFIT": (True, 3, "Take the profit"),
    "TIME_21":     (True, 4, "Close or roll -- 21 days left"),
    "LONG_RULE":   (True, 4, "The long's own rule fired"),
    "REVIEW_LONG": (True, 5, "Review the long -- 90 days left"),
    "SELL_CALL":   (True, 5, "Sell the next call"),
    "OPEN_FLAG":   (True, 6, "An earlier flag is still open"),
    "HEADS_UP":    (True, 7, "Heads-up"),
    "HOLD":        (False, 9, "Hold"),
}


def _m(x, sign=False):
    if x is None:
        return "--"
    s = "-" if x < 0 else ("+" if sign and x > 0 else "")
    v = abs(float(x))
    return "%s$%s" % (s, format(v, ",.0f"))


def _p(x):
    return "$%.2f" % float(x)


def _half_up(x):
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _dte(exp, today):
    if not exp:
        return None
    return (date.fromisoformat(str(exp)[:10]) - today).days


def _roll_hint(ticker):
    """s146: where the roll choices are priced."""
    return " -- `cd ~/Projects/helm && helm roll %s` prices the rolls" % ticker


def _grade(conn, ticker):
    if S._has_table(conn, "approved_funds") and conn.execute(
            "SELECT 1 FROM approved_funds WHERE ticker=?", (ticker,)).fetchone():
        return "FUND"
    if not S._has_table(conn, "ownership_quality"):
        return None
    r = conn.execute("SELECT grade FROM ownership_quality WHERE ticker=? "
                     "ORDER BY date DESC, updated_at DESC LIMIT 1", (ticker,)).fetchone()
    return r[0] if r else None


def _earnings(conn, ticker, today):
    r = conn.execute("SELECT next_earnings FROM watchlist WHERE ticker=?", (ticker,)).fetchone()
    if not r or not r[0]:
        return None, None
    try:
        d = date.fromisoformat(str(r[0])[:10])
    except ValueError:
        return None, None
    return d, (d - today).days


def _leg_mark(conn, leg, n_legs, pos_id):
    """(mark, checked_at, quality) from the leg's latest reading; a single-leg
    position with no leg row falls back to its check (as bookview does)."""
    r = conn.execute("SELECT checked_at, current_price, delta, data_quality FROM leg_checks "
                     "WHERE leg_id=? AND current_price IS NOT NULL ORDER BY checked_at DESC LIMIT 1",
                     (leg["id"],)).fetchone()
    if r is None and n_legs == 1:
        r = conn.execute("SELECT checked_at, current_price, delta, data_quality FROM checks "
                         "WHERE position_id=? AND current_price IS NOT NULL ORDER BY checked_at DESC LIMIT 1",
                         (pos_id,)).fetchone()
    return dict(r) if r else None


def _spot(conn, pos_id):
    r = conn.execute("SELECT checked_at, spot_price, data_quality FROM checks WHERE position_id=? "
                     "AND spot_price IS NOT NULL ORDER BY checked_at DESC LIMIT 1", (pos_id,)).fetchone()
    return dict(r) if r else None


# s148 (Russ, 2026-11-02): the PMCC rules as rows, for the PMCC card. Same constants and the
# same comparisons as the PMCC path of _diag_advice below, so the card and Today can't disagree;
# the verb each row stands for is in VERB. Pure. Display only.
PMCC_RULE_VERB = {"pos_stop": "LOSS_LIMIT", "pmcc_itm_expiry": "DECIDE", "pmcc_take_profit": "TAKE_PROFIT",
                  "pmcc_21": "TIME_21", "pmcc_long_review": "REVIEW_LONG", "pmcc_no_short": "SELL_CALL"}


def pmcc_rule_rows(whole, long_cost, long_strike, long_dte, spot, short=None, short_mark=None,
                   short_dte=None, width_floor=None):
    """[{kind, label, rule, reading, firing, layer}] — every PMCC rule with its reading.
    short: the open short leg (strike, open_price, option_type) or None."""
    out = []

    def add(kind, label, rule, reading, firing, layer):
        out.append({"kind": kind, "label": label, "rule": rule, "reading": reading,
                    "firing": bool(firing), "layer": layer})

    lim = LOSS_LIMIT_FRAC * long_cost
    if whole is not None:
        gap = -whole - lim
        add("pos_stop", "loss limit", "the whole trade loses half of what the long cost (%s)" % _m(lim),
            "whole trade %s · %s" % (_m(whole, sign=True), ("%s past it" % _m(gap)) if gap >= 0
                                      else ("%s to go" % _m(-gap))),
            whole <= -lim, "whole")
    else:
        add("pos_stop", "loss limit", "the whole trade loses half of what the long cost (%s)" % _m(lim),
            "whole trade not read", False, "whole")
    if short is not None:
        k = short["strike"]
        call = short.get("option_type") != "PUT"
        itm = None if spot is None else ((spot > k) if call else (spot < k))
        where = ("spot unread" if spot is None else
                 "%s %s, %.1f%% %s the %g strike" % ("spot", _p(spot), abs(spot - k) / spot * 100.0,
                                                    "through" if itm else "inside", k))
        add("pmcc_itm_expiry", "in the money near expiry",
            "the short in the money with %d days or less left — decide: buy back, roll, or be assigned"
            % SHORT_EXPIRY_SOON_DAYS,
            "%s, %s days left" % (where, "—" if short_dte is None else short_dte),
            short_dte is not None and short_dte <= SHORT_EXPIRY_SOON_DAYS and bool(itm), "short")
        op = short.get("open_price")
        kept = (op - short_mark) / op if (op and short_mark is not None) else None
        add("pmcc_take_profit", "take the profit at 50%",
            "%.0f%% of the short's %s credit kept — your resting buy-back at %s"
            % (PROFIT_TAKE * 100, _p(op) if op else "—", _p(_half_up(op * (1 - PROFIT_TAKE))) if op else "—"),
            "kept %s · short at %s" % ("—" if kept is None else "%.0f%%" % (kept * 100),
                                       "—" if short_mark is None else _p(short_mark)),
            kept is not None and kept >= PROFIT_TAKE, "short")
        add("pmcc_21", "21 days left on the short", "close or roll the short at %d days left" % TIME_EXIT_DTE,
            "%s days left" % ("—" if short_dte is None else short_dte),
            short_dte is not None and short_dte <= TIME_EXIT_DTE, "short")
    else:
        floor = width_floor
        add("pmcc_no_short", "no short open",
            "no short is open — the next one's strike must sit more than %s above the long's %g strike (the width test)"
            % ("—" if floor is None else _p(floor), long_strike),
            "strike above %s" % ("—" if floor is None else _p(long_strike + floor)), False, "short")
    add("pmcc_long_review", "review the long", "at %d days left on the long" % PMCC_LONG_REVIEW_DTE,
        "%s days left" % ("—" if long_dte is None else long_dte),
        long_dte is not None and long_dte <= PMCC_LONG_REVIEW_DTE, "long")
    return out


# s155 (Russ, 2026-11-08): the board shows rules as data, not sentences (standing rules, "Display rules for the
# board"). Each row: {key, rule, state, reading, line}. state: "fired" | "near" | "next" (not fired; `line` is the
# price or date to act on) | "pass" | "info" (applies alongside a fired rule, no colour). Built from the SAME
# values and comparisons as the verb chosen in _single_short; the self-test checks the first fired row against
# the verb. advice.json does not carry these rows (build() picks its keys) -- the Book's file is unchanged.
SHORT_RULE_VERB = {"close_count": "CLOSE", "tested": "TESTED", "take_profit": "TAKE_PROFIT",
                   "time_21": "TIME_21"}


def put_close_rows(spot, k, credit, mark):
    """s169 (Russ, 2026-11-29): a sold put's three close lines and how many are reached. Pure; prices per share.
    The lines: the stock at or below the strike; the buy-back (the stored mid) at or above PREMIUM_CLOSE_X times
    the premium taken in; the stock at or below break-even (strike - premium). Rows in order: the count, then the
    three lines. A line reached reads "near" (amber) while it is alone and "fired" (red) once CLOSE_LINES of them
    are reached, so one line on its own never reads as a rule that fired -- the put holds and the rest are lines
    to watch. Break-even sits below the strike, so it never lights alone. No stored mid: that line cannot be read
    and is not counted."""
    be = k - (credit or 0.0)
    pl = PREMIUM_CLOSE_X * credit if credit else None
    on = {"tested": spot <= k,
          "premium_2x": mark is not None and pl is not None and mark >= pl - 1e-9,
          "breakeven": spot <= be}
    lit = sum(1 for v in on.values() if v)
    hot = "fired" if lit >= CLOSE_LINES else "near"
    rule = {"tested": "Stock through the strike",
            "premium_2x": "Buy-back at %g× the premium" % PREMIUM_CLOSE_X,
            "breakeven": "Stock below break-even"}
    read = {"tested": ("spot %s below strike %s" % (_p(spot), _num(k)) if on["tested"] else
                       "spot %s, %.1f%% above strike %s" % (_p(spot), (spot - k) / spot * 100.0, _num(k))),
            "premium_2x": ("mid %s, sold %s" % (_p(mark), _p(credit)) if mark is not None else "no mid"),
            "breakeven": "spot %s, break-even %s" % (_p(spot), _p(be))}
    nxt = {"tested": "stock %s" % _p(k), "breakeven": "stock %s" % _p(be),
           "premium_2x": None if pl is None else "buy-back %s" % _p(pl)}
    lines = [{"key": key, "rule": rule[key], "state": hot if on[key] else "next",
              "reading": read[key], "line": None if on[key] else nxt[key]} for key in CLOSE_LINE_KEYS]
    rest = [r for r in lines if r["state"] == "next"]
    if any(r["key"] == "tested" for r in rest):      # break-even sits behind the strike: not yet a line to watch
        rest = [r for r in rest if r["key"] != "breakeven"]
    return [{"key": "close_count", "rule": "Any %d of 3 close lines" % CLOSE_LINES,
             "state": "fired" if lit >= CLOSE_LINES else ("near" if lit else "next"),
             "reading": "%d of 3 reached" % lit,
             "line": None if lit >= CLOSE_LINES else (" or ".join(r["line"] for r in rest if r["line"]) or None)}
            ] + lines


def short_rule_rows(is_cc, spot, k, delta, dte, kept, credit, expiry, earnings=None, mark=None):
    """The rule rows for one short put or covered call. Pure. expiry: ISO date; earnings: an ISO date inside the
    trade, or None; mark: the short's stored mid (a put's buy-back line reads it). A covered call keeps the tested
    row -- the spot past the strike, or delta >= 0.50 inside 21 days, _single_short's own comparison. A put
    carries the three close lines instead (put_close_rows; Russ, 2026-11-29), and no longer an assignment-default
    row: the rule it stated is gone -- a put is closed or rolled before assignment."""
    rows = []

    def add(key, rule, state, reading, line=None):
        rows.append({"key": key, "rule": rule, "state": state, "reading": reading, "line": line})

    if is_cc:
        by_price = spot >= k
        by_delta = delta is not None and abs(delta) >= TESTED_DELTA and dte is not None and dte <= TIME_EXIT_DTE
        side = "above" if spot >= k else "below"
        if by_price:
            add("tested", "Tested", "fired", "spot %s %s strike %s" % (_p(spot), side, _num(k)))
        elif by_delta:
            add("tested", "Tested", "fired", "delta %.2f, %d days" % (abs(delta), dte))
        else:
            add("tested", "Tested", "pass", "spot %s, %.1f%% %s strike %s"
                % (_p(spot), abs(spot - k) / spot * 100.0, side, _num(k)))
    else:
        rows.extend(put_close_rows(spot, k, credit, mark))
    bb = _half_up(credit * (1 - PROFIT_TAKE)) if credit else None
    # a short now dearer than it was sold has kept nothing: say the prices, not a negative percentage
    kept_s = ("—" if kept is None else "%.0f%% kept" % (kept * 100) if kept >= 0
              else "short %s, sold %s" % (_p(credit * (1 - kept)), _p(credit)))
    add("take_profit", "50% profit-take", "fired" if (kept is not None and kept >= PROFIT_TAKE) else "next",
        kept_s, None if bb is None else "buy back %s" % _p(bb))
    if dte is not None and dte <= TIME_EXIT_DTE:
        add("time_21", "21-day close-or-roll", "fired", "%d days" % dte)
    else:
        line = None
        if expiry:
            from datetime import timedelta
            line = (date.fromisoformat(str(expiry)[:10]) - timedelta(days=TIME_EXIT_DTE)).isoformat()[5:]
        add("time_21", "21-day close-or-roll", "next", "%s days" % ("—" if dte is None else dte), line)
    if is_cc:
        add("cc_earnings", "No earnings inside a covered call", "fired" if earnings else "pass",
            ("report %s" % str(earnings)[5:10]) if earnings else "none inside")
    return rows


# s156 (Russ, 2026-11-08): the PMCC's rule rows for the board, in short_rule_rows' format ({key, rule, state, reading,
# line}). The same values and comparisons as _diag_family's PMCC path, in its order, so the first fired row is the
# verb (PMCC_ROW_VERB; the self-test checks it). pmcc_rule_rows above stays for the closed and run-off cards.
PMCC_ROW_VERB = {"loss_limit": "LOSS_LIMIT", "itm_expiry": "DECIDE", "take_profit": "TAKE_PROFIT",
                 "time_21": "TIME_21", "long_review": "REVIEW_LONG", "short_open": "SELL_CALL"}


def pmcc_rows(whole, long_cost, long_expiry, long_dte, spot, short=None, short_mark=None, short_dte=None,
              width=(None, None), last_short=None):
    """The rule rows for one PMCC. Pure. short: the open short leg (strike, open_price, option_type, expiration)
    or None; width: fillopens.width_floor's (floor a share, long strike); last_short: the latest closed short leg
    (close_date, close_price) or None."""
    from datetime import timedelta
    rows = []

    def add(key, rule, state, reading, line=None):
        rows.append({"key": key, "rule": rule, "state": state, "reading": reading, "line": line})

    def minus(exp, days):
        return (date.fromisoformat(str(exp)[:10]) - timedelta(days=days)).isoformat()

    lim = LOSS_LIMIT_FRAC * long_cost
    add("loss_limit", "Loss limit (whole trade)", "fired" if whole <= -lim else "next", _m(whole, sign=True), _m(-lim))
    floor, lk = width
    floor_s = None if floor is None else "strike > %s" % _p(lk + floor)
    if short is not None:
        k = short["strike"]
        itm = (spot > k) if short.get("option_type") != "PUT" else (spot < k)
        where = "spot %.1f%% %s strike %s" % (abs(spot - k) / spot * 100.0, "through" if itm else "inside", _num(k))
        add("itm_expiry", "Short in the money, last %d days" % SHORT_EXPIRY_SOON_DAYS,
            "fired" if (short_dte is not None and short_dte <= SHORT_EXPIRY_SOON_DAYS and itm) else "pass",
            "%s days, %s" % ("—" if short_dte is None else short_dte, where))
        op = short.get("open_price")
        kept = (op - short_mark) / op if (op and short_mark is not None) else None
        kept_s = ("—" if kept is None else "%.0f%% kept" % (kept * 100) if kept >= 0
                  else "short %s, sold %s" % (_p(short_mark), _p(op)))
        add("take_profit", "Short 50% profit-take", "fired" if (kept is not None and kept >= PROFIT_TAKE) else "next",
            kept_s, None if not op else "buy back %s" % _p(_half_up(op * (1 - PROFIT_TAKE))))
        add("time_21", "Short 21 days left", "fired" if (short_dte is not None and short_dte <= TIME_EXIT_DTE) else "next",
            "%s days" % ("—" if short_dte is None else short_dte), minus(short["expiration"], TIME_EXIT_DTE)[5:])
    add("long_review", "Long review at %d days" % PMCC_LONG_REVIEW_DTE,
        "fired" if (long_dte is not None and long_dte <= PMCC_LONG_REVIEW_DTE) else "next",
        "%s days" % ("—" if long_dte is None else long_dte), minus(long_expiry, PMCC_LONG_REVIEW_DTE))
    if short is None:
        add("short_open", "Short open", "next",
            "none" + ("" if not last_short else " · closed %s at %s" % (str(last_short["close_date"])[5:10],
                                                                       _p(last_short["close_price"] or 0))))
        add("width_floor", "Next short: width floor", "next", floor_s or "—")
    else:
        add("width_floor", "Next short: width floor", "next", "—", floor_s)
    return rows


def limit_row(key, rule, used, cap):
    """One limit as a row: over / near (>= NEAR_FRAC of it) / pass. Pure."""
    state = "fired" if used > cap + 1e-6 else ("near" if cap and used >= NEAR_FRAC * cap else "pass")
    return {"key": key, "rule": rule, "state": state, "reading": "%s / %s" % (_m(used), _m(cap)), "line": None}


def _num(x):
    return "%g" % x


def _rec(p, verb, headline, reason, numbers=None, act=None, lean=None, marks=None, as_of=None, rules=None):
    needs, prio, label = VERBS[verb]
    return {"position_id": p["id"], "ticker": p["ticker"], "strategy": p["strategy"],
            "verb": verb, "label": label, "needs_you": needs, "priority": prio,
            "headline": headline, "reason": reason, "numbers": numbers or {},
            "act": act, "lean": lean, "marks": marks or [], "as_of": as_of, "rules": rules or []}


def _stale_headline(conn, p, what):
    """s150 (Russ, 2026-11-03): a position no snapshot has read yet (no `checks` row at all -- e.g. booked by
    the import after the day's last snapshot) says so; an old or bad reading keeps "no advice from an old reading"."""
    never = conn.execute("SELECT 1 FROM checks WHERE position_id=? LIMIT 1", (p["id"],)).fetchone() is None
    return "%s -- %s" % (what, "not read yet -- first reading at the next snapshot" if never
                         else "no advice from an old reading")


def _stale(rd, today):
    if rd is None:
        return "no stored reading"
    age = (today - date.fromisoformat(rd["checked_at"][:10])).days
    if age > STALE_DAYS:
        return "latest reading is from %s (%d days old)" % (rd["checked_at"][:10], age)
    if (rd.get("data_quality") or "GOOD") != "GOOD":
        return "latest reading (%s) is marked %s" % (rd["checked_at"][:16].replace("T", " "), rd["data_quality"])
    return None


# ---------------------------------------------------------------- single short

def _single_short(conn, p, legs, today):
    """CSP or covered call: one open short option (a covered call also has stock)."""
    is_cc = p["strategy"] == "COVERED_CALL"
    shorts = [l for l in legs if l["direction"] == "SHORT" and l["option_type"] in ("PUT", "CALL")]
    if len(shorts) != 1:
        return _rec(p, "STALE", "%s: can't read this position" % p["ticker"],
                    "expected one open short option, found %d" % len(shorts))
    l = shorts[0]
    rd = _leg_mark(conn, l, len([x for x in legs if x["option_type"] in ("PUT", "CALL")]), p["id"])
    sp = _spot(conn, p["id"])
    why = _stale(rd, today) or (_stale(sp, today) if sp else "no stored stock price")
    k, n, credit = l["strike"], l["contracts"] or 0, l["open_price"] or 0.0
    dte = _dte(l["expiration"], today)
    exp_s = str(l["expiration"])[:10]
    what = "%s %s %g %s x%d" % (p["ticker"], "call" if is_cc else "put", k, exp_s[5:], n)
    if why:
        return _rec(p, "STALE", _stale_headline(conn, p, what), why)
    mark, spot, delta = rd["current_price"], sp["spot_price"], rd.get("delta")
    kept = (credit - mark) / credit if credit else None
    pnl = (credit - mark) * 100 * n
    buy_half = _half_up(credit * (1 - PROFIT_TAKE))
    as_of = rd["checked_at"][:16].replace("T", " ")
    nums = {"credit": credit, "mark": mark, "kept_pct": None if kept is None else round(kept * 100, 1),
            "pnl": round(pnl, 2), "dte": dte, "spot": spot, "strike": k, "delta": delta,
            "resting_buy_back": buy_half}
    marks = []
    e_day, e_in = _earnings(conn, p["ticker"], today)
    e_inside = e_day is not None and e_in is not None and 0 <= e_in and dte is not None and e_in <= dte
    if e_inside:
        marks.append("earnings %s%s" % (e_day.isoformat()[5:],
                                       (" (in %d days)" % e_in) if e_in <= EARNINGS_SOON_DAYS else ""))
    if kept is not None and kept >= 0:
        status = "%.0f%% of the profit taken (%s), %d days left" % (kept * 100, _m(pnl, sign=True), dte)
    else:
        status = "%s on a %s credit, %d days left" % (_m(pnl, sign=True), _m(credit * 100 * n), dte)

    g = None if is_cc else _grade(conn, p["ticker"])
    rules = short_rule_rows(is_cc, spot, k, delta, dte, kept, credit, exp_s,
                            earnings=e_day.isoformat() if (is_cc and e_inside) else None, mark=mark)
    cnt = next((r for r in rules if r["key"] == "close_count"), None)
    lit = [r for r in rules if r["key"] in CLOSE_LINE_KEYS and r["state"] in ("fired", "near")]
    on = {r["key"] for r in lit}
    be = k - credit
    if not is_cc:
        nums.update({"breakeven": be, "close_lines": len(lit),
                     "premium_line": PREMIUM_CLOSE_X * credit if credit else None})
    # s169 (Russ, 2026-11-29): a put through its strike is closed or rolled before assignment -- this replaces
    # the old lean to take the shares while the name graded A-C. The lean appears where assignment is in
    # prospect (the close lines reached, or the 21-day rule with the stock through the strike).
    lean_assign = (None if (is_cc or spot > k) else
                   ("HELM leans: close or roll before assignment -- buying back now costs about %s (%s); "
                    "rolling out and down, if it still pays a net credit, is the alternative. Taking the shares "
                    "is a decision to buy %d shares at %g (%s, effective basis %s), not the default.%s"
                    % (_p(mark), _m(pnl, sign=True), 100 * n, k, _m(k * 100 * n), _p(be),
                       "" if g in PASSING else " %s grades %s." % (p["ticker"], g or "ungraded"))))

    if is_cc and (spot >= k or (delta is not None and abs(delta) >= TESTED_DELTA and dte <= TIME_EXIT_DTE)):
        return _rec(p, "TESTED", "%s -- tested: roll up and out, or let the shares go?" % what,
                    "%s is at %s, %s %s the %g strike%s." % (
                        p["ticker"], _p(spot), _p(abs(spot - k)), "above" if spot >= k else "below", k,
                        "" if delta is None else " (delta %.2f)" % abs(delta)),
                    nums, act="buy back now at about %s; or let the shares go at %g" % (_p(mark), k)
                    + _roll_hint(p["ticker"]),
                    lean=None, marks=marks, as_of=as_of, rules=rules)
    if cnt is not None and cnt["state"] == "fired":
        bits = []
        if "tested" in on:
            bits.append("%s below the %g strike" % (_p(abs(spot - k)), k))
        if "breakeven" in on:
            bits.append("below break-even %s" % _p(be))
        if "premium_2x" in on:
            bits.append("its buy-back %s is %g× the %s you sold it for"
                        % (_p(mark), PREMIUM_CLOSE_X, _p(credit)))
        why = " and ".join(bits) if len(bits) < 3 else ", ".join(bits[:-1]) + " and " + bits[-1]
        return _rec(p, "CLOSE", "%s -- close: %s close lines"
                    % (what, {2: "two of three", 3: "all three"}.get(len(lit), "%d of three" % len(lit))),
                    "%s is at %s, %s." % (p["ticker"], _p(spot), why),
                    nums, act="buy back now at about %s (%s)" % (_p(mark), _m(pnl, sign=True))
                    + _roll_hint(p["ticker"]),
                    lean=lean_assign, marks=marks, as_of=as_of, rules=rules)
    if kept is not None and kept >= PROFIT_TAKE:
        return _rec(p, "TAKE_PROFIT", "%s -- take the profit" % what,
                    "%.0f%% of the credit is taken (%s); the rule is 50%%." % (kept * 100, _m(pnl, sign=True)),
                    nums, act="your resting order at %s should fill; if it isn't placed, buy back at %s"
                    % (_p(buy_half), _p(buy_half)), marks=marks, as_of=as_of, rules=rules)
    if dte is not None and dte <= TIME_EXIT_DTE:
        return _rec(p, "TIME_21", "%s -- close or roll: %d days left" % (what, dte),
                    "The rule closes at 21 days; %s." % status, nums,
                    act="buy back at about %s (%s)" % (_p(mark), _m(pnl, sign=True)) + _roll_hint(p["ticker"]),
                    lean=lean_assign, marks=marks, as_of=as_of, rules=rules)
    heads = ""
    if cnt is not None and cnt["state"] == "near":
        heads = "; one close line reached (%s)%s" % (lit[0]["rule"].lower(),
                                                     ", next %s" % cnt["line"] if cnt["line"] else "")
    return _rec(p, "HOLD", "%s -- hold" % what,
                status + heads + ("; " + ", ".join(marks) if marks else "") + ".",
                nums, act="resting buy-back at %s" % _p(buy_half), marks=marks, as_of=as_of, rules=rules)


# ---------------------------------------------------------------- long + short

def _diag_family(conn, p, legs_all, today):
    """PMCC (rulebook 6) and the run-off DIAGONALs (their own exit_flags rules)."""
    from helm import exit_flags as EF
    is_pmcc = p["strategy"] == "PMCC"
    opts = [l for l in legs_all if l["option_type"] in ("PUT", "CALL")]
    open_ = [l for l in opts if l["status"] == "OPEN"]
    longs = [l for l in open_ if l["direction"] == "LONG"]
    shorts = [l for l in open_ if l["direction"] == "SHORT"]
    if len(longs) != 1:
        return _rec(p, "STALE", "%s: can't read this position" % p["ticker"],
                    "expected one open long, found %d" % len(longs))
    L = longs[0]
    sp = _spot(conn, p["id"])
    reads = {l["id"]: _leg_mark(conn, l, len(open_), p["id"]) for l in open_}
    why = next((w for w in [_stale(reads[l["id"]], today) for l in open_] if w), None) or \
        (_stale(sp, today) if sp else "no stored stock price")
    long_cost = (L["open_price"] or 0) * (L["multiplier"] or 100) * (L["contracts"] or 0)
    what = "%s %s (long %g %s" % (p["ticker"], "PMCC" if is_pmcc else "diagonal", L["strike"],
                                  str(L["expiration"])[:10][5:])
    what += (", short %g %s)" % (shorts[0]["strike"], str(shorts[0]["expiration"])[:10][5:])) if shorts else ", no short)"
    if why:
        return _rec(p, "STALE", _stale_headline(conn, p, what), why)
    spot = sp["spot_price"]
    # whole-trade P&L: closed legs at their close, open legs at their mark
    pnl, rent = 0.0, 0.0
    for l in opts:
        mult = (l["multiplier"] or 100) * (l["contracts"] or 0)
        px = l["close_price"] if l["status"] != "OPEN" else reads[l["id"]]["current_price"]
        if px is None:
            continue
        pnl += ((l["open_price"] - px) if l["direction"] == "SHORT" else (px - l["open_price"])) * mult
        if l["direction"] == "SHORT":
            rent += (l["open_price"] or 0) * mult - ((l["close_price"] or 0) * mult if l["status"] != "OPEN" else 0)
    l_dte = _dte(L["expiration"], today)
    as_of = min(reads[l["id"]]["checked_at"] for l in open_)[:16].replace("T", " ")
    nums = {"pnl": round(pnl, 2), "long_cost": round(long_cost, 2), "rent_banked": round(rent, 2),
            "loss_limit": round(-LOSS_LIMIT_FRAC * long_cost, 2), "long_dte": l_dte, "spot": spot}
    marks = []
    e_day, e_in = _earnings(conn, p["ticker"], today)
    status = "whole trade %s; the long cost %s and has %d days left" % (_m(pnl, sign=True), _m(long_cost), l_dte)
    rules = None
    if is_pmcc:     # s156: the board's rule rows, from the values below (pmcc_rows)
        from helm.fillopens import width_floor as _wfl
        _s0 = shorts[0] if shorts else None
        _cl = sorted((l for l in opts if l["direction"] == "SHORT" and l["status"] != "OPEN"),
                     key=lambda l: (str(l["close_date"] or ""), str(l["id"])))
        rules = pmcc_rows(pnl, long_cost, L["expiration"], l_dte, spot, _s0,
                          reads[_s0["id"]]["current_price"] if _s0 else None,
                          _dte(_s0["expiration"], today) if _s0 else None, _wfl(opts), _cl[-1] if _cl else None)

    if pnl <= -LOSS_LIMIT_FRAC * long_cost:
        return _rec(p, "LOSS_LIMIT", "%s -- loss limit reached" % what,
                    "The whole trade is %s, past the limit of %s (half the long's cost)." % (
                        _m(pnl, sign=True), _m(-LOSS_LIMIT_FRAC * long_cost)),
                    nums, act="close the whole trade, or log why you're holding it", as_of=as_of, rules=rules)

    firing = set() if is_pmcc else EF.diag_firing_now(conn, p["id"])
    S0 = shorts[0] if shorts else None
    if S0 is not None:
        s_mark = reads[S0["id"]]["current_price"]
        s_dte = _dte(S0["expiration"], today)
        itm = (spot > S0["strike"]) if S0["option_type"] == "CALL" else (spot < S0["strike"])
        n = S0["contracts"] or 0
        nums.update({"short_strike": S0["strike"], "short_dte": s_dte, "short_mark": s_mark,
                     "short_credit": S0["open_price"]})
        s_what = "short %g %s x%d" % (S0["strike"], "call" if S0["option_type"] == "CALL" else "put", n)
        if s_dte is not None and s_dte <= SHORT_EXPIRY_SOON_DAYS and itm:
            return _rec(p, "DECIDE", "%s -- decide before %s: the %s is in the money" % (
                            what, str(S0["expiration"])[:10][5:], s_what),
                        "%s is at %s, %s through the %g strike, with %d days left. No rule picks for you." % (
                            p["ticker"], _p(spot), _p(abs(spot - S0["strike"])), S0["strike"], s_dte),
                        nums, act="buy it back at about %s (%s for %d), or roll it out; if it's left, "
                        "expect assignment -- %d shares called away at %g against your long" % (
                            _p(s_mark), _m(s_mark * 100 * n), n, 100 * n, S0["strike"])
                        + (_roll_hint(p["ticker"]) if is_pmcc else ""),
                        as_of=as_of, rules=rules)
        if "breach" in firing:
            return _rec(p, "DECIDE", "%s -- the short is breached" % what,
                        "%s at %s is through the %g short for two days running. %s." % (
                            p["ticker"], _p(spot), S0["strike"], status.capitalize()),
                        nums, act="roll the short, buy it back at about %s, or close the whole trade"
                        % _p(s_mark) + (_roll_hint(p["ticker"]) if is_pmcc else ""), as_of=as_of, rules=rules)
        s_kept = (S0["open_price"] - s_mark) / S0["open_price"] if S0["open_price"] else None
        if s_kept is not None and s_kept >= PROFIT_TAKE:
            bb = _half_up(S0["open_price"] * (1 - PROFIT_TAKE))
            return _rec(p, "TAKE_PROFIT", "%s -- take the profit on the short" % what,
                        "The short has given up %.0f%% of its %s credit." % (s_kept * 100, _p(S0["open_price"])),
                        nums, act="buy the short back at %s%s" % (
                            _p(bb) if is_pmcc else _p(s_mark),
                            " (your resting order)" if is_pmcc else ""), as_of=as_of, rules=rules)
        if is_pmcc and s_dte is not None and s_dte <= TIME_EXIT_DTE:
            return _rec(p, "TIME_21", "%s -- close or roll the short: %d days left" % (what, s_dte),
                        "The rule closes the short at 21 days.", nums,
                        act="buy it back at about %s, or roll up and out for a credit" % _p(s_mark)
                        + _roll_hint(p["ticker"]), as_of=as_of, rules=rules)
    long_kinds = [k for k in ("long_stop", "long_giveback", "long_dte7", "long_dte21") if k in firing]
    if long_kinds:
        return _rec(p, "LONG_RULE", "%s -- %s" % (what, EF.KIND_LABEL[long_kinds[0]]),
                    "The long's own rule fired (%s). %s." % (EF.KIND_LABEL[long_kinds[0]], status.capitalize()),
                    nums, act="sell the long (or the whole trade), or log why you're holding", as_of=as_of, rules=rules)
    if is_pmcc and l_dte is not None and l_dte <= PMCC_LONG_REVIEW_DTE:
        return _rec(p, "REVIEW_LONG", "%s -- review the long: %d days left" % (what, l_dte),
                    "The rule reviews the long at 90 days. %s." % status.capitalize(), nums, as_of=as_of, rules=rules)
    if S0 is None:
        from helm.fillopens import width_floor
        width = width_floor(opts)[0]
        nums["width_floor"] = round(width, 2)
        if is_pmcc:
            # s167 (Russ, 2026-11-27): no standing reminder to sell a call -- a call is priced only when he asks
            return _rec(p, "HOLD", "%s -- hold" % what,
                        "%s. No call sold against it; one is priced only when you ask -- its strike must sit "
                        "more than %s above the long's %g strike (the width test)."
                        % (status.capitalize(), _p(width), L["strike"]), nums, as_of=as_of, rules=rules)
        return _rec(p, "DECIDE",
                    "%s -- %s" % (what, "the long has no short on it"),
                    "No short is open. %s." % status.capitalize(), nums,
                    act="run `cd ~/Projects/helm && helm calls` for three choices -- a 30-60 day, 0.20-0.30 "
                    "delta call whose strike sits more than %s above the long's %g strike (the width test)"
                    % (_p(width), L["strike"]), as_of=as_of, rules=rules)
    pend = [d for d in EF.pending(conn, ensure=False) if d["position_id"] == p["id"]] if not is_pmcc else []
    if pend:
        d = pend[0]
        return _rec(p, "OPEN_FLAG", "%s -- a flag from %s is still open" % (what, d["flag_date"][5:]),
                    "'%s' fired on %s and has no keep or close logged%s. %s." % (
                        d["label"], d["flag_date"], "" if d["still_firing"] else " (not firing now)",
                        status.capitalize()), nums, act="log a keep reason, or close", as_of=as_of, rules=rules)
    if e_day is not None and e_in is not None and e_in >= 0 and S0 is not None and e_in <= (_dte(S0["expiration"], today) or 0):
        marks.append("earnings %s%s" % (e_day.isoformat()[5:],
                                       (" (in %d days)" % e_in) if e_in <= EARNINGS_SOON_DAYS else ""))
    return _rec(p, "HOLD", "%s -- hold" % what, status + ("; " + ", ".join(marks) if marks else "") + ".",
                nums, marks=marks, as_of=as_of, rules=rules)


# ---------------------------------------------------------------- rule flags

def _flag(key, headline, reason, act, numbers=None):
    needs, prio, label = VERBS["OVER_RULE"]
    return {"position_id": None, "ticker": key, "strategy": None, "verb": "OVER_RULE", "label": label,
            "needs_you": needs, "priority": prio, "headline": headline, "reason": reason,
            "numbers": numbers or {}, "act": act, "lean": None, "marks": [], "as_of": None}


_PLAIN = {"CSP": "put", "COVERED_CALL": "covered call", "DIAGONAL": "diagonal", "PMCC": "PMCC",
          "DIAGONAL_PUT": "diagonal put"}


# s154 (Russ, 2026-11-08): ONE order for every list of open positions the board shows, and for the
# cards' previous / next -- A-Z by ticker; on one ticker puts, then covered calls, PMCCs, diagonals,
# shares; then the nearest open expiry; then the id. Display only: nothing it advises depends on it.
ORDER_STRATEGY = ("CSP", "COVERED_CALL", "PMCC", "DIAGONAL", "DIAGONAL_PUT", "SHARES")


def order_key(ticker, strategy=None, expiry=None, ident=None):
    """The sort key behind position_order(), for rows that carry their own fields (e.g. HELM-held shares)."""
    s = ORDER_STRATEGY.index(strategy) if strategy in ORDER_STRATEGY else len(ORDER_STRATEGY)
    return ((ticker or "").upper(), s, str(expiry or "9999-12-31")[:10], str(ident or ""))


def position_keys(db=None, account_id=None):
    """{position id: order_key} for the open REAL positions (expiry = the nearest OPEN leg's). Read-only."""
    conn = S._conn(db)
    try:
        q = ("SELECT p.id, p.ticker, p.strategy, (SELECT MIN(l.expiration) FROM legs l WHERE l.position_id=p.id "
             "AND l.status='OPEN') AS exp FROM positions p WHERE p.book='REAL' AND p.status='OPEN'"
             + (" AND p.account_id=?" if account_id else ""))
        return {r["id"]: order_key(r["ticker"], r["strategy"], r["exp"], r["id"])
                for r in conn.execute(q, ((account_id,) if account_id else ())).fetchall()}
    finally:
        conn.close()


def position_order(db=None, account_id=None):
    """The open REAL positions' ids in the board's one order -- the cards' previous / next."""
    keys = position_keys(db, account_id)
    return sorted(keys, key=keys.get)


def in_order(items, keys, id_key="position_id"):
    """items in the one order: an open position by its key (position_keys); any other row (no id -- e.g.
    HELM-held shares -- or not open) by order_key on its own ticker and strategy, so it falls in A-Z among
    them. A stable sort -- ties keep their given order."""
    return sorted(items, key=lambda r: keys[r.get(id_key)] if r.get(id_key) in keys
                  else order_key(r.get("ticker"), r.get("strategy")))


def _what_frees(w):
    w = w.lower()
    if w.startswith("csp"):
        return "closing the put"
    if "share" in w:
        return "selling the shares"
    for k in ("pmcc", "diagonal put", "diagonal"):
        if w.startswith(k):
            return "closing the %s" % k.replace("pmcc", "PMCC")
    return "closing the " + w.replace(" at cost", "")


def _frees(items):
    return "; ".join("%s frees %s" % (_what_frees(it["what"]), _m(it["dollars"]))
                     for it in sorted(items, key=lambda i: i["dollars"]))


def rule_flags(conn, b, today):
    out = []
    if b["used"] > b["share"] + 1e-6:
        out.append(_flag("SLEEVE", "The sleeve is over its share",
                         "%s in use of %s, %s over. Nothing is forced; every new put or PMCC is declined."
                         % (_m(b["used"]), _m(b["share"]), _m(b["used"] - b["share"])),
                         "hold until expiries free room, or close something to make room",
                         {"used": b["used"], "share": b["share"]}))
    for t in b["over_name"]:
        v = b["by_name"][t]
        its = [it for it in b["items"] if S.name_key(it["ticker"]) == t]
        out.append(_flag(t, "%s is over the name limit" % t,
                         "%s uses %s, %s over the %s limit (20%% of the sleeve). Nothing is forced; new %s "
                         "trades are declined." % (t, _m(v), _m(v - b["name_cap"]), _m(b["name_cap"]), t),
                         "hold, or reduce: " + _frees(its), {"in_use": v, "limit": b["name_cap"]}))
    for sec in b["over_sector"]:
        v = b["by_sector"][sec]
        its = [it for it in b["items"] if it["sector"] == sec]
        out.append(_flag(sec, "%s is over the sector limit" % sec,
                         "%s uses %s, %s over the %s limit (30%% of the sleeve), across %s. Nothing is forced; new "
                         "trades in it are declined." % (sec, _m(v), _m(v - b["sector_cap"]), _m(b["sector_cap"]),
                                                         ", ".join(sorted({it["ticker"] for it in its}))),
                         "hold, or reduce: " + _frees(its), {"in_use": v, "limit": b["sector_cap"]}))
    held = {}
    for p in conn.execute("SELECT ticker, strategy FROM positions WHERE book='REAL' AND status='OPEN'"):
        held.setdefault(p["ticker"], []).append(p["strategy"])
    for t in sorted(held):
        g = _grade(conn, t)
        if g not in PASSING:
            out.append(_flag(t, "%s grades %s -- below C" % (t, g or "ungraded"),
                             "Your rules offer only A-C names (or approved funds). You hold %s (%s); its latest "
                             "grade is %s, so taking shares there is not the default." % (
                                 t, ", ".join(sorted({_PLAIN.get(x, x.lower()) for x in held[t]})), g or "none"),
                             "keep it and let it run, or close it"))
    for p in conn.execute("SELECT * FROM positions WHERE book='REAL' AND status='OPEN' AND strategy='COVERED_CALL'"):
        e_day, e_in = _earnings(conn, p["ticker"], today)
        for l in conn.execute("SELECT * FROM legs WHERE position_id=? AND status='OPEN' AND direction='SHORT' "
                              "AND option_type='CALL'", (p["id"],)):
            dte = _dte(l["expiration"], today)
            if e_in is not None and dte is not None and 0 <= e_in <= dte:
                out.append(_flag(p["ticker"], "%s covered call has earnings inside the trade" % p["ticker"],
                                 "Earnings %s fall before the %s expiry; your rule is no earnings inside a "
                                 "covered call." % (e_day.isoformat(), str(l["expiration"])[:10]),
                                 "keep it through the report, or buy the call back before it"))
    return out


def book_limit_flags(account_id=None, db=None, today=None, view=None):
    """s138 (Russ, 2026-10-27): the whole-book theta range and beta-weighted delta
    limit -- outside either is a flag for Russ, like the sleeve, name and sector
    limits. From helm.bookview (stored readings only); never resolves anything."""
    from helm import bookview as V      # lazy: bookview imports this module
    v = view or V.view(account_id, db)
    L = v["limits"]
    rows = v["positions"]
    stale = (" Readings: %s -- check before acting." % "; ".join(L["stale"])) if L["stale"] else ""
    nums = {k: L[k] for k in ("theta", "theta_pct", "theta_lo", "theta_hi", "bw_delta", "delta_cap")}

    def top(key, n=3):
        rs = sorted((r for r in rows if r.get(key)), key=lambda r: -(r[key] or 0))[:n]
        return ", ".join("%s %s %s" % (r["ticker"], {"SHARES": "shares"}.get(r["strategy"], _PLAIN.get(r["strategy"], r["strategy"].lower())),
                                      _m(r[key], sign=True)) for r in rs)
    out = []
    if L["theta_state"] == "high":
        out.append(_flag("THETA", "Premium is running rich: %s a day" % _m(L["theta"]),
                         "Theta is %.3f%% of the sleeve a day, above your 0.12%% (%s). Premium that rich means "
                         "more risk -- it came with the May-June losses. Largest: %s.%s" % (
                             100 * L["theta_pct"], _m(L["theta_hi"]), top("theta"), stale),
                         "hold, or close or skip the richest positions", nums))
    elif L["theta_state"] == "low" and rows:
        out.append(_flag("THETA", "The sleeve is idle: %s a day" % _m(L["theta"]),
                         "Theta is %.3f%% of the sleeve a day, below your 0.05%% (%s).%s" % (
                             100 * L["theta_pct"], _m(L["theta_lo"]), stale),
                         "look at the new puts, or leave it idle", nums))
    if L["delta_state"] == "over":
        out.append(_flag("DELTA", "The book moves like %s of the S&P 500" % _m(abs(L["bw_delta"])),
                         "Beta-weighted delta is %s, %s over your limit of half the sleeve (%s). Largest: %s.%s" % (
                             _m(L["bw_delta"], sign=True), _m(abs(L["bw_delta"]) - L["delta_cap"]),
                             _m(L["delta_cap"]), top("bw_delta"), stale),
                         "hold, or reduce the largest; new puts add to it", nums))
    return out


# ---------------------------------------------------------------- the book

def advise(db=None, today=None, account_id=None, book_limits=True):
    today = today or date.today()
    conn = S._conn(db)
    try:
        q = "SELECT * FROM positions WHERE book='REAL' AND status='OPEN'" + (" AND account_id=?" if account_id else "")
        out = []
        for p in conn.execute(q, ((account_id,) if account_id else ())).fetchall():
            legs_all = [dict(r) for r in conn.execute("SELECT * FROM legs WHERE position_id=?", (p["id"],))]
            legs = [l for l in legs_all if l["status"] == "OPEN"]
            if p["strategy"] in ("CSP", "COVERED_CALL"):
                out.append(_single_short(conn, p, legs, today))
            elif p["strategy"] in S.DIAG_FAMILY:
                out.append(_diag_family(conn, p, legs_all, today))
            else:
                out.append(_rec(p, "DECIDE", "%s %s -- a retired structure" % (p["ticker"], p["strategy"]),
                                "HELM no longer advises on %s; it finishes under the rules it was opened under."
                                % p["strategy"]))
        b = S.book(account_id, db)
        for r in out:                       # s155: this position's name and sector against their limits
            if r.get("position_id") and r["verb"] != "STALE":
                nk = S.name_key(r["ticker"])
                sec = b["sector_of_name"].get(nk) or b["sector_of_name"].get(r["ticker"])
                r["rules"] = r["rules"] + [limit_row("name_limit", "%s name limit (20%%)" % nk,
                                                     b["by_name"].get(nk, 0.0), b["name_cap"])]
                if sec:
                    r["rules"].append(limit_row("sector_limit", "%s sector limit (30%%)" % sec,
                                                b["by_sector"].get(sec, 0.0), b["sector_cap"]))
        out.extend(rule_flags(conn, b, today))
        if book_limits:
            try:
                out.extend(book_limit_flags(account_id, db, today))
            except Exception as exc:      # noqa: BLE001 -- a failed check must not take the advice down
                out.append(_flag("LIMITS", "The book's theta and delta limits couldn't be checked",
                                 "%s: %s" % (type(exc).__name__, exc), "look at Details, or ask a session"))
        out.sort(key=lambda r: (r["priority"], r["ticker"]))
        return out
    finally:
        conn.close()


SNAPSHOT_SLOTS = ("10:00", "12:30", "15:15")   # com.helm.snapshot.daily (audit_cmd.EXPECTED_RUNS)
SLOT_WINDOW_MIN = 40                           # a slot's readings land within this many minutes of its start


def _day_label(d):
    return date.fromisoformat(d).strftime("%a %m-%d")


def _import_close_times(conn, ids):
    """When the Fidelity import booked each position's close: {position_id: 'YYYY-MM-DDTHH:MM'}.
    The import stamps a close 16:00 on its trade date (date only); the snapshot stops reading the
    position as soon as it is booked, so coverage needs the booking time (s157)."""
    out = {}
    if not ids:
        return out
    try:
        q = ("SELECT position_id, MAX(imported_at) FROM broker_fills WHERE outcome='BOOKED' "
             "AND position_id IN (%s) GROUP BY position_id" % ",".join("?" * len(ids)))
        for pid, at in conn.execute(q, list(ids)).fetchall():
            if at:
                out[pid] = str(at)[:16]
    except sqlite3.OperationalError:
        pass                      # no broker_fills table (an old copy, a self-test)
    return out


def coverage(conn, day=None, now=None):
    """Did every real position get a reading at every snapshot slot on `day`?
    `day` defaults to the latest day with a reading on a real position. A
    position is expected only at slots after it was BOOKED in HELM (created_at):
    a fill typed in later and backdated (JPM's put, sold 10-22, booked 10-23
    11:03) could not have been read before it existed.
    A slot is judged only once its window (SLOT_WINDOW_MIN) has ended, so today's later
    snapshots are not counted missed before they run; a close booked by the import counts
    from the time it was booked, not the 16:00 stamp (s157). `now` is for tests.
    Returns {day, n, missed: [(ticker, slot)]}."""
    if day is None:
        r = conn.execute("SELECT MAX(substr(k.checked_at,1,10)) FROM checks k JOIN positions p "
                         "ON p.id=k.position_id WHERE p.book='REAL'").fetchone()
        day = r[0] if r else None
    if not day:
        return None
    pos = conn.execute("SELECT id, ticker, opened_at, created_at, closed_at FROM positions WHERE book='REAL' "
                       "AND substr(opened_at,1,10) <= ? AND (closed_at IS NULL OR substr(closed_at,1,10) >= ?) "
                       "ORDER BY ticker", (day, day)).fetchall()
    from datetime import timedelta
    now = now or datetime.now()
    booked_close = _import_close_times(conn, [p["id"] for p in pos if p["closed_at"]])
    missed = []
    for p in pos:
        known = max(str(p["opened_at"] or ""), str(p["created_at"] or ""))
        for slot in SNAPSHOT_SLOTS:
            start = datetime.fromisoformat("%sT%s" % (day, slot))
            end = start + timedelta(minutes=SLOT_WINDOW_MIN)
            if end > now:
                continue          # this slot's window hasn't ended yet: not judged
            if known[:10] > day or (known[:10] == day and len(known) > 10 and known[11:16] > slot):
                continue
            gone = str(p["closed_at"] or "")
            bc = booked_close.get(p["id"], "")
            if bc[:10] == day and bc < gone[:16]:
                gone = bc         # booked closed by the import earlier than its 16:00 stamp
            if gone[:10] == day and (len(gone) <= 10 or gone[11:16] <= slot):
                continue          # closed before this slot (a date-only close counts as before every slot)
            hit = conn.execute("SELECT 1 FROM checks WHERE position_id=? AND checked_at >= ? AND checked_at < ? LIMIT 1",
                               (p["id"], start.isoformat(), end.isoformat())).fetchone()
            if not hit:
                missed.append((p["ticker"], slot))
    return {"day": day, "n": len(pos), "missed": missed}


def coverage_text(cov):
    if not cov:
        return "no readings stored yet"
    day = date.fromisoformat(cov["day"]).strftime("%A")
    if not cov["missed"]:
        return "%s's check: all %d positions read at every snapshot" % (day, cov["n"])
    by = {}
    for t, slot in cov["missed"]:
        by.setdefault(t, []).append(slot)
    return "%s's check: %s" % (day, "; ".join("%s missed %s" % (t, ", ".join(v)) for t, v in sorted(by.items())))


def status(db=None, account_id=None, root=None):
    """The page's one status line: sleeve, freshness, snapshot coverage, the latest audit verdict."""
    b = S.book(account_id, db)
    conn = S._conn(db)
    try:
        r = conn.execute("SELECT MAX(k.checked_at) FROM checks k JOIN positions p ON p.id=k.position_id "
                         "WHERE p.book='REAL' AND p.status='OPEN'").fetchone()
        marks_at = r[0][:16].replace("T", " ") if r and r[0] else None
        cov = coverage(conn)
    finally:
        conn.close()
    verdict = None
    try:
        import glob
        root = root or os.environ.get("HELM_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        files = sorted(glob.glob(os.path.join(root, "logs", "audit_eod_*.txt")))
        if files:
            for line in open(files[-1], errors="replace"):
                if line.startswith("VERDICT:"):
                    verdict = {"file": os.path.basename(files[-1]), "text": line.strip()[len("VERDICT:"):].strip()}
                    break
    except Exception:
        verdict = None
    return {"sleeve": b["share"], "in_use": b["used"], "free": b["share"] - b["used"],
            "marks_at": marks_at, "audit": verdict, "gross": True,
            "prices_as_of": ("%s, %s" % (_day_label(marks_at[:10]), marks_at[11:16])) if marks_at else None,
            "coverage": cov, "coverage_text": coverage_text(cov)}


_JOB_NAME = {"ivr refresh": "Volatility refresh", "snapshot": "Snapshots"}


def health(brief, db=None):
    """Health page, in plain words, from `helm audit eod --json` (the audit is the one
    implementation of "did the day collect"; this only says what it found). Returns
    {sentence, todo: [..], jobs: [..], other: n}."""
    res = brief.get("results") or []
    day = brief.get("date")
    conn = S._conn(db)
    try:
        cov = coverage(conn, day)
    finally:
        conn.close()
    todo, handled = [], set()
    for r in res:
        n, st, det = r.get("name", ""), r.get("status"), r.get("detail") or ""
        if n.startswith("retry: ivr") and "still failing:" in det:
            names = det.split("still failing:")[1].strip()
            todo.append("The volatility refresh keeps failing on %s. If it's a junk watchlist row, remove it "
                        "(helm watchlist remove %s)." % (names, names.split(",")[0].strip()))
            handled.add(n)
        elif n.startswith("slot:") and st == "FAIL":
            todo.append("%s didn't run on time (%s)." % (n[6:].capitalize(), det))
            handled.add(n)
        elif n == "broker reachable" and st != "PASS":
            todo.append("The broker connection was down: %s. Check IB Gateway is logged in." % det)
            handled.add(n)
        elif n == "machine awake" and st != "PASS":
            todo.append("The Mac was asleep or off during market hours: %s." % det)
            handled.add(n)
        elif n == "agent roster" and st == "FAIL":
            todo.append("The scheduled jobs aren't what HELM expects: %s." % det)
            handled.add(n)
    jobs = []
    slots = {}
    for r in res:
        n = r.get("name", "")
        if n.startswith("slot: "):
            label, t = n[6:].rsplit(" ", 1)
            slots.setdefault(label, []).append((t, r.get("status") == "PASS"))
    for label, ts in slots.items():
        ok = all(x[1] for x in ts)
        jobs.append("%s: %s -- %s" % (_JOB_NAME.get(label, label.capitalize()), ", ".join(x[0] for x in ts),
                                      "all on time" if ok and len(ts) > 1 else ("on time" if ok else "not all on time")))
    for r in res:
        if r.get("name") == "broker reachable":
            jobs.append("Broker connection: %s" % (r.get("detail") or ""))
    other = sum(1 for r in res if r.get("status") in ("FAIL", "WARN") and r.get("name") not in handled)
    if cov and cov.get("day") == day:
        lead = "%s: %s." % (_day_label(day), coverage_text(cov).split(": ", 1)[1].replace(
            "all %d positions" % cov["n"], "all %d of your positions" % cov["n"]))
    else:
        lead = "%s: no readings of your positions that day." % (_day_label(day) if day else "--")
    sentence = lead + (" Nothing for you to do." if not todo else
                       " %s for you:" % ("One thing" if len(todo) == 1 else "%d things" % len(todo)))
    return {"sentence": sentence, "todo": todo, "jobs": jobs, "other": other}


def last_audit_day(root):
    """s153: the day of the newest end-of-day report HELM wrote (logs/audit_eod_YYYY-MM-DD.txt,
    the 16:15 run), or None. On a weekend or before 16:15 that is the last finished session."""
    import glob, re
    days = []
    for p in glob.glob(os.path.join(root, "logs", "audit_eod_*.txt")):
        m = re.search(r"audit_eod_(\d{4}-\d\d-\d\d)\.txt$", p)
        if m:
            days.append(m.group(1))
    return max(days) if days else None


def health_flag(brief, db=None):
    """s153 (Russ, 2026-11-07): Today's one-line warning from the last end-of-day check, or None when
    it found nothing for Russ to do. Read from `health()` -- the Health page's own "things for you" --
    so Today's line and the page can't disagree; routine WARNs (the Health page's "other") don't count."""
    if not brief:
        return None
    if brief.get("error"):
        return {"text": "The last end-of-day check couldn't be read (%s)." % brief["error"], "day": None, "n": 0}
    h = health(brief, db)
    todo = h["todo"]
    if not todo:
        return None
    day = brief.get("date")
    more = len(todo) - 1
    text = "%s's check found %s: %s%s" % (
        _day_label(day) if day else "The last", "a problem" if not more else "%d problems" % len(todo),
        todo[0], "" if not more else " (+%d more)" % more)
    return {"text": text, "day": day, "n": len(todo)}


def _report():
    from rich.console import Console
    con = Console()
    st = status()
    free = st["free"]
    con.print("[bold]HELM -- today[/bold]   sleeve %s, in use %s, %s   marks %s"
              % (_m(st["sleeve"]), _m(st["in_use"]),
                 ("room %s" % _m(free)) if free > 0 else "[yellow]full[/yellow] (%s over)" % _m(-free),
                 st["marks_at"] or "--"))
    if st["audit"]:
        con.print("[dim]last audit (%s): %s[/dim]" % (st["audit"]["file"], st["audit"]["text"]))
    recs = advise()
    flags = [r for r in recs if r["verb"] == "OVER_RULE"]
    need = [r for r in recs if r["needs_you"] and r["verb"] != "OVER_RULE"]
    if flags:
        con.print("\n[bold]Over your rules[/bold] -- you decide")
        for r in flags:
            con.print("  [bold]%s[/bold]\n    %s\n    -> %s" % (r["headline"], r["reason"], r["act"]))
    con.print("\n[bold]Needs you[/bold]" + ("" if need else ": nothing today."))
    for r in need:
        con.print("  [bold]%s[/bold]\n    %s" % (r["headline"], r["reason"]))
        if r["act"]:
            con.print("    -> %s" % r["act"])
        if r["lean"]:
            con.print("    %s" % r["lean"])
    hold = [r for r in recs if not r["needs_you"]]
    if hold:
        con.print("\n[bold]Holding[/bold]")
        for r in hold:
            con.print("  %s: %s" % (r["headline"].replace(" -- hold", ""), r["reason"]))
    con.print("\n[dim]From stored readings (as of each line's reading); advice only -- you decide and place every trade. "
              "Not yet available: ex-dividend dates (none stored).[/dim]")


# ---------------------------------------------------------------- advice.json (s143)
# The Book of Books' combined view (HELM + Factor Lab) reads HELM's advice from a
# file HELM writes after each scheduled snapshot (Russ, 2026-10-31). READ-ONLY for
# the Book; `helm advise` and the board are unchanged. Built from the same advise()
# call, so the three can't disagree.
#   advice.json         the last GOOD advice (kept as is when a slot fails)
#   advice-status.json  written every slot: run time, ok / failed / skipped, reason
# Written to a temp file in the same folder, then swapped in (os.replace), so a
# reader never sees half a file. Nothing here writes the database.

SCHEMA_VERSION = 1
ADVICE_FILE = "advice.json"
STATUS_FILE = "advice-status.json"
BOOK_FLAG_KEYS = ("SLEEVE", "THETA", "DELTA", "LIMITS")


def _now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def out_dir():
    """HELM_ADVICE_DIR, else <HELM folder>/Claude outputs."""
    from pathlib import Path
    d = os.environ.get("HELM_ADVICE_DIR")
    if d:
        return Path(d).expanduser()
    from helm.config import PROJECT_ROOT
    return PROJECT_ROOT / "Claude outputs"


def writes_allowed():
    """(ok, why). A run on a database COPY (HELM_DB pointed elsewhere) must never
    overwrite the Book's live file, unless HELM_ADVICE_DIR says where to write."""
    if os.environ.get("HELM_ADVICE_DIR"):
        return True, None
    from helm.config import DB_PATH, DATA_DIR
    if os.path.realpath(str(DB_PATH)) == os.path.realpath(str(DATA_DIR / "helm.db")):
        return True, None
    return False, "HELM_DB is a copy (%s) and HELM_ADVICE_DIR is not set" % DB_PATH


def slot_of(when_iso):
    """The scheduled slot ('10:00', '12:30', '15:15') a run started in, else None."""
    if not when_iso:
        return None
    try:
        t = datetime.fromisoformat(str(when_iso)[:19])
    except ValueError:
        return None
    for s in SNAPSHOT_SLOTS:
        h, m = (int(x) for x in s.split(":"))
        start = t.replace(hour=h, minute=m, second=0, microsecond=0)
        if 0 <= (t - start).total_seconds() <= SLOT_WINDOW_MIN * 60:
            return s
    return None


def _share_line(h, covered_by, grade):
    """HELM's line for HELM-held shares -- the covered-call rules (rulebook v0.2 s5)."""
    t, sh, free = h["ticker"], h["shares"], h["free_shares"]
    basis = h["effective_basis"]
    b = _p(basis) if basis is not None else "unknown"
    cov = (" Covered by: %s." % ", ".join("%s (%s)" % (c["position_id"], _PLAIN.get(c["strategy"], c["strategy"].lower()))
                                          for c in covered_by)) if covered_by else ""
    if h["contracts"] >= 1:
        # s167 (Russ, 2026-11-27): no standing reminder to sell a covered call -- priced only when he asks
        verb, head = "HOLD", "%s %d shares -- hold" % (t, sh)
        reason = ("%d of %d shares have no call on them; a covered call is priced only when you ask "
                  "(effective basis %s).%s" % (free, sh, b, cov))
        act = None
    elif free > 0:
        verb, head = "HOLD", "%s %d shares -- hold" % (t, sh)
        reason = "%d shares have no call on them, fewer than 100, so no call can be sold on them.%s" % (free, cov)
        act = None
    else:
        verb, head = "HOLD", "%s %d shares -- hold" % (t, sh)
        reason = "All %d shares have a call on them; that position's line is the advice.%s" % (sh, cov)
        act = None
    needs, prio, label = VERBS[verb]
    return {"verb": verb, "label": label, "needs_you": needs, "priority": prio,
            "headline": head, "reason": reason, "act": act, "lean": None}


def _share_entries(db, view_rows):
    from helm import calltool as C
    conn = S._conn(db)
    try:
        out = []
        ids = {r["ticker"]: r["id"] for r in conn.execute("SELECT id, ticker FROM stock_positions")} \
            if S._has_table(conn, "stock_positions") else {}
        hs = C.holdings(conn) if ids else []
        px = {r["ticker"]: r for r in view_rows if r.get("strategy") == "SHARES"}
        for h in hs:
            t = h["ticker"]
            covered_by = [{"position_id": r["id"], "strategy": r["strategy"]} for r in conn.execute(
                "SELECT DISTINCT p.id, p.strategy FROM positions p JOIN legs l ON l.position_id=p.id "
                "WHERE p.book='REAL' AND p.status='OPEN' AND p.strategy='COVERED_CALL' AND p.ticker=? "
                "AND l.status='OPEN' AND l.direction='SHORT' AND l.option_type='CALL' ORDER BY p.id", (t,))]
            g = _grade(conn, t)
            v = px.get(t, {})
            out.append({"kind": "shares", "id": ids.get(t), "ticker": t, "shares": h["shares"],
                        "effective_basis": h["effective_basis"], "cost_basis": h["cost_basis"],
                        "basis_note": h.get("basis_note"), "grade": g,
                        "call_on_them": h["free_shares"] < h["shares"], "shares_without_call": h["free_shares"],
                        "covered_by": covered_by, "price": v.get("spot"), "price_as_of": v.get("as_of"),
                        "price_note": v.get("price_note"),
                        "recommendation": _share_line(h, covered_by, g), "rule_flags": []})
        return out
    finally:
        conn.close()


def _flag_out(f, kind):
    return {"kind": kind, "key": f["ticker"], "headline": f["headline"], "reason": f["reason"],
            "act": f["act"], "numbers": f["numbers"]}


def build(db=None, today=None, snapshot=None, source="helm advise --json", slot_at=None):
    """The advice.json document. Read-only. Raises on any failure (the caller keeps
    the last good file)."""
    from helm import bookview as V
    today = today or date.today()
    recs = advise(db=db, today=today)
    v = V.view(None, db)
    b, L = v["sleeve"], v["limits"]
    entries = {}
    for r in recs:
        if r["position_id"] is None:
            continue
        entries[r["position_id"]] = {
            "kind": "position", "id": r["position_id"], "ticker": r["ticker"], "strategy": r["strategy"],
            "recommendation": {k: r[k] for k in ("verb", "label", "needs_you", "priority", "headline", "reason",
                                                 "act", "lean")},
            "numbers": r["numbers"], "marks": r["marks"], "reading_as_of": r["as_of"], "rule_flags": []}
    for e in _share_entries(db, v["positions"]):
        entries[e["id"] or ("shares:" + e["ticker"])] = e
    # every open real position must have its entry -- a missing one is a failure, not a gap
    conn = S._conn(db)
    try:
        open_ids = {r[0] for r in conn.execute("SELECT id FROM positions WHERE book='REAL' AND status='OPEN'")}
    finally:
        conn.close()
    missing = sorted(open_ids - {k for k, e in entries.items() if e["kind"] == "position"})
    if missing:
        raise RuntimeError("no advice line for open position(s): %s" % ", ".join(missing))
    sectors = set(b["by_sector"])
    book_flags = []
    for f in (r for r in recs if r["position_id"] is None):
        if f["ticker"] in BOOK_FLAG_KEYS:
            book_flags.append(_flag_out(f, "book"))
            continue
        if f["ticker"] in sectors:
            book_flags.append(_flag_out(f, "sector"))
            continue
        hit = [e for e in entries.values() if S.name_key(e["ticker"]) == S.name_key(f["ticker"])]
        for e in hit:
            e["rule_flags"].append(_flag_out(f, "name"))
        if not hit:
            book_flags.append(_flag_out(f, "name"))
    order = sorted(entries.values(), key=lambda e: (e["recommendation"]["priority"], e["ticker"], e["kind"]))
    share = b["share"]
    pct = lambda x: round(x / share, 4) if share else None
    r2 = lambda x: None if x is None else round(x, 2)
    limits = {
        "sleeve": {"share": r2(share), "in_use": r2(b["used"]), "free": r2(b["free"]), "basis": b["basis"],
                   "state": "over" if b["used"] > share + 1e-6 else "ok"},
        "name": {"limit_pct": S.NAME_PCT, "limit": r2(b["name_cap"]), "over": b["over_name"],
                 "by_name": {k: {"in_use": r2(x), "pct_of_sleeve": pct(x),
                                 "state": "over" if k in b["over_name"] else "ok"}
                             for k, x in sorted(b["by_name"].items(), key=lambda kv: -kv[1])}},
        "sector": {"limit_pct": S.SECTOR_PCT, "limit": r2(b["sector_cap"]), "over": b["over_sector"],
                   "by_sector": {k: {"in_use": r2(x), "pct_of_sleeve": pct(x),
                                     "state": "over" if k in b["over_sector"] else "ok"}
                                 for k, x in sorted(b["by_sector"].items(), key=lambda kv: -kv[1])},
                   "unsectored": b["unsectored"]},
        "beta_weighted_delta": {"value": r2(L["bw_delta"]), "limit": r2(L["delta_cap"]), "state": L["delta_state"],
                                "meaning": "the book moves like this many dollars of the S&P 500",
                                "beta_assumed_1": v["beta_assumed"]},
        "theta": {"per_day": r2(L["theta"]),
                  "pct_of_sleeve": None if L["theta_pct"] is None else round(L["theta_pct"], 6),
                  "range_low": r2(L["theta_lo"]), "range_high": r2(L["theta_hi"]), "state": L["theta_state"]},
        "readings": {"as_of": list(v["as_of"]) if v["as_of"] else None, "notes": L["stale"]},
    }
    # s163 (Russ 2026-11-20, for the Book's daily market read): how many of the names the desk may
    # sell have rich premium by the put list's own measure. Additive; a failure never costs the file.
    try:
        from helm import puttool as P
        pconn = S._conn(db)
        try:
            premium = P.premium_count(pconn)
        finally:
            pconn.close()
        premium["meaning"] = ("of the names the desk may sell (graded A-C or an approved fund) with a reading on "
                              "as_of's morning, how many have implied volatility in the upper half of its own "
                              "past-year range (IV rank at or above bar)")
    except Exception as e:
        premium = {"as_of": None, "error": "%s: %s" % (type(e).__name__, str(e)[:120])}
    return {"schema_version": SCHEMA_VERSION, "generated_at": _now_iso(), "source": source,
            "slot": slot_of(slot_at or (snapshot or {}).get("started")) if snapshot else None,
            "snapshot": snapshot, "book": "REAL", "today": today.isoformat(),
            "entries": {e["id"] if e["kind"] == "position" else (e["id"] or "shares:" + e["ticker"]): e for e in order},
            "book_flags": book_flags, "limits": limits, "premium_count": premium,
            "note": "Advice only, from stored readings: Russ decides and places every trade; HELM never acts. "
                    "Ex-dividend dates are not stored."}


def _atomic_write(path, doc):
    import json
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump(doc, fh, indent=2, default=str)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _last_good(d):
    import json
    try:
        with open(d / ADVICE_FILE) as fh:
            j = json.load(fh)
        return {"generated_at": j.get("generated_at"), "slot": j.get("slot")}
    except Exception:      # noqa: BLE001 -- none yet, or unreadable
        return {"generated_at": None, "slot": None}


def write_files(db=None, today=None, snapshot=None, source="helm advise --json", skipped=None, error=None,
                slot_at=None):
    """Write advice.json (only when good) and advice-status.json (always).
    Returns the status document. Never raises -- a failure is the status.
    slot_at (s152): when the run is a retry, the scheduled run's start -- the slot is read
    from it, so a retry is labelled with its slot. No change to either file's layout."""
    ok_w, why_not = writes_allowed()
    if not ok_w:
        return {"status": "not written", "reason": why_not}
    d = out_dir()
    run_at = _now_iso()
    st = {"schema_version": SCHEMA_VERSION, "run_at": run_at, "source": source,
          "slot": slot_of(slot_at or (snapshot or {}).get("started") or datetime.now().isoformat()),
          "snapshot": snapshot}
    # s149 (Russ 2026-11-03): a snapshot that read none of its positions is a failed slot --
    # 11-03 15:15 read 0 of 7 during a gateway outage and was reported "ok". A partial read
    # stays ok, with how many were read as its reason. No positions open: unchanged.
    att = (snapshot or {}).get("attempted") or 0
    jrn = (snapshot or {}).get("journaled")
    if skipped:
        st.update(status="skipped", ok=False, reason=skipped)
    elif error:
        st.update(status="failed", ok=False, reason=error)
    elif att > 0 and jrn == 0:
        st.update(status="failed", ok=False,
                  reason="the snapshot read none of the %d open positions -- advice.json is the last good one" % att)
    else:
        try:
            doc = build(db=db, today=today, snapshot=snapshot, source=source, slot_at=slot_at)
            _atomic_write(d / ADVICE_FILE, doc)
            st.update(status="ok", ok=True,
                      reason=("the snapshot read %d of %d positions" % (jrn, att))
                      if (att > 0 and jrn is not None and jrn < att) else None)
        except Exception as exc:      # noqa: BLE001 -- the status file carries it
            st.update(status="failed", ok=False, reason="%s: %s" % (type(exc).__name__, exc))
    st["advice"] = _last_good(d)
    st["advice"]["file"] = ADVICE_FILE
    try:
        _atomic_write(d / STATUS_FILE, st)
    except Exception as exc:          # noqa: BLE001
        st["status_write_error"] = "%s: %s" % (type(exc).__name__, exc)
    return st



def run():
    import sys
    if "--selftest" in sys.argv:
        return _selftest()
    if "--json" in sys.argv:          # s143: write advice.json + advice-status.json now
        st = write_files(source="helm advise --json")
        print("advice.json: %s%s  (%s)" % (st["status"], (" -- " + st["reason"]) if st.get("reason") else "", out_dir()))
        return
    _report()


def _selftest():
    import tempfile
    fails = []

    ran = []

    def ok(c, m):
        ran.append(m)
        if not c:
            fails.append(m)
            print("FAIL", m)

    d = tempfile.mkdtemp()
    db = os.path.join(d, "t.db")
    c = sqlite3.connect(db)
    c.executescript("""
      CREATE TABLE positions (id TEXT, account_id TEXT, strategy TEXT, ticker TEXT, status TEXT, book TEXT, max_loss REAL);
      CREATE TABLE legs (id TEXT, position_id TEXT, leg_role TEXT, option_type TEXT, direction TEXT, strike REAL,
                         expiration TEXT, contracts INT, multiplier INT, open_price REAL, close_price REAL,
                         close_date TEXT, status TEXT, open_date TEXT, created_at TEXT);
      CREATE TABLE leg_checks (leg_id TEXT, checked_at TEXT, current_price REAL, delta REAL, data_quality TEXT);
      CREATE TABLE checks (position_id TEXT, checked_at TEXT, spot_price REAL, current_price REAL, delta REAL, data_quality TEXT);
      CREATE TABLE watchlist (ticker TEXT, sector TEXT, beta REAL, next_earnings TEXT);
      CREATE TABLE ownership_quality (ticker TEXT, date TEXT, grade TEXT, updated_at TEXT);
      CREATE TABLE stock_positions (account_id TEXT, ticker TEXT, shares INT, cost_basis REAL);
      INSERT INTO watchlist VALUES ('HLD','Tech',1,'2026-12-01'),('TP','Tech',1,NULL),('T21','Tech',1,NULL),
        ('TB','Tech',1,NULL),('TD','Tech',1,NULL),('ER','Tech',1,'2026-10-28'),('OLD','Tech',1,NULL),
        ('DG','Tech',1,NULL),('LL','Tech',1,NULL),('PM','Tech',1,NULL),('PMX','Tech',1,NULL),
        ('BIG','Bank',1,NULL),('CC','Food',1,'2026-11-05'),
        ('L1','Tech',1,NULL),('L2','Tech',1,NULL),('L3','Tech',1,NULL),('A21','Tech',1,NULL);
      INSERT INTO ownership_quality VALUES ('TB','2026-10-24','B',''),('TD','2026-10-24','D',''),('TD','2026-07-01','A',''),
        ('BIG','2026-10-24','A',''),('CC','2026-10-24','B','');
    """)
    T = "2026-10-23T15:15"
    def csp(t, k, exp, credit, mark, spot, delta, when=T, q="GOOD"):
        c.execute("INSERT INTO positions VALUES (?,?,?,?,?,?,?)", (t, 'a', 'CSP', t, 'OPEN', 'REAL', None))
        c.execute("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (t + 'L', t, 'SHORT_PUT', 'PUT', 'SHORT', k, exp, 2, 100, credit, None, None, 'OPEN', '', ''))
        c.execute("INSERT INTO leg_checks VALUES (?,?,?,?,?)", (t + 'L', when, mark, delta, q))
        c.execute("INSERT INTO checks VALUES (?,?,?,?,?,?)", (t, when, spot, mark, delta, q))
    csp('HLD', 100, '2026-11-20', 2.00, 1.40, 110, -0.20)          # 30% kept, 28 days -> hold, earnings after expiry
    csp('TP', 100, '2026-11-20', 2.00, 0.90, 112, -0.10)           # 55% -> take profit
    csp('T21', 100, '2026-11-13', 2.00, 1.50, 108, -0.25)          # 20 days -> close or roll
    csp('TB', 100, '2026-11-20', 2.00, 3.50, 98, -0.62)            # spot under strike, grade B -> lean assign
    csp('TD', 100, '2026-11-20', 2.00, 3.50, 98, -0.62)            # grade D (latest) -> named in the lean
    # s169 (Russ, 2026-11-29): the close lines -- one alone holds, two close
    csp('L1', 100, '2026-11-20', 2.00, 2.50, 99, -0.55)            # through the strike only -> hold, heads-up
    csp('L2', 100, '2026-11-20', 2.00, 6.00, 101, -0.45)           # the buy-back at exactly 3x only -> hold
    csp('L3', 100, '2026-11-20', 2.00, 6.00, 99, -0.60)            # strike + buy-back, above break-even -> close
    csp('A21', 100, '2026-11-13', 2.00, 2.60, 99, -0.55)           # one line, 21 days -> close or roll before assignment
    csp('ER', 100, '2026-11-20', 2.00, 1.60, 109, -0.22)           # earnings in 4 days inside trade -> heads-up
    csp('OLD', 100, '2026-11-20', 2.00, 1.60, 109, -0.22, when='2026-10-12T15:15')  # stale
    c.execute("INSERT INTO positions VALUES ('NEW','a','CSP','NEW','OPEN','REAL',NULL)")   # s150: booked after the last snapshot
    c.execute("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              ('NEWL', 'NEW', 'SHORT_PUT', 'PUT', 'SHORT', 100, '2026-11-20', 1, 100, 2.00, None, None, 'OPEN', '', ''))
    csp('BIG', 400, '2026-11-20', 8.00, 6.00, 440, -0.20)          # 2 x 400 = $80,000 > $60,000 name limit
    # covered call with earnings inside the trade -> a rule flag
    c.execute("INSERT INTO positions VALUES ('CC','a','COVERED_CALL','CC','OPEN','REAL',NULL)")
    c.executemany("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        ('CCs', 'CC', 'SHORT_CALL', 'CALL', 'SHORT', 60, '2026-11-20', 1, 100, 1.00, None, None, 'OPEN', '', ''),
        ('CCk', 'CC', 'LONG_STOCK', 'STOCK', 'LONG', None, None, 100, 1, 55.0, None, None, 'OPEN', '', '')])
    c.execute("INSERT INTO leg_checks VALUES ('CCs',?,?,?,?)", (T, 0.80, 0.25, 'GOOD'))
    c.execute("INSERT INTO checks VALUES ('CC',?,?,?,?,?)", (T, 57.0, 0.80, 0.25, 'GOOD'))
    # run-off diagonal: short 235C ITM expiring in 6 days -> DECIDE, no lean
    c.execute("INSERT INTO positions VALUES ('DG','a','DIAGONAL','DG','OPEN','REAL',NULL)")
    c.executemany("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        ('DGl', 'DG', 'LONG_CALL', 'CALL', 'LONG', 220, '2026-12-18', 2, 100, 29.80, None, None, 'OPEN', '', ''),
        ('DGs', 'DG', 'SHORT_CALL', 'CALL', 'SHORT', 235, '2026-10-30', 2, 100, 8.75, None, None, 'OPEN', '', '')])
    c.executemany("INSERT INTO leg_checks VALUES (?,?,?,?,?)", [('DGl', T, 35.91, 0.8, 'GOOD'), ('DGs', T, 18.90, 0.9, 'GOOD')])
    c.execute("INSERT INTO checks VALUES ('DG',?,?,?,?,?)", (T, 253.0, None, None, 'GOOD'))
    # loss-limit diagonal: long cost 3050, now 1000; short OTM; pnl ~ -2050+ < -1525
    c.execute("INSERT INTO positions VALUES ('LL','a','DIAGONAL','LL','OPEN','REAL',NULL)")
    c.executemany("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        ('LLl', 'LL', 'LONG_CALL', 'CALL', 'LONG', 52.5, '2026-12-18', 5, 100, 6.10, None, None, 'OPEN', '', ''),
        ('LLs', 'LL', 'SHORT_CALL', 'CALL', 'SHORT', 60, '2026-11-20', 5, 100, 0.50, None, None, 'OPEN', '', '')])
    c.executemany("INSERT INTO leg_checks VALUES (?,?,?,?,?)", [('LLl', T, 2.00, 0.4, 'GOOD'), ('LLs', T, 0.20, 0.1, 'GOOD')])
    c.execute("INSERT INTO checks VALUES ('LL',?,?,?,?,?)", (T, 48.0, None, None, 'GOOD'))
    # PMCC with no short -> sell the next call, width floor = (long cost - rent)/100/contracts
    c.execute("INSERT INTO positions VALUES ('PM','a','PMCC','PM','OPEN','REAL',NULL)")
    c.executemany("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        ('PMl', 'PM', 'LONG_CALL', 'CALL', 'LONG', 80, '2027-12-17', 1, 100, 30.00, None, None, 'OPEN', '', ''),
        ('PMo', 'PM', 'SHORT_CALL', 'CALL', 'SHORT', 115, '2026-10-16', 1, 100, 2.00, 0.50, '2026-10-10', 'CLOSED', '', '')])
    c.execute("INSERT INTO leg_checks VALUES ('PMl',?,?,?,?)", (T, 31.0, 0.8, 'GOOD'))
    c.execute("INSERT INTO checks VALUES ('PM',?,?,?,?,?)", (T, 105.0, None, None, 'GOOD'))
    # PMCC long within 90 days, short fine -> review the long
    c.execute("INSERT INTO positions VALUES ('PMX','a','PMCC','PMX','OPEN','REAL',NULL)")
    c.executemany("INSERT INTO legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        ('PXl', 'PMX', 'LONG_CALL', 'CALL', 'LONG', 80, '2027-01-15', 1, 100, 30.00, None, None, 'OPEN', '', ''),
        ('PXs', 'PMX', 'SHORT_CALL', 'CALL', 'SHORT', 115, '2026-12-04', 1, 100, 2.00, None, None, 'OPEN', '', '')])
    c.executemany("INSERT INTO leg_checks VALUES (?,?,?,?,?)", [('PXl', T, 31.0, 0.8, 'GOOD'), ('PXs', T, 1.80, 0.25, 'GOOD')])
    c.execute("INSERT INTO checks VALUES ('PMX',?,?,?,?,?)", (T, 105.0, None, None, 'GOOD'))
    c.commit(); c.close()

    c = sqlite3.connect(db)
    c.execute("INSERT INTO stock_positions VALUES ('a','CC',100,55.0)")
    c.commit(); c.close()
    import helm.exit_flags as EF
    _orig_fire, _orig_pend = EF.diag_firing_now, EF.pending
    EF.diag_firing_now = lambda conn, pid: set()          # the diagonal rule's own tests live in exit_flags
    EF.pending = lambda conn, as_of=None, ensure=True: []
    try:
        ALL = advise(db=db, today=date(2026, 10, 24), book_limits=False)   # s138: tested below on their own
        R = {r["ticker"]: r for r in ALL if r["verb"] != "OVER_RULE"}
        F = [r for r in ALL if r["verb"] == "OVER_RULE"]
    finally:
        EF.diag_firing_now, EF.pending = _orig_fire, _orig_pend
    v = lambda t: R[t]["verb"]
    ok(v("HLD") == "HOLD" and not R["HLD"]["needs_you"] and "30% of the profit taken" in R["HLD"]["reason"]
       and R["HLD"]["act"] == "resting buy-back at $1.00", "hold: %s / %s" % (R["HLD"]["reason"], R["HLD"]["act"]))
    ok(R["HLD"]["marks"] == [], "earnings after expiry is not a mark")
    ok(v("TP") == "TAKE_PROFIT" and "$1.00" in R["TP"]["act"], "take profit at half the credit: %s" % R["TP"]["act"])
    ok(v("T21") == "TIME_21" and "20 days" in R["T21"]["headline"], "21-day rule: %s" % R["T21"]["headline"])
    ok(v("TB") == "CLOSE" and R["TB"]["numbers"]["close_lines"] == 2
       and "below break-even $98.00" in R["TB"]["reason"] and "grades" not in R["TB"]["lean"]
       and R["TB"]["lean"].startswith("HELM leans: close or roll before assignment"),
       "s169: the stock at break-even is two close lines -> close, and the lean is close or roll before assignment")
    ok(v("TD") == "CLOSE" and "TD grades D." in R["TD"]["lean"] and "not the default" in R["TD"]["lean"],
       "s169: a below-C name closes the same way, and its grade is named in the lean")
    ok(v("L1") == "HOLD" and not R["L1"]["needs_you"] and R["L1"]["lean"] is None
       and "one close line reached (stock through the strike)" in R["L1"]["reason"]
       and "next buy-back $6.00 or stock $98.00" in R["L1"]["reason"],
       "s169: one close line alone holds, with the next line to watch: %s" % R["L1"]["reason"])
    ok(v("L2") == "HOLD" and "one close line reached (buy-back at 3× the premium)" in R["L2"]["reason"]
       and "next stock $100.00" in R["L2"]["reason"],
       "s169: the buy-back line alone holds, reached at exactly 3x: %s" % R["L2"]["reason"])
    ok(v("L3") == "CLOSE" and R["L3"]["numbers"]["close_lines"] == 2
       and R["L3"]["headline"].endswith("-- close: two of three close lines")
       and "$1.00 below the 100 strike" in R["L3"]["reason"]
       and "3× the $2.00 you sold it for" in R["L3"]["reason"],
       "s169: the strike and the buy-back together close, above break-even: %s" % R["L3"]["reason"])
    ok(v("A21") == "TIME_21" and R["A21"]["lean"] and "before assignment" in R["A21"]["lean"],
       "s169: a put through its strike at 21 days is closed or rolled before assignment")
    ok("if it still pays a net credit" in R["TB"]["lean"]
       and "for a net credit is the alternative" not in R["TB"]["lean"],
       "s169: the lean offers the roll without promising the credit -- `helm roll` prices it")
    ok(R["T21"]["lean"] is None and R["HLD"]["lean"] is None,
       "s169: no assignment lean on a put above its strike")
    ok(v("ER") == "HOLD" and R["ER"]["marks"] == ["earnings 10-28 (in 4 days)"] and not R["ER"]["needs_you"],
       "earnings inside 7 days -> a highlighted mark on the holding line: %s" % R["ER"]["marks"])
    FH = {f["headline"]: f for f in F}
    ok("BIG is over the name limit" in FH and "$20,000 over the $60,000 limit" in FH["BIG is over the name limit"]["reason"]
       and "closing the put frees $80,000" in FH["BIG is over the name limit"]["act"], "name-limit flag with the choices")
    ok("Tech is over the sector limit" in FH, "sector-limit flag")
    ok("TD grades D -- below C" in FH and "TB grades B -- below C" not in FH and "BIG grades A -- below C" not in FH
       and "HLD grades ungraded -- below C" in FH, "grade flags: D and ungraded flagged, A-C not")
    ok("CC covered call has earnings inside the trade" in FH, "covered call with earnings inside -> flag")
    ok(all(f["needs_you"] and f["reason"] and f["act"] for f in F), "every flag carries its reason and choices")
    ok(v("OLD") == "STALE" and "12 days old" in R["OLD"]["reason"], "stale reading not advised from: %s" % R["OLD"]["reason"])
    ok(R["OLD"]["headline"].endswith("-- no advice from an old reading"), "an old reading keeps its headline: %s" % R["OLD"]["headline"])
    ok(v("NEW") == "STALE" and R["NEW"]["headline"] == "NEW put 100 11-20 x1 -- not read yet -- first reading at the next snapshot"
       and R["NEW"]["reason"] == "no stored reading", "s150: a never-read position says so: %s / %s" % (R["NEW"]["headline"], R["NEW"]["reason"]))
    ok(v("DG") == "DECIDE" and R["DG"]["lean"] is None and "$18.00 through" in R["DG"]["reason"]
       and "200 shares called away at 235" in R["DG"]["act"], "ITM short expiring this week: decide, no lean")
    ok(v("LL") == "LOSS_LIMIT" and R["LL"]["numbers"]["loss_limit"] == -1525.0, "loss limit at half the long's cost")
    ok(v("PM") == "HOLD" and R["PM"]["numbers"]["width_floor"] == 28.5 and "$28.50 above" in R["PM"]["reason"]
       and R["PM"]["act"] is None and not R["PM"]["needs_you"],
       "s167 PMCC with no short: hold, no reminder; width floor = (3000 - 150)/100: %s" % R["PM"]["numbers"].get("width_floor"))
    ok(v("PMX") == "REVIEW_LONG", "PMCC long at 83 days -> review")
    # s146: the acts point to the tools
    ok("priced only when you ask" in R["PM"]["reason"] and R["PM"]["headline"].endswith("-- hold"), "s167: a PMCC with no short says a call is priced on request")
    ok("helm roll %s" % R["T21"]["ticker"] in R["T21"]["act"] and "helm roll %s" % R["TB"]["ticker"] in R["TB"]["act"],
       "a put at 21 days and a put at its close lines point to helm roll")
    ok("helm roll" not in R["DG"]["act"], "a run-off diagonal does not (helm roll covers puts, covered calls, PMCCs)")
    ok(all(R[t]["reason"] for t in R), "every recommendation carries a reason")
    pr = sorted(R.values(), key=lambda r: (r["priority"], r["ticker"]))
    ok(pr[0]["verb"] == "STALE" and pr[-1]["verb"] == "HOLD", "sorted most urgent first")
    # s155: the rule rows -- the same comparisons as the verb
    def rows(t):
        return {x["key"]: x for x in R[t]["rules"]}
    for t in ("HLD", "TP", "T21", "TB", "TD", "ER"):
        fired = [x["key"] for x in R[t]["rules"] if x["state"] == "fired" and x["key"] in SHORT_RULE_VERB]
        ok((SHORT_RULE_VERB[fired[0]] if fired else "HOLD") == v(t),
           "s155 rows agree with the verb for %s: %s vs %s" % (t, fired, v(t)))
    ok(rows("TB")["tested"]["reading"] == "spot $98.00 below strike 100", "tested reading: %s" % rows("TB")["tested"])
    ok(rows("HLD")["tested"]["state"] == "next" and rows("HLD")["take_profit"]["state"] == "next"
       and rows("HLD")["take_profit"]["line"] == "buy back $1.00" and rows("HLD")["time_21"]["line"] == "10-30"
       and rows("HLD")["time_21"]["reading"] == "27 days",
       "next lines: the buy-back and the 21-day date: %s %s" % (rows("HLD")["take_profit"], rows("HLD")["time_21"]))
    ok(not any("assign_default" in rows(t) for t in R if R[t]["rules"]),
       "s169: the assignment-default row is gone with the rule it stated")
    ok(rows("TB")["close_count"]["state"] == "fired" and rows("TB")["close_count"]["reading"] == "2 of 3 reached"
       and rows("TB")["tested"]["state"] == "fired" and rows("TB")["breakeven"]["state"] == "fired"
       and rows("TB")["premium_2x"]["state"] == "next",
       "s169: two lines reached read as fired, the third as a line to watch")
    ok(rows("L1")["close_count"]["state"] == "near" and rows("L1")["tested"]["state"] == "near"
       and rows("L1")["close_count"]["line"] == "buy-back $6.00 or stock $98.00",
       "s169: one line alone is amber, and the count names what reaches the second: %s" % rows("L1")["close_count"])
    ok(rows("HLD")["close_count"]["state"] == "next"
       and rows("HLD")["close_count"]["line"] == "stock $100.00 or buy-back $6.00"
       and rows("HLD")["tested"]["reading"] == "spot $110.00, 9.1% above strike 100",
       "s169: with no line reached the strike is what to watch: %s" % rows("HLD")["close_count"])
    ok(rows("BIG")["name_limit"]["state"] == "fired" and rows("HLD")["sector_limit"]["state"] == "fired",
       "limit rows: BIG over its name, Tech over its sector")
    ok(rows("CC")["cc_earnings"]["state"] == "fired", "covered call: earnings inside fires")
    ok(R["OLD"]["rules"] == [] and R["NEW"]["rules"] == [], "a stale position has no rule rows")
    # s156: the PMCC rows -- the first fired row is the verb; the lines; the edges
    for t in ("PM", "PMX"):
        fired = [x["key"] for x in R[t]["rules"] if x["state"] == "fired" and x["key"] in PMCC_ROW_VERB]
        ok((PMCC_ROW_VERB[fired[0]] if fired else "HOLD") == v(t),
           "s156 PMCC rows agree with the verb for %s: %s vs %s" % (t, fired, v(t)))
    ok(rows("PM")["short_open"]["reading"] == "none · closed 10-10 at $0.50"
       and rows("PM")["short_open"]["state"] == "next"
       and rows("PM")["width_floor"]["state"] == "next" and rows("PM")["width_floor"]["reading"] == "strike > $108.50",
       "PMCC with no short: short open none, width floor $80 + $28.50: %s %s" % (rows("PM")["short_open"], rows("PM")["width_floor"]))
    ok(rows("PMX")["long_review"]["reading"] == "83 days" and rows("PMX")["long_review"]["line"] == "2026-10-17"
       and rows("PMX")["take_profit"]["line"] == "buy back $1.00" and rows("PMX")["take_profit"]["reading"] == "10% kept"
       and rows("PMX")["time_21"]["line"] == "11-13" and rows("PMX")["width_floor"]["line"] == "strike > $110.00"
       and rows("PMX")["itm_expiry"]["state"] == "pass",
       "PMCC with a short: the lines: %s" % [rows("PMX")[k] for k in ("long_review", "take_profit", "time_21", "width_floor")])
    _S = {"strike": 100.0, "open_price": 2.0, "option_type": "CALL", "expiration": "2026-12-18"}

    def _st(key, **kw):
        a = dict(whole=0.0, long_cost=3000.0, long_expiry="2027-12-17", long_dte=400, spot=95.0, short=_S,
                 short_mark=1.5, short_dte=40, width=(30.0, 70.0))
        a.update(kw)
        return {x["key"]: x for x in pmcc_rows(**a)}[key]["state"]
    ok(_st("loss_limit", whole=-1500.0) == "fired" and _st("loss_limit", whole=-1499.0) == "next", "loss limit at half the long's cost")
    ok(_st("take_profit", short_mark=1.0) == "fired" and _st("take_profit", short_mark=1.01) == "next", "50% profit-take at 50%")
    ok(_st("time_21", short_dte=21) == "fired" and _st("time_21", short_dte=22) == "next", "21 days at 21")
    ok(_st("itm_expiry", short_dte=7, spot=100.5) == "fired" and _st("itm_expiry", short_dte=8, spot=100.5) == "pass"
       and _st("itm_expiry", short_dte=7, spot=100.0) == "pass", "in the money in the last 7 days")
    ok(_st("long_review", long_dte=90) == "fired" and _st("long_review", long_dte=91) == "next", "long review at 90 days")
    ok(rows("TB")["take_profit"]["reading"] == "short $3.50, sold $2.00", "a short dearer than sold: prices, not a percentage: %s"
       % rows("TB")["take_profit"]["reading"])
    ok(limit_row("x", "x", 90, 100)["state"] == "near" and limit_row("x", "x", 89.99, 100)["state"] == "pass"
       and limit_row("x", "x", 100.01, 100)["state"] == "fired" and limit_row("x", "x", 100, 100)["state"] == "near",
       "near = 90% of a limit; over only past it")
    # coverage: a backdated booking and an early close are not misses; a real gap is
    db2 = os.path.join(d, "c.db")
    c = sqlite3.connect(db2)
    c.executescript("""
      CREATE TABLE positions (id TEXT, ticker TEXT, book TEXT, opened_at TEXT, created_at TEXT, closed_at TEXT);
      CREATE TABLE checks (position_id TEXT, checked_at TEXT);
      INSERT INTO positions VALUES ('a','AAA','REAL','2026-10-01','2026-10-01',NULL),
        ('b','BBB','REAL','2026-10-22T12:30:00','2026-10-23T11:03:00',NULL),
        ('x','XXX','REAL','2026-10-01','2026-10-01','2026-10-23T11:00:00'),
        ('p','PPP','PAPER','2026-10-01','2026-10-01',NULL);
      INSERT INTO checks VALUES ('a','2026-10-23T10:04:00'),('a','2026-10-23T15:19:00'),
        ('b','2026-10-23T12:31:00'),('b','2026-10-23T15:16:00'),('x','2026-10-23T10:05:00');
    """)
    c.commit(); c.row_factory = sqlite3.Row
    cv = coverage(c, "2026-10-23")
    ok(cv["missed"] == [("AAA", "12:30")] and cv["n"] == 3,
       "coverage: backdated booking and early close skipped, real gap found: %s" % cv)
    ok(coverage_text(cv) == "Friday's check: AAA missed 12:30", "coverage text: %s" % coverage_text(cv))
    # s157: a slot isn't judged before its window ends; an import close counts from when it was booked
    T = lambda hm: datetime.fromisoformat("2026-10-23T" + hm)
    ok(coverage(c, "2026-10-23", now=T("10:39"))["missed"] == [], "coverage: nothing judged before 10:40")
    ok(coverage(c, "2026-10-23", now=T("13:09"))["missed"] == [], "coverage: 12:30 not judged at 13:09")
    ok(coverage(c, "2026-10-23", now=T("13:10"))["missed"] == [("AAA", "12:30")], "coverage: 12:30 judged at 13:10")
    c.executescript("""
      CREATE TABLE broker_fills (position_id TEXT, outcome TEXT, imported_at TEXT);
      INSERT INTO positions VALUES ('y','YYY','REAL','2026-10-01','2026-10-01','2026-10-23T16:00:00'),
        ('z','ZZZ','REAL','2026-10-01','2026-10-01','2026-10-23T16:00:00');
      INSERT INTO broker_fills VALUES ('y','BOOKED','2026-10-01T09:00:00'),('y','BOOKED','2026-10-23T09:36:32'),
        ('z','BOOKED','2026-10-23T13:20:00'),('z','CORRECTED','2026-10-23T09:00:00');
      INSERT INTO checks VALUES ('z','2026-10-23T10:03:00');
    """)
    c.commit()
    cv = coverage(c, "2026-10-23", now=T("17:00"))
    ok(cv["missed"] == [("AAA", "12:30"), ("ZZZ", "12:30")],
       "coverage: import close at 09:36 expects no slot; one at 13:20 still owes 12:30: %s" % cv["missed"])
    c.close()
    # s138: the book's theta range and delta limit, from a view (no database)
    def fv(theta, bw, stale=()):
        sh = 300000.0
        rows = [{"ticker": "AAA", "strategy": "CSP", "theta": theta * 0.6, "bw_delta": bw * 0.7},
                {"ticker": "BBB", "strategy": "SHARES", "theta": 0.0, "bw_delta": bw * 0.3},
                {"ticker": "CCC", "strategy": "CSP", "theta": theta * 0.4, "bw_delta": 0.0}]
        from helm import bookview as V
        L = V.limits({"theta": theta, "bw_delta": bw}, sh, [])
        L["stale"] = list(stale)
        return {"limits": L, "positions": rows}
    ok(book_limit_flags(view=fv(230, 131986)) == [], "inside both limits: no flag (today's book)")
    f = book_limit_flags(view=fv(400, 100000))
    ok(len(f) == 1 and f[0]["ticker"] == "THETA" and "rich" in f[0]["headline"] and "AAA put +$240" in f[0]["reason"]
       and f[0]["verb"] == "OVER_RULE", "theta above 0.12%%: a rule flag naming the largest: %s" % (f and f[0]["reason"]))
    f = book_limit_flags(view=fv(100, 100000))
    ok(len(f) == 1 and "idle" in f[0]["headline"], "theta below 0.05%: the sleeve is idle")
    f = book_limit_flags(view=fv(230, 160000, ["no reading on AAA"]))
    ok(len(f) == 1 and f[0]["ticker"] == "DELTA" and "$10,000 over" in f[0]["reason"]
       and "AAA put +$112,000, BBB shares +$48,000" in f[0]["reason"] and "no reading on AAA" in f[0]["reason"],
       "delta over half the sleeve: flagged with the excess, the largest and the stale readings: %s" % (f and f[0]["reason"]))
    ok(book_limit_flags(view={"limits": fv(0, 0)["limits"], "positions": []}) == [],
       "an empty book is not called idle")
    # s153: health_flag -- Today's line from the last end-of-day check
    _r = lambda n, st, det="": {"name": n, "status": st, "detail": det}
    _hdb = os.path.join(tempfile.mkdtemp(), "h.db")          # health() reads coverage: a minimal book
    _hc = sqlite3.connect(_hdb)
    _hc.execute("CREATE TABLE positions (id TEXT, ticker TEXT, book TEXT, opened_at TEXT, created_at TEXT, closed_at TEXT)")
    _hc.execute("CREATE TABLE checks (position_id TEXT, checked_at TEXT)")
    _hc.commit(); _hc.close()
    db = _hdb
    _clean = {"date": "2026-11-05", "results": [_r("agent roster", "WARN", "x"), _r("market context", "WARN", "y")]}
    ok(health_flag(_clean, db) is None, "health_flag: routine WARNs only -> no line on Today")
    _bad = {"date": "2026-11-04", "results": [_r("agent roster", "WARN"), _r("broker reachable", "FAIL", "IB Gateway unreachable")]}
    hf = health_flag(_bad, db)
    ok(hf and hf["text"].startswith("Wed 11-04's check found a problem: The broker connection was down: IB Gateway unreachable")
       and hf["day"] == "2026-11-04" and hf["n"] == 1, "health_flag: one problem named with its day: %s" % (hf and hf["text"]))
    _two = {"date": "2026-11-04", "results": [_r("broker reachable", "FAIL", "down"), _r("machine awake", "FAIL", "asleep 14-16")]}
    hf = health_flag(_two, db)
    ok(hf and "found 2 problems" in hf["text"] and hf["text"].endswith("(+1 more)") and hf["n"] == 2,
       "health_flag: two problems -> the first named, '+1 more': %s" % (hf and hf["text"]))
    hf = health_flag({"error": "the audit produced no output"}, db)
    ok(hf and "couldn't be read" in hf["text"] and hf["day"] is None, "health_flag: an unreadable check is said, not hidden")
    ok(health_flag(None, db) is None and health_flag({}, db) is None, "health_flag: no brief -> no line")
    _ld = tempfile.mkdtemp(); os.makedirs(os.path.join(_ld, "logs"))
    for _d in ("2026-11-04", "2026-11-06", "2026-11-05"):
        open(os.path.join(_ld, "logs", "audit_eod_%s.txt" % _d), "w").close()
    open(os.path.join(_ld, "logs", "audit_eod.log"), "w").close()
    ok(last_audit_day(_ld) == "2026-11-06", "last_audit_day: the newest report's day")
    ok(last_audit_day(tempfile.mkdtemp()) is None, "last_audit_day: no reports -> None")
    # s154: the one order
    _od = os.path.join(tempfile.mkdtemp(), "o.db")
    _oc = sqlite3.connect(_od)
    _oc.executescript("""
      CREATE TABLE positions (id TEXT, account_id TEXT, strategy TEXT, ticker TEXT, status TEXT, book TEXT);
      CREATE TABLE legs (id TEXT, position_id TEXT, expiration TEXT, status TEXT);
      INSERT INTO positions VALUES ('V1','A','CSP','VRT','OPEN','REAL'), ('N2','A','PMCC','NVDA','OPEN','REAL'),
        ('C3','A','CSP','CSCO','OPEN','REAL'), ('C4','A','PMCC','CSCO','OPEN','REAL'),
        ('C5','A','CSP','CSCO','OPEN','REAL'), ('C6','A','CSP','CSCO','CLOSED','REAL'),
        ('P7','A','CSP','AAPL','OPEN','PAPER'), ('B8','B','CSP','BA','OPEN','REAL');
      INSERT INTO legs VALUES ('l1','V1','2026-12-18','OPEN'), ('l2','N2','2027-12-17','OPEN'),
        ('l3','N2','2026-12-04','OPEN'), ('l4','C3','2026-12-18','OPEN'), ('l5','C4','2028-01-21','OPEN'),
        ('l6','C5','2026-11-20','OPEN'), ('l7','C5','2026-10-16','CLOSED'), ('l8','C6','2026-11-20','OPEN');
    """)
    _oc.commit(); _oc.close()
    _po = position_order(_od, "A")
    ok(_po == ["C5", "C3", "C4", "N2", "V1"],
       "position_order: A-Z, puts before PMCCs, nearer OPEN expiry first, closed/paper/other account out: %s" % _po)
    ok(position_order(_od) == ["B8", "C5", "C3", "C4", "N2", "V1"], "position_order: no account -> every REAL open")
    _it = in_order([{"position_id": "V1"}, {"position_id": None, "ticker": "GOOGL", "strategy": "SHARES"},
                    {"position_id": "C3"}, {"position_id": None, "ticker": "AMD", "strategy": "SHARES"},
                    {"position_id": None, "ticker": "CSCO", "strategy": "SHARES"}, {"position_id": "C5"}],
                   position_keys(_od, "A"))
    ok([(r["position_id"] or r["ticker"] + "sh") for r in _it] == ["AMDsh", "C5", "C3", "CSCOsh", "GOOGLsh", "V1"],
       "in_order: shares fall in A-Z among the positions, after a ticker's options: %s"
       % [(r["position_id"] or r["ticker"] + "sh") for r in _it])
    ok(order_key("csco", "CSP") < order_key("CSCO", "PMCC") < order_key("CSCO", "SHARES") < order_key("DELL", "CSP"),
       "order_key: ticker first (case-blind), then the strategy order")
    # s169 (Russ, 2026-11-29): the three close lines, as a pure function
    def pcr(spot, k, credit, mark):
        return {r["key"]: r for r in put_close_rows(spot, k, credit, mark)}

    ok(pcr(120, 100, 0.42, 1.26)["premium_2x"]["state"] == "near"
       and pcr(120, 100, 0.42, 1.2599)["premium_2x"]["state"] == "next",
       "s169: the buy-back line is reached at exactly 3x the premium, not a cent under")
    ok(pcr(120, 100, 0.42, 0.10)["premium_2x"]["line"] == "buy-back $1.26"
       and pcr(120, 100, 19.47, 76.70)["premium_2x"]["reading"] == "mid $76.70, sold $19.47",
       "s169: the buy-back line's price and reading: %s" % pcr(120, 100, 19.47, 76.70)["premium_2x"])
    ok(pcr(120, 100, 1.0, None)["premium_2x"]["reading"] == "no mid"
       and pcr(120, 100, 1.0, None)["close_count"]["reading"] == "0 of 3 reached",
       "s169: no stored mid -> that line cannot be read and is not counted")
    ok(pcr(100, 100, 2.0, 1.0)["tested"]["state"] == "near"
       and pcr(100.01, 100, 2.0, 1.0)["tested"]["state"] == "next",
       "s169: the strike line is reached at the strike itself")
    ok(pcr(98, 100, 2.0, 1.0)["close_count"]["state"] == "fired"
       and pcr(98.01, 100, 2.0, 1.0)["close_count"]["state"] == "near"
       and pcr(98, 100, 2.0, 1.0)["breakeven"]["reading"] == "spot $98.00, break-even $98.00",
       "s169: break-even -- the strike less the premium -- is the second line")
    ok(all(pcr(90, 100, 2.0, 7.0)[key]["state"] == "fired" for key in CLOSE_LINE_KEYS)
       and pcr(90, 100, 2.0, 7.0)["close_count"]["reading"] == "3 of 3 reached",
       "s169: all three lines reached")
    ok("premium_2x" not in SHORT_RULE_VERB and "premium_2x" not in PMCC_ROW_VERB
       and SHORT_RULE_VERB["close_count"] == "CLOSE",
       "s169: the close verb comes from the count, not from a single line")
    _sh = [t for t in R if R[t]["strategy"] == "CSP" and R[t]["verb"] != "STALE"]
    ok(_sh and all(all(x in rows(t) for x in ("close_count",) + CLOSE_LINE_KEYS) for t in _sh),
       "s169: every read open put carries the count and its three lines: %s" % _sh)
    ok(all(not any(x in rows(t) for x in ("close_count", "premium_2x", "breakeven")) for t in R
           if R[t]["strategy"] != "CSP"), "s169: nothing but a put carries them")
    print("advice selftest:", "PASS (%d checks)" % len(ran) if not fails else "%d FAIL" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    import sys
    sys.exit(_selftest() if "--selftest" in sys.argv else (_report() or 0))
