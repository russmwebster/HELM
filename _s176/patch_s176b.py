"""s176b: HELM books its trades from the Book's file by itself -- at every scheduled reading and in the evening.
Usage: python3 patch_s176b.py HELM_TREE PG_TREE   (copies _s176/autofills.py in as helm/autofills.py)"""
import sys, os, shutil
HELM, PG = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
TODAY_LINE = (
  "{% set au = ua.auto if ua else none %}{# s176b: the last automatic import from the Book's file #}\n"
  "{% if au %}<div class=\"dim\">Trades from the Book · checked {{ au.ran_at[5:10] }} {{ au.ran_at[11:16] }}"
  "{% if not au.ok %} · not run: {{ au.error }}{% endif %}"
  "{% set lb = au.last_booked %}{% if lb %} · last booked {{ lb.at[5:10] }} {{ lb.at[11:16] }}: "
  "{% for b in lb['items'] %}{{ b.day[5:] }} {{ b.symbol }} {{ b.qty }} @ {{ b.price }}{{ ', ' if not loop.last }}{% endfor %}"
  "{% elif au.ok %} · nothing new{% endif %}</div>{% endif %}\n")
EDITS = [
 (os.path.join(HELM, "helm/cli/check_cmd.py"),
  "    SNAPSHOT_INFO.clear()\n    _err = None\n    try:\n        cmd_snapshot(args)\n",
  "    SNAPSHOT_INFO.clear()\n    _err = None\n    _autofills_before_snapshot()\n    try:\n        cmd_snapshot(args)\n"),
 (os.path.join(HELM, "helm/cli/check_cmd.py"),
  "def _today_copy_after_snapshot():\n",
  "def _autofills_before_snapshot():\n"
  "    \"\"\"s176 (Russ, 2026-12-10): book HELM's trades from the Book of Books' file before the reading, so the\n"
  "    reading and the advice see the current book (helm.autofills). Never costs the snapshot. A retried slot runs it\n"
  "    again, which books nothing twice. HELM_AUTOFILLS_OFF=1 switches it off.\"\"\"\n"
  "    import os as _os\n"
  "    if _os.environ.get(\"HELM_AUTOFILLS_OFF\") == \"1\":\n"
  "        return\n"
  "    try:\n"
  "        from helm import autofills as _af\n"
  "        _af.run(\"%s reading\" % datetime.now().strftime(\"%H:%M\"))\n"
  "    except Exception as _e:     # noqa: BLE001\n"
  "        print(\"trades from the Book: FAILED: %s: %s\" % (type(_e).__name__, _e))\n\n\n"
  "def _today_copy_after_snapshot():\n"),
 (os.path.join(HELM, "helm/cli/fills_cmd.py"),
  "        elif a == \"--yes\":\n",
  "        elif a == \"--auto\":                        # s176: the evening job -- book from the Book's file, no question\n"
  "            from helm import autofills as AF\n"
  "            st = AF.run(\"evening\")\n"
  "            return 0 if st.get(\"ok\") else 1\n"
  "        elif a == \"--yes\":\n"),
 (os.path.join(HELM, "helm/todayview.py"),
  "        out = {\"rows\": BK.waiting(unassigned, BOOK_FROM), \"built\": exp.downloaded}\n",
  "        out = {\"rows\": BK.waiting(unassigned, BOOK_FROM), \"built\": exp.downloaded}\n"
  "        try:                          # s176b: the last automatic import\n"
  "            from helm import autofills as AF\n"
  "            out[\"auto\"] = AF.last()\n"
  "        except Exception:             # noqa: BLE001\n"
  "            out[\"auto\"] = None\n"),
 (os.path.join(PG, "templates/today.html"),
  "{% if ua and ua.unbooked %}{# s176: HELM's trades in the Book's file, not yet booked #}\n",
  TODAY_LINE + "{% if ua and ua.unbooked %}{# s176: HELM's trades in the Book's file, not yet booked #}\n"),
]
texts = {}
for path, old, new in EDITS:
    t = texts.get(path) or open(path, encoding="utf-8").read()
    n = t.count(old)
    if n != 1:
        sys.exit("REFUSED: anchor found %d times in %s" % (n, path))
    texts[path] = t.replace(old, new)
dst = os.path.join(HELM, "helm/autofills.py")
if os.path.exists(dst):
    sys.exit("REFUSED: %s exists" % dst)
for path, t in texts.items():
    open(path, "w", encoding="utf-8").write(t)
shutil.copy(os.path.join(HERE, "autofills.py"), dst)
print("patched:", ", ".join(sorted(texts) + [dst]))
