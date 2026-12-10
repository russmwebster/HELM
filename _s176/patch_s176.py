"""s176 (Russ, 2026-12-10 07:11, "I agree. go."): Today lists HELM's trades that are in the Book's trades file and
not yet booked. Read-only; booking stays `helm fills --apply`. Usage: python3 patch_s176.py HELM_TREE PG_TREE
Each edit is anchored on text that must occur exactly once; nothing is written unless every edit applies."""
import sys, os

HELM, PG = sys.argv[1], sys.argv[2]

EDITS = [
 (os.path.join(HELM, "helm/bookfills.py"),
  "    e.downloaded = built_at(os.path.join(os.path.dirname(path), \"stamp.json\"))\n    return e, unassigned\n",
  "    e.downloaded = built_at(os.path.join(os.path.dirname(path), \"stamp.json\"))\n"
  "    e.rows = mine                           # s176: the Book's rows behind fills/keys, same order\n"
  "    return e, unassigned\n"),
 (os.path.join(HELM, "helm/bookfills.py"),
  "MONEY_MARKET = (\"SPAXX\",",
  "def unbooked(exp, known, start):\n"
  "    \"\"\"s176 (Russ, 2026-12-10): the trades the Book's journal gives to HELM, dated `start` or later, that the import\n"
  "    has not yet seen -- their key is in neither broker_fills nor broker_not_helm (`fillimport.known_keys`). Shown at\n"
  "    the top of Today so a trade Russ made is not missing from HELM's book unnoticed; booked only by `helm fills\n"
  "    --apply`. A row the import reports and does not book stays here, which is true: it is not in HELM's book.\n"
  "    `exp` is read_trades' first value.\"\"\"\n"
  "    rows = getattr(exp, \"rows\", None)\n"
  "    if rows is None or not (len(rows) == len(exp.fills) == len(exp.keys)):\n"
  "        raise ValueError(\"the trades file's rows and fills don't line up\")\n"
  "    out = []\n"
  "    for f, k, row in zip(exp.fills, exp.keys, rows):\n"
  "        if f.as_of < start or k in known:\n"
  "            continue\n"
  "        out.append({\"day\": f.as_of, \"symbol\": (row.get(\"symbol\") or \"\").strip().upper(),\n"
  "                    \"side\": (row.get(\"side\") or \"\").lower(),\n"
  "                    \"what\": (row.get(\"open_close\") or row.get(\"event\") or \"\").lower(),\n"
  "                    \"qty\": row.get(\"quantity\"), \"price\": row.get(\"price\") or \"\\u2014\",\n"
  "                    \"fill_id\": row.get(\"fill_id\")})\n"
  "    out.sort(key=lambda r: (r[\"day\"], r[\"symbol\"]))\n"
  "    return out\n\n\n"
  "MONEY_MARKET = (\"SPAXX\","),
 (os.path.join(HELM, "helm/todayview.py"),
  "        exp, unassigned = BK.read_trades(path)\n"
  "        return {\"rows\": BK.waiting(unassigned, BOOK_FROM), \"built\": exp.downloaded}\n",
  "        exp, unassigned = BK.read_trades(path)\n"
  "        out = {\"rows\": BK.waiting(unassigned, BOOK_FROM), \"built\": exp.downloaded}\n"
  "        try:                          # s176: HELM's trades in the Book's file that the import has not booked\n"
  "            import sqlite3\n"
  "            from helm import fillimport as FI\n"
  "            from helm.config import DB_PATH\n"
  "            c = sqlite3.connect(\"file:%s?mode=ro\" % DB_PATH, uri=True)\n"
  "            try:\n"
  "                out[\"unbooked\"] = BK.unbooked(exp, FI.known_keys(c), BOOK_FROM)\n"
  "            finally:\n"
  "                c.close()\n"
  "        except Exception as exc:      # noqa: BLE001 -- Today must still render\n"
  "            out[\"unbooked_error\"] = \"%s: %s\" % (type(exc).__name__, exc)\n"
  "        return out\n"),
 (os.path.join(PG, "templates/today.html"),
  "{% set ua = v.unassigned %}{# s173: trades the Book has not given to any desk -- HELM books none of them #}\n",
  "{% set ua = v.unassigned %}{# s173: trades the Book has not given to any desk -- HELM books none of them #}\n"
  "{% if ua and ua.unbooked %}{# s176: HELM's trades in the Book's file, not yet booked #}\n"
  "<h3>HELM's trades not booked <span class=\"meta\">{{ ua.unbooked|length }} · in the Book's file{% if ua.built %} ({{ ua.built[5:10] }} {{ ua.built[11:16] }}){% endif %} · cd ~/Projects/helm &amp;&amp; helm fills</span></h3>\n"
  "<div class=\"tw\"><table>\n"
  "  <tr><th>Date</th><th class=\"t\">Contract</th><th class=\"t\">Trade</th><th>Qty</th><th>Price</th></tr>\n"
  "  {% for r in ua.unbooked %}<tr><td>{{ r.day[5:] }}</td><td class=\"t\">{{ r.symbol }}</td><td class=\"t\">{{ r.side }} {{ r.what }}</td><td>{{ r.qty }}</td><td>{{ r.price }}</td></tr>{% endfor %}\n"
  "</table></div>\n"
  "{% elif ua and ua.unbooked_error %}<div class=\"dim\">HELM's trades in the Book's file not checked: {{ ua.unbooked_error }}</div>\n"
  "{% endif %}\n"),
]

texts = {}
for path, old, new in EDITS:
    t = texts.get(path) or open(path, encoding="utf-8").read()
    n = t.count(old)
    if n != 1:
        sys.exit("REFUSED: anchor found %d times in %s" % (n, path))
    texts[path] = t.replace(old, new)
for path, t in texts.items():
    open(path, "w", encoding="utf-8").write(t)
print("patched:", ", ".join(sorted(texts)))
