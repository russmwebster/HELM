"""s177: the put list reads its chains in batches. Patch script -- run on a TREE given as argv[1].
Edits helm/cli/open_cmd.py (shared helpers pulled out of fetch_chain_from_ibkr unchanged, plus the new
fetch_chains_batched), helm/puttool.py (fetch_many, and build() uses it by default) and helm/cli/puts_cmd.py
(the waiting line). Refuses unless every old text is found exactly once."""
import sys, os

ROOT = sys.argv[1]


def patch(rel, pairs):
    p = os.path.join(ROOT, rel)
    s = open(p).read()
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit("REFUSED: %s: expected 1 copy of %r, found %d" % (rel, old[:70], n))
        s = s.replace(old, new)
    open(p, "w").write(s)
    print("patched", rel)


# ---------------------------------------------------------------- open_cmd.py
OC_WINDOW_OLD = '''            # Filter to spot +/- 3xATR
            atr_buf = atr * 3
            if strike_range is not None:
                filtered = sorted(s for s in all_strikes
                                  if strike_range[0] <= s <= strike_range[1])
                if not filtered:
                    continue
            else:
                filtered = sorted(s for s in all_strikes
                                   if (spot - atr_buf) <= s <= (spot + atr_buf))
                if not filtered:
                    filtered = sorted(all_strikes, key=lambda s: abs(s - spot))[:20]
'''
OC_WINDOW_NEW = '''            # Filter to spot +/- 3xATR (s177: one helper, shared with the batched reader)
            filtered = _strike_window(all_strikes, spot, atr, strike_range)
            if not filtered:
                continue
'''

OC_PARSE_START = '''            ib.sleep(3)

            def vld(v):'''
OC_PARSE_END = '''                    "source": "ibkr",
                })

        if borrow:                                   # s174: the same figure on every row of this name'''


def oc_parse_block(src):
    f = src.index("\ndef fetch_chain_from_ibkr(")        # inside fetch_chain_from_ibkr only
    end = src.index("\ndef ", f + 10)
    if src.count(OC_PARSE_START, f, end) != 1 or src.count(OC_PARSE_END, f, end) != 1:
        sys.exit("REFUSED: the quote loop of fetch_chain_from_ibkr is not where expected")
    a = src.index(OC_PARSE_START, f)
    b = src.index(OC_PARSE_END, a) + len(OC_PARSE_END)
    if b > end:
        sys.exit("REFUSED: the quote loop runs past fetch_chain_from_ibkr")
    return src[a:b]


OC_PARSE_NEW = '''            ib.sleep(3)

            results.extend(_quote_rows(tmap, ticker, exp, days, spot, opt_type, delta_min, delta_max,
                                       spread_threshold, _pin_k))

        if borrow:                                   # s174: the same figure on every row of this name'''

OC_BORROW_OLD = '''        if borrow:                                   # s174: the same figure on every row of this name
            _sh = None
            try:
                v = getattr(_borrow_t, "shortableShares", None) if _borrow_t is not None else None
                f = float(v)
                if not math.isnan(f) and f >= 0:
                    _sh = int(f)
            except Exception:
                _sh = None
            for _r in results:'''
OC_BORROW_NEW = '''        if borrow:                                   # s174: the same figure on every row of this name
            _sh = _shortable(_borrow_t)
            for _r in results:'''

HELPERS = '''

# -- s177: pieces of fetch_chain_from_ibkr, pulled out unchanged so the batched reader below uses the same
#    strike window and the same quote rules (one copy of each, never two).

def _strike_window(all_strikes, spot, atr, strike_range):
    """The strikes read for one expiry: strike_range when given, else spot +/- 3 x ATR (nearest 20 if none).
    An empty list means: skip this expiry."""
    if strike_range is not None:
        return sorted(s for s in all_strikes if strike_range[0] <= s <= strike_range[1])
    atr_buf = atr * 3
    filtered = sorted(s for s in all_strikes if (spot - atr_buf) <= s <= (spot + atr_buf))
    if not filtered:
        filtered = sorted(all_strikes, key=lambda s: abs(s - spot))[:20]
    return filtered


def _vld(v):
    import math
    try:
        f = float(v)
        return not math.isnan(f) and f not in (-1.0, 0.0)
    except Exception:
        return False


def _shortable(borrow_ticker):
    """s174: IB's shares available to borrow (generic tick 236), or None when not read."""
    import math
    try:
        v = getattr(borrow_ticker, "shortableShares", None) if borrow_ticker is not None else None
        f = float(v)
        if not math.isnan(f) and f >= 0:
            return int(f)
    except Exception:
        pass
    return None


def _quote_rows(tmap, ticker, exp, days, spot, opt_type, delta_min, delta_max, spread_threshold, _pin_k):
    """One expiry's quotes -> contract rows, under the reader's rules (two-sided market, spread threshold,
    delta band; a pinned strike passes the selection rules). tmap: [(strike, option, ticker_data)]."""
    import math
    vld = _vld
    results = []
'''

HELPERS_TAIL = '''    return results


def fetch_chains_batched(reqs, line_cap=40, client_id=15):
    """s177: the same reading as fetch_chain_from_ibkr(report_errors=True) for many names on ONE connection,
    with their quotes read in waves that share the waits. A wave holds whole names up to `line_cap` quote
    lines (a name bigger than the cap goes alone); each wave's lines are cancelled before the next, so the
    run never holds more than one wave of lines -- the rest of the account's 100 stays free.
    reqs: [{ticker, opt_type, target_exps, spot, atr, delta_min, delta_max, spread_threshold,
            strike_range, borrow}]. Returns {ticker: (rows, error or None)}; the error texts are the
    ChainReadError texts fetch_chain_from_ibkr gives."""
    from ib_insync import IB, Option as IBOption, Stock as IBStock
    out = {}
    ib = IB()
    try:
        ib.connect("127.0.0.1", 4002, clientId=client_id, readonly=True, timeout=15)
    except Exception as _e:
        msg = ("IB Gateway not reachable on client %d (%s%s)"
               % (client_id, type(_e).__name__, (": %s" % _e) if str(_e) else ""))
        return {r["ticker"]: ([], msg) for r in reqs}
    lost = "IB Gateway connection lost while reading"
    try:
        ib.RequestTimeout = 45
        ib.reqMarketDataType(2)  # HELM-076: frozen; IBKR upgrades to live when a live session exists
        # 1. strikes for every name (no quote lines used)
        plans = []
        for r in reqs:
            t = r["ticker"]
            if not ib.isConnected():
                out[t] = ([], lost)
                continue
            try:
                stk = IBStock(t, "SMART", "USD")
                try:
                    ib.qualifyContracts(stk)
                except Exception:
                    pass
                params = ib.reqSecDefOptParams(t, "", "STK", getattr(stk, "conId", 0) or 0)
                right = "P" if r["opt_type"] == "PUT" else "C"
                exps = []
                for exp, days in r["target_exps"]:
                    exp_fmt = exp.replace("-", "")
                    all_strikes = set()
                    for p in params:
                        if exp_fmt in p.expirations:
                            all_strikes.update(p.strikes)
                    if not all_strikes:
                        continue
                    filtered = _strike_window(all_strikes, r["spot"], r["atr"], r.get("strike_range"))
                    if not filtered:
                        continue
                    exps.append((exp, days, [(s, IBOption(t, exp_fmt, s, right, "SMART", "", "USD"))
                                             for s in filtered]))
                plans.append((r, stk, exps))
            except Exception as _e:
                out[t] = ([], "chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e))
        ib.sleep(1)
        # 2. the waves
        waves, cur, n = [], [], 0
        for pl in plans:
            k = sum(len(o) for _, _, o in pl[2]) + (1 if pl[0].get("borrow") else 0)
            if cur and n + k > line_cap:
                waves.append(cur)
                cur, n = [], 0
            cur.append(pl)
            n += k
        if cur:
            waves.append(cur)
        for wave in waves:
            if not ib.isConnected():
                for pl in wave:
                    out[pl[0]["ticker"]] = ([], lost)
                continue
            held = []
            try:
                btick = {}
                for r, stk, _ in wave:                 # borrow first: it gets the whole wave's wait
                    if r.get("borrow") and getattr(stk, "conId", 0):
                        btick[r["ticker"]] = ib.reqMktData(stk, "236", False, False)
                        held.append(stk)
                opts = [o for _, _, exps in wave for _, _, so in exps for _, o in so]
                try:
                    if opts:
                        ib.qualifyContracts(*opts)
                except Exception:
                    pass
                tmaps = []
                for r, stk, exps in wave:
                    per = []
                    for exp, days, so in exps:
                        tm = []
                        for strike, opt in so:
                            if not getattr(opt, "conId", 0):
                                continue
                            tm.append((strike, opt, ib.reqMktData(opt, "106,101", False, False)))
                            held.append(opt)
                        per.append((exp, days, tm))
                    tmaps.append((r, per))
                ib.sleep(3)
                for _ in range(2):                     # a borrow figure not in yet: up to 2 more seconds
                    if all(_shortable(bt) is not None for bt in btick.values()):
                        break
                    ib.sleep(1)
                ok = ib.isConnected()
                for r, per in tmaps:
                    t = r["ticker"]
                    if not ok:
                        out[t] = ([], lost)
                        continue
                    try:
                        rows = []
                        for exp, days, tm in per:
                            rows.extend(_quote_rows(tm, t, exp, days, r["spot"], r["opt_type"], r["delta_min"],
                                                    r["delta_max"], r["spread_threshold"], None))
                        if r.get("borrow"):
                            sh = _shortable(btick.get(t))
                            for x in rows:
                                x["shortable_shares"] = sh
                        out[t] = (rows, None)
                    except Exception as _e:
                        out[t] = ([], "chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e))
            except Exception as _e:
                for pl in wave:
                    out.setdefault(pl[0]["ticker"],
                                   ([], "chain read failed after connecting (%s: %s)" % (type(_e).__name__, _e)))
            finally:
                for c in held:
                    try:
                        ib.cancelMktData(c)
                    except Exception:
                        pass
    finally:
        try:
            ib.disconnect()
        except Exception:
            pass
    for r in reqs:                                     # nothing silently missing
        out.setdefault(r["ticker"], ([], "chain read failed after connecting (not read)"))
    return out
'''

ANCHOR = '''

# ── HELM-106 (s82): entry-runway invariant'''

p = os.path.join(ROOT, "helm/cli/open_cmd.py")
src = open(p).read()
block = oc_parse_block(src)
# the parse loop body: from "for (strike, opt, t) in tmap:" to the results.append(...) end, re-indented 4 left
a = block.index("            for (strike, opt, t) in tmap:")
b = block.index('                    "source": "ibkr",\n                })\n') + len('                    "source": "ibkr",\n                })\n')
loop = block[a:b]
loop = "\n".join(l[8:] if l.startswith("        ") else l for l in loop.split("\n"))
helpers = HELPERS + loop + HELPERS_TAIL
if src.count(ANCHOR) != 1:
    sys.exit("REFUSED: anchor")
new_src = src.replace(block, OC_PARSE_NEW)
open(p, "w").write(new_src)
patch("helm/cli/open_cmd.py", [(OC_WINDOW_OLD, OC_WINDOW_NEW), (OC_BORROW_OLD, OC_BORROW_NEW),
                               (ANCHOR, helpers + ANCHOR)])

# ---------------------------------------------------------------- puttool.py
PT_FETCH_OLD = '''def fetch_contracts(ticker, today=None):
    """Live puts straight from IBKR -- no Yahoo quotes (s138). Yahoo gives only
    the spot, the 14-day range and the listed expiries. (contracts, spot, err)."""
    from helm.cli import open_cmd as oc
    today = today or date.today()
    try:'''
PT_FETCH_NEW = '''def fetch_contracts(ticker, today=None):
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
    try:'''

PT_TAIL_OLD = '''    from helm import strikewindow as SW   # s148: strikes from the stock's IV, not 3 x ATR
    rng = SW.delta_range(spot, SW.latest_iv(ticker, today), [d for _, d in exps_in], "PUT", SW.PUT_NET)
    try:
        rows = oc.fetch_chain_from_ibkr(ticker, "PUT", exps_in, spot, atr, NET_DELTA[0], NET_DELTA[1],
                                        (DELTA_MIN, DELTA_MAX), spread_threshold=NET_SPREAD, strike_range=rng,
                                        report_errors=True, borrow=v3())
    except oc.ChainReadError as e:                 # s149: say so, never "no quotes"
        return [], spot, str(e)
    return rows, spot, None
'''
PT_TAIL_NEW = '''    from helm import strikewindow as SW   # s148: strikes from the stock's IV, not 3 x ATR
    rng = SW.delta_range(spot, SW.latest_iv(ticker, today), [d for _, d in exps_in], "PUT", SW.PUT_NET)
    return ({"ticker": ticker, "opt_type": "PUT", "target_exps": exps_in, "spot": spot, "atr": atr,
             "delta_min": NET_DELTA[0], "delta_max": NET_DELTA[1], "spread_threshold": NET_SPREAD,
             "strike_range": rng, "borrow": v3()}, spot, None)
'''
PT_EARLY_OLD = '''    except Exception as e:
        return [], None, "price or expiries not read: %s" % str(e)[:80]
    exps_in, why = target_expiries(exps, today)
    if not exps_in:
        return [], spot, why
    atr = spot * 0.05'''
PT_EARLY_NEW = '''    except Exception as e:
        return None, None, "price or expiries not read: %s" % str(e)[:80]
    exps_in, why = target_expiries(exps, today)
    if not exps_in:
        return None, spot, why
    atr = spot * 0.05'''

PT_BUILD_OLD = '''    b = book if book is not None else S.book()
    bests = []
    streak, stopped = [], None'''
PT_BUILD_NEW = '''    b = book if book is not None else S.book()
    if fetch is fetch_contracts and batched():  # s177: every chain this run reads, read up front in batches
        want = {t.upper() for t in tickers} if tickers else None
        names = [c["ticker"] for c in checked]
        names += [t for t in index_names(conn) if t not in names and (want is None or t in want)
                  and below_bar(rejects.get(t) or "not on the run")]
        pre = fetch_many(names, today)
        fetch = lambda t: pre[t] if t in pre else fetch_contracts(t, today)
    bests = []
    streak, stopped = [], None'''

patch("helm/puttool.py", [("\nimport json\nimport uuid\n", "\nimport json\nimport os\nimport uuid\n"),
                          (PT_FETCH_OLD, PT_FETCH_NEW), (PT_EARLY_OLD, PT_EARLY_NEW), (PT_TAIL_OLD, PT_TAIL_NEW),
                          (PT_BUILD_OLD, PT_BUILD_NEW)])

# ---------------------------------------------------------------- puts_cmd.py
patch("helm/cli/puts_cmd.py", [(
    '''        console.print("[dim]Reading the live put chains from IBKR (about 10-15 seconds a name)...[/dim]")''',
    '''        console.print("[dim]Reading the live put chains from IBKR (%s)...[/dim]"
                      % ("in batches, a few minutes" if P.batched() else "about 10-15 seconds a name"))''')])
