"""s169 (Russ, 2026-11-29): exit advice on puts -- the three close lines decide (the buy-back line at 3x the
premium, a loss of twice the credit), and a put through its strike is closed or rolled before assignment
(never the old lean to take the shares).

Usage: python3 patch_puts_s169.py ENGINE_DIR BOARD_DIR
  ENGINE_DIR: a copy of ~/Projects/helm     BOARD_DIR: a copy of ~/Projects/helm-pg
Dry run by default; --apply writes. Refuses unless every anchor appears exactly once, and refuses a tree that
already carries the change (sentinel: CLOSE_LINE_KEYS in helm/advice.py).
"""
import hashlib
import os
import sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
APPLY = "--apply" in sys.argv
if len(args) != 2:
    print(__doc__)
    sys.exit(2)
ENG, BRD = args[0], args[1]
E = []
F = {}


def disk(root, rel):
    return open(os.path.join(root, rel), encoding="utf-8").read()


def get(root, rel):
    if (root, rel) not in F:
        F[(root, rel)] = disk(root, rel)
    return F[(root, rel)]


def sub(root, rel, old, new):
    s = get(root, rel)
    if s.count(old) != 1:
        E.append((rel, "anchor appears %d times, expected 1" % s.count(old), old[:70]))
        return
    F[(root, rel)] = s.replace(old, new)


def span(root, rel, start, end, new):
    """Replace from start (inclusive) up to end (exclusive). Both anchors must be unique."""
    s = get(root, rel)
    if s.count(start) != 1 or s.count(end) != 1:
        E.append((rel, "span anchors %d / %d, expected 1 / 1" % (s.count(start), s.count(end)), start[:70]))
        return
    i, j = s.index(start), s.index(end)
    if j <= i:
        E.append((rel, "end anchor precedes start", start[:70]))
        return
    F[(root, rel)] = s[:i] + new + s[j:]


if "CLOSE_LINE_KEYS" in disk(ENG, "helm/advice.py"):
    print("REFUSED: helm/advice.py already carries s169 (CLOSE_LINE_KEYS)")
    sys.exit(1)

# ---------------------------------------------------------------- helm/advice.py
sub(ENG, "helm/advice.py", '''PREMIUM_HEADSUP_X = 2.0     # s164 (Russ, 2026-11-22): a sold put's buy-back (mid) at this many times the premium taken
                            # in is shown amber on the board -- display only: no verb, no advice text, no stop''',
    '''PREMIUM_CLOSE_X = 3.0       # s169 (Russ, 2026-11-29): one of a sold put's three close lines -- its buy-back (mid)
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
CLOSE_LINE_KEYS = ("tested", "premium_2x", "breakeven")''')

sub(ENG, "helm/advice.py", '''    "LOSS_LIMIT":  (True, 1, "Loss limit reached"),
''', '''    "LOSS_LIMIT":  (True, 1, "Loss limit reached"),
    "CLOSE":       (True, 2, "Close -- two of three close lines"),
''')

sub(ENG, "helm/advice.py",
    '''SHORT_RULE_VERB = {"tested": "TESTED", "take_profit": "TAKE_PROFIT", "time_21": "TIME_21"}''',
    '''SHORT_RULE_VERB = {"close_count": "CLOSE", "tested": "TESTED", "take_profit": "TAKE_PROFIT",
                   "time_21": "TIME_21"}''')

span(ENG, "helm/advice.py", "def short_rule_rows(",
     "# s156 (Russ, 2026-11-08): the PMCC's rule rows for the board",
     '''def put_close_rows(spot, k, credit, mark):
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


''')

span(ENG, "helm/advice.py", "def premium_row(credit, mark):", "def _num(x):", "")

span(ENG, "helm/advice.py", '''    if is_cc:
        tested = spot >= k or (delta is not None''',
     "# ---------------------------------------------------------------- long + short",
     '''    g = None if is_cc else _grade(conn, p["ticker"])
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


''')

# ---------------------------------------------------------------- helm/advice.py: the self-test
sub(ENG, "helm/advice.py", '''        ('BIG','Bank',1,NULL),('CC','Food',1,'2026-11-05');''',
    '''        ('BIG','Bank',1,NULL),('CC','Food',1,'2026-11-05'),
        ('L1','Tech',1,NULL),('L2','Tech',1,NULL),('L3','Tech',1,NULL),('A21','Tech',1,NULL);''')

sub(ENG, "helm/advice.py",
    '''    csp('TD', 100, '2026-11-20', 2.00, 3.50, 98, -0.62)            # grade D (latest) -> no default
''',
    '''    csp('TD', 100, '2026-11-20', 2.00, 3.50, 98, -0.62)            # grade D (latest) -> named in the lean
    # s169 (Russ, 2026-11-29): the close lines -- one alone holds, two close
    csp('L1', 100, '2026-11-20', 2.00, 2.50, 99, -0.55)            # through the strike only -> hold, heads-up
    csp('L2', 100, '2026-11-20', 2.00, 6.00, 101, -0.45)           # the buy-back at exactly 3x only -> hold
    csp('L3', 100, '2026-11-20', 2.00, 6.00, 99, -0.60)            # strike + buy-back, above break-even -> close
    csp('A21', 100, '2026-11-13', 2.00, 2.60, 99, -0.55)           # one line, 21 days -> close or roll before assignment
''')

sub(ENG, "helm/advice.py",
    '''    ok(v("TB") == "TESTED" and R["TB"]["lean"].startswith("HELM leans: take the shares") and "grades B" in R["TB"]["lean"],
       "tested, grade B leans to assignment")
    ok(v("TD") == "TESTED" and R["TD"]["lean"].startswith("No default") and "grades D" in R["TD"]["lean"],
       "tested, latest grade D: no default (older A ignored)")''',
    '''    ok(v("TB") == "CLOSE" and R["TB"]["numbers"]["close_lines"] == 2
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
       "s169: no assignment lean on a put above its strike")''')

sub(ENG, "helm/advice.py",
    '''    ok(rows("HLD")["tested"]["state"] == "pass" and rows("HLD")["take_profit"]["state"] == "next"''',
    '''    ok(rows("HLD")["tested"]["state"] == "next" and rows("HLD")["take_profit"]["state"] == "next"''')

sub(ENG, "helm/advice.py",
    '''    ok(rows("TB")["assign_default"]["line"] == "yes" and rows("TD")["assign_default"]["line"] == "no"
       and "assign_default" not in rows("HLD"), "assignment default shown only beside a fired tested rule")''',
    '''    ok(not any("assign_default" in rows(t) for t in R if R[t]["rules"]),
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
       "s169: with no line reached the strike is what to watch: %s" % rows("HLD")["close_count"])''')

sub(ENG, "helm/advice.py",
    '''       "a put at 21 days and a tested put point to helm roll")''',
    '''       "a put at 21 days and a put at its close lines point to helm roll")''')

sub(ENG, "helm/advice.py",
    '''    # s164: the display-only line at twice the premium
    ok(premium_row(0.42, 0.84)["state"] == "near" and premium_row(0.42, 0.8399)["state"] == "next",
       "s164: the 2x line: reached at exactly twice, not a cent under")
    ok(premium_row(0.42, 0.10)["line"] == "buy-back $0.84" and premium_row(19.47, 76.70)["reading"] == "mid $76.70, sold $19.47",
       "s164: the line's price and the reading: %s" % premium_row(19.47, 76.70))
    ok(premium_row(1.0, None)["state"] == "next", "s164: no mid -> not reached")
    ok("premium_2x" not in SHORT_RULE_VERB and "premium_2x" not in PMCC_ROW_VERB, "s164: the line is in no verb map")
    _sh = [t for t in R if R[t]["strategy"] == "CSP" and R[t]["verb"] != "STALE"]
    ok(_sh and all("premium_2x" in rows(t) for t in _sh), "s164: every read open put carries the line: %s" % _sh)
    ok(all("premium_2x" not in rows(t) for t in R if R[t]["strategy"] != "CSP"), "s164: nothing but a put carries it")''',
    '''    # s169 (Russ, 2026-11-29): the three close lines, as a pure function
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
           if R[t]["strategy"] != "CSP"), "s169: nothing but a put carries them")''')

# ---------------------------------------------------------------- helm/todayview.py
sub(ENG, "helm/todayview.py",
    '''SHORT_LABEL = {"tested": "tested", "time_21": "21-day", "take_profit": "50%", "loss_limit": "loss limit",
               "itm_expiry": "in the money", "long_review": "long review", "short_open": "no short",
               "cc_earnings": "earnings inside", "grade": "grade below C"}''',
    '''SHORT_LABEL = {"tested": "tested", "time_21": "21-day", "take_profit": "50%", "loss_limit": "loss limit",
               "itm_expiry": "in the money", "long_review": "long review", "short_open": "no short",
               "cc_earnings": "earnings inside", "grade": "grade below C",
               "close_count": "close lines", "premium_2x": "%g× premium" % A.PREMIUM_CLOSE_X,   # s169
               "breakeven": "below break-even"}''')

sub(ENG, "helm/todayview.py",
    '''            hu = next((x for x in rows if x["key"] == "premium_2x" and x["state"] == "near"), None)   # s164
            row = {"position_id": pid, "ticker": p["ticker"], "strategy": p["strategy"], "label": label,
                   "heads": ("%g× premium" % A.PREMIUM_HEADSUP_X) if hu else None,
                   "heads_reading": hu["reading"] if hu else None,''',
    '''            # s169: one close line reached is a heads-up on the holding line, never a decision
            hu = next((x for x in rows if x["key"] == "close_count" and x["state"] == "near"), None)
            h1 = next((x for x in rows if x["key"] in A.CLOSE_LINE_KEYS and x["state"] == "near"), None)
            row = {"position_id": pid, "ticker": p["ticker"], "strategy": p["strategy"], "label": label,
                   "heads": hu["reading"] if hu else None,
                   "heads_reading": ("%s · %s%s" % (h1["rule"], h1["reading"],
                                                    "; next %s" % hu["line"] if hu["line"] else "")
                                     if (hu and h1) else None),''')

sub(ENG, "helm/todayview.py",
    '''            row["assigned"] = (short["strike"] * 100 * (short["contracts"] or 0)
                               if (p["strategy"] == "CSP" and short is not None and
                                   any(x["key"] == "tested" for x in fired)) else None)
            ad = next((x for x in rows if x["key"] == "assign_default"), None)
            row["default"] = ("assign: %s · %s" % (ad["line"], ad["reading"].replace("grade ", ""))) if ad else None''',
    '''            row["assigned"] = (short["strike"] * 100 * (short["contracts"] or 0)
                               if (p["strategy"] == "CSP" and short is not None and
                                   any(x["key"] == "tested" and x["state"] in ("fired", "near")
                                       for x in rows)) else None)
            row["default"] = None      # s169: no assignment default -- a put is closed or rolled before it''')

# ---------------------------------------------------------------- helm/boardview.py
sub(ENG, "helm/boardview.py",
    '''        "premium_x": "%g×" % A.PREMIUM_HEADSUP_X,      # s164''',
    '''        "premium_x": "%g×" % A.PREMIUM_CLOSE_X, "close_lines": A.CLOSE_LINES,      # s169 (s164's line)''')

# ---------------------------------------------------------------- helm/decide.py
sub(ENG, "helm/decide.py",
    '''DEFAULT_TAKE = ("A", "B", "C")          # advice: assignment accepted by default while the name grades A-C
''', '')
sub(ENG, "helm/decide.py",
    '''        out["own"] = {"grade": grade, "graded": (g["date"] if g and not fund else None),
                      "default_take": bool(fund) or grade in DEFAULT_TAKE}''',
    '''        # s169 (Russ, 2026-11-29): no "default if assigned" -- a put is closed or rolled before assignment
        out["own"] = {"grade": grade, "graded": (g["date"] if g and not fund else None)}''')
sub(ENG, "helm/decide.py",
    '''            out["rules"] = A.short_rule_rows(is_cc, ck["spot_price"], k, lc["delta"], (exp - rd).days, kept, credit,
                                             exp.isoformat(), grade=out["grade"])''',
    '''            out["rules"] = A.short_rule_rows(is_cc, ck["spot_price"], k, lc["delta"], (exp - rd).days, kept, credit,
                                             exp.isoformat(), mark=lc["current_price"])   # s169: the close lines''')

# ---------------------------------------------------------------- the board's templates
for _rel in ("templates/today.html", "templates/put_card.html"):
    _s = get(BRD, _rel)
    if _s.count("/reference#premium-2x") < 1:
        E.append((_rel, "no link to the reference entry", "/reference#premium-2x"))
    else:
        F[(BRD, _rel)] = _s.replace("/reference#premium-2x", "/reference#close-lines")

sub(BRD, "templates/put_card.html",
    '''  {% set BOOK = ['book_delta'] %}{% set HEADS = ['premium_2x'] %}''',
    '''  {% set BOOK = ['book_delta'] %}{% set HEADS = [] %}{# s169: the close lines are rules, not a heads-up #}
  {% set cnt = rules|selectattr('key', 'equalto', 'close_count')|list|first %}''')
sub(BRD, "templates/put_card.html",
    '''  {% set tested = rules|selectattr('key', 'equalto', 'tested')|selectattr('state', 'equalto', 'fired')|list %}''',
    '''  {% set tested = rules|selectattr('key', 'equalto', 'tested')|selectattr('state', 'in', ['fired', 'near'])|list %}''')
sub(BRD, "templates/put_card.html",
    '''  {% macro result(r) %}{% if r.key in ('name_limit', 'sector_limit', 'book_delta') %}{{ 'over' if r.state == 'fired' else 'near' }}{% elif r.key == 'premium_2x' %}reached{% else %}fired{% endif %}{% endmacro %}''',
    '''  {% macro result(r) %}{% if r.key in ('name_limit', 'sector_limit', 'book_delta') %}{{ 'over' if r.state == 'fired' else 'near' }}{% elif r.key in ('premium_2x', 'tested', 'breakeven') %}reached{% elif r.key == 'close_count' %}{{ 'fired' if r.state == 'fired' else 'near' }}{% else %}fired{% endif %}{% endmacro %}''')
sub(BRD, "templates/put_card.html",
    '''  {% if rules and not own_hot and nexts %}''',
    '''  {# s169: with one close line reached the remaining lines are the decision, so they stay on the card #}
  {% if rules and nexts and (not own_hot or (cnt and cnt.state != 'fired')) %}''')

sub(BRD, "templates/put_closed.html",
    '''  {% set fired = rules|selectattr('state', 'equalto', 'fired')|list %}''',
    '''  {% set fired = rules|selectattr('state', 'in', ['fired', 'near'])|list %}{# s169: a close line reached #}''')
sub(BRD, "templates/put_closed.html",
    '''    {% for r in fired %}<tr><td>{{ r.rule }}</td><td class="t red">fired</td><td class="t">{{ r.reading }}</td></tr>{% endfor %}''',
    '''    {% for r in fired %}<tr><td>{{ r.rule }}</td><td class="t {{ 'red' if r.state == 'fired' else 'amber' }}">{{ 'fired' if r.state == 'fired' else 'reached' }}</td><td class="t">{{ r.reading }}</td></tr>{% endfor %}''')

sub(BRD, "templates/reference.html",
    '''<dt id="tested">Tested</dt><dd>A put: the stock at or below the strike. A covered call: at or above it. Either, also: delta {{ k.tested_delta }} or more with {{ k.time_exit }} days or fewer left. Reading: the latest stored stock price and delta.</dd>''',
    '''<dt id="tested">Tested <span class="dim">covered calls</span></dt><dd>A covered call: the stock at or above the strike, or delta {{ k.tested_delta }} or more with {{ k.time_exit }} days or fewer left. Reading: the latest stored stock price and delta. A sold put carries the close lines below instead.</dd>''')
sub(BRD, "templates/reference.html",
    '''<dt id="premium-2x">Buy-back at {{ k.premium_x }} the premium <span class="dim">display only</span></dt><dd>An open put whose buy-back (the stored mid) is at or above {{ k.premium_x }} the premium taken in, per share: shown amber, "reached", with the mid and the sale price, on the card and beside the position on Today. Below it, a next line with the buy-back price at {{ k.premium_x }}. A heads-up, not a rule: it changes no advice, moves nothing into Decisions and closes nothing; puts have no stop. Added 2026-11-22, from the re-run of the exit replay on real puts.</dd>''',
    '''<dt id="close-lines">Any {{ k.close_lines }} of 3 close lines <span class="dim">puts</span></dt><dd>A sold put's three lines: the stock at or below the strike; its buy-back (the stored mid) at or above {{ k.premium_x }} the premium taken in, per share -- a loss of twice the credit; the stock at or below break-even (the strike less the premium). One line reached shows amber and the put holds, with the remaining line shown as the next to watch. {{ k.close_lines }} reached and the advice is to close. Break-even sits below the strike, so it never lights alone: in practice, the stock below break-even, or through the strike with the buy-back at three times the premium. No stored mid: that line cannot be read and is not counted. Russ's rule, adopted 2026-11-27, HELM's advice on a put from 2026-11-29.</dd>''')
sub(BRD, "templates/reference.html",
    '''<dt id="assign-default">Assignment default</dt><dd>Shown beside a fired tested rule on a put: "yes" when the name's latest grade is {{ k.passing }}, else "no".</dd>
''',
    '''<dt id="assignment">Assignment</dt><dd>No default: a put is closed or rolled before assignment (Russ, 2026-11-27, replacing "assignment accepted by default while the name grades {{ k.passing }}"). Taking the shares is a decision to buy them. Where the stock is at or below the strike, the card and Today show what assignment would cost and whether a covered call above the effective basis would be possible.</dd>
''')

sub(BRD, "templates/thesis.html",
    '''          {% if dz.own.default_take %}HELM's default if assigned: take the shares.{% else %}<span class="dz-warn">Below C or ungraded: assignment is not the default &mdash; your call.</span>{% endif %}</div></div>''',
    '''          Assignment has no default: a put is closed or rolled before it.</div></div>{# s169 #}''')

# ---------------------------------------------------------------- write
if E:
    print("REFUSED -- nothing written:")
    for x in E:
        print("  ", x)
    sys.exit(1)
changed = [(root, rel) for (root, rel), s in F.items() if s != disk(root, rel)]
for root, rel in sorted(changed, key=lambda x: x[1]):
    p = os.path.join(root, rel)
    if APPLY:
        open(p, "w", encoding="utf-8").write(F[(root, rel)])
        print("patched %-34s %s" % (rel, hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]))
    else:
        print("would patch %-30s %s" % (rel, hashlib.sha256(F[(root, rel)].encode("utf-8")).hexdigest()[:12]))
print(("applied " if APPLY else "dry run: ") + "%d files" % len(changed))
