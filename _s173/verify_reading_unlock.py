#!/usr/bin/env python3
"""s173 harness.  verify_reading_unlock.py HELM_DIR HELM_PG_DIR   -- run with python3 -B. Exit 0 = all pass.
Says which code it loaded. Touches no database and no IBKR; HELM_ADVICE_DIR points at a temp folder."""
import sys, os, json, tempfile, importlib
from datetime import datetime
helm, pg = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.environ['HELM_ROOT'] = helm
D = tempfile.mkdtemp(prefix='s173adv'); os.environ['HELM_ADVICE_DIR'] = D
sys.path.insert(0, helm); sys.path.insert(0, pg)
from helm.cli import puts_cmd as P, recovery_cmd as R
import helm_engine as E
print('loaded:', P.__file__, '|', R.__file__, '|', E.__file__)
SF = os.path.join(D, 'advice-status.json')
def status(day='2026-12-01', slot='15:15', st='ok', ok=True, source='helm snapshot', fin=True, hhmmss='15:15:25', att=3, jr=3):
    return {"schema_version": 1, "run_at": "%sT%s-05:00" % (day, hhmmss), "source": source, "slot": slot,
            "snapshot": {"started": "%sT%s.0" % (day, hhmmss), "finished": ("%sT%s.7" % (day, hhmmss)) if fin else None,
                         "attempted": att, "journaled": jr}, "status": st, "ok": ok, "reason": None}
def put(doc):
    if doc is None:
        if os.path.exists(SF): os.remove(SF)
    elif isinstance(doc, str): open(SF, 'w').write(doc)
    else: json.dump(doc, open(SF, 'w'))
def at(h, m, day=(2026, 12, 1)): return datetime(day[0], day[1], day[2], h, m, 30)
fails = []
def check(name, got, want):
    okk = got == want
    print(('PASS ' if okk else 'FAIL ') + name + ('' if okk else '   got %r want %r' % (got, want)))
    if not okk: fails.append(name)
W = '15:15-15:50'
cases = [  # name, status doc, now, expected
 ('outside any window, no file', None, at(14, 0), None),
 ('15:14 just before the window', status(), at(15, 14), None),
 ('15:50 the window has ended', None, at(15, 50), None),
 ('in window, no status file -> clock rule', None, at(15, 20), W),
 ('in window, 15:49, no file', None, at(15, 49), W),
 ('in window, reading in and ok -> unlocked', status(), at(15, 20), None),
 ('partial read (2 of 3) still ok -> unlocked', status(jr=2), at(15, 20), None),
 ("yesterday's ok file for the same slot -> locked", status(day='2026-11-30'), at(15, 20), W),
 ("today's 12:30 file while in the 15:15 window (reading still running) -> locked", status(slot='12:30', hhmmss='12:30:20'), at(15, 16), W),
 ('reading failed, waiting to retry -> locked', status(st='failed', ok=False), at(15, 20), W),
 ('reading skipped -> locked', status(st='skipped', ok=False), at(15, 20), W),
 ('ok true but status word not ok -> locked', status(st='failed', ok=True), at(15, 20), W),
 ('written by a hand-run "helm advise --json", not the snapshot -> locked', status(source='helm advise --json'), at(15, 20), W),
 ('no finished time -> locked', status(fin=False), at(15, 20), W),
 ('file is not JSON -> locked', '{half a fi', at(15, 20), W),
 ('file is a JSON list -> locked', '[1,2]', at(15, 20), W),
 ('slot is null -> locked', status(slot=None), at(15, 20), W),
 ('10:00 window, its reading in -> unlocked', status(slot='10:00', hhmmss='10:00:21'), at(10, 5), None),
 ('10:00 window, no file -> locked', None, at(10, 5), '10:00-10:35'),
 ('12:30 window, its reading in -> unlocked', status(slot='12:30', hhmmss='12:30:19'), at(12, 40), None),
 ("12:30 window with the morning's file -> locked", status(slot='10:00', hhmmss='10:00:21'), at(12, 31), '12:30-13:05'),
 ('a retry that finished ok at 15:31, labelled 15:15 -> unlocked', status(hhmmss='15:31:02'), at(15, 32), None),
]
for name, doc, now, want in cases:
    put(doc)
    check(name, P._in_window(now), want)
    check('   same through helm recovery', R._in_window(now), want)
    check('   the clock rule itself is unchanged', P._clock_window(now), {None: None}.get(None) if not any(a <= now.strftime('%H:%M') < b for a, b in P.WINDOWS) else next('%s-%s' % (a, b) for a, b in P.WINDOWS if a <= now.strftime('%H:%M') < b))
# the callers' own path: _in_window() with no argument, the clock patched
class _Fixed(datetime):
    _n = at(15, 20)
    @classmethod
    def now(cls, tz=None): return cls._n
P.datetime = _Fixed
put(None)
r = E._chain_refusal('put list')
check('board, locked: refused', bool(r and r.get('refused') and r.get('ok') is False), True)
check('board, locked: the line', (r or {}).get('output'), '15:15 reading not finished · unlocks when it is in, or at 15:50')
put(status())
r = E._chain_refusal('put list')
check('board, reading in: not refused', r, None)
r2 = E._chain_refusal('covered-call check')
check('board: a second chain run is still refused while the first holds the lock', bool(r2 and 'still running' in r2.get('output', '')), True)
E._chain_release()
_Fixed._n = at(16, 30); put(None)
r = E._chain_refusal('put list'); check('board, outside a window: not refused', r, None); E._chain_release()
print('\n%d checks, %d failed' % (3 * len(cases) + 5, len(fails)))
sys.exit(1 if fails else 0)
