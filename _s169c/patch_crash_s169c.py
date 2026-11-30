"""s169c (Russ, 2026-11-30): a sold put's crash count is worked out from the name's own worst month and from
where the put was sold, instead of a flat 30% of the cash.

Usage: python3 patch_crash_s169c.py ENGINE_DIR BOARD_DIR [--apply]   (dry run by default)
Refuses unless every anchor appears exactly once, and refuses a tree that already carries the change.
"""
import hashlib
import os
import sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
APPLY = "--apply" in sys.argv
ENG, BRD = args[0], args[1]
E, F = [], {}


def disk(root, rel):
    return open(os.path.join(root, rel), encoding="utf-8").read()


def get(root, rel):
    if (root, rel) not in F:
        F[(root, rel)] = disk(root, rel)
    return F[(root, rel)]


def sub(root, rel, old, new):
    s = get(root, rel)
    if s.count(old) != 1:
        E.append((rel, "anchor appears %d times" % s.count(old), old[:70]))
        return
    F[(root, rel)] = s.replace(old, new)


for _root, _rel, _mark in ((ENG, "helm/accountlimits.py", "put_crash_share("),
                           (ENG, "helm/boardview.py", "put_crash_version"),
                           (ENG, "helm/puttool.py", "s169c: per name"),
                           (BRD, "templates/reference.html", 'id="put-crash"')):
    if _mark in disk(_root, _rel):
        print("REFUSED: %s already carries s169c (%s)" % (_rel, _mark))
        sys.exit(1)

# ---------------------------------------------------------------- the figures, and the rule as built
sub(ENG, "helm/accountlimits.py",
    '''PATH = os.path.expanduser("~/Projects/book_of_books/for-desks/account-limits.json")
RULE_VERSION = "account-v1 (s167, Russ 2026-11-27)"''',
    '''PATH = os.path.expanduser("~/Projects/book_of_books/for-desks/account-limits.json")
FIGURES = os.path.expanduser("~/Projects/book_of_books/for-desks/prices/figures.csv")
RULE_VERSION = "account-v2 (s169c, Russ 2026-11-30: a sold put's crash count is per name)"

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


def crash_figure(ticker, p=None):
    """The name's crash figure as a fraction (0.25 = a 25% fall), or None when the Book has no row for it.
    Read fresh -- cached only while the file's timestamp is unchanged, like the limits themselves."""
    import csv
    p = p or figures_path()
    try:
        key = (p, os.path.getmtime(p))
    except OSError:
        return None
    if key not in _FIG:
        rows = {}
        try:
            with open(p, newline="", encoding="utf-8-sig") as handle:
                for r in csv.DictReader(handle):
                    v = (r.get("crash_figure_pct") or "").strip()
                    if r.get("ticker") and v:
                        try:
                            rows[r["ticker"].strip().upper()] = float(v) / 100.0
                        except ValueError:
                            pass
        except OSError:
            return None
        _FIG.clear()
        _FIG[key] = rows
    return _FIG[key].get((ticker or "").strip().upper())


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
                   % (f * 100, ticker, _money(float(spot) * (1.0 - f)), _money(loss), _money(float(strike))))''')

# ---------------------------------------------------------------- read(): carry the Book's sentence
sub(ENG, "helm/accountlimits.py",
    '''               "room_ceiling": float(room["under_ceiling"]), "room_crash_budget": float(room["under_crash_budget"])}''',
    '''               "room_ceiling": float(room["under_ceiling"]), "room_crash_budget": float(room["under_crash_budget"]),
               "put_crash_rule": (rates.get("sold_put_crash_rule") or "").strip()}
        said = " ".join(out["put_crash_rule"].split())
        mine = " ".join(RULE_AS_BUILT.split()).rstrip(".")
        # the arithmetic is what HELM implements; the Book may explain as much as it likes around it, so a
        # changed FORMULA is a change and added prose is not
        out["rule_changed"] = bool(said) and mine not in said''')

# ---------------------------------------------------------------- cash_cap takes the share
sub(ENG, "helm/accountlimits.py",
    '''def cash_cap(A, strategy):
    """(label, dollars): the most one trade may put behind it by the account's limits -- cash for a sold put,
    the most it can lose for a put spread (the Book's how_each_trade_counts)."""
    if strategy == "CSP":
        opts = [("the one-trade ordinary limit", A["one_trade_ordinary"] / A["put_ordinary_rate"]),
                ("the one-trade crash limit", A["one_trade_crash"] / A["put_crash_share"]),
                ("the room under the account's ceiling", A["room_ceiling"]),
                ("the room under the account's crash budget", A["room_crash_budget"] / A["put_crash_share"])]''',
    '''def cash_cap(A, strategy, share=None):
    """(label, dollars): the most one trade may put behind it by the account's limits -- cash for a sold put,
    the most it can lose for a put spread (the Book's how_each_trade_counts). `share` is the put's crash loss
    as a share of its cash (s169c, put_crash_share); without it the account's flat share is used."""
    if strategy == "CSP":
        sh = A["put_crash_share"] if share is None else share
        big = float("inf")
        opts = [("the one-trade ordinary limit", A["one_trade_ordinary"] / A["put_ordinary_rate"]),
                ("the one-trade crash limit", (A["one_trade_crash"] / sh) if sh else big),
                ("the room under the account's ceiling", A["room_ceiling"]),
                ("the room under the account's crash budget", (A["room_crash_budget"] / sh) if sh else big)]''')

# ---------------------------------------------------------------- apply(): the per-name share, and the words
sub(ENG, "helm/accountlimits.py",
    '''def apply(strategy, per_contract, helm, A=None, now=None):''',
    '''def apply(strategy, per_contract, helm, A=None, now=None, ticker=None, strike=None, spot=None):''')
sub(ENG, "helm/accountlimits.py",
    '''    lab, amt = cash_cap(A, strategy)
    m = max(int(math.floor(amt / float(per_contract) + 1e-9)), 0)
    what = "secures" if strategy == "CSP" else "can lose"
    warn = (" · account limits from the %s download: %s" % (A.get("downloaded"), A["sentence"])
            if A["state"] == "warn" else "")
    if m < n:
        return m, "account", "HELM %d · account %d -- one contract %s %s; %s allows %s%s" % (
            n, m, what, _money(per_contract), lab, _money(amt), warn)
    return n, binding, "HELM %d · account %d -- %s%s" % (n, m, note, warn)''',
    '''    share, how = (None, None)
    if strategy == "CSP" and ticker and strike and spot:
        share, how = put_crash_share(A, ticker, strike, spot)      # s169c: per name, and per strike
    lab, amt = cash_cap(A, strategy, share)
    m = max(int(math.floor(amt / float(per_contract) + 1e-9)), 0)
    what = "secures" if strategy == "CSP" else "can lose"
    warn = (" · account limits from the %s download: %s" % (A.get("downloaded"), A["sentence"])
            if A["state"] == "warn" else "")
    if A.get("rule_changed"):
        warn += " · the account has rewritten its crash rule for a sold put: HELM still counts it the way it was built"
    if how and "crash" in lab:
        warn = " · " + how + warn            # say which figure decided it, only where the crash test bound
    if m < n:
        if m == 0 and share and lab.endswith("crash limit"):
            # s169c: its own binding, so the one-line cells can say it is the STRIKE and not the name
            return 0, "account_strike", ("HELM %d · account none -- no size at this strike: one contract would lose %s "
                                  "in a crash, over %s of %s%s"
                                  % (n, _money(float(per_contract) * share), lab, _money(A["one_trade_crash"]), warn))
        return m, "account", "HELM %d · account %d -- one contract %s %s; %s allows %s%s" % (
            n, m, what, _money(per_contract), lab, _money(amt), warn)
    return n, binding, "HELM %d · account %d -- %s%s" % (n, m, note, warn)''')

# ---------------------------------------------------------------- the self-test: the per-name crash share
sub(ENG, "helm/accountlimits.py",
    '''    ok(apply("CSP", 16500, (None, None, None), A=F0) == (None, None, None), "nothing to size: unchanged")''',
    '''    ok(apply("CSP", 16500, (None, None, None), A=F0) == (None, None, None), "nothing to size: unchanged")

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
    _FIG.clear()''')

# ---------------------------------------------------------------- the put list passes the name and the price
sub(ENG, "helm/puttool.py",
    '''    n, binding, note = AL.apply("CSP", best["strike"] * 100.0, (n, binding, note))''',
    '''    n, binding, note = AL.apply("CSP", best["strike"] * 100.0, (n, binding, note),      # s169c: per name
                                ticker=t, strike=best["strike"], spot=spot)''')

# ---------------------------------------------------------------- the board's reference page
sub(ENG, "helm/boardview.py",
    '''        "premium_x": "%g×" % A.PREMIUM_CLOSE_X, "close_lines": A.CLOSE_LINES,      # s169 (s164's line)''',
    '''        "premium_x": "%g×" % A.PREMIUM_CLOSE_X, "close_lines": A.CLOSE_LINES,      # s169 (s164's line)
        "put_crash_version": AL.RULE_VERSION,      # s169c: a sold put's crash count, per name''')
sub(ENG, "helm/boardview.py",
    '''    from helm import opportunity as OP, sleeve as SL''',
    '''    from helm import accountlimits as AL
    from helm import opportunity as OP, sleeve as SL''')
sub(BRD, "templates/reference.html",
    '''<dt id="cc-earnings">''',
    '''<dt id="put-crash">A sold put's crash count <span class="dim">the account's</span></dt><dd>The account allows one trade to lose at most its crash limit in a crash. For a sold put that loss is worked out from the name's own worst month over ten years, Covid left out, with a 25% floor: the stock falls by that much, and the put loses the strike less the crashed price, never below zero, times 100 times contracts. The premium taken in is not subtracted (Russ, 2026-11-30). The figure comes from the Book's figures file, read fresh at every run; a name with no figure falls back to the account's flat share of the cash. Where the crash test is what limits the size, the put list's note names the figure and the arithmetic. Because the loss depends on where the put was sold, a name with a high figure can fit no size at one strike and one contract further out -- the list chooses the strike before it sizes, so it says "no size at this strike" rather than refusing the name.</dd>
<dt id="cc-earnings">''')
# ---------------------------------------------------------------- the one-line cells say which it was
sub(ENG, "helm/puttool.py",
    '''           "sleeve_sector": "sector over 30%", "account": "over the account's limits",
           "account_stale": "account limits stale", "account_missing": "account limits not readable"''',
    '''           "sleeve_sector": "sector over 30%", "account": "over the account's limits",
           "account_strike": "no size at this strike -- the crash loss is over the account's limit",   # s169c
           "account_stale": "account limits stale", "account_missing": "account limits not readable"''')
sub(ENG, "helm/todayview.py",
    '''           "account": "account over", "account_stale": "account limits stale",
           "account_missing": "account limits unread"}      # s167''',
    '''           "account": "account over", "account_stale": "account limits stale",
           "account_missing": "account limits unread",
           "account_strike": "no size at this strike"}      # s167; s169c added the strike''')

if E:
    print("REFUSED -- nothing written:")
    for x in E:
        print("  ", x)
    sys.exit(1)
changed = [(r, p) for (r, p), s in F.items() if s != disk(r, p)]
for root, rel in sorted(changed, key=lambda x: x[1]):
    path = os.path.join(root, rel)
    if APPLY:
        open(path, "w", encoding="utf-8").write(F[(root, rel)])
    print("%s %-30s %s" % ("patched" if APPLY else "would patch", rel,
                           hashlib.sha256(F[(root, rel)].encode("utf-8")).hexdigest()[:12]))
print(("applied " if APPLY else "dry run: ") + "%d files" % len(changed))
