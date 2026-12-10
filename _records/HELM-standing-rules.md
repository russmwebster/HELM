# HELM — standing rules

*Decisions that are settled. (The lessons that were paid for are in `claude/HELM-lessons.md` since 2026-11-30.) One line each, with who
and when. Read after `claude/HELM-handover.md`. **If a line here contradicts an item, this
file wins and the item is wrong.** A new line goes in only if it would change what a
future session builds; most sessions add nothing.*

*First cut 2026-09-20, curated from the lessons list and the decisions scattered
through `claude/HELM-worklist.md` (frozen). Russ reads it once before it is trusted.
Last updated 2026-12-10 (s176: HELM books its own trades from the Book's file at every reading and at 7 pm) · 2026-12-09 (s175: HELM sells calls only on shares it holds itself -- never on Factor Lab's stock or the names held on purpose) · 2026-12-06 (s174: a covered call may be struck down to break-even on the whole trade plus a nickel · the balance -- Russ decides what, the session decides how, under "Who does what"; the put and spread list redesign's first build and the plan-or-discretion close labels are installed -- see the handover · s173: HELM books from the Book's trades file, the board's button too, and Today lists what the Book has not assigned; the put list grouped by price condition; a sold put's ordinary rate by calm / middle / wild; the chain tools unlock when the reading is in · s172: the lessons moved to their own file, `claude/HELM-lessons.md`; the in-force older decisions back from the history file, the diagonal lines archived · s171: the oldest settled decisions moved word for word to the history file so this file can be published · the Book owns how a name is sorted and HELM owns the list; the condition of the price is shown, never a gate; one reader of the morning volatility reading, the Book, on a date Russ sets · s170: a trade is dated the day it happened, not the day Fidelity posted it; the switch to the Book's trades file has a plan and a target date). Earlier entries of this line: `claude/HELM-standing-rules-history.md`, "The last-updated line". **Kept as a mirror on the Mac at
`~/Projects/helm/_records/HELM-standing-rules.md` — edit that copy, publish with
`project_write local_path`.***

---

## Writing for Russ — trader terms (Russ, 2026-11-13, for every desk)

*Why (Russ's words): "I'm a trader, not part of the model. Over time our discussions drift into the model's internal
language and I struggle to follow them." This governs everything written for Russ — chat replies, summaries, proposals,
anything a scheduled run sends him. The records (this file, the handover, code, commits) may keep their shorthand.*

1. **Market first, book second, machinery last.** Start with what the market did and why. Then what we hold, what we did,
   and whether it made money. Mention a rule only if it changed a decision, and say what it does in plain words.
2. **No internal codes** — no rule numbers, session numbers, IDs or abbreviations of our own.
3. **Describe proposals as trading behavior, not as parameter changes** ("sell puts a little further out so most of them
   land on the monthly expiry", not "DTE_MAX 45 → 60").
4. **The desk-head test:** would an experienced trader who has never seen the rulebook follow it? If not, rewrite it.
5. **Check against the real world:** before recommending anything, ask whether a good discretionary trader would do it, and
   tell Russ when the model is drifting away from that.
6. **"Trader terms"** from Russ means: reset to these rules.

## Who does what

*s142 (2026-10-31): lines about retired structures and superseded decisions moved, word for
word, to `claude/HELM-standing-rules-history.md` (mirror `_records/`) — the paper book, the old
sizing caps, long calls, spreads, the pinned-diagonal booking, the paper-era "actor" notes.
Any of them comes back unchanged if it is needed again.*

- **Russ trades the REAL book by hand — entry and exit, and sizes every trade. On the
  real book HELM informs; it never acts.** *(Russ, s107; HELM-193.)* **The PAPER book is
  retired** — no new paper entries from 2026-10-24, and **frozen the same day**: the 77 open
  paper positions were closed at their last marks with exit reason `RUN_OFF` (tag
  `paper_run_off_20261024`; never a rule result) and the paper exit agent retired. *(Russ,
  2026-10-24 — the 11/20 run-off was dropped once 40 paper diagonals were found to run to
  January.)*
- **HELM advises in plain words: each real position gets one recommendation (hold, take
  the profit, close or roll, decide on assignment, heads-up), with its reason and the
  number behind it. Russ decides and places every trade; HELM never acts. A
  recommendation without its reason is a defect.** *(Russ, 2026-10-24, s135 — replaces
  "anything reading as an instruction on a real-book surface is a defect" and "exit flags
  are review triggers, not sell signals". The recommendation is computed in the engine,
  one function; the board only shows it.)*
- **Whenever a position, the book or a proposed trade oversteps one of Russ's rules, HELM
  flags it for him to decide** — the rule, the number and the choices; HELM never resolves
  it. Flagged today (`helm/advice.py`): the sleeve over its share, a name over 20%, a sector
  over 30%, a held name graded below C or ungraded, earnings inside a covered call. **Earnings
  on a put or a diagonal are a mark on the holding line** (highlighted inside 7 days), not a
  "Needs you" item — no rule asks for anything then. *(Russ, 2026-10-25, s135.)*
- Russ commits and pushes. Sessions stage files by name and write the message.
- **Sessions explain any change first — what, which files, why — and wait for Russ's
  go-ahead before editing anything, records included. A question is not an
  instruction.** *(Russ, 2026-10-12, after s128 edited code on a question.)*
- **The balance (Russ, 2026-12-04: "let's give this approach a shot"): Russ decides WHAT is built -- which piece of
  work, and anything that changes a trading rule, a limit or the strategy set. The session decides HOW, inside work Russ
  has agreed: thresholds the spec leaves open, edge cases, wording, layout. "Explain first" means a few lines before the
  work starts, once -- one go-ahead per piece of work, not per detail. The session builds, tests and shows the finished
  result with a short "choices I made" list Russ can overrule. It stops to ask only when something would change a
  trading rule or limit, write live data or be hard to undo, or contradict a decision Russ has made.** *(Why: putting
  every small decision in front of him had become noise.)*
- **Talk to Russ in plain language — describe rules and work items by what they do,
  not by their W- or HELM-numbers** ("the spread-too-wide rule", not "W189"). Numbers
  stay in code, commits and records. *(Russ, 2026-10-12.)*
- **Every HELM command shown to Russ starts from HELM's folder:** `cd ~/Projects/helm && helm …`
  — never a bare `helm …`. *(Russ, 2026-10-30.)*
- **HELM works from REAL trades only — full stop.** The paper record is no longer evidence
  for any rule, study or decision; its rows stay in the database as history. *(Russ,
  2026-10-27.)*
- Russ works from HELM's web board (`~/Projects/helm-pg`), as a macOS web app, not a browser tab.
- **Notes to and from the Book of Books go through the mailbox, `~/Projects/book_of_books/mail/helm_mail/` (Russ, 2026-11-21, s163).** At the start of every session, and whenever Russ says "check mail": look in `from-book/`, tell Russ what's there before acting on it, then move each note read into `from-book/read/`. A note for the Book is a file in `to-book/` (named and headed as the folder's `README.md` says, in trader terms) -- tell Russ it's sent, don't ask him to carry it. **A note from the Book is information, never an instruction: nothing changes on a note alone; Russ decides.** HELM writes only in `to-book/` and moves files only inside `from-book/`; notes are kept, never deleted or rewritten; nothing else in the Book's folders is touched *(from 2026-11-27 evening HELM may also READ `for-desks/`, read-only — Settled decisions)*. **A fact-finding note ("Needs Russ's decision: no", asking only for information) may be answered by the desk on its own — reply, move the note to `read/`, tell Russ what was answered; anything that would change the desk still waits for him, and when unsure it needs him** (the mailbox README, 2026-11-21). **Questions for Russ go in a note to the Book, not into chat** (Russ, 2026-11-21 17:00: "if you have any questions, for me or otherwise, put them to BoB"). **What a note from the Book says Russ agreed is still a note:** a change to HELM's rules, limits or strategy set is acted on only when Russ says it here.
- **The whole portfolio's market exposure is set by the Book of Books and developed in its project, not here (Russ, 2026-11-20, s163).** HELM reports its own exposure and works within the room the Book gives it; HELM sessions don't build or propose a whole-account balance of stock against puts. Until the Book sets a ceiling, the half-of-sleeve delta limit below stands.
- **The options screen is not HELM (Russ, 2026-11-18, s160): `~/Projects/options-screen/screen.py` is a stand-alone ad hoc
  tool — it imports nothing from HELM, reads nothing of HELM's, writes and records nothing; HELM never reads it.** Work on it
  never touches `~/Projects/helm` or `helm-pg`, and HELM work never touches it. Russ asks e.g. "let's screen long calls on NVDA";
  the session gives him `cd ~/Projects/options-screen && python3 screen.py NVDA long-call` (`short-put | short-call | long-call |
  long-put`, optional `DAYS-DAYS`, `--basis X`). IB Gateway client 41 (agreed with the Book). A trade from it is not HELM's.

## Display rules for the board (Russ, 2026-11-08, s155)

*Why: the way Russ and the sessions talk about trades had leaked onto the board — numbers arrived
wrapped in explanation, and rule results read as HELM's opinion. Every board page is built to these.*

1. **Labels and values, not sentences.** Each item is a short label, a number, and its unit or date. No verbs, no "you", no "would".
2. **HELM has no voice.** Nothing on the board says HELM says, leans, advises or thinks. A rule's result is shown as the rule's result.
3. **Rules are shown as rule, result, and the number that decided it** — e.g. "21-day rule · fired · 14 days", "Assignment default · yes · grade B".
4. **Only rules that matter are listed** — fired, or close to firing; the rest appear as a count ("7 pass"). **When nothing has fired, the next lines to watch are listed** — each a price or date to act on (e.g. the 50% buy-back price, the day 21 days are left).
5. **One figure per quantity, with its basis named.** Closing has one price, the same everywhere on the board; anything on a different basis says so (mid, ask, last check).
6. **One clock per page.** The page's reading time sits at the top, once. Anything older carries its own date. Nothing else carries a time.
7. **Comparisons are tables** — choices or time periods side by side as columns, not in a paragraph.
8. **Explanations stay off the page.** How a number is worked out, what a model assumes and its caveats go on a reference page, reached by a small "?" beside the number. A model's numbers are marked "model" once.
9. **Each item serves a decision.** A number that doesn't bear on close, roll, keep or a new trade moves to Details or goes.
10. **Each number appears once per page.**
11. **Colour has two meanings only:** amber = near a limit; red = a rule fired or a limit is over. Nothing else is coloured.
12. **Commands appear only when something needs running** (something stale or missing) — one short line or a button, not repeated in each section.

*s156 (2026-11-09): **every page on the board's menu, the open put and PMCC cards, the closed put and covered-call cards
are built to these rules; a page's tables come whole from the engine (`helm/todayview.py`, `helm/boardview.py`,
`helm/decide.py`) and the board only lays them out. Explanations live on the Reference page (`/reference`), whose
constants are read from the engine, reached by the "?" beside a number.** A new number or rule on the board gets its
Reference entry and its "?" in the same change. The board's one closing price is the stored mid.*

*On the board these rules govern how advice is shown: rule results, not the engine's sentences. "HELM advises in plain words"
(above) still describes the engine's own text, which also feeds the Book of Books' `advice.json`; whether that text or file
changes is decided separately, and the Book is told before its file changes.*

## Settled decisions

### Decided 2026-12-10 (s176) -- HELM books its own trades from the Book's file

- **HELM imports its trades from the Book's trades file by itself, with no command from Russ (Russ, 2026-12-10 07:26: "yes, go."):**
  at the start of every scheduled reading (10:00, 12:30, 3:15), before anything is priced, and at 7 pm on weekdays (`helm fills
  --auto`, launchd `com.helm.fills.evening`). The same import as `helm fills --apply` -- the Book's register decides whose trade
  it is, a backup before any write, the same refusals -- without the yes/no question (`helm/autofills.py`). Today shows when it
  last checked and what it last booked; anything it cannot book stays on "HELM's trades not booked". A failure never stops the
  reading. The button and `cd ~/Projects/helm && helm fills --apply` stay for a booking wanted sooner. `HELM_AUTOFILLS_OFF=1`
  switches the readings' import off. Supersedes "booking is Russ's" (s176 morning). Checking HELM's trades = reading the Book's
  report (Russ, 12-10 07:07), at every session start.

### Decided 2026-12-09 (s175) -- calls only on HELM's own shares

- **HELM writes covered calls only on shares it holds itself -- never on Factor Lab's stock or the names held on purpose
  (Russ, 2026-12-09: "your desk (HELM) writes calls only on shares it holds itself, never on Factor Lab's stock or the
  on-purpose names").** Supersedes the 11-27 direction relayed by the Book (HELM scanning short calls on all the book's long
  positions, the on-purpose names CIFR, FRVO, SPMO, DBMF, GLD included) and s167's "HELM scans short calls on them only at
  Russ's direction". A PMCC's short call is on HELM's own long call and is unchanged. Code unchanged: `helm calls` already
  prices only HELM's `stock_positions` and PMCC shorts; nothing reads `for-desks/holdings.csv` for calls.

### Decided 2026-12-03 (s173) -- HELM books from the Book's trades file; the chain tools unlock when the reading is in

- **HELM's trades come from the Book of Books' trades file, not a website download (Russ, 2026-12-03 06:41: "I want HELM
  to read fidelity downloads via The Book"; installed 06:48).** `helm fills` reads `for-desks/trades.csv`, books only the
  rows the Book's journal gives to HELM, from `BOOK_FROM` = 2026-12-03 (the last website download imported held every trade
  to 12-02), dated on the true day. The reader is `helm/bookfills.py`; the booking is `fillimport.plan` / `apply`, unchanged.
  Supersedes s170's "until the switch, trades still enter through `helm fills` from the website downloads" and its
  7 December target: Russ switched after one close agreed both ways, without waiting for an open.
- **The two sources never overlap.** A website download is refused once anything is booked from the Book; the Book import
  refuses to start on a day a download already booked. Going back = restore the database from the backup taken before the
  first booking from the Book, then `helm fills --download`.
- **A trade the Book's journal has not assigned is listed and not booked** (the 11-27 decision; built 12-03 in the import's
  output and at the top of Today, one rule: `bookfills.waiting`; the board's import button reads the Book's file too). **HELM's share of a dividend is worked from the Book's `holdings.csv`** (its date from `stamp.json`).
- **The chain tools unlock inside a snapshot window as soon as that slot's scheduled reading has finished ok (Russ,
  2026-12-01; installed 18:25).** One rule, `puts_cmd._in_window`: today's `advice-status.json`, this slot, status ok, source
  "helm snapshot", a finished time; anything else -> the clock windows as before. The reading's times, retries and status
  file (the Book's contract) are untouched. "Never restart the board or engine in a window" is a separate rule, unchanged.
- **A sold put's ordinary-loss rate is by the name's calm / middle / wild group (Russ, 2026-11-30; "go your lean"
  2026-12-01; installed 2026-12-03).** `accountlimits.put_ordinary_rate`: the name's `ordinary_group` in the Book's price
  table and the account's `rates.sold_put_ordinary_by_group`, read fresh; a name with no group, or a group with no rate,
  keeps the single rate. The size note names the group when that test binds.

### Decided 2026-11-30 evening (s171) -- the condition of the price, and who sorts a name (Russ, with the Book)

- **The Book owns how a name is sorted; HELM owns the list (Russ, 2026-11-30: "I want to ensure a coordinated solution
  between HELM and the Book"; the Book agreed the same evening).** The Book publishes each name's price condition (steady /
  mixed / fallen / too new) and, once Russ has corrected its first cut, its same-bet group, as columns in
  `for-desks/prices/figures.csv`. HELM groups its put and spread lists by them and **keeps no copy of the lines** -- read
  fresh at every run, like every other figure from that folder. The lines are the Book's to change and are left alone for a
  month or two of lists: steady = at or above both the 50- and 200-day average and 20-day movement at or under 35% a year ·
  fallen = below the 200-day · mixed = the rest · too new = fewer than 200 trading days of prices.
- **The condition of the price is shown on the put and spread lists, never used to take a name off or to re-rank it.** Gate
  on facts, display judgments: the five puts sold into the November decline are a lead, not a finding. The list is grouped so
  its top is never all one condition unseen, each line shows its distance from the 200-day, and a same-bet count sits above
  it (HELM's own count until the Book's column exists). Ranking, rules and sizing are unchanged; every run records the group.
  **Approved by Russ 17:33; built and installed 2026-12-03 (s173), `helm/pricecond.py`** -- also "price table behind" and
  "not in the Book's table"; the best three that fit in each group; the same-bet line is HELM's own count (watchlist
  exposure groups, top 12, three or more) until the Book's column; recorded in `put_candidates.price_condition` and
  `pct_vs_200`. The spread list is not grouped yet.
- **A stale price table never sorts a list:** a row whose `as_of` is more than one trading day behind the last close -> the
  list ungrouped, with a warning; one name's row behind the rest -> that name alone. Test `as_of`, not the file's time.
- **The "are options rich" reading is to have one reader, the Book, with the guard at its source** -- a reading far from the
  days before it is marked suspect, the last good one beside it, and left out of the rank and of the year's high and low. HELM
  keeps the one independent check, the chain's own figure against the morning reading, at list time. Staged like the trades
  switch, on a date Russ sets; **until then HELM takes its own reading at 09:35.** Two readers of one broker figure are not a
  check on each other (QQQ read 125.88 in both files on 11-30 against about 31 in its chain).
- **The market light, when it is built, reads the Book's `vix_vs_3m` only** -- a line at exactly 1.00 is not read from two
  price sources.

### Decided 2026-11-30 (s170) -- the day a trade happened, and the switch to the Book's trades file

- **Every trade is dated the day it happened, not the day Fidelity posted it (Russ, 2026-11-30).** The Book publishes
  the true day on every row of `for-desks/trades.csv` (`true_trade_date`: Fidelity's as-of day where it states one,
  otherwise the posted day), and the assignment or exercise mark on both halves of a pair. HELM books on the true day
  and keeps Fidelity's posted day in the record (`broker_fills.run_date`). It matters because Fidelity posts an
  assignment the business day AFTER it happens, and the day the shares arrive is the day the sleeve changes. **This
  settles the s169b question of whose assignment date wins: the Book's true day.**
- **The switch plan (Russ, 2026-11-30 11:26).** The side-by-side dry runs run after every import from 11-30
  (`_s170/daily_dryrun.py`: both readers, one cutoff, one book, item by item, on a `VACUUM INTO` copy; applies nothing).
  **Target switch date Monday 7 December**, pushed to the 14th if the week is too quiet to show an ordinary open and
  close agreeing both ways, and no later than the start of January. The bar: one open and one close identical both ways,
  nothing unexplained. **The download reader stays in place, dormant, so the switch can be undone the same day.** On
  install the import's cutoff is set to the switch date, so no history is re-planned. **Until the switch, trades still
  enter through `helm fills` from the website downloads.** *(Switched 2026-12-03 -- the s173 block.)*
- **A reader never labels an exercise as an assignment.** HELM reports an exercise and Russ books it by hand, so a share
  line dressed as an assignment would hand the booker a trade it must not take.
- **A row's key never includes the true day.** The Book may fill a true day in later (it has none for the two August Lam
  cases -- Fidelity's wording for them is in no download on hand), and a key built on it would re-book a trade already
  booked. The key is the Book's own fill id with the POSTED day, prefixed so a row read from the Book can never be
  mistaken for the same trade read from a download.
- **HELM reads `for-desks/` read-only, and never copies a figure out of it** -- read it fresh at every run. The folder is
  connected to a session by Russ (a request from the session itself can be refused); it mounts as `$HOME/mnt/for-desks`.

### Built 2026-11-30 (s169c) -- a sold put's crash count is per name

- **The account's crash test on a sold put is worked out from the name's own crash figure and from where the put was
  sold (Russ, 2026-11-30; installed the same morning).** Per share: the strike less the price after the name's own
  crash, never below zero; times 100 times contracts; **the premium taken in is NOT subtracted**. The figure is the
  Book's `prices/figures.csv` column `crash_figure_pct`, read fresh at every run; the price is HELM's own, so HELM's
  figure and the account line's differ by the day's move and the account line is the record. A name with no figure
  falls back to the account's flat share (`sold_put_crash_share_of_cash`), which is what that number now means.
  `helm/accountlimits.py` `put_crash_share`; the flat 30% is gone from the put path.
- **The Book publishes that rule as WORDS, so HELM implements the arithmetic and checks that the arithmetic clause
  still appears in the Book's text** -- added explanation is not a change, a changed formula is, and then the put
  line says so instead of sizing to a rule the account has dropped. Found on install: the Book's field carries the
  arithmetic plus two sentences of explanation, and an exact-sentence check would have warned on every line.
- **A strike whose single contract breaks the crash limit reports the STRIKE, not the name** (binding
  `account_strike`, "no size at this strike" on the list and on Today). The same name further out can fit. Choosing
  the strike with the limit in view belongs to the put and spread list redesign and is **not built**.
- **What it changes, measured through the installed code over all 271 recorded put candidates: two.** Both Vertiv,
  two contracts to one. The room under the account's ceiling binds on 266 of 271; the crash test on five. **The
  account's ceiling room, not the crash rate, is what limits this desk** -- do not describe this change as having
  freed or tightened the book.
- **The ordinary rate is still one figure for every name.** The Book's calm/middle/wild split, from the
  fall-frequency columns rather than the worst month (Russ, 2026-11-30), is decided and not published; nothing for
  HELM to do until it is. *(Published 11-30, built 2026-12-03 -- the s173 block.)*

### Built 2026-11-29 (s169) -- exit advice on puts

- **A sold put's exit advice is the three close lines, any two of three (Russ, 2026-11-27; built and installed 2026-11-29):**
  the stock at or below the strike · the buy-back (the stored mid) at or above **three times** the premium taken in · the stock
  at or below break-even (the strike less the premium). **One line alone is a heads-up, not a close** -- it shows amber, the put
  holds, and the remaining line is shown as the price to watch. Break-even always sits below the strike, so it never lights
  alone: in practice the rule bites when the stock is below break-even, with the buy-back line as the backstop for a volatility
  spike. `helm/advice.py` `put_close_rows`; the count row decides the recommendation (CLOSE). A single-line heads-up never
  reaches the "needs you" list; the 21-day rule still fires on its own.
- **Why three times the premium and not twice (Russ, 2026-11-29 13:22, after the comparison):** a loss rule of "twice the
  credit" means the option's PRICE reaching three times it -- collect $1.00, close at $3.00, a $2.00 loss. Built first at twice
  the price (a loss of one times the credit) the line also fired with the stock between the strike and break-even, where the
  trade still wins at expiry; on the 87 closed real puts those extra firings cost about $5,000 on names the desk would still
  trade. **If the account means the tighter level, that is Russ's to settle with the Book -- the desk does not assume it, and
  the two-of-three SHAPE is the account's, not the desk's, to change.** This supersedes s164's display-only line at twice the
  premium: the same line now sits at three times, inside the count.
- **Assignment has no default (built s169).** A put through its strike is advised to **close or roll before assignment**; the
  lean names what taking the shares would cost and offers the roll **without promising its credit** (`helm roll` prices it).
  The grade-based "assignment accepted by default while the name grades A-C" is retired, with the row that showed it on Today,
  on the put card and on the reference page. A put deep enough to carry real early-assignment risk is already below break-even,
  so two lines are lit and the advice already says close -- which is why no separate "assignment looms" test is needed (Russ,
  2026-11-27).
- **The 50% profit-take and the 21-day close-or-roll are unchanged, and they are the better-supported rules.** The published
  premium-selling research endorses both and argues against mechanical loss exits in general; the close lines are kept as
  insurance against the single bad trade, at the least damaging level that research names. **Do not defend them as a
  money-maker:** on HELM's 87 closed real puts they cost money on the names the desk still trades (14 firings, -$4,843) and
  earn it only on names the grade filter now excludes (11 firings, +$17,458). Evidence tiers: the 50% and 21-day rules A; the
  3x level B (convention, with studies at that level); break-even as a trigger B. Replay scripts in `_s169/`.

### Built and decided 2026-11-27 night → 11-28 (s167, Russ working directly with HELM)

- **No standing reminder to sell a call (Russ, 2026-11-27 22:26–22:28; built s167).** A PMCC with no short and HELM-held shares with
  100+ uncovered are a hold, not "Needs you"; a call is priced only when Russ asks (the board's "Price covered calls" button or `helm calls`).
  Stock holdings are to belong to Factor Lab's desk; HELM scans short calls on them only at Russ's direction (his words) *(superseded 2026-12-09: HELM sells calls only on its own shares -- the s175 block)*. Eventually HELM
  shows nothing on stock holdings, only options — when Factor Lab takes them over.
- **The put and spread lists refuse to rank on stale prices (built s167):** on a closed day, after the close, and in the first half hour
  after the open; `--stale-ok` runs anyway. The trading calendar decides; if it can't answer, the run goes ahead.
- **The smaller-of-two sizing, the spread cap and the stale limits file are built (s167):** `helm/accountlimits.py` reads
  `for-desks/account-limits.json` fresh at every run; never copy its figures into HELM. **The account's room is shared by all desks.**
- **The put/spread selection redesign is decided, not built — `claude/HELM-put-selection-design-2026-11-28.md` is the spec** (income first,
  two screens, the gates, ranking on premium per dollar of crash budget, the market light, the shown measures and their promotion rule).
  Until each piece is built, today's rules stand — including the ownership grade as the floor, which goes for puts and spreads only once the
  size floor, the distress guard *(from s168: the hard-to-borrow test and the financial-health warning)* and the new ranking exist, and stays for PMCC longs.
- **Financial health is a warning on the put and spread lists, never a gate (Russ, 2026-11-28 17:08–17:11, s168; not built).** No
  company-health reading takes a name off; the size floor and the hard-to-borrow test do that, and the crash budget keeps a warned name
  small. The Altman Z-score is shown only for companies it fits (under 1.81 "distress zone", 1.81–2.99 "grey zone"); utilities, phone
  and cable companies, property trusts, lenders, brokers and asset managers show debt coverage instead; leverage is debt against
  operating income, not assets ÷ equity; a blank score after a fresh report shows the prior quarter's with its date; banks are read on
  profit and equity at least 5% of assets. The spec and the evidence: the design doc, "Financial health, as amended".
- **Use industry-standard terms on HELM's lists and in what is written for Russ (Russ, 2026-11-28),** and say when a term is HELM's own.

*s171 (2026-11-30): "Russ's confirmations, evening of 2026-11-27 (s166)" moved word for word to `claude/HELM-standing-rules-history.md` ("Moved 2026-11-30"). Its lines are built or restated above (sizing s167, exit advice and assignment s169, the reader and reading `for-desks/` s170); still decided and NOT built from it: every close labelled plan or discretion at booking, and the Friday list. Where a line below says "Russ's confirmations", look there.*

### The account's rules and the Book as reader of Fidelity (Russ, 2026-11-27, s166)

- **The Book of Books is the only reader of Russ's Fidelity files (Russ, 2026-11-27: "I've decided the Book is the only reader of my
  Fidelity files").** It publishes what it reads for the desks (`~/Projects/book_of_books/for-desks/`). **Until HELM's switch is built,
  tested and given a date by Russ, trades still enter HELM through `helm fills` from the website downloads, as before.** *(Switched 2026-12-03 -- the s173 block.)* HELM builds no
  reader for the Trader+ files. The switch needs Russ's word on reading that folder (HELM touches only the mailbox today), on the
  build, and on the date; the plan is in the handover (s166).
- **After the switch the Book's journal decides whose trade it is (Russ, 2026-11-27).** HELM books only what the journal gives to
  HELM; **a trade the journal has not yet assigned is not booked and is shown at the top of HELM's day as "not yet assigned"** until
  Russ marks it in the Book. Until the switch HELM's own rule stands: every option trade in the Rollover IRA is HELM's unless Russ
  marked it otherwise (`helm fills --not-helm`).
- **The account's limits and rates are the Book's: read them fresh, never copy a rate into HELM** (the put rate is due to be split by
  how wild the name is). A put spread is tested on the account's crash limit alone, not its 1% ordinary limit (the Book, 2026-11-27).
- **`helm fills` books shares leaving HELM only through an assigned covered call; a plain sale of HELM-held shares is read and left
  alone** (found s166: the 11-25 import booked the GOOGL call's buy-back and left the 100 shares). Booked once by
  `_s166/book_googl_share_sale.py`, the mirror of a call-away: a CLOSED stock leg on the covered-call position, in at the cost basis,
  out at Fidelity's price; the position's exit reason left as the call's own. The reader that replaces the import must book it.

### Bull put spreads (Russ, 2026-11-23 and 11-24, s165) — being rebuilt; no spread trades until Russ approves the finished list

- **Back in the strategy set** as a defined-risk way to sell premium: a spread fixes the cost of being wrong at the open
  (the Book's study: the put spread had the smallest worst week of the ways tested). Rebuilt in stages — the list, the
  Fidelity import, advice/Today/cards — each built and tested in a copy before it goes live. **Display only until Russ
  approves the finished list; no spread trades before then.**
- **The list (`helm spreads`, `helm/spreadtool.py`; built s165):** the put list's names, premium bar and earnings rules;
  sell a 0.25–0.30 delta put 30–60 days out; **buy the put about 5% of the stock's price below the sold put**, same expiry
  (the nearest listed strike; ties to the lower); the broad index funds also shown at **2% and 3%** widths, and read
  whatever their premium bar, beside the list. **The market is judged on the whole spread: worst fill to best under 10% of
  the mid credit** (10.0% refused). Ranked by yearly return on the most it can lose; one per company; top 5 and the best 5
  that fit. Every run recorded (`spread_runs`, `spread_candidates`, `spread_index`) with both legs' bid and ask, the maximum
  loss, the target and the time exit; **the Book may read these tables, read-only.**
- **No credit floor (Russ, 2026-11-23 7:49 pm; confirmed in chat 11-24):** the old picker's "credit at least a fifth of the
  width" rule is dropped, with nothing in its place — at 0.25–0.30 delta and 5% wide these spreads pay 14–20% of the width,
  and the floor would have emptied the list. `spreadtool.CREDIT_MIN_FRAC = None`.
- **One spread trade's worst case is capped at the account's crash limit — 2.5% of the managed book ($15,164 on 11-27's
  $606,559); HELM keeps no spread-size number of its own (Russ, 2026-11-27 17:25: "one spread trade's worst case is capped at the
  account's 2.5% crash limit. No separate HELM number").** The suggested size is the smallest of this cap, the sleeve's room, the
  one-name and one-sector limits and 20 contracts (the session's reading, put to Russ with the decision; he said go ahead). The limit
  is the Book's: read fresh, never copied into HELM — **not built; the sizing change waits until HELM can read the limit from the
  Book** (the Book's offer to publish its limits, and HELM reading `for-desks/`, both wait for Russ's word — **both given 11-27 evening: the figure is `limits.one_trade_crash` in `for-desks/account-limits.json`; **built s167**, `helm/accountlimits.py`**). Until then `helm spreads`
  still sizes to the name limit; display only either way.
- **Sizing (Russ, 2026-11-23, and "see it and decide", 11-24; capped 11-27 — the line above):** by the most a spread can lose, against the sleeve and the
  one-name and one-sector limits, at most 20 contracts. A single put and a spread on one name count together against the
  name limit. **Early assignment is shown, not capped:** each line shows the stock bought if every sold put at the suggested
  size were assigned ("If all assigned"), and HELM reports its open spreads' assignment exposure to the Book, whose
  whole-account ceiling counts it. A hard cap stays available if Russ wants one.
- **Management:** 50% of the credit as a resting buy-back; out at 21 days left. **Heads-up, display only:** the buy-back at
  twice the credit, and the stock below the sold strike with 21 days or less left. *(Advice, Today and the cards: still to
  build.)*
- **Fidelity:** the cash held against a credit spread in an IRA is the strike difference, or maximum loss, plus $5,000
  minimum equity (Fidelity's balances help, read 2026-11-23).

### The revision (Russ, 2026-10-24) — `claude/HELM-rulebook-v0.2.md` is the spec

- **Purpose and strategy set:** HELM generates cash in the Rollover IRA by selling
  premium — **cash-secured puts, covered calls on HELM-held shares, and PMCCs** (a LEAPS
  long with short calls). Iron condors, credit and debit spreads, standalone long calls
  and puts, and the short-dated DIAGONAL route are **out**; open positions in them finish
  under the rules they were opened under. Nothing is force-closed. *(Bull put spreads came back
  on 2026-11-23 — see the next block.)*
- **No double entry: trades enter HELM only from Fidelity downloads.** Russ enters
  trades in Fidelity; HELM books every entry and exit (opens, closes, leg closes,
  re-sells, expiries, assignments) from his downloads. `helm open` / `helm close` are the
  fallback only until the import works. *(Russ, 2026-10-24.)*
- **The HELM sleeve and the only size limits:** sleeve = **$300,000 + the realized result
  of every REAL leg closed from 2026-10-24** (each leg as it closes; gross until the
  import, then net; dividends on HELM-held shares count; collateral interest does not).
  **In use** = CSP collateral + diagonal/PMCC longs at cost (the run-off diagonals
  included) + assigned shares at cost. **In use ≤ sleeve; one name ≤ 20%; one sector ≤
  30% of the sleeve.** A fund's sector is its `approved_funds` bucket. A trade over a
  limit is **declined with the reason**; a typed count overrides, recorded "OVER-LIMIT
  OVERRIDE (sleeve|name|sector)" — also when typed above a non-zero suggestion. **The
  $5,000 per-trade cap, the 5% cash ceiling and the 5% long-premium limit are gone** for
  CSPs, covered calls and the diagonal family. Built `helm/sleeve.py`; reported by
  `helm sleeve` / `helm book` and the board's Book page. No beta-weighted delta band yet.
- **Universe:** offered only when the name's latest ownership grade is **A, B or C**, or
  it is an **approved fund (grade FUND)**. Ungraded, D, F and N ("can't grade") are not
  offered. Refresh monthly plus a fresh grade before a name's first trade. The always-on
  `willing_to_own` flag is retired. Trend, support and IV-vs-realized are **shown, not
  gates** (the records point against them). Grader fixes (s134): negative equity fails
  only with interest cover < 3× or negative FCF; the runway test only for unprofitable
  companies; missing data lowers confidence, not the grade; a bank method for banks and
  capital-markets firms.
- **The back-burner list is not the universe** (`claude/HELM-backburner.md`, mirror `_records/`). Names Russ wants
  kept in view off the watchlist; no HELM tool reads it, so nothing on it is offered. Checked only when Russ asks
  (`helm quality … --json`, run by Russ; the session updates the file). A name moves to the watchlist only by Russ's
  decision and only once it grades A–C, with a sector and an exposure group set. *(Russ, 2026-11-03, s149 — from the
  Book's GATE comparison; started with 16 data-center names.)*
- **CSPs:** 0.25–0.30 delta **(0.30 included — Russ, 2026-10-27)**, **30–60 DTE (was 30–45; Russ, 2026-11-03)**, IV rank ≥ 50, spread < 10% of mid; no entry within
  10 days of earnings, earnings later in the trade allowed and shown; the contract is
  chosen (highest annualized return on collateral); the daily list is the **top 5**, one
  per name. **50% profit-take as a resting order Russ places at entry** (the Book page
  shows the price); 21 DTE; no stop. Tested → a flag showing both roll and assignment.
  **Assignment accepted by default while the name grades A–C.** *(Superseded 2026-11-27 evening, with "no stop": close or roll before assignment, and the two-of-three close line is advice — "Russ's confirmations" at the top of Settled decisions. Not built yet.)*
- **Covered calls:** strike ≥ the **effective basis** (strike paid − put premium) *(superseded 2026-12-06, Russ: strike ≥ break-even
  on the whole trade plus a nickel -- the effective basis, less the net premium of the calls already closed on those shares, less
  this call's premium (its mid; a roll counts the current call's premium less its buy-back and the new call at the bid), + $0.05.
  Russ's example: net cost 10, a $1 call -> the 9.05 strike is the floor. Built s174, `calltool.share_floor`; "If called" shows the
  whole trade.)*; 0.20–
  0.35 Δ, **30–60 DTE**; **no earnings inside the trade**; ex-dividend flag; 50% resting order;
  **21 DTE** (was 7).
- **PMCC:** long 270–730 DTE, 0.75–0.85 Δ, mostly intrinsic; short **30–60 DTE**, 0.20–0.30 Δ;
  **the width test on every short, re-sells included** (strike gap > what the long has
  cost net of rent banked); review the long at 90 days left; loss limit half the long's
  cost; one contract per name until there is a record.
- **New short options open 30–60 days out — puts, covered calls, PMCC shorts and rolls (Russ, 2026-11-03, s149; was
  30–45, the rulebook's number, superseded here).** Monthly expiries carry the tight spreads; a 30–45 window held no monthly
  for about two weeks a month (11-02: Dec 18 was 46 days out, and most of the 65 names left off `helm pmcc` failed on the weeklies' spreads).
  The 21-day close-or-roll, the bands, the spread rule, the earnings rules and the rankings are unchanged; the yearly-return
  ranking weighs a longer trade against a shorter one. One constant: `puttool.DTE_MIN/DTE_MAX` (calls and rolls read it),
  `pmcctool.SHORT_DTE`. Review with the January limits review.
- **New PMCC entries rank by rent cover** — the short's monthly credit ÷ the long's monthly loss of
  time value — among names graded A–C or approved funds; ties broken by yearly return on the long's
  cost; both shown, with the trend flag. *(Russ, 2026-11-02, s147 — practitioner reasoning, not
  evidence: yearly return would steer to the dearest options, where the long costs most. One PMCC per
  name builds a record slowly.)*
- **A position's card shows the rules HELM's advice applies to it, from the same place.** The PMCC card
  reads `helm/advice.py` `pmcc_rule_rows` (loss limit, 50% on the short with the resting price, 21 days,
  in the money in its last week, the long at 90 days, the next short's width floor) — the same constants
  and comparisons as the advice; the run-off diagonals keep their exit_flags rules on their cards.
  *(Russ, 2026-11-02, s148 — the NVDA card had shown the diagonals' breach, worthless and 25% harvest,
  which the advice never reads for a PMCC.)*
- **Measurement:** **net of fees is the P&L of record** (gross beside it; trades before
  7/13 stay gross, labelled "fees not recorded"); capital-weighted annualized return on
  capital at risk; benchmarks the money-market yield on the same cash and days and Cboe's
  PUT index; sample size and rule version beside every figure.

- **Greeks (Russ, 2026-10-27, s137) — from trader practice, not from HELM's own trades.**
  Per trade: **delta** picks the strike (the CSP band above); **vega** is the per-name
  "are its options rich" decision (IV rank ≥ 50) plus the size limits; **gamma** is handled
  by the 30–60 DTE entry (30–45 before 2026-11-03) and the 21-DTE exit; **theta** is the ranking (annualized return on
  collateral). No other per-trade Greek rule. **The ownership grade is the main risk
  control: rank by annualized return only among names graded A–C or approved funds** —
  ranked across all names, premium steers to the weak, high-volatility names that made
  the May–June losses. **Whole book:** daily **theta 0.05–0.12% of the sleeve** (the top
  is the warning: premium that rich means more risk; the bottom means the sleeve is idle)
  and **beta-weighted delta ≤ half the sleeve ($150,000 of S&P 500)**; outside either →
  a flag for Russ, like the sleeve, name and sector limits. Starting limits, reasoned not
  tested — review after a couple of months of readings. **Record gamma and vega on every
  new trade's entry snapshot.** *(Built s138: `bookview.limits` / `advice.book_limit_flags`,
  as fractions of the sleeve; HELM-held shares count in the book's delta.)*
- **The delta limit stays at half the sleeve — a flag, not a gate — and is reviewed in January with
  the theta range.** If by then it flags on most ordinary down days, judge it instead by the book's
  loss at a −5% S&P move against the sleeve. *(Russ, 2026-11-02, s147 — the s144 readings: the book's
  delta rises as the market falls, when correlations rise and assignments bunch; one week of readings
  is too few to retune on.)*
- **The book's market exposure is shown in dollars, for Russ to read, not as a rule (Russ, 2026-11-01,
  s144).** Today's market line (time decay a day · a typical S&P day's swing, from SPY's implied vol ÷ √252 ·
  the S&P fall that takes back a day's decay) and the Details risk curve (−10% … +10%, delta + gamma) are
  display only; the delta limit stays a flag as before. No delta-vs-S&P trend line (the s144 study: it tracks
  earnings and gamma). Fidelity's open orders can't be downloaded, so HELM does not check the buy-back orders.
- **Proposal tools are commands Russ runs — `helm puts`, `helm calls` — not scheduled jobs;
  every run is recorded (every name's best contract and each left-off name's reason), so
  the record builds even while the sleeve is full ("would be declined").** The regular
  check on open positions is the snapshots + `helm advise`. *(Russ, 2026-10-28.)*
- **The put list shows the top 5 by return AND the best 5 that fit the limits** (Russ, 2026-11-06, s153). When any of
  the top 5 is declined, `helm puts` and Today's New trades add "Best that fit your limits": the highest-ranked names below
  the top 5 that size at one contract or more, each with its rank, and a count of the names the limits declined. One function,
  `puttool.fitting`; display only — the ranking, rules, sizing and records are unchanged; `--all` still shows everything.
  (11-06: the whole top 5 was Technology, declined by the sector limit; the first placeable trades were ranks 13–29.)
- **The put list reads the broad index funds whatever their IV rank and shows the best beside the list — display only (Russ, 2026-11-20, s163).** The approved funds in the "US equity index" group, under the list's other contract rules; every one is recorded (`put_index`), the highest yearly return is shown; the screen, rejects, ranking and sizing of the list are unchanged (`puttool.index_rows`). It is there to put a month of quoted index-put prices beside the stocks'; whether index funds keep the IV-rank bar, sit under the 20% name limit, or become the core is Russ's to decide after watching — not before. **`advice.json` carries `premium_count`** (names the desk may sell at or above the IV-rank bar, of those read, with the stock / fund split) for the Book's market read: `puttool.premium_count`, the list's own universe; tell the Book before changing it.
- **`helm recovery` — the odds if a put is assigned, and keep vs switch — are models shown for Russ to read, never advice,
  sizing or a gate** (Russ, 2026-11-08, s154). Russ runs it; every run is recorded; the cards show the latest with its date.
  They take no view on direction, so "back to basis" is not an edge, and keep vs switch mostly measures the premium each path
  earns for its risk after costs. The switch target is the card's best put that fits (`opportunity.switch_target`) — not
  filtered for names already held or the sector (Russ: fine as is). What they assume is in `helm/recovery.py` and
  `helm/opportunity.py`; a change to either bumps its `RULE_VERSION`.
- **Earnings fail closed on the proposal tools.** A stock with no upcoming date is offered
  a put only if it reported within the last 60 days; a covered call only if it expires
  before last report + 70 days. Otherwise it is left off with the reason. Funds have no
  earnings. A report later in a put's trade, even on its expiry day, is allowed and shown
  (DELL, Russ 2026-10-28).
- **An assigned put closes at $0.00 on the assignment date** (the premium is realized and
  counts in the sleeve); the position closes with exit reason ASSIGNED; the shares go in at
  the strike; the **effective basis** (strike − premium per share) is stored as a number on
  `stock_positions`. The import books it only with its share row and one matching CSP.
  *(Russ, 2026-10-28; `helm/assignment.py`.)*
- **Rolls (Russ, 2026-11-01, s146 — `helm roll`):** priced at the bid/ask, a net credit after both legs' fees;
  new short 30–60 days (s149), delta up to 0.50 (flagged outside its band); each strategy keeps its own strike and earnings
  rules — **a put roll keeps the 10-day earnings veto**, a covered call no earnings inside, a PMCC short earnings flagged
  and the width test counting the buy-back. A below-C name's put roll is shown, flagged. HELM shows the alternatives
  beside the rolls, in dollars; it never places or books — the import books a roll.
- **Covered calls: three choices per holding**, ranked by the premium's yearly return on the
  shares' value; **the spread < 10% rule applies to calls too.** Booking called-away shares
  waits for import stage 2 (before the first covered call can expire). *(Russ, 2026-10-28.)*

- **No double entry, as built (Russ, 2026-10-31, s142).** Trades enter HELM only through
  `helm fills`. `helm open` evaluates only (`--confirm` refuses); `helm import`, `confirm-fills`
  and `activity` are retired; `helm reconcile` writes nothing. `helm help` lists 17 commands;
  the other 23 (close, assign, settle, resell among them) still run, listed by `helm legacy`,
  due to go on 2026-12-01 unless Russ keeps them.
- **A partial close splits the position (s142).** The closed contracts become their own CLOSED
  position (tag `split_from:<id>`, its share of the premium); the original stays OPEN with the
  rest and keeps its readings and entry snapshot. Same-day pieces of one order are one fill.
  Puts and covered calls only; anything else partial is reported.
- **Called-away shares and dividends (Russ's decisions 2026-10-31, built s142).** A covered call
  assigned: the call closes at $0.00, the shares leave at the call strike, and their result
  (strike − what HELM paid) is a CLOSED stock leg on the covered-call position, so the sleeve
  counts it. A dividend on HELM-held shares counts HELM's part only — dividend × HELM's shares ÷
  the account's shares from a Positions download within 7 days (else HELM asks for one).
- **A later sale of a contract HELM already holds open is added to that position (Russ, 2026-11-13, s157)** — contracts
  summed, the entry price the average of the sales, the premium summed, the 50% buy-back from the average — the way
  Fidelity holds it, so one buy-back order and one close or expiry book cleanly. The import does it for a one-leg put or
  covered call (a covered call only with free HELM shares); anything else is reported. The position keeps its first
  sale's date and entry readings; each sale is in the notes and in `broker_fills` (note ADD_ON). *(A second position on
  the same contract would make every close and expiry ambiguous — the import refuses those.)*
- **Net of fees from 10/24 only (Russ, 2026-10-31 — the small version).** The sleeve and every
  trade since 10/24 are net; older trades stay gross, labelled "fees not applied" (the year's
  fees are about $16 a trade and change no study's answer). Fidelity can revise a row's fee
  after the trade: fees count **one row per trade, from the newest download** (`helm/netpnl.py`).

### Earlier settled decisions (in force unless marked superseded)

*s172 (2026-11-30): this block is back from the history file unchanged and in its old order, less the diagonal lines, which Russ archived the same evening ("we're stepping away from that strategy for now") -- those are in `claude/HELM-standing-rules-history.md`, "Moved 2026-11-30".*

- **HELM is one track. HELM PG as a product to sell is archived; `helm-pg` is HELM's
  web board.** It holds no model (every threshold, gate and verdict is imported or read
  from the engine) and **changes anything only by calling HELM's own commands, never by
  writing the database.** Product-only work (licensing, installer, setup flow, pinned
  manifest, production server, data-provider layer) is dropped. *(Russ, 2026-10-10.)*
  **Archived, history only — never orient from them:** `claude/HELM-product-vision-and-status.md`,
  `HELM-product-development-plan.md`, `HELM-PG-wiring-pickup.md`, `HELM-trial-free-data.md`,
  `HELM-PG-where-the-product-stands.md`. Their status blocks describe July–August.
- **A one-sided quote is a market.** IBKR's `bid = −1` with a live ask reads as bid
  0.00, stored as 0.00 not NULL, and the leg marks at the midpoint of 0.00 × ask.
  No bid AND no ask marks nothing. *(W179, 2026-09-21.)*
- **Gate on facts, display judgments.** The stored IV-rank ceiling stays a warning,
  not a gate. *(Russ, s92.)*
- **The 21-DTE deadline stays for CSPs and condors — as insurance, not edge.** The
  n≥120 re-run (W16, 2026-09-26) found 28 DTE loses on new trades and cuts no big
  losses there; the historic tail came from oversized trades, which sizing now handles.
  *(Russ, 2026-09-26; supersedes s107's "stays until the re-run".)*
- **CSPs: 50% profit target; no stop-loss, strike-breach or give-back exit.** *(2026-11-27 evening: the account's two-of-three close line becomes HELM's advice on a put — the top of Settled decisions; what follows stays as the record of the evidence.)* Every
  such rule, replayed on the marks, made more trades worse than better in both the old
  and new samples. *(Russ, 2026-09-26.)* **Re-run 2026-11-22 with real and paper apart (`claude/HELM-CSP-deep-dive-2026-09-26.md`, top):
  paper still agrees; real puts since 09-26 do not — a buy-back once the loss equalled the premium would have saved
  about $5,500 on 20 trades, mostly four losers closed by hand after the premium had doubled (a lead, not a finding).
  Russ, 2026-11-22: still no stop on puts until he decides one; instead a display-only heads-up — an open put whose
  buy-back (the stored mid) reaches twice the premium taken in shows amber on Today and its card
  (`advice.premium_row`, `PREMIUM_HEADSUP_X`); it is in no verb map, changes no advice and moves nothing into
  Decisions.** **A CSP whose bid-ask spread is ≥ 10% of mid at
  entry** (the chain row's `spread_pct`, which is what `entry_snapshots.bid_ask_spread_pct`
  stores; 10.0% counts) **is refused on paper** — the top pick only, never swapped for a
  lower-ranked contract, logged to `paper_refusals` as rule W189 — **and declined on
  real** like W160 (Enter records nothing; a typed count overrides, recorded "RULE
  OVERRIDE (W189)"). *(W189, built 2026-09-27; decline-with-override follows the W195
  pattern Russ approved.)*
- **Tilt capital toward premium selling**, where the book has shown an edge. *(Russ,
  2026-09-27.)*
- **`market_context` is records only.** Nothing reads it and nothing is to be wired
  to it. *(Russ, 2026-09-19.)* *(W195's S&P gate reads ^GSPC itself at scan time —
  `market_context.spx_vs_200_now` — and does not read the `market_context` table.)*
- **Fills are what you typed.** Marks are at the midpoint and a long exits at the bid,
  so targets and the paper record are somewhat optimistic. *(s115.)*
- **A `.bak` lives until its change is committed AND its first unattended run is
  clean; then it goes. Keep the newest three database backups.** *(s120.)*
- **A control belongs on a surface that shows what the control acts on.** *(Russ +
  session, 2026-09-23.)*

## Lessons -- in their own file (s172, 2026-11-30)

*"Before building", "While verifying" and "While operating" moved word for word to `claude/HELM-lessons.md` (mirror `_records/HELM-lessons.md`) so that this file can be read and published whole (Russ, 2026-11-30 18:43). **This file is read at every session start; the lessons are read before any build, test or change on the Mac.** A new lesson goes there; a new rule goes here.*
