#!/usr/bin/env python3
"""s173 (Russ, 2026-12-03 07:05 "go your lean"): the board's "Update book from Fidelity" button books from the Book of
Books' trades file, as `helm fills` now does; Today shows the trades the Book has not assigned to a desk.
One rule for which unassigned trades are listed: helm/bookfills.waiting (the import's own list now calls it).
Usage: patch_board_import.py HELM_DIR PG_DIR [--apply]     dry run by default; refuses a second run."""
import sys, os, shutil, py_compile, hashlib, tempfile
helm, pg = sys.argv[1], sys.argv[2]; apply = '--apply' in sys.argv
F = {'bk': os.path.join(helm, 'helm/bookfills.py'), 'cmd': os.path.join(helm, 'helm/cli/fills_cmd.py'),
     'tv': os.path.join(helm, 'helm/todayview.py'), 'eng': os.path.join(pg, 'helm_engine.py'),
     'es': os.path.join(pg, 'engine_store.py'), 'tpl': os.path.join(pg, 'templates/today.html')}
T = {k: open(p, encoding='utf-8').read() for k, p in F.items()}
if 'def waiting(' in T['bk']: sys.exit('REFUSED: already applied')
def sub(k, a, b):
    assert T[k].count(a) == 1, '%s: anchor count %d != 1: %r' % (k, T[k].count(a), a[:70])
    T[k] = T[k].replace(a, b)

# ---------------------------------------------------------------- engine: one rule for the unassigned list
T['bk'] += '''

MONEY_MARKET = ("SPAXX", "FDRXX", "FZFXX", "SPRXX", "FCASH", "CORE")


def waiting(unassigned, start):
    """s173: the trades the Book's journal has not given to any desk, dated `start` or later -- what `helm fills`
    lists and Today shows (one rule, two readers). A money-market dividend is the cash's interest, never a desk's
    trade, and is left out. `unassigned` is read_trades' second value."""
    out = []
    for _, row in unassigned:
        day = ((row.get("true_trade_date") or "").strip() or (row.get("trade_date") or ""))[:10]
        sym = (row.get("symbol") or "").strip().upper()
        if day < start or ((row.get("event") or "").upper() == "DIVIDEND" and sym.rstrip("*") in MONEY_MARKET):
            continue
        out.append({"day": day, "symbol": sym, "side": (row.get("side") or "").lower(),
                    "what": (row.get("open_close") or row.get("event") or "").lower(),
                    "qty": row.get("quantity"), "price": row.get("price") or "—"})
    return out
'''
sub('cmd', '''MONEY_MARKET = ("SPAXX", "FDRXX", "FZFXX", "SPRXX", "FCASH", "CORE")
''', '')
sub('cmd', '''    waiting = []
    for _, row in unassigned:
        day = ((row.get("true_trade_date") or "").strip() or (row.get("trade_date") or ""))[:10]
        sym = (row.get("symbol") or "").strip().upper()
        if day < start or ((row.get("event") or "").upper() == "DIVIDEND" and sym.rstrip("*") in MONEY_MARKET):
            continue
        waiting.append("%s  %s  %s %s x%s at %s" % (day, sym, (row.get("side") or "").lower(),
                                                    (row.get("open_close") or row.get("event") or "").lower(),
                                                    row.get("quantity"), row.get("price") or "—"))
''', '''    waiting = ["%s  %s  %s %s x%s at %s" % (w["day"], w["symbol"], w["side"], w["what"], w["qty"], w["price"])
               for w in BK.waiting(unassigned, start)]           # s173: one rule, shared with Today
''')
sub('tv', '''def _selftest():''', '''def unassigned_view():
    """s173 (Russ, 2026-11-27 decided; 2026-12-03 built): the trades the Book's journal has not given to any desk, from
    the day HELM began booking from the Book -- shown at the top of Today; HELM books none of them until the Book
    assigns them. Read fresh from the Book's file. Never raises: {"rows": [...], "built": ...} or {"error": ...}."""
    try:
        import os
        from helm import bookfills as BK
        from helm.cli.fills_cmd import _book_trades, BOOK_FROM
        path = _book_trades()
        if not os.path.exists(path):
            return {"error": "the Book's trades file isn't there"}
        exp, unassigned = BK.read_trades(path)
        return {"rows": BK.waiting(unassigned, BOOK_FROM), "built": exp.downloaded}
    except Exception as exc:          # noqa: BLE001 -- Today must still render
        return {"error": "%s: %s" % (type(exc).__name__, exc)}


def _selftest():''')

# ---------------------------------------------------------------- board
sub('eng', '''def _fills_newest():
    import os
    from helm.cli.fills_cmd import _pick          # the engine's own choice of file
    from helm.brokerfills import mask_name
    path, _ = _pick(None)
    if not path or not os.path.exists(path):
        return None, None, None
    return path, mask_name(os.path.basename(path)), int(os.path.getmtime(path))''',
'''def _fills_newest():
    """s173 (Russ, 2026-12-03): the Book of Books' trades file -- what `helm fills` books from (the engine's own path).
    Its time is checked between the preview and the write, as the download's was."""
    import os
    from helm.cli.fills_cmd import _book_trades
    path = _book_trades()
    if not os.path.exists(path):
        return None, None, None
    return path, "the Book's trades file", int(os.path.getmtime(path))''')
sub('eng', '''    """`helm fills --file <newest>` -- a dry run; writes nothing."""
    path, name, mtime = _fills_newest()
    if path is None:
        return {"ok": False, "output": "No Fidelity activity download in Downloads. In Fidelity: Activity & "
                                       "Orders, then download (CSV).", "changes": 0}
    r = _run_cli(["fills", "--file", path], timeout=120)''',
'''    """`helm fills` -- a dry run from the Book's trades file (s173); writes nothing."""
    path, name, mtime = _fills_newest()
    if path is None:
        return {"ok": False, "output": "The Book of Books' trades file isn't there (for-desks/trades.csv) -- "
                                       "nothing read.", "changes": 0}
    r = _run_cli(["fills"], timeout=120)''')
sub('eng', '''    """`helm fills --file <same file> --apply --yes`, only if the newest
    download is still the one the trader previewed."""
    path, name, mtime = _fills_newest()
    if path is None or name != expect_name or mtime != int(expect_mtime or -1):
        return {"ok": False, "stale": True,
                "output": "The newest download changed since the preview -- preview again before writing."}
    r = _run_cli(["fills", "--file", path, "--apply", "--yes"], timeout=300)''',
'''    """`helm fills --apply --yes` (s173: from the Book's trades file), only if the file is still the one
    the trader previewed."""
    path, name, mtime = _fills_newest()
    if path is None or name != expect_name or mtime != int(expect_mtime or -1):
        return {"ok": False, "stale": True,
                "output": "The Book's trades file was rebuilt since the preview -- preview again before writing."}
    r = _run_cli(["fills", "--apply", "--yes"], timeout=300)''')
sub('es', '''        v["pmcc_job"] = eng.pmcc_status()''', '''        v["pmcc_job"] = eng.pmcc_status()
        v["unassigned"] = todayview.unassigned_view()                               # s173: not yet assigned in the Book''')
sub('tpl', '''<h3>Book rules</h3>''', '''{% set ua = v.unassigned %}{# s173: trades the Book has not given to any desk -- HELM books none of them #}
{% if ua and ua.rows %}
<h3>Not yet assigned in the Book <span class="meta">{{ ua.rows|length }} · not in HELM until assigned</span></h3>
<div class="tw"><table>
  <tr><th>Date</th><th class="t">Contract</th><th class="t">Trade</th><th>Qty</th><th>Price</th></tr>
  {% for r in ua.rows %}<tr><td>{{ r.day[5:] }}</td><td class="t">{{ r.symbol }}</td><td class="t">{{ r.side }} {{ r.what }}</td><td>{{ r.qty }}</td><td>{{ r.price }}</td></tr>{% endfor %}
</table></div>
{% elif ua and ua.error %}<div class="dim">Book's trades file not readable: {{ ua.error }}</div>
{% endif %}

<h3>Book rules</h3>''')
sub('tpl', "show('Reading the download…');", "show('Reading the Book’s trades file…');")
sub('tpl', "'\\n\\nHELM matches the download.'", "'\\n\\nNothing new to book.'")

S = tempfile.mkdtemp(prefix='s173c-chk')
for k, p in F.items():
    print('%-34s %s' % (os.path.relpath(p, os.path.dirname(helm)), hashlib.sha256(T[k].encode()).hexdigest()[:16]))
    if p.endswith('.py'):
        t = os.path.join(S, k + '.py'); open(t, 'w', encoding='utf-8').write(T[k]); py_compile.compile(t, doraise=True, cfile=t + 'c')
if not apply: print('DRY RUN - nothing written'); sys.exit(0)
for k, p in F.items():
    b = p + '.bak-20261203-s173b'; assert not os.path.exists(b), b; shutil.copy2(p, b)
for k, p in F.items():
    open(p, 'w', encoding='utf-8').write(T[k]); assert open(p, encoding='utf-8').read() == T[k]
print('APPLIED')
