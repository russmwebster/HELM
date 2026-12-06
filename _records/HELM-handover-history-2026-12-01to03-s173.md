# HELM handover -- history, s173 (2026-12-01 to 12-03)

*Moved word for word from `claude/HELM-handover.md` on 2026-12-04 (s174), when the handover passed 60 KB.*

## s173 (2026-12-01 to 12-03) -- the chain tools unlock when the reading is in; HELM books from the Book's trades file; three put lists read, nothing sold; the AbbVie short bought back.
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
- **The board's import button and "not yet assigned" on Today (Russ, 07:05 "go your lean"; installed 07:14; board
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
  helm-pg (three s105 patch scripts) -- Russ deletes; kept scratch ignored by git (`.gitignore`, committed).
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
- **Committed and pushed through 12-03 09:57** (helm `37a19a5`, helm-pg `26b2f4b`). **Not committed:** this checkpoint's
  `_records/HELM-handover.md`, `_records/HELM-standing-rules.md`, `_s173/checkpoint_s173b.py`; the page sample
  `_s173/grouped_list/sample_today_grouped.html` is left uncommitted on purpose.

