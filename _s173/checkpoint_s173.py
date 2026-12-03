#!/usr/bin/env python3
"""s173 checkpoint (Russ, 2026-12-03 06:52 "yes"): records only. Backups first; dry run by default; refuses a second run.
 - the handover's s171 and s170 entries move word for word to _records/HELM-handover-history-2026-11-30-s170-s171.md
 - the handover gets the s173 entry, state, open items and pointers
 - the standing rules get the s173 block; two superseded "until the switch" lines are marked
 - the lessons get two lines
Usage: checkpoint_s173.py RECORDS_DIR [--apply]"""
import sys, os, shutil, hashlib
d = sys.argv[1]; apply = '--apply' in sys.argv
P = lambda n: os.path.join(d, n)
HO, RU, LE = 'HELM-handover.md', 'HELM-standing-rules.md', 'HELM-lessons.md'
HI = 'HELM-handover-history-2026-11-30-s170-s171.md'
if os.path.exists(P(HI)): sys.exit('REFUSED: %s exists (already applied?)' % HI)
ho, ru, le = (open(P(n), encoding='utf-8').read() for n in (HO, RU, LE))
def one(t, s):
    assert t.count(s) == 1, 'anchor count %d != 1: %r' % (t.count(s), s[:80]); return t.index(s)
def sub(t, a, b):
    one(t, a); return t.replace(a, b)

# ---------------------------------------------------------------- handover: move s171 + s170 word for word
i = one(ho, '## s171 (2026-11-30, Monday afternoon)'); j = one(ho, '## The revision — read this before any rule or build work')
moved = ho[i:j]
hist = ('# HELM — handover history: s170 and s171 (2026-11-30)\n\n'
        '*Moved word for word from `claude/HELM-handover.md` on 2026-12-03 (s173), when the handover neared its size limit '
        '(Russ, 2026-11-14). Nothing reworded or dropped. Search it; the open items still live in the handover.*\n\n---\n\n' + moved)
ho = ho[:i] + ho[j:]

entry = '''## s173 (2026-12-01 to 12-03) -- the chain tools unlock when the reading is in; HELM books from the Book's trades file; three put lists read, nothing sold; the AbbVie short bought back. **Start the next session here.**
- **HELM books from the Book (Russ, 12-03 06:41: "I want HELM to read fidelity downloads via The Book"; installed 06:48).**
  Fidelity's download changed 12-02 (the "Activity" files the Book reads); HELM's old reader can't read them. `helm fills`
  now reads `for-desks/trades.csv` by default: only rows the Book's journal gives HELM, from `BOOK_FROM` = 2026-12-03 (the
  last old-style download, 12-03 06:29, held every trade to 12-02). `--download` / `--file` read a website download --
  refused once anything is booked from the Book; `--book --from DATE` is refused if a download already booked that day.
  Unassigned rows are listed "Not yet assigned in the Book", never booked (money-market dividends hidden). Dividends from
  `holdings.csv` + the holdings date in `stamp.json`. The old-history comparison is hidden unless `--history` (157 lines:
  the Book's journal has assigned little of July-September to a desk; it touches nothing from 12-03 on). Files: new
  `helm/bookfills.py` (= `_s169b/bookfills.py` + `read_holdings`), `helm/cli/fills_cmd.py` (backup `.bak-20261203-s173`).
  `_s173/book_switch/`: patch_book_switch.py, verify_book_switch.py (33 checks, the real CLI on fresh copies of the live
  database, fixture = the real file + six rows), perturb.sh (7 breaks, each caught), CHECKSUMS.txt. The side-by-side check
  12-03 06:30 ET agreed on one close both ways (ABBV); no open was seen -- Russ switched without one. Live dry run 06:48:
  nothing to write. `_s170/daily_dryrun.py` is retired by the switch.
- **Not built yet:** the board's import button still reads downloads (`helm_engine.fills_preview` / `fills_apply` pass
  `--file`) and will be refused after the first Book booking -- use Terminal until it is changed (describe first) ·
  "not yet assigned" at the top of Today (Russ, 11-27) -- only in the import's output.
- **The reading-done unlock (Russ, 12-01 "go on dashboard"; installed 18:25).** Inside a snapshot window the put list, the
  covered-call check, the PMCC search, spreads, rolls and recovery unlock as soon as that slot's scheduled reading has
  finished ok (`advice-status.json`: today, this slot, status ok, source "helm snapshot", finished set); anything else
  keeps the clock rule. One rule: `puts_cmd._in_window` (`_clock_window`, `_reading_done`); recovery_cmd's own copy now
  calls it; the board's refusal reads "HH:MM reading not finished · unlocks when it is in, or at HH:MM". Files: helm
  `helm/cli/puts_cmd.py`, `helm/cli/recovery_cmd.py`; helm-pg `helm_engine.py` (backups `.bak-20261201-s173`).
  `_s173/`: patch_reading_unlock.py, verify_reading_unlock.py (71 checks), perturb.sh (7), CHECKSUMS.txt. In use 12-02:
  lists at 11:17 and 12:41 ran inside windows after clean readings. Snapshot times, retries and the status file are
  untouched (the Book's contract). Not built: a standing "reading not finished" line on Today. A slip on install: the
  script's compile check left two temp files beside `puts_cmd.py` (the device shell can't delete) -- moved to
  `_to_delete/`, script fixed, lesson filed. `helm restart pg` was given to Russ 12-01; not confirmed.
- **The market and the lists.** 12-01: S&P back above its 200-day; 15 offered; Russ passed. The one candidate worth a
  look, BMY Jan-15 57.5 (grade A, calm, IV rank 88), carried a dated event inside the trade: milvexian's secondary-stroke
  Phase 3 readout "before year-end" -- the rich premium was the event's price (Russ: "good advice"). The list knows
  earnings dates, not trial readouts or rulings; offered a shown flag "options rich while the stock is quiet" for the
  redesign -- not decided. 12-02 (11:17, 12:41, 12:56): nothing to sell. Room under the account's 20% ceiling fell to
  $4,986 after 21 LLY shares bought 12-01 (about $29,000); 8 of 9 declined by the account. Russ: "all good" -- the 20%
  stays. The board showed the 12-01 list until reloaded (not a fault).
- **The book.** ABBV's Jan-15 310 short bought back 12-02 at $2.38 (sold $4.77; the take-half rule) -- booked 12-03 06:31
  from an old-style download (backup `data/helm.db.bak-fills-20261203-063114`); ABBV is a long with no short. NKE: the 40
  call Jan-15 (about $0.69) clears the $39.91 width floor by 9 cents and the 12-17 report is inside it -- lean wait for
  the report (Russ agreed); the 33 put on the 12-01 list would be a second Nike bet into the same report. CVX unchanged.
- **QQQ:** the broker kept 125.88 as the year's high (12-01 09:35 row) -> QQQ's IV rank reads 7-10 until the Book's guard
  exists.
- **Mail.** Read: 11-30 19:05 (calm / middle / wild rates published; Russ 12-01 "go your lean" -- built with the grouped
  put list) · 11-30 19:15 (`price_condition` from 12-01's close -- it is in). Sent: 12-03 06:55, HELM now books from the
  trades file (what it relies on, for the Book's warn-first list; the unassigned July-September rows noted, nothing
  asked). `from-book/` empty at the checkpoint.
- **Not committed (s172 and s173):** helm `_records/HELM-handover.md`, `_records/HELM-handover-history-2026-11-30-s170-s171.md`
  (new), `_records/HELM-standing-rules.md`, `_records/HELM-standing-rules-history.md`, `_records/HELM-lessons.md` (new),
  `helm/cli/puts_cmd.py`, `helm/cli/recovery_cmd.py`, `helm/cli/fills_cmd.py`, `helm/bookfills.py` (new), `_s172/`, `_s173/`,
  `_s170/dryruns/` (two 12-03 runs); helm-pg `helm_engine.py`. The s170 and s171 entries moved to the new history file.

'''
ho = sub(ho, '## s172 (2026-11-30, Monday evening, 18:46 on)', entry + '## s172 (2026-11-30, Monday evening, 18:46 on)')
ho = sub(ho, '- **Trades enter HELM only through `helm fills` (s142: `helm open` evaluates only; the old booking commands are retired).**',
         '- **Trades enter HELM only through `helm fills` (s142: `helm open` evaluates only; the old booking commands are retired).** '
         '**From 2026-12-03 it reads the Book of Books\' trades file, not a website download (s173); a download is refused once '
         'anything is booked from the Book.**')
ho = sub(ho, '`claude/HELM-handover-history-2026-11-30.md` (s169b-c, moved s171)',
         '`claude/HELM-handover-history-2026-11-30-s170-s171.md` (s170-s171, moved s173), `claude/HELM-handover-history-2026-11-30.md` (s169b-c, moved s171)')
ho = sub(ho, 'Older sessions: `claude/HELM-handover-history-2026-11-30.md` (s169b-c)',
         'Older sessions: `claude/HELM-handover-history-2026-11-30-s170-s171.md` (s170-s171), `claude/HELM-handover-history-2026-11-30.md` (s169b-c)')
ho = sub(ho, '*Last updated 2026-11-30, later that evening (s172:',
         '*Last updated 2026-12-03 (s173: **HELM books from the Book of Books\' trades file -- installed, the default; the chain tools '
         'unlock as soon as a reading is in -- installed; three put lists read, nothing sold; the AbbVie short bought back and booked**). '
         'Before that: 2026-11-30, later that evening (s172:')
ho = sub(ho, '## Current state (11-20 15:15, from the Today copy and the book)\n',
         '## Current state (11-20 15:15, from the Today copy and the book)\n'
         '- **12-03 (s173):** PMCCs ABBV (long only -- the Jan-15 short bought back 12-02), CVX (short Jan-15 230), NKE (long only); '
         'no puts, spreads or shares. The account\'s room under its 20% ceiling about $5,000 (12-02). Last trade import 12-03 06:31, '
         'the last from a website download; from now on `helm fills` reads the Book. helm `7948a52` + s172/s173 uncommitted.\n')
ho = sub(ho, '## Open items\n', '''## Open items
**s173 (12-03): next, each described to Russ before building -- (1) the board's import button reads the Book's file, and
"not yet assigned" at the top of Today; (2) the grouped put list with the calm / middle / wild sizing (approved; the Book's
`price_condition` and `ordinary_group` columns are in) -- the first piece of step 3, with the "options rich while the stock is
quiet" flag if Russ wants it; (3) the legacy commands (due 12-01) -- lean: keep a few weeks, until the Book import has
handled a real assignment and an expiry. Still with the Book (from s171): a clock time for its morning IV run once HELM stops
taking its own; the IV guard (due "this week"); its first cut of the same-bet groups for Russ; the room after a trade.**

''')

# ---------------------------------------------------------------- standing rules
block = '''### Decided 2026-12-03 (s173) -- HELM books from the Book's trades file; the chain tools unlock when the reading is in

- **HELM's trades come from the Book of Books' trades file, not a website download (Russ, 2026-12-03 06:41: "I want HELM
  to read fidelity downloads via The Book"; installed 06:48).** `helm fills` reads `for-desks/trades.csv`, books only the
  rows the Book's journal gives to HELM, from `BOOK_FROM` = 2026-12-03 (the last website download imported held every trade
  to 12-02), dated on the true day. The reader is `helm/bookfills.py`; the booking is `fillimport.plan` / `apply`, unchanged.
  Supersedes s170's "until the switch, trades still enter through `helm fills` from the website downloads" and its
  7 December target: Russ switched after one close agreed both ways, without waiting for an open.
- **The two sources never overlap.** A website download is refused once anything is booked from the Book; the Book import
  refuses to start on a day a download already booked. Going back = restore the database from the backup taken before the
  first booking from the Book, then `helm fills --download`.
- **A trade the Book's journal has not assigned is listed and not booked** (the 11-27 decision; built in the import's output,
  not yet on Today). **HELM's share of a dividend is worked from the Book's `holdings.csv`** (its date from `stamp.json`).
- **The chain tools unlock inside a snapshot window as soon as that slot's scheduled reading has finished ok (Russ,
  2026-12-01; installed 18:25).** One rule, `puts_cmd._in_window`: today's `advice-status.json`, this slot, status ok, source
  "helm snapshot", a finished time; anything else -> the clock windows as before. The reading's times, retries and status
  file (the Book's contract) are untouched. "Never restart the board or engine in a window" is a separate rule, unchanged.

'''
ru = sub(ru, '### Decided 2026-11-30 evening (s171)', block + '### Decided 2026-11-30 evening (s171)')
ru = sub(ru, '**Until the switch, trades still\n  enter through `helm fills` from the website downloads.**',
         '**Until the switch, trades still\n  enter through `helm fills` from the website downloads.** *(Switched 2026-12-03 -- the s173 block.)*')
k = one(ru, '**Until HELM\'s switch is built,')
e = ru.index('as before.', k) + len('as before.')
ru = ru[:e] + ' *(Switched 2026-12-03 -- the s173 block.)*' + ru[e:]
ru = sub(ru, 'Last updated 2026-11-30 (s172:', 'Last updated 2026-12-03 (s173: HELM books from the Book\'s trades file; the chain tools unlock when the reading is in · s172:')

# ---------------------------------------------------------------- lessons
le = sub(le, '''- **Build in a scratch copy, never in a live folder;''',
'''- **A patch script's own checks run in `/tmp`, never beside the live file.** The device shell cannot delete: s173's
  first install compiled its check copy next to `helm/cli/puts_cmd.py`, failed on cleanup, and left two temp files in the
  live folder (moved to `_to_delete/`). Any scratch file belongs in a `tempfile.mkdtemp()` folder. *(s173.)*
- **A harness that books a new position needs a home folder holding `.helm_profile`** (the account id), as the board on a
  copy does: without it the open fails on a foreign key and reads like a booking fault. *(s173.)*

- **Build in a scratch copy, never in a live folder;''')

out = {HO: ho, RU: ru, LE: le, HI: hist}
for n, t in out.items():
    print('%-52s %6d bytes  %s' % (n, len(t.encode()), hashlib.sha256(t.encode()).hexdigest()[:16]))
assert moved in hist and moved not in ho
if not apply: print('DRY RUN - nothing written'); sys.exit(0)
for n in (HO, RU, LE):
    b = P(n + '.bak-20261203-s173'); assert not os.path.exists(b), b; shutil.copy2(P(n), b)
for n, t in out.items():
    open(P(n), 'w', encoding='utf-8').write(t); assert open(P(n), encoding='utf-8').read() == t
print('APPLIED')
