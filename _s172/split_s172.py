#!/usr/bin/env python3
"""s172 (2026-11-30): split the lessons out of the standing rules; bring the in-force older
decisions back from the history file; leave the diagonal lines archived (Russ, 18:50).
Records only.  Usage: split_s172.py RECORDS_DIR [--apply]   (dry run by default)
Refuses a second run (HELM-lessons.md must not exist)."""
import sys, os, re, shutil, collections, hashlib
d = sys.argv[1]; apply = '--apply' in sys.argv
P = lambda n: os.path.join(d, n)
R, H, HO, L = 'HELM-standing-rules.md', 'HELM-standing-rules-history.md', 'HELM-handover.md', 'HELM-lessons.md'
BAK = 'HELM-standing-rules.md.bak-20261130-s171b'
rd = lambda n: open(P(n), encoding='utf-8').read()
if os.path.exists(P(L)): sys.exit('REFUSED: HELM-lessons.md already exists (already applied?)')
rules, hist, hand, bak = rd(R), rd(H), rd(HO), rd(BAK)

def one(text, s):
    assert text.count(s) == 1, 'anchor count %d != 1: %r' % (text.count(s), s[:70]); return text.index(s)
def bullets(block):
    out, cur = [], None
    for ln in block.split('\n'):
        if ln.startswith('- '):
            if cur is not None: out.append('\n'.join(cur))
            cur = [ln]
        elif cur is not None and ln.strip() and not ln.startswith('#') and not ln.startswith('*s1'):
            cur.append(ln)
        elif cur is not None:
            out.append('\n'.join(cur)); cur = None
    if cur is not None: out.append('\n'.join(cur))
    return out
DIAG = ['- **Diagonals stay in the model', "- **A LONG-ONLY diagonal's v3", '- **A leg added to an open position',
        '- **A diagonal shows BOTH', '- **A diagonal card draws', '- **A breached diagonal may be closed',
        '- **Net rent banked =', "- **A diagonal's whole-trade stop", '- **The diagonal card is organised',
        '- **"Holding the long to keep renting']
isdiag = lambda b: any(b.startswith(p) for p in DIAG)

# --- the block as it stood before the 11-30 move (the s171b backup) gives the original order
EH = '### Earlier settled decisions (in force unless marked superseded)\n'
bi = one(bak, EH); bj = one(bak, '## Before building\n')
orig = bullets(bak[bi:bj]); assert len(orig) == 20, len(orig)
live = [b for b in orig if not isdiag(b)]; assert len(live) == 10 and len(orig) - len(live) == 10

# --- history: the moved block
h1 = one(hist, '### From "Earlier settled decisions" (September to 1 October) -- STILL IN FORCE unless a line says otherwise\n')
h2 = one(hist, '### From "Before building", "While verifying" and "While operating"')
hb = bullets(hist[h1:h2]); assert len(hb) == 17, len(hb)
hdiag = [b for b in hb if isdiag(b)]; hlive = [b for b in hb if not isdiag(b)]
assert len(hdiag) == 10 and len(hlive) == 7
ri = one(rules, EH); rj = one(rules, '## Before building\n')
rkeep = bullets(rules[ri:rj]); assert len(rkeep) == 3
for b in live:   # every returning line is byte-identical to what history / the rules file hold now
    assert b in hlive or b in rkeep, 'line differs from current copies: ' + b[:60]
assert [b for b in orig if isdiag(b)] == hdiag, 'diagonal lines differ from the backup'

new_hist = (hist[:h1]
  + '### From "Earlier settled decisions" (September to 1 October) -- the diagonal lines, ARCHIVED 2026-11-30 (Russ, 18:50: "you can archive the diagonals rule - we\'re stepping away from that strategy for now")\n\n'
  + '*s172 (2026-11-30 evening): the other lines of this block (HELM is one track · a one-sided quote is a market · the 21-day deadline as insurance · CSPs 50% target, with the record of the no-stop evidence and the 10% spread refusal · tilt to premium selling · fills are what you typed · a control belongs on a surface that shows what it acts on) went back to `claude/HELM-standing-rules.md` unchanged, in the place they left. What stays here is every diagonal line, word for word, in its old order: no diagonal is open and new ones are out of the strategy set. A line needed again moves back unchanged. (PMCC rules are in the rules file, "The revision"; the width test is `helm/fillopens.py`.)*\n\n'
  + '\n'.join(hdiag) + '\n\n' + hist[h2:])

lessons_body = rules[rj:]
new_block = (EH + '\n'
  + '*s172 (2026-11-30): this block is back from the history file unchanged and in its old order, less the diagonal lines, which Russ archived the same evening ("we\'re stepping away from that strategy for now") -- those are in `claude/HELM-standing-rules-history.md`, "Moved 2026-11-30".*\n\n'
  + '\n'.join(live) + '\n\n')
pointer = ('## Lessons -- in their own file (s172, 2026-11-30)\n\n'
  + '*"Before building", "While verifying" and "While operating" moved word for word to `claude/HELM-lessons.md` (mirror `_records/HELM-lessons.md`) so that this file can be read and published whole (Russ, 2026-11-30 18:43). **This file is read at every session start; the lessons are read before any build, test or change on the Mac.** A new lesson goes there; a new rule goes here.*\n')
new_rules = rules[:ri] + new_block + pointer
a = 'Last updated 2026-11-30 (s171: the oldest settled decisions'
one(new_rules, a)
new_rules = new_rules.replace(a, 'Last updated 2026-11-30 (s172: the lessons moved to their own file, `claude/HELM-lessons.md`; the in-force older decisions back from the history file, the diagonal lines archived · s171: the oldest settled decisions')
a = 'has a plan and a target date. Earlier entries of this line'
one(new_rules, a); new_rules = new_rules.replace(a, 'has a plan and a target date). Earlier entries of this line')
a = '*Decisions that are settled, and lessons that were paid for. One line each'
one(new_rules, a); new_rules = new_rules.replace(a, '*Decisions that are settled. (The lessons that were paid for are in `claude/HELM-lessons.md` since 2026-11-30.) One line each')

lessons = ('# HELM — lessons\n\n'
  '*Lessons that were paid for: what to check before building, while verifying and while operating. **Read this before any\n'
  'build, test or change on the Mac.** Moved word for word from `claude/HELM-standing-rules.md` on 2026-11-30 (s172; Russ, 18:43)\n'
  'so that both files can be read and published whole. The rules file is read at every session start and wins where the two\n'
  'differ. A new line goes in only if it would change what a future session builds. Lessons about retired things (long calls,\n'
  'the old flags, `helm settle`, the Chrome bridge) are in `claude/HELM-standing-rules-history.md`. **Kept as a mirror on the Mac\n'
  'at `~/Projects/helm/_records/HELM-lessons.md` — edit that copy, publish with `project_write local_path`.***\n\n---\n\n') + lessons_body

# --- handover
nh = hand
def sub(a, b):
    global nh
    one(nh, a); nh = nh.replace(a, b)
sub("It holds every settled rule and paid-for lesson, and where it contradicts anything else, it wins. Don't skip it, even for a small task.",
    "It holds every settled rule, and where it contradicts anything else, it wins. Don't skip it, even for a small task. **Before any build, test or change on the Mac, also read `claude/HELM-lessons.md`** -- the paid-for lessons, split out of the rules file on 11-30 (s172) so both can be read and published whole.")
sub('Add a line to the standing rules (edited and published the same way) only when the session earned one.',
    'Add a line to the standing rules -- or, for a lesson, to `_records/HELM-lessons.md` -- (edited and published the same way) only when the session earned one.')
sub('*Last updated 2026-11-30 evening (s171:',
    '*Last updated 2026-11-30, later that evening (s172: **the lessons split out of the standing rules into their own file; the in-force older rules back from the history file; the diagonal rules archived -- records only**). Before that: 2026-11-30 evening (s171:')
entry = ('## s172 (2026-11-30, Monday evening, 18:46 on) -- records only: the lessons get their own file.\n'
 '- **Why:** the publishing tool needs a file read whole in one pass (about 65 KB); the rules file had reached 78 KB and the 18:37\n'
 '  move of old rules to history (`_s171/rules_move_s171.py`, not named in the s171 entry) had put still-in-force rules in a file\n'
 '  headed "nothing here is in force". Russ agreed the lasting fix at 18:43 and gave the go-ahead at 18:50.\n'
 '- **Done (`_s172/split_s172.py`, dry run on a copy first; backups `.bak-20261130-s172`):** "Before building", "While verifying"\n'
 '  and "While operating" moved word for word to `_records/HELM-lessons.md` (`claude/HELM-lessons.md`) · the seven in-force older\n'
 '  decisions back in the rules file, unchanged, in their old order · **the diagonal rules stay archived in the history file (Russ,\n'
 '  18:50: "we\'re stepping away from that strategy for now")** · step 1 above and "End of session" name the lessons file. Rules\n'
 '  file 66.9 KB -> about 51 KB.\n'
 '- **s170\'s and s171\'s files are committed and pushed** (helm `7948a52`, level with origin) -- the "not committed" lines below are\n'
 '  out of date. **Not committed (s172):** `_records/HELM-lessons.md` (new), `_records/HELM-standing-rules.md`,\n'
 '  `_records/HELM-standing-rules-history.md`, `_records/HELM-handover.md`, `_s172/`. Mail: both trays empty at 18:46.\n'
 '- Nothing in the engine, the board or the database was touched. **For trading work, start from the s171 entry.**\n\n')
sub('## s171 (2026-11-30, Monday afternoon)', entry + '## s171 (2026-11-30, Monday afternoon)')
m = re.search(r'^## Current state .*\n', nh, re.M); assert m
nh = nh[:m.end()] + "- **11-30 later (s172):** book unchanged; records only. helm `7948a52`, level with origin (s170 and s171 committed and pushed); s172's records uncommitted; `helm restart pg` still unconfirmed.\n" + nh[m.end():]

# --- checks: nothing lost, nothing reworded
C = collections.Counter
before = C((rules + '\n' + hist).split('\n')); after = C((new_rules + '\n' + new_hist + '\n' + lessons).split('\n'))
print('lines only BEFORE:'); [print('  -', k[:110]) for k in (before - after) if k.strip()]
print('lines only AFTER:');  [print('  +', k[:110]) for k in (after - before) if k.strip()]
assert lessons.endswith(lessons_body) and hashlib.sha256(lessons_body.encode()).hexdigest() == hashlib.sha256(rules[rj:].encode()).hexdigest()
for b in live: assert new_rules.count(b) == 1 and b not in new_hist
for b in hdiag: assert new_hist.count(b) == 1 and b not in new_rules
for n, t in ((R, new_rules), (H, new_hist), (L, lessons), (HO, nh)): print('%-34s %6d bytes' % (n, len(t.encode())))
if not apply: print('DRY RUN - nothing written'); sys.exit(0)
for n in (R, H, HO):
    b = P(n + '.bak-20261130-s172'); assert not os.path.exists(b), b; shutil.copy2(P(n), b)
for n, t in ((R, new_rules), (H, new_hist), (L, lessons), (HO, nh)):
    open(P(n), 'w', encoding='utf-8').write(t)
    assert rd(n) == t; print('written', n, hashlib.sha256(t.encode()).hexdigest()[:16])
