"""s178b: install volatility from the Book's table. Usage: python3 _s178b/patch_s178b.py ROOT [--apply].
Adds helm/bookiv.py; hooks helm/cli/check_cmd.py (before each reading), helm.py (before list commands),
helm/cli/ivr_cmd.py (9:35 run = report dates only once active) and helm/cli/audit_cmd.py (market-context check).
Refuses a second run. Backups .bak-20261218-s178b."""
import hashlib, py_compile, shutil, sys, tempfile
from pathlib import Path

root = Path(sys.argv[1]); apply = "--apply" in sys.argv
here = Path(__file__).parent
E = []   # (relative path, [(anchor, replacement)])

E.append(("helm/cli/check_cmd.py", [
("    _autofills_before_snapshot()\n    try:\n        cmd_snapshot(args)\n",
 "    _autofills_before_snapshot()\n    _bookiv_before_snapshot()\n    try:\n        cmd_snapshot(args)\n"),
("def _today_copy_after_snapshot():\n",
 '''def _bookiv_before_snapshot():
    """s178b (Russ, 2026-12-17/18): copy the Book of Books' morning volatility table into HELM's daily record before
    the reading, so the reading, the advice and every list see the Book's figures (helm.bookiv). Before its first
    day it does nothing. Never costs the snapshot."""
    try:
        from helm import bookiv as _bi
        if _bi.active():
            print(_bi.line(_bi.sync(why="%s reading" % datetime.now().strftime("%H:%M"))))
    except Exception as _e:     # noqa: BLE001
        print("volatility from the Book: FAILED: %s: %s" % (type(_e).__name__, _e))


def _today_copy_after_snapshot():
'''),
]))

E.append(("helm.py", [
("    sys.argv = [f'helm {cmd}'] + sys.argv[2:]\n",
 """    if cmd in BOOKIV_CMDS:
        # s178b: the Book's morning volatility table into HELM's record before any list or pricing run. Quiet on a
        # pipe (the board reads these commands' output); one dim line at a terminal only when something is off.
        try:
            from helm import bookiv as _bi
            if _bi.active():
                _s = _bi.sync(why=cmd)
                if (_s.get('error') or _s.get('missing')) and sys.stderr.isatty():
                    sys.stderr.write('\\033[2m%s\\033[0m\\n' % _bi.line(_s))
        except Exception:
            pass

    sys.argv = [f'helm {cmd}'] + sys.argv[2:]
"""),
("def main():\n",
 "BOOKIV_CMDS = {'puts', 'spreads', 'calls', 'pmcc', 'roll', 'open', 'recovery'}   # s178b\n\n\ndef main():\n"),
]))

E.append(("helm/cli/ivr_cmd.py", [
("    # W175: record the tape for the PREVIOUS session day, from official\n",
 """    # s178b (Russ, 2026-12-17; the Book agreeing 12-18): from helm.bookiv's first day the scheduled run keeps the
    # report dates above and stops here -- no broker volatility reading, no market-context row. The ledger row stays,
    # same agent name: the Book's 9:42 run starts when it sees this row. `helm ivr refresh TICKER ...` or --own still
    # takes HELM's own reading by hand.
    try:
        from helm import bookiv as _bi
        _book = _bi.active() and not [a for a in args if not a.startswith('--')] and '--own' not in args
    except Exception:
        _book = False
    args = [a for a in args if a != '--own']
    if _book:
        _record_ivr_run(_ivr_started, 0, 0, 0,
                        "report dates only -- volatility from the Book's 9:42 table (s178b)")
        print("ivr refresh: report dates only -- volatility comes from the Book's 9:42 table")
        return

    # W175: record the tape for the PREVIOUS session day, from official
"""),
]))

E.append(("helm/cli/audit_cmd.py", [
("        prev = self._prev_session_day()\n        if not prev:\n            self.add(WARN, \"market context\",\n",
 """        prev = self._prev_session_day()
        try:                                   # s178b (Russ, 2026-12-17): the row is no longer written
            from helm import bookiv as _bi
            if prev and prev >= _bi.book_from():
                self.add(PASS, "market context", "not recorded from %s -- stopped (Russ, 2026-12-17)"
                         % _bi.book_from())
                return
        except Exception:
            pass
        if not prev:
            self.add(WARN, "market context",
"""),
('         "Refreshes IV rank across the watchlist", "agent_runs"),\n',
 '         "Refreshes report dates (volatility from the Book\'s table from 2026-12-21)", "agent_runs"),\n'),
]))

new = {}
for rel, edits in E:
    src = (root / rel).read_text()
    if "bookiv" in src:
        sys.exit("%s already patched -- refusing" % rel)
    for a, b in edits:
        n = src.count(a)
        if n != 1:
            sys.exit("%s: anchor found %d times: %r" % (rel, n, a[:60]))
        src = src.replace(a, b)
    d = Path(tempfile.mkdtemp()); p = d / Path(rel).name; p.write_text(src)
    py_compile.compile(str(p), doraise=True)
    new[rel] = src
if (root / "helm/bookiv.py").exists():
    sys.exit("helm/bookiv.py exists -- refusing")
print("checked: %s + helm/bookiv.py" % ", ".join(new))
if not apply:
    print("dry run -- add --apply"); sys.exit(0)
for rel, src in new.items():
    shutil.copy2(root / rel, str(root / rel) + ".bak-20261218-s178b")
    (root / rel).write_text(src)
shutil.copy2(here / "bookiv.py", root / "helm/bookiv.py")
for rel in list(new) + ["helm/bookiv.py"]:
    print("%s %s" % (hashlib.sha256((root / rel).read_bytes()).hexdigest(), rel))
