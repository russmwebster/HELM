"""s167 (Russ, 2026-11-27): the put and spread lists refuse to rank on stale prices -- on a closed day, after the close,
and in the first half hour after the open (the s149 lesson: spreads are wide then). --stale-ok runs anyway.
Usage: python3 patch_guard_s167.py ENGINE_DIR   (edits helm/cli/puts_cmd.py and helm/cli/spreads_cmd.py)"""
import os, sys
E = []
def edit(path, pairs):
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if s.count(old) != 1:
            E.append((path, s.count(old), old[:60])); continue
        s = s.replace(old, new)
    return s

pc = os.path.join(sys.argv[1], "helm", "cli", "puts_cmd.py")
sc = os.path.join(sys.argv[1], "helm", "cli", "spreads_cmd.py")
GUARD = '''

# s167 (Russ, 2026-11-27): a ranked list read on stale prices looks real and isn't (11-27 09:04: Wednesday's quotes,
# 23 names with no live quote, 38 failed on width). Refuse on a closed day, after the close, and in the first half
# hour after the open (s149: the spreads are wide then). The trading calendar decides; if it can't answer, run (as
# the scheduled agents do), and say so.
OPEN_SETTLE_MIN = 30


def _quote_refusal(now=None):
    """None when the chains carry live, settled quotes; otherwise the sentence saying why not."""
    from datetime import timedelta
    from helm import market_calendar as MC
    now = MC._as_et(now)
    st = MC.session_state(now)
    if st.get("degraded"):
        return None
    if not st["run"]:
        return ("The market isn't open (%s), so the chains would carry the last session's prices and the list would "
                "not be real." % st["reason"])
    try:
        import pandas as pd
        opened = MC._calendar().session_open(pd.Timestamp(now.date())).tz_convert(MC.ET)
    except Exception:                          # noqa: BLE001 -- the calendar answered above; run if it can't now
        return None
    settled = opened + timedelta(minutes=OPEN_SETTLE_MIN)
    if now < settled:
        return ("It's before %s -- the open is at %s and quotes are wide for the first half hour, so the list would "
                "not be real. Try after %s." % (settled.strftime("%H:%M"), opened.strftime("%H:%M"),
                                                 settled.strftime("%H:%M")))
    return None
'''
REFUSE = '''        q = _quote_refusal()
        if q and "--stale-ok" not in flags:              # s167
            console.print("[yellow]%s Nothing read or recorded; add --stale-ok to run anyway.[/yellow]" % q)
            return
'''
s_p = edit(pc, [
    ('''    helm puts --force         run inside a snapshot window anyway\n''',
     '''    helm puts --force         run inside a snapshot window anyway\n'''
     '''    helm puts --stale-ok      run on a closed day or in the first half hour anyway (prices not live)\n'''),
    ('''            return "%s-%s" % (a, b)
    return None
''', '''            return "%s-%s" % (a, b)
    return None
''' + GUARD),
    ('''        console.print("[dim]Reading the live put chains from IBKR (about 10-15 seconds a name)...[/dim]")''',
     REFUSE + '''        console.print("[dim]Reading the live put chains from IBKR (about 10-15 seconds a name)...[/dim]")'''),
])
s_s = edit(sc, [
    ('''    helm spreads --force      run inside a snapshot window anyway\n''',
     '''    helm spreads --force      run inside a snapshot window anyway\n'''
     '''    helm spreads --stale-ok   run on a closed day or in the first half hour anyway (prices not live)\n'''),
    ('''    from helm.cli.puts_cmd import _in_window\n''', '''    from helm.cli.puts_cmd import _in_window, _quote_refusal\n'''),
    ('''        console.print("[dim]Reading the live put chains from IBKR (about 15-20 seconds a name)...[/dim]")''',
     REFUSE + '''        console.print("[dim]Reading the live put chains from IBKR (about 15-20 seconds a name)...[/dim]")'''),
])
if E:
    print("REFUSED:", E); sys.exit(1)
open(pc, "w", encoding="utf-8").write(s_p); open(sc, "w", encoding="utf-8").write(s_s)
print("patched", pc, sc)
