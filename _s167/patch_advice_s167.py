"""s167 (Russ, 2026-11-27 22:26/22:28): no standing reminder to sell a call.
A PMCC with no short, and HELM-held shares with 100+ uncovered, become HOLD (not "Needs you");
a call is priced only when Russ asks. Usage: python3 patch_advice_s167.py ENGINE_DIR  (edits ENGINE_DIR/helm/advice.py)"""
import sys, os
p = os.path.join(sys.argv[1], "helm", "advice.py")
s = open(p, encoding="utf-8").read()
E = []
def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        E.append((n, old[:70])); return
    s = s.replace(old, new)

# 1. the PMCC with no short: hold, the width floor in the reason, no command
rep('''        return _rec(p, "SELL_CALL" if is_pmcc else "DECIDE",
                    "%s -- %s" % (what, "sell the next call" if is_pmcc else "the long has no short on it"),
                    "No short is open. %s." % status.capitalize(), nums,
                    act="run `cd ~/Projects/helm && helm calls` for three choices -- a 30-60 day, 0.20-0.30 "
                    "delta call whose strike sits more than %s above the long's %g strike (the width test)"
                    % (_p(width), L["strike"]), as_of=as_of, rules=rules)''',
'''        if is_pmcc:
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
                    % (_p(width), L["strike"]), as_of=as_of, rules=rules)''')

# 2. HELM-held shares with 100+ uncovered: hold
rep('''        verb, head = "SELL_CALL", "%s %d shares -- sell a covered call" % (t, sh)
        reason = ("%d of %d shares have no call on them; effective basis %s, so the strike must be at or above it "
                  "(0.20-0.35 delta, 30-60 days, no earnings inside the trade).%s" % (free, sh, b, cov))
        act = "see three choices: cd ~/Projects/helm && helm calls"''',
'''        # s167 (Russ, 2026-11-27): no standing reminder to sell a covered call -- priced only when he asks
        verb, head = "HOLD", "%s %d shares -- hold" % (t, sh)
        reason = ("%d of %d shares have no call on them; a covered call is priced only when you ask "
                  "(effective basis %s).%s" % (free, sh, b, cov))
        act = None''')

# 3. the closed/run-off card's PMCC row: no longer firing
rep('''        add("pmcc_no_short", "sell the next call",''', '''        add("pmcc_no_short", "no short open",''')
rep('''            "strike above %s" % ("—" if floor is None else _p(long_strike + floor)), True, "short")''',
    '''            "strike above %s" % ("—" if floor is None else _p(long_strike + floor)), False, "short")''')

# 4. the board's PMCC rows: "short open" is a reading, the width floor a next line
rep('''        add("short_open", "Short open", "fired",''', '''        add("short_open", "Short open", "next",''')
rep('''        add("width_floor", "Next short: width floor", "info", floor_s or "—")''',
    '''        add("width_floor", "Next short: width floor", "next", floor_s or "—")''')

# 5. self-test
rep('''    ok(v("PM") == "SELL_CALL" and R["PM"]["numbers"]["width_floor"] == 28.5 and "$28.50 above" in R["PM"]["act"],
       "PMCC: sell the next call; width floor = (3000 - 150)/100: %s" % R["PM"]["numbers"].get("width_floor"))''',
'''    ok(v("PM") == "HOLD" and R["PM"]["numbers"]["width_floor"] == 28.5 and "$28.50 above" in R["PM"]["reason"]
       and R["PM"]["act"] is None and not R["PM"]["needs_you"],
       "s167 PMCC with no short: hold, no reminder; width floor = (3000 - 150)/100: %s" % R["PM"]["numbers"].get("width_floor"))''')
rep('''    ok("helm calls" in R["PM"]["act"], "PMCC with no short points to helm calls")''',
    '''    ok("priced only when you ask" in R["PM"]["reason"] and R["PM"]["headline"].endswith("-- hold"), "s167: a PMCC with no short says a call is priced on request")''')
rep('''       and rows("PM")["width_floor"]["state"] == "info" and rows("PM")["width_floor"]["reading"] == "strike > $108.50",''',
    '''       and rows("PM")["short_open"]["state"] == "next"
       and rows("PM")["width_floor"]["state"] == "next" and rows("PM")["width_floor"]["reading"] == "strike > $108.50",''')

advice_s = s
# 6. Today (helm/todayview.py): a PMCC with no short now sits in Holding -- give it the Holding columns, and keep it on
#    the "Price covered calls" button (pressing the button is asking)
tp = os.path.join(sys.argv[1], "helm", "todayview.py")
s = open(tp, encoding="utf-8").read()
rep('''            if not fired and not r["needs_you"]:
                hold.append(row)''',
'''            row.setdefault("kept", None)       # s167: a PMCC with no short now holds
            row.setdefault("cushion", None)
            if pm and not pm["Sh"]:
                to_price.append(p["ticker"])
            if not fired and not r["needs_you"]:
                hold.append(row)''')
if E:
    print("REFUSED, not unique or missing:", E); sys.exit(1)
open(p, "w", encoding="utf-8").write(advice_s)
open(tp, "w", encoding="utf-8").write(s)
print("patched", p, tp)
