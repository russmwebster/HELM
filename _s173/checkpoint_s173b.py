#!/usr/bin/env python3
"""s173 second checkpoint (Russ, 2026-12-03 09:57 "handover now"): records only -- the board's import button, the
"not yet assigned" table, the grouped put list and the calm / middle / wild rate, all installed 12-03.
Backups first; dry run by default; refuses a second run.  Usage: checkpoint_s173b.py RECORDS_DIR [--apply]"""
import sys, os, shutil, hashlib
d = sys.argv[1]; apply = '--apply' in sys.argv
P = lambda n: os.path.join(d, n)
HO, RU = 'HELM-handover.md', 'HELM-standing-rules.md'
ho, ru = (open(P(n), encoding='utf-8').read() for n in (HO, RU))
if 'the put list grouped by price condition' in ho: sys.exit('REFUSED: already applied')
def sub(t, a, b):
    assert t.count(a) == 1, 'anchor count %d != 1: %r' % (t.count(a), a[:80]); return t.replace(a, b)

# ------------------------------------------------------------------ handover
ho = sub(ho, '''*Last updated 2026-12-03 (s173: **HELM books from the Book of Books' trades file -- installed, the default; the chain tools unlock as soon as a reading is in -- installed; three put lists read, nothing sold; the AbbVie short bought back and booked**).''',
'''*Last updated 2026-12-03, 10:00 (s173: **HELM books from the Book of Books' trades file -- installed, the default, and the board's import button with it; Today lists trades the Book has not assigned; the put list grouped by price condition, with a sold put's ordinary rate by calm / middle / wild -- installed; the chain tools unlock as soon as a reading is in; three put lists read, nothing sold; the AbbVie short bought back and booked; Valaris off the watchlist**).''')
ho = sub(ho, '''- **Not built yet:** the board's import button still reads downloads (`helm_engine.fills_preview` / `fills_apply` pass
  `--file`) and will be refused after the first Book booking -- use Terminal until it is changed (describe first) ·
  "not yet assigned" at the top of Today (Russ, 11-27) -- only in the import's output.''',
'''- **The board's import button and "not yet assigned" on Today (Russ, 07:05 "go your lean"; installed 07:14; board
  restarted by Russ).** "Update book from Fidelity" runs `helm fills` (the Book's file) and refuses the write if the Book
  rebuilt its file since the preview (`helm_engine._fills_newest` returns the Book's file and its time). Today shows "Not
  yet assigned in the Book" at the top when the Book's file has trades from `BOOK_FROM` on that no desk has (date,
  contract, trade, quantity, price); a missing or broken file leaves Today readable with one line. One rule for the list:
  `helm/bookfills.waiting` (the import's own list now calls it). Files: helm `helm/bookfills.py`, `helm/cli/fills_cmd.py`,
  `helm/todayview.py` (`unassigned_view`); helm-pg `helm_engine.py`, `engine_store.py`, `templates/today.html` (backups
  `.bak-20261203-s173b`). `_s173/board_import/`: patch, verify_board_import.py (23 checks, boards started as production
  starts them), perturb.sh (7), CHECKSUMS.txt. Two slips: about 1.5 GB of database copies left in the VM's `/tmp` by
  the harnesses filled the disk (cleared; both harnesses now remove their work folder); an old check assumed downloads
  were the default (fixed).
- **The put list grouped by price condition, and a sold put's ordinary rate by calm / middle / wild (Russ: 11-30
  approved; 12-01 "go your lean" on the rates; 12-03 07:55 "go", 08:34 "install"; board restarted 09:57).**
  `helm/pricecond.py` (new) reads the Book's `price_condition`, `pct_vs_ma_200` and `as_of` per name: groups steady /
  mixed / fallen / too new, plus "price table behind" (one name's row older than the rest) and "not in the Book's
  table"; the table more than one trading day behind the last close, or unreadable -> the old ungrouped list with a
  warning. Every run records `put_candidates.price_condition` and `pct_vs_200` (`puttool.ensure_tables` adds the columns;
  `latest` reads an unmigrated table the old way). `helm puts` and Today: "Price condition: N steady, N mixed, N fallen ·
  Same bet: ..." then each group's best three that fit, with a "vs 200-day" column; `--all` stays the ranked list. Same
  bet = HELM's own count (watchlist exposure groups, top 12, three or more of a kind) until the Book's `same_bet_group`.
  Sizing: `accountlimits.put_ordinary_rate` -- the name's `ordinary_group` and `rates.sold_put_ordinary_by_group`; no group
  -> the single rate; the size note names the group when the ordinary test binds. Most cash one put may tie up on that
  test: calm about $74,200, middle $52,900, wild $35,100 (was $44,800 for all). Over the 341 recorded put candidates with
  today's limits: 136 size larger (98 calm, 38 middle), 52 smaller (all wild), 153 unchanged. A Reference entry
  (`#price-condition`). Files: helm `helm/pricecond.py`, `helm/accountlimits.py` (RULE_VERSION account-v3),
  `helm/puttool.py`, `helm/cli/puts_cmd.py`, `helm/todayview.py`; helm-pg `templates/today.html`,
  `templates/reference.html` (backups `.bak-20261203-s173c`). `_s173/grouped_list/`: patch, pricecond_new.py,
  verify_grouped_list.py (35 engine + 8 board checks), perturb.sh (7), CHECKSUMS.txt, sample_12-01_grouped.txt (Monday's
  real list grouped). **Not grouped yet: the spread list** (display only, not traded). The first grouped list is the next
  put run; the record of each group is there for a later look at how puts sold into each did.
- **The account's room changed:** the Book's limits file built 12-03 05:37 (from the 12-02 16:47 download) shows about
  $126,200 under the 20% ceiling and $33,600 under the crash budget, against $4,986 under the ceiling on 12-02. HELM did
  not ask the Book why; Russ may.
- **Valaris (VAL) merged into Transocean on or about 12-01** (15.235 RIG per VAL); the broker no longer knows the symbol, so
  the morning volatility reading failed 12-01 and 12-02. Russ ran `helm watchlist remove VAL`; **"Let's not add RIG."** The
  Book told (12-03 07:22). The warning on Today clears after the 12-03 end-of-day check.
- **Housekeeping (Russ, "#2", "tidy up"):** throwaway scratch moved to `_to_delete/s173-cleanup/` in helm (12 files) and
  helm-pg (three s105 patch scripts) -- Russ deletes; kept scratch ignored by git (`.gitignore`, committed).''')
ho = sub(ho, '''- **Not committed (s172 and s173):** helm `_records/HELM-handover.md`, `_records/HELM-handover-history-2026-11-30-s170-s171.md`
  (new), `_records/HELM-standing-rules.md`, `_records/HELM-standing-rules-history.md`, `_records/HELM-lessons.md` (new),
  `helm/cli/puts_cmd.py`, `helm/cli/recovery_cmd.py`, `helm/cli/fills_cmd.py`, `helm/bookfills.py` (new), `_s172/`, `_s173/`,
  `_s170/dryruns/` (two 12-03 runs); helm-pg `helm_engine.py`. The s170 and s171 entries moved to the new history file.''',
'''- **Committed and pushed through 12-03 09:57** (helm `37a19a5`, helm-pg `26b2f4b`). **Not committed:** this checkpoint's
  `_records/HELM-handover.md`, `_records/HELM-standing-rules.md`, `_s173/checkpoint_s173b.py`; the page sample
  `_s173/grouped_list/sample_today_grouped.html` is left uncommitted on purpose.''')
ho = sub(ho, '''- **12-03 (s173):** PMCCs ABBV (long only -- the Jan-15 short bought back 12-02), CVX (short Jan-15 230), NKE (long only); no puts, spreads or shares. The account's room under its 20% ceiling about $5,000 (12-02). Last trade import 12-03 06:31, the last from a website download; from now on `helm fills` reads the Book. helm `7948a52` + s172/s173 uncommitted.''',
'''- **12-03 10:00 (s173):** PMCCs ABBV (long only -- the Jan-15 short bought back 12-02), CVX (short Jan-15 230), NKE (long only); no puts, spreads or shares. The account's room about $126,200 under its 20% ceiling, $33,600 under the crash budget (limits built 12-03 05:37). Last trade import 12-03 06:31, the last from a website download; from now on `helm fills` and the board's button read the Book. helm `37a19a5`, helm-pg `26b2f4b`, pushed; board restarted 09:57.''')
ho = sub(ho, '''**s173 (12-03): next, each described to Russ before building -- (1) the board's import button reads the Book's file, and
"not yet assigned" at the top of Today; (2) the grouped put list with the calm / middle / wild sizing (approved; the Book's
`price_condition` and `ordinary_group` columns are in) -- the first piece of step 3, with the "options rich while the stock is
quiet" flag if Russ wants it; (3) the legacy commands (due 12-01) -- lean: keep a few weeks, until the Book import has
handled a real assignment and an expiry. Still with the Book (from s171): a clock time for its morning IV run once HELM stops
taking its own; the IV guard (due "this week"); its first cut of the same-bet groups for Russ; the room after a trade.**''',
'''**s173 (12-03 10:00): next -- (1) read the first grouped put lists WITH Russ (he: "It will take me a while to understand how
best to use, so I'll be consulting you") -- which group the best ideas fall in, the same-bet line, a steady name at a lower
return against a fallen one at a higher; (2) the first real booking from the Book's file (import button or `helm fills`)
-- check it; (3) the spread list grouped the same way (display only; describe first); (4) the "options rich while the stock
is quiet" flag (offered 12-01 after BMY; Russ to decide); (5) the legacy commands (due 12-01) -- lean: keep a few weeks,
until the Book import has handled a real assignment and an expiry. Still with the Book: a clock time for its morning IV run
once HELM stops taking its own; the IV guard (due "this week"); its first cut of the same-bet groups for Russ to correct;
the room after a trade; why the room under the ceiling went from $4,986 to $126,200 overnight (only if Russ asks).**''')

# ------------------------------------------------------------------ standing rules
ru = sub(ru, '''Last updated 2026-12-03 (s173: HELM books from the Book's trades file; the chain tools unlock when the reading is in · s172:''',
'''Last updated 2026-12-03 (s173: HELM books from the Book's trades file, the board's button too, and Today lists what the Book has not assigned; the put list grouped by price condition; a sold put's ordinary rate by calm / middle / wild; the chain tools unlock when the reading is in · s172:''')
ru = sub(ru, '''- **A trade the Book's journal has not assigned is listed and not booked** (the 11-27 decision; built in the import's output,
  not yet on Today).''', '''- **A trade the Book's journal has not assigned is listed and not booked** (the 11-27 decision; built 12-03 in the import's
  output and at the top of Today, one rule: `bookfills.waiting`; the board's import button reads the Book's file too).''')
ru = sub(ru, '''  "helm snapshot", a finished time; anything else -> the clock windows as before. The reading's times, retries and status
  file (the Book's contract) are untouched. "Never restart the board or engine in a window" is a separate rule, unchanged.''',
'''  "helm snapshot", a finished time; anything else -> the clock windows as before. The reading's times, retries and status
  file (the Book's contract) are untouched. "Never restart the board or engine in a window" is a separate rule, unchanged.
- **A sold put's ordinary-loss rate is by the name's calm / middle / wild group (Russ, 2026-11-30; "go your lean"
  2026-12-01; installed 2026-12-03).** `accountlimits.put_ordinary_rate`: the name's `ordinary_group` in the Book's price
  table and the account's `rates.sold_put_ordinary_by_group`, read fresh; a name with no group, or a group with no rate,
  keeps the single rate. The size note names the group when that test binds.''')
ru = sub(ru, '''  **Approved by Russ 17:33, not built at s171.**''',
'''  **Approved by Russ 17:33; built and installed 2026-12-03 (s173), `helm/pricecond.py`** -- also "price table behind" and
  "not in the Book's table"; the best three that fit in each group; the same-bet line is HELM's own count (watchlist
  exposure groups, top 12, three or more) until the Book's column; recorded in `put_candidates.price_condition` and
  `pct_vs_200`. The spread list is not grouped yet.''')
ru = sub(ru, '''- **The ordinary rate is still one figure for every name.** The Book's calm/middle/wild split, from the
  fall-frequency columns rather than the worst month (Russ, 2026-11-30), is decided and not published; nothing for
  HELM to do until it is.''', '''- **The ordinary rate is still one figure for every name.** The Book's calm/middle/wild split, from the
  fall-frequency columns rather than the worst month (Russ, 2026-11-30), is decided and not published; nothing for
  HELM to do until it is. *(Published 11-30, built 2026-12-03 -- the s173 block.)*''')

for n, t in ((HO, ho), (RU, ru)):
    print('%-28s %6d bytes  %s' % (n, len(t.encode()), hashlib.sha256(t.encode()).hexdigest()[:16]))
if not apply: print('DRY RUN - nothing written'); sys.exit(0)
for n in (HO, RU):
    b = P(n + '.bak-20261203-s173b'); assert not os.path.exists(b), b; shutil.copy2(P(n), b)
for n, t in ((HO, ho), (RU, ru)):
    open(P(n), 'w', encoding='utf-8').write(t); assert open(P(n), encoding='utf-8').read() == t
print('APPLIED')
