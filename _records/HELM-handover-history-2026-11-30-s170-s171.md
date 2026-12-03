# HELM — handover history: s170 and s171 (2026-11-30)

*Moved word for word from `claude/HELM-handover.md` on 2026-12-03 (s173), when the handover neared its size limit (Russ, 2026-11-14). Nothing reworded or dropped. Search it; the open items still live in the handover.*

---

## s171 (2026-11-30, Monday afternoon) -- the put list read with Russ; the Book's read of it reviewed; a joint HELM / Book solution agreed for the condition of the price and the morning IV reading. Nothing built. **Start the next session here.**
- **The list and Russ's call.** `puts_4ac86f50f527` (11:41; 102 names, 53 read, 29 offered). The S&P fell about 11% from its
  October high to the 11-20 low, has half of it back and sits just under its 200-day; chips fell 30% and bounced 13%. Ten of
  the top twelve were chips or AI hardware (VRT the same trade under an Industrials label); every top strike sat inside the
  last six sessions' range; the account's room ($34,707, one pot) was the binding limit on 20 of the 29, the 20% name limit on
  9. HELM's read: one trade under 29 tickers, at most one small piece, LRCX Jan-15 180 the cleanest on break-even ($169.38
  against the selloff's low of $171.53). **Russ, 12:32: sat tight** ("I'd just be looking to spend money").
- **The per-name crash sizing ran live for the first time (owed from s169c) and ran clean:** VRT "crash 52.2%: VRT falls to
  $89, the put loses $81 of $170 a share", HELM 3 / account 1.
- **Mail.** Read and moved: 12:10 (ten August LRCX rows now marked HELM's -- the Book's file 127 -> 137 rows for this desk; the
  two August true days in the file, basis "HELM's record"; the 12:00 dry run read all 137 and AGREED) · 13:20 the Book's read
  of the put list, seven points, written at Russ's request · 17:25 the Book's answer on the joint solution. Sent: 13:18 HELM's
  review (agree on all seven, with additions, and two questions for Russ) · 17:11 Russ's decision, a proposed split and three
  leans. All picked up. **Both trays empty at the checkpoint.**
- **Decided (Russ: 13:14 "go on both"; 13:19 "I want to ensure a coordinated solution between HELM and the Book"; 17:11 the
  three leans "look right"; 17:33 the go-ahead for HELM's side). The Book agreed the split and all three leans (17:25).**
  - **The put list (and the spread list) shows the condition of the price as a DISPLAY, never a gate. The Book owns the
    sorting and publishes it per name in `for-desks/prices/figures.csv`; HELM owns the list.** Ranking, rules and sizing are
    unchanged; no name comes off for its group; HELM keeps no copy of the lines.
  - **The group lines are the Book's, left alone for a month or two of lists:** steady = at or above both its 50- and 200-day
    average and 20-day movement at or under 35% a year · fallen = below its 200-day · mixed = the rest · "too new" = fewer
    than 200 trading days of prices (FRVO today). The distance from the 200-day is shown on each line. Every run records the
    group. (The 35% line is on 20-day movement, so a name on it can change group day to day: XLY was at 34.7%.)
  - **Freshness: the prior close is enough.** The Book rebuilds the table every weekday at 18:05 (11-30 the first scheduled
    run). Stale = a row's `as_of` more than one trading day behind the last close -> the list shown ungrouped with a warning;
    one name's row behind the rest -> that name stale by itself. Test `as_of`, not the file's time.
  - **The "are options rich" reading: one reader, the Book, with the guard at the source** -- a reading far from the previous
    few days is marked suspect in `iv-rank/iv-rank.csv` with the last good one beside it, and is left out of the rank and of
    the year's high and low. HELM keeps the one independent check: the chain's own figure against the morning reading, at list
    time. Staged like the trades switch: side by side, then a date Russ sets. **Not built: HELM still takes its own reading at
    09:35, and the Book's run still waits for HELM's to finish.**
  - **The market light has one source, the Book's `vix_vs_3m`** (`market-read/numbers.json`; 1.002 on 11-27, 0.971 during
    11-30). Still not built in HELM (HELM's own stored closes gave 1.000 for 11-27 -- a line at exactly 1.00 must not be read
    from two price sources).
- **HELM's build, approved 17:33, NOT started.** Once `price_condition` is in `figures.csv` (the Book: after 12-01's close, on
  Russ's word to it): the grouped list in a scratch copy -- three groups and "too new", the best three that fit the account's
  room in each, the distance from the 200-day, and HELM's own same-bet count on top until the Book's `same_bet_group` column
  exists (a first cut goes to Russ to correct first); the stale rules above; tested against the real file; the layout shown to
  Russ on a real list; installed only on his word. The layout shown to him on 11-30 (not approved as final) is in the 17:11 note.
- **The QQQ reading, traced (read-only).** `iv_history` QQQ 2026-11-30 = 125.88, rank 100; its option chain said about 31 at
  11:41. `helm ivr refresh` works the rank and the year's high and low from IBKR's own one-year daily series each morning, the
  last bar being the day in progress; nothing reads HELM's stored rows for the high (11-23 stored 43.18, the next day's high
  was 37.15). A re-read at 13:18 (`helm ivr refresh QQQ --force`, run by Russ) returned 125.88 again, so it is the broker's
  figure for the day, not the 09:39 timing; the Book's `iv-rank.csv` carries the same 125.88 -- two readers of one source are
  not a check on each other. QQQ would have met the bar without it, so the list was not changed by it. **First thing 12-01:
  read QQQ's 09:35 row -- if `iv_52wk_high` still says 125.88 the broker kept it and QQQ's rank reads low until the guard
  exists.** Readings since 10-01 that sit far from the five days before them: CTVA 10-02/05/07 (high), GOOG and GOOGL 10-29
  (13 and 17 against about 37), ISRG 11-04 (high), APLD 11-23 (low), QQQ 11-30.
- **Three statements this session made and withdrew, all told to Russ and to the Book:** that QQQ was on the list only because
  of the bad reading · that the bad reading would linger through HELM's stored rows · that it was an opening-minutes misread.
  Each was asserted before it was checked (the standing rules: name the mechanism from the code, not from a tool's output).
- **HELM's record, as given to the Book (read-only query, 11-30):** 92 real closed puts, -$11,372. On names in the 11-30 list:
  30 puts, 26 won, +$9,260. On the Book's "fallen" names: 17, 15 won, +$8,844 -- nearly all sold May to August in a rising
  market, so it does not answer the question. Sold into this decline: DELL 10-29 -$6,514, VRT 11-06 +$1,428, DELL 11-11
  -$1,998, AVGO -$2,133, PFE -$280 -- a lead, not a finding.
- **Waiting on Russ, with the Book:** a clock time for the Book's morning IV run once HELM stops taking its own, and how the
  put list knows the table is in before it ranks · his word to the Book to publish `price_condition` · the Book's first cut of
  the same-bet groups, for him to correct · the room after a trade (every line stays sized as if the room were untouched
  until the next import -- on his list) · the Book's calm / middle / wild proposal for the ordinary rate (cut lines at 10% and
  20% on `fell_10pct_in_30d`; put to Russ 11-30, not decided).
- **Carried, not done:** `helm restart pg` (s169 / s169c) still unconfirmed · s170's files still uncommitted · no import since
  11-26, so no dry run was owed after 12:00 · 12-01 is the date set to decide the legacy commands.
- **Not committed (s171):** `_records/HELM-handover.md`, `_records/HELM-handover-history-2026-11-30.md` (new),
  `_records/HELM-standing-rules.md` (one Settled-decisions block added on Russ's word, 18:07), `_s171/checkpoint_s171.py`,
  `_s171/rules_s171.py`. Nothing in the engine, the board or the database was touched by this session. The project memory
  note is `areas/put-list-price-condition.md`.

## s170 (2026-11-30, Monday) -- the Book's trades reader learns the true day and the assignment mark; the dry-run week started, 7 December set as the switch target.
- **Russ connected the Book's published folder to HELM's session at 10:09, read-only** (`~/Projects/book_of_books/for-desks`,
  mounted `$HOME/mnt/for-desks`). A request for it earlier in the session was refused, so the morning's tests ran on
  fixtures alone and the real-file tests were re-run after 10:09. The walls are unchanged: HELM reads that folder and
  writes nothing in it; the mailbox is still the only place HELM writes.
- **Mail.** Read and moved: the Book's 09:40 note -- four columns added to `for-desks/trades.csv` at 09:35
  (`true_trade_date`, `true_date_basis`, `arrived_by`, `pair_fill_id`); the true day on every row, the assignment or
  exercise mark on both halves of a pair, and each half carrying the other's fill id. **Sent:** 09:45, answering its one
  question on the desk's own record of the two August Lam cases (assigned 08-19 not 08-20, exercised 08-21 not 08-24,
  from the 08-26 close-reconciliation note in that position's notes; not re-checkable against any download on hand) ·
  10:12, that HELM can now read the folder, with the test results · 11:30, Russ's switch plan. The two morning notes
  were picked up by the Book during the session; the 11:30 note was unread at the checkpoint. **`from-book/` empty.**
- **Built, tested and NOT installed: the reader now reads all four columns** (`_s169b/bookfills.py`, backup
  `.bak-20261130-s170`; nothing in HELM imports it). It dates a row on the true day and keeps Fidelity's posted day as
  the row's `run_date` (the only place `run_date` is read is the `broker_fills` record, so the audit trail still shows
  what Fidelity printed); it finds the share leg of an assignment through `arrived_by` + `pair_fill_id` instead of
  guessing, and still checks the facts the booker itself checks (same day, price = strike, 100 x contracts, shares in
  for a put and out for a call) -- a pair that fails them is reported, not labelled; **an exercise is dated but never
  labelled as an assignment** (HELM reports exercises for Russ to book by hand), guarded twice; a file without the four
  columns reads as before and says so; and **the row's key still uses the POSTED day** -- the Book says the two August
  cases show the posted day only because Fidelity's wording is in no download on hand, so a key built on the true day
  would re-book a trade already booked if that day were filled in later.
- **Tests.** `_s170/verify_truedays.py` 46 fixture checks pass (the Alphabet case as the Book describes it; the same
  file with the columns removed; a call-away; an exercise; a pair whose shares came in off the strike; halves dated
  differently; an orphan mark; an ordinary purchase on an assignment's day left alone; the key's stability; seven
  unreadable true-day values; an ordinary sale; another desk's row and an unassigned row; a partial assignment of 13
  contracts). `_s170/perturb.sh` six perturbations, each failing the suite, the control passing. **Against the real
  file:** the Alphabet assignment now reads "2026-11-05 GOOGL 2026-11-20 PUT 335 x1 assigned -- already booked in HELM"
  where it had been a REPORT (the file's 11-06 against HELM's close date of 11-05); reader against reader unchanged (59
  trades both sources carry, every field matches); at a cutoff on the switch date the plan still proposes 0 items.
- **The two-sales case is NOT a reader difference (settled 2026-11-30).** When one contract is sold twice the Book keeps
  the sales as separate rows where HELM holds them as one position. Field by field the Book's rows are identical to the
  download's (days, sizes, prices, commissions, fees), so the booker gets the same input and cannot behave differently.
  Probes: two rows of one order on one day group into a single position at the weighted average price, as the download
  reader does; two sales on different days, neither booked yet, plan as two opens in one run, the same as the download
  reader, with the add-on path applying at the second run. The REPORT on the old case is a replay artifact and **both**
  readers raise it today.
- **Russ's decisions, 11:26 ("go your lean").** (1) The side-by-side dry runs start today and run after every import.
  (2) **The target switch date is Monday 7 December** -- pushed to the 14th if the week is too quiet to show an ordinary
  open and close agreeing both ways, and no later than the start of January. (3) The bar: one open and one close
  identical both ways, nothing unexplained. (4) The download reader stays in place, dormant, so the switch can be undone
  the same day. (5) **An assignment is dated the day it happened, not the day Fidelity posted it -- the Book's true day
  wins.** That closes the open item carried from s169b.
- **The daily dry run: `cd ~/Projects/helm && python3 _s170/daily_dryrun.py`** -- both ways in, the same cutoff, the same
  book, item by item, on a `VACUUM INTO` copy; applies nothing, writes `_s170/dryruns/YYYY-MM-DD-HHMM.txt`, exit 0
  agreed / 1 differs / 2 a side unreadable. **First run 11:29: agreed from the watch date on.** It counts differences
  from a watch date (2026-11-30) because a row read from the Book carries a different key from the same row read from a
  download -- deliberately, so the two sources are told apart -- so every historical row in the Book's file re-plans and
  comes back "already booked". It books nothing, but it is a long list: **at the switch, set the import's cutoff to the
  switch date** (tested: 0 items).
- **Not committed (s170):** helm `_s169b/bookfills.py` (and its `.bak-20261130-s170`), `_s170/` (patch_truedays.py,
  verify_truedays.py, perturb.sh, daily_dryrun.py, NOTES.txt, CHECKSUMS.txt, dryruns/), `_records/HELM-handover.md`,
  `_records/HELM-handover-history-2026-11-27to29.md` (new), `_records/HELM-standing-rules.md`. Nothing in the live engine
  changed this session, so no restart is owed by s170 -- **but `helm restart pg` from s169/s169c is still unconfirmed.**
- **Next:** run the dry run after every import this week; install the reader once the week is clean (one open, one close,
  nothing unexplained), with the cutoff set to the switch date; then **step 3, the put and spread list redesign**, which
  is otherwise next in the build order.
- **Open with Russ:** whether the account's own text is corrected to the three-times buy-back reading and the
  two-of-three shape (with the Book) · whether the two-of-three should simply read "close below break-even" · the
  hard-to-borrow walk-through, still owed · the put list's "1 contract fit the limits" wording slip (not touched) ·
  whether the Book's journal should name the desk on the two August Lam rows, which are HELM's and sit unassigned.

