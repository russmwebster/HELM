#!/usr/bin/env python3
"""s173 (Russ, 2026-12-01 "go on dashboard"): the chain tools unlock inside a snapshot window as soon as
that slot's scheduled reading has finished cleanly (advice-status.json), instead of on the clock alone.
Any doubt -> the clock rule, as before.
Usage: patch_reading_unlock.py HELM_DIR HELM_PG_DIR [--apply]      (dry run by default; refuses a second run)"""
import sys, os, shutil, py_compile, hashlib
helm, pg = sys.argv[1], sys.argv[2]; apply = '--apply' in sys.argv
F = {'puts': os.path.join(helm, 'helm/cli/puts_cmd.py'), 'rec': os.path.join(helm, 'helm/cli/recovery_cmd.py'),
     'eng': os.path.join(pg, 'helm_engine.py')}
T = {k: open(p, encoding='utf-8').read() for k, p in F.items()}
SENT = 's173: unlock when the reading is in'
if any(SENT in t for t in T.values()): sys.exit('REFUSED: already applied')
def sub(k, old, new):
    assert T[k].count(old) == 1, '%s: anchor count %d != 1: %r' % (k, T[k].count(old), old[:60])
    T[k] = T[k].replace(old, new)

sub('puts', '''def _in_window(now=None):
    hm = (now or datetime.now()).strftime("%H:%M")
    for a, b in WINDOWS:
        if a <= hm < b:
            return "%s-%s" % (a, b)
    return None
''', '''def _clock_window(now=None):
    hm = (now or datetime.now()).strftime("%H:%M")
    for a, b in WINDOWS:
        if a <= hm < b:
            return "%s-%s" % (a, b)
    return None


def _reading_done(slot, now=None):
    """s173: unlock when the reading is in (Russ, 2026-12-01). True only when advice-status.json says TODAY's
    scheduled snapshot for this slot finished ok. Anything else -- no file, another day, another slot, failed or
    skipped, written by something other than the snapshot, unreadable -- is False, and the clock rule stands.
    Reads the file only; the snapshot, its retry timing and the file's layout are untouched."""
    try:
        import json
        from helm import advice as A
        st = json.loads((A.out_dir() / A.STATUS_FILE).read_text(encoding="utf-8"))
        today = (now or datetime.now()).strftime("%Y-%m-%d")
        return bool(st.get("ok") is True and st.get("status") == "ok"
                    and st.get("slot") == slot
                    and str(st.get("source") or "").startswith("helm snapshot")
                    and (st.get("snapshot") or {}).get("finished")
                    and str(st.get("run_at") or "")[:10] == today)
    except Exception:                          # noqa: BLE001 -- any doubt keeps the clock rule
        return False


def _in_window(now=None):
    """The snapshot window we are in, or None. From s173 a window ends early once its reading is in."""
    w = _clock_window(now)
    if w and _reading_done(w.split("-")[0], now):
        return None
    return w
''')

sub('rec', '''WINDOWS = (("10:00", "10:35"), ("12:30", "13:05"), ("15:15", "15:50"))   # as helm puts


def _in_window(now=None):
    hm = (now or datetime.now()).strftime("%H:%M")
    for a, b in WINDOWS:
        if a <= hm < b:
            return "%s-%s" % (a, b)
    return None
''', '''def _in_window(now=None):
    """s173: unlock when the reading is in -- one rule, helm puts' own (this was a second copy of its windows)."""
    from helm.cli.puts_cmd import _in_window as _shared
    return _shared(now)
''')

sub('eng', '''                "output": "It's inside the %s snapshot window -- a run would compete with "
                          "the snapshot for IBKR. Try after it." % w}''',
'''                "output": "%s reading not finished · unlocks when it is in, or at %s"   # s173: unlock when the reading is in
                          % tuple(w.split("-"))}''')

import tempfile
for k, p in F.items():
    tmp = os.path.join(tempfile.mkdtemp(prefix='s173c'), os.path.basename(p))     # compile check in /tmp, never in the live folder
    open(tmp, 'w', encoding='utf-8').write(T[k])
    py_compile.compile(tmp, doraise=True, cfile=tmp + 'c')
    print('%-28s %s' % (os.path.relpath(p, os.path.dirname(helm)), hashlib.sha256(T[k].encode()).hexdigest()[:16]))
if not apply: print('DRY RUN - nothing written'); sys.exit(0)
for k, p in F.items():
    b = p + '.bak-20261201-s173'; assert not os.path.exists(b), b; shutil.copy2(p, b)
    open(p, 'w', encoding='utf-8').write(T[k]); assert open(p, encoding='utf-8').read() == T[k]
print('APPLIED')
