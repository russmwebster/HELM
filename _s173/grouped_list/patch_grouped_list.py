#!/usr/bin/env python3
"""s173 (Russ, 2026-11-30 decided, 2026-12-01 "go your lean" on the calm/middle/wild rates, 2026-12-03 "go"):
  * the account's ordinary-loss test on a sold put uses the name's calm / middle / wild rate (accountlimits);
  * every put run records each name's price condition and distance from its 200-day (puttool);
  * the put list is shown grouped by the Book's sorting -- best three that fit in each group, a same-bet line --
    in Terminal (puts_cmd) and on Today (todayview + today.html); a Reference entry for the new column.
New module helm/pricecond.py (from pricecond_new.py beside this script).
Usage: patch_grouped_list.py HELM_DIR PG_DIR [--apply]     dry run by default; refuses a second run."""
import sys, os, shutil, py_compile, hashlib, tempfile
helm, pg = sys.argv[1], sys.argv[2]; apply = '--apply' in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))
NEW = os.path.join(helm, 'helm/pricecond.py')
F = {'al': os.path.join(helm, 'helm/accountlimits.py'), 'pt': os.path.join(helm, 'helm/puttool.py'),
     'pc': os.path.join(helm, 'helm/cli/puts_cmd.py'), 'tv': os.path.join(helm, 'helm/todayview.py'),
     'tpl': os.path.join(pg, 'templates/today.html'), 'ref': os.path.join(pg, 'templates/reference.html')}
if os.path.exists(NEW): sys.exit('REFUSED: helm/pricecond.py already exists')
T = {k: open(p, encoding='utf-8').read() for k, p in F.items()}
T['new'] = open(os.path.join(HERE, 'pricecond_new.py'), encoding='utf-8').read()
def sub(k, a, b):
    assert T[k].count(a) == 1, '%s: anchor count %d != 1: %r' % (k, T[k].count(a), a[:80])
    T[k] = T[k].replace(a, b)

# ================================================================ accountlimits: the rate by group
sub('al', 'RULE_VERSION = "account-v2 (s169c, Russ 2026-11-30: a sold put\'s crash count is per name)"',
    'RULE_VERSION = "account-v3 (s173, Russ 2026-11-30/12-01: a sold put\'s ordinary rate is by calm / middle / wild)"')
sub('al', '''def crash_figure(ticker, p=None):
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
''', '''def _figrows(p=None):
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
''')
sub('al', '''               "put_ordinary_rate": float(rates["sold_put_ordinary_per_dollar_of_cash"]),''',
    '''               "put_ordinary_rate": float(rates["sold_put_ordinary_per_dollar_of_cash"]),
               "put_ordinary_by_group": {str(k).strip().lower(): float(v) for k, v in      # s173
                                         (rates.get("sold_put_ordinary_by_group") or {}).items()},''')
sub('al', '''def cash_cap(A, strategy, share=None):''', '''def cash_cap(A, strategy, share=None, rate=None):''')
sub('al', '''    as a share of its cash (s169c, put_crash_share); without it the account's flat share is used."""''',
    '''    as a share of its cash (s169c, put_crash_share); without it the account's flat share is used. `rate` is the put's
    ordinary-loss rate (s173, put_ordinary_rate); without it the account's single rate is used."""''')
sub('al', '''        opts = [("the one-trade ordinary limit", A["one_trade_ordinary"] / A["put_ordinary_rate"]),''',
    '''        opts = [("the one-trade ordinary limit", A["one_trade_ordinary"] / (rate or A["put_ordinary_rate"])),''')
sub('al', '''    share, how = (None, None)
    if strategy == "CSP" and ticker and strike and spot:
        share, how = put_crash_share(A, ticker, strike, spot)      # s169c: per name, and per strike
    lab, amt = cash_cap(A, strategy, share)''', '''    share, how, rate, grp = (None, None, None, None)
    if strategy == "CSP" and ticker and strike and spot:
        share, how = put_crash_share(A, ticker, strike, spot)      # s169c: per name, and per strike
    if strategy == "CSP" and ticker:
        rate, grp = put_ordinary_rate(A, ticker)                   # s173: calm / middle / wild
    lab, amt = cash_cap(A, strategy, share, rate)''')
sub('al', '''    if how and "crash" in lab:
        warn = " · " + how + warn            # say which figure decided it, only where the crash test bound''',
    '''    if how and "crash" in lab:
        warn = " · " + how + warn            # say which figure decided it, only where the crash test bound
    if grp and "ordinary" in lab:
        warn = " · %s name: ordinary rate %.1f%% of the cash" % (grp, rate * 100) + warn      # s173''')

# ================================================================ puttool: record the condition
sub('pt', '''    size_note     TEXT,
    PRIMARY KEY (run_id, ticker)
);
CREATE TABLE IF NOT EXISTS put_index (''', '''    size_note     TEXT,
    price_condition TEXT,                     -- s173: the Book's sorting at the run (helm/pricecond)
    pct_vs_200    REAL,                       -- s173: the close against its 200-day average, %
    PRIMARY KEY (run_id, ticker)
);
CREATE TABLE IF NOT EXISTS put_index (''')
sub('pt', '''def ensure_tables(conn):
    conn.executescript(TABLES_SQL)
''', '''def ensure_tables(conn):
    conn.executescript(TABLES_SQL)
    have = {r[1] for r in conn.execute("PRAGMA table_info(put_candidates)")}       # s173: tables made before
    for col, typ in (("price_condition", "TEXT"), ("pct_vs_200", "REAL")):
        if col not in have:
            conn.execute("ALTER TABLE put_candidates ADD COLUMN %s %s" % (col, typ))
''')
sub('pt', '''    for i, r in enumerate(ranked, 1):
        r["rank"] = i
''', '''    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    cond_problem = None
    try:                                        # s173: the Book's price condition on every line -- display only
        from helm import pricecond as PC
        cond, cond_problem = PC.conditions([r["ticker"] for r in ranked])
    except Exception as e:                      # noqa: BLE001 -- never costs the list
        cond, cond_problem = {}, "the price condition was not read (%s)" % str(e)[:80]
    for r in ranked:
        r["price_condition"], r["pct_vs_200"] = cond.get(r["ticker"], ("table not read", None))
''')
sub('pt', '''            "candidates": ranked, "stopped": stopped, "index": index}''',
    '''            "candidates": ranked, "stopped": stopped, "index": index, "cond_problem": cond_problem}''')
sub('pt', '''INDEX_COLS = ("ticker", "bar_met", "note") + CAND_COLS[1:]      # s163: put_index's columns''',
    '''INDEX_COLS = ("ticker", "bar_met", "note") + CAND_COLS[1:]      # s163: put_index's columns
COND_COLS = ("price_condition", "pct_vs_200")                    # s173: put_candidates only''')
sub('pt', '''        conn.execute("INSERT INTO put_candidates (run_id, %s) VALUES (?, %s)" % (
            ", ".join(CAND_COLS), ", ".join("?" * len(CAND_COLS))),
            (run["id"],) + tuple(c.get(k) for k in CAND_COLS))''',
    '''        conn.execute("INSERT INTO put_candidates (run_id, %s) VALUES (?, %s)" % (
            ", ".join(CAND_COLS + COND_COLS), ", ".join("?" * len(CAND_COLS + COND_COLS))),
            (run["id"],) + tuple(c.get(k) for k in CAND_COLS + COND_COLS))''')
sub('pt', '''    run["candidates"] = [dict(zip(CAND_COLS, tuple(x))) for x in conn.execute(
        "SELECT %s FROM put_candidates WHERE run_id=? ORDER BY rank" % ", ".join(CAND_COLS), (run["id"],))]''',
    '''    have = {x[1] for x in conn.execute("PRAGMA table_info(put_candidates)")}        # s173: read-only readers
    cols = CAND_COLS + tuple(k for k in COND_COLS if k in have)                       # of an unmigrated table
    run["candidates"] = [dict(zip(cols, tuple(x))) for x in conn.execute(
        "SELECT %s FROM put_candidates WHERE run_id=? ORDER BY rank" % ", ".join(cols), (run["id"],))]''')

# ================================================================ Terminal: the grouped list
sub('pc', '''                     ("Secures", "right"), ("50% buy-back", "right"), ("IVR", "right"),
                     ("Earnings", "left"), ("Size", "left")):''', '''                     ("Secures", "right"), ("50% buy-back", "right"), ("IVR", "right"),
                     ("vs 200d", "right"), ("Earnings", "left"), ("Size", "left")):''')
sub('pc', '''                      "%.0f" % c["iv_rank"] if c["iv_rank"] is not None else "",
                      earnings_short(c["earnings"]), decision_text(c).replace("would be declined", "declined"))''',
    '''                      "%.0f" % c["iv_rank"] if c["iv_rank"] is not None else "",
                      "%+.0f%%" % c["pct_vs_200"] if c.get("pct_vs_200") is not None else "",
                      earnings_short(c["earnings"]), decision_text(c).replace("would be declined", "declined"))''')
sub('pc', '''    if not cands:
        console.print("\\n  No put passes every rule today.")
    else:''', '''    G = None
    if not show_all and cands:                   # s173: grouped by the Book's price condition (display only)
        try:
            from helm.pricecond import grouped
            G = grouped(run["candidates"])
        except Exception as e:                   # noqa: BLE001
            console.print("[dim]Price condition not read (%s) -- the list is shown ungrouped[/dim]" % str(e)[:60])
    if G and G["state"] == "ungrouped":
        console.print("[yellow]%s.[/yellow]" % G["warning"].capitalize())
    if not cands:
        console.print("\\n  No put passes every rule today.")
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
    else:''')
sub('pc', '''        r["note"] = note
        if "--no-record" not in flags:''', '''        if r.get("cond_problem"):                # s173: why the list could not be grouped
            note = ((note + "; ") if note else "") + "price table: " + r["cond_problem"]
        r["note"] = note
        if "--no-record" not in flags:''')

# ================================================================ Today: the grouped list
sub('tv', '''                "held": held.get((c["ticker"], c["expiry"], c["strike"]), held_err or ""),
                "market": mkt.get((c["ticker"], c["expiry"], c["strike"]))}
    cands = run["candidates"]''', '''                "held": held.get((c["ticker"], c["expiry"], c["strike"]), held_err or ""),
                "market": mkt.get((c["ticker"], c["expiry"], c["strike"])),
                "vs200": c.get("pct_vs_200")}                                       # s173
    cands = run["candidates"]
    try:                                         # s173: grouped by the Book's price condition (display only)
        from helm import pricecond as PC
        G = PC.grouped(cands)
        if G and G["state"] == "grouped":
            G = dict(G, groups=[dict(g, rows=[row(c) for c in g["rows"]]) for g in G["groups"]])
    except Exception as e:                       # noqa: BLE001 -- never costs the list
        G = {"state": "ungrouped", "warning": "the price condition could not be shown (%s)" % str(e)[:60]}''')
sub('tv', '''            "index": (dict(row(ibest), iv_rank=ibest.get("iv_rank"), bar=P.IVR_MIN) if ibest else None)}''',
    '''            "index": (dict(row(ibest), iv_rank=ibest.get("iv_rank"), bar=P.IVR_MIN) if ibest else None),
            "cond": G}''')

sub('tpl', '''{% macro putrow(c) %}<tr><td>{{ c.rank }}</td><td class="tk">{{ c.ticker }}{{ tv(c.ticker) }}</td><td class="t">{{ c.held or '—' }}</td><td class="t">{{ c.grade }}</td><td class="t">{{ c.put }}</td>''',
    '''{% macro putrow(c, cond=False) %}<tr><td>{{ c.rank }}</td><td class="tk">{{ c.ticker }}{{ tv(c.ticker) }}</td><td class="t">{{ c.held or '—' }}</td><td class="t">{{ c.grade }}</td><td class="t">{{ c.put }}</td>{% if cond %}<td>{{ ('%+.0f%%'|format(c.vs200)) if c.vs200 is not none else '—' }}</td>{% endif %}''')
sub('tpl', '''<div class="tw"><table>
  <tr><th>#</th><th>Name</th><th class="t">Held</th><th class="t">Grade</th><th class="t">Put</th><th>Days</th>''',
    '''{% set G = pu.cond if (pu.cond and pu.cond.state == 'grouped') else None %}{% set nc = 16 if G else 15 %}{# s173 #}
{% if pu.cond and pu.cond.state == 'ungrouped' %}<div class="amber">{{ pu.cond.warning }}</div>{% endif %}
{% if G %}<div class="dim">Price condition <a class="q" href="/reference#price-condition" title="How this is worked out">?</a> {% for g in G.counts %}{{ g[1] }} {{ g[0] }}{{ ', ' if not loop.last }}{% endfor %}{% if G.same_bet %} · Same bet: {{ G.same_bet }}{% endif %}</div>{% endif %}
<div class="tw"><table>
  <tr><th>#</th><th>Name</th><th class="t">Held</th><th class="t">Grade</th><th class="t">Put</th>{% if G %}<th>vs 200-day</th>{% endif %}<th>Days</th>''')
sub('tpl', '''  {% for c in pu.top %}{{ putrow(c) }}{% endfor %}
  {% if pu.fit %}<tr class="sub"><td colspan="15">Best that fit</td></tr>{% for c in pu.fit %}{{ putrow(c) }}{% endfor %}{% endif %}{% if not pu.top %}<tr class="sub"><td colspan="15">no put passed every rule on the last run</td></tr>{% endif %}{% if pu.index %}<tr class="sub"><td colspan="15">''',
    '''  {% if G %}{% for g in G.groups %}<tr class="sub"><td colspan="{{ nc }}">{{ g.name[:1]|upper }}{{ g.name[1:] }} · {{ g.n }} on the list · {{ g.n_fit }} fit</td></tr>{% for c in g.rows %}{{ putrow(c, True) }}{% endfor %}{% if not g.rows %}<tr><td colspan="{{ nc }}" class="dim">none fit the limits</td></tr>{% endif %}{% endfor %}{% else %}
  {% for c in pu.top %}{{ putrow(c) }}{% endfor %}
  {% if pu.fit %}<tr class="sub"><td colspan="15">Best that fit</td></tr>{% for c in pu.fit %}{{ putrow(c) }}{% endfor %}{% endif %}{% if not pu.top %}<tr class="sub"><td colspan="15">no put passed every rule on the last run</td></tr>{% endif %}{% endif %}{% if pu.index %}<tr class="sub"><td colspan="{{ nc }}">''')
sub('tpl', '''{% endif %}</td></tr>{{ putrow(pu.index) }}{% endif %}''', '''{% endif %}</td></tr>{{ putrow(pu.index, G) }}{% endif %}''')

sub('ref', '''<dt id="fits">Limits: fits ×N, sector / name over, sleeve full</dt>''',
    '''<dt id="price-condition">Price condition, vs 200-day, same bet</dt><dd>The Book of Books' sorting of each name's price, read from its price table at the run: steady = the close at or above both its 50- and 200-day averages and moving no more than 35% a year over 20 days; fallen = below its 200-day; mixed = the rest; too new = under 200 trading days of prices. vs 200-day = the close against its 200-day average. Each group shows its best three that fit the limits. Shown, never a gate: no name is taken off or re-ranked for its group. A table more than one trading day behind the last close is not used, and the list is shown ungrouped. Same bet: the largest group of names that move together among the top 12 (HELM's own grouping until the Book publishes one).</dd>
<dt id="fits">Limits: fits ×N, sector / name over, sleeve full</dt>''')

S = tempfile.mkdtemp(prefix='s173d-chk')
outs = dict(F, new=NEW)
for k, p in outs.items():
    print('%-38s %s' % (os.path.relpath(p, os.path.dirname(helm)), hashlib.sha256(T[k].encode()).hexdigest()[:16]))
    if p.endswith('.py'):
        t = os.path.join(S, k + '.py'); open(t, 'w', encoding='utf-8').write(T[k]); py_compile.compile(t, doraise=True, cfile=t + 'c')
if not apply: print('DRY RUN - nothing written'); sys.exit(0)
for k, p in F.items():
    b = p + '.bak-20261203-s173c'; assert not os.path.exists(b), b; shutil.copy2(p, b)
for k, p in outs.items():
    open(p, 'w', encoding='utf-8').write(T[k]); assert open(p, encoding='utf-8').read() == T[k]
print('APPLIED')
