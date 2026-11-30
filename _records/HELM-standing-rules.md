# HELM — standing rules

*Decisions that are settled, and lessons that were paid for. One line each, with who
and when. Read after `claude/HELM-handover.md`. **If a line here contradicts an item, this
file wins and the item is wrong.** A new line goes in only if it would change what a
future session builds; most sessions add nothing.*

*First cut 2026-09-20, curated from the lessons list and the decisions scattered
through `claude/HELM-worklist.md` (frozen). Russ reads it once before it is trusted.
Last updated 2026-11-30 (s171: the Book owns how a name is sorted and HELM owns the list; the condition of the price is shown, never a gate; one reader of the morning volatility reading, the Book, on a date Russ sets · s170: a trade is dated the day it happened, not the day Fidelity posted it; the switch to the Book's trades file has a plan and a target date · s169c: a sold put's crash count is per name and per strike, not a flat share of the cash · s169: a sold put's exit advice is the three close lines, any two of three, the buy-back line at three times the premium; close or roll before assignment, no grade-based default · s167: no standing reminder to sell a call; the put and spread lists refuse stale prices; the smaller-of-two sizing, the spread cap and the stale limits file built; the put/spread selection redesign decided, not built; industry-standard terms · s168, the same afternoon: financial health on the put and spread lists is a warning, not a gate). Earlier entries of this line: `claude/HELM-standing-rules-history.md`, "The last-updated line". **Kept as a mirror on the Mac at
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
  **Approved by Russ 17:33, not built at s171.**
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
  enter through `helm fills` from the website downloads.**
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
  HELM to do until it is.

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
  Stock holdings are to belong to Factor Lab's desk; HELM scans short calls on them only at Russ's direction (his words). Eventually HELM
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

### Russ's confirmations, evening of 2026-11-27 (s166) — decided here; the sizing lines built s167, the rest not built; until each is built HELM's tools behave as before

*Russ, in HELM's project, 17:38: "Confirmed, all seven" (the list the Book set out in `from-book/read/2026-11-27-1738-…`), and 17:46 "go your
lean" on the two sizing choices below. Where a line further down this file says otherwise, this block wins.*

- **The account's size is shown beside HELM's own on the put and spread lists, and HELM's suggested size is the smaller of the two**
  (shown: confirmed 17:38; the smaller: 17:46, on the session's lean — the account has about $34,600 of room against HELM's $259,800, so
  suggesting HELM's figure would suggest a size Russ has ruled out; it matches the spread cap). The account's figures are read fresh from
  `for-desks/account-limits.json`; how a put counts is in that file (`how_each_trade_counts`, `rates`) — check the arithmetic with the
  Book at the build. The put rate is due to be split by how wild the name is, so suggested put sizes will move when the Book does it.
- **A stale limits file (Russ, 17:46, on the session's lean):** `stale` empty → size as normal; `stale` not empty but the download is from
  the trading day before the last close → size, with the Book's sentence shown as a warning; older → no size suggested, the sentence
  shown. (The cap is 2.5% of the book, so a day moves it about $150; it goes stale fastest in a selloff, when the old figure is too
  generous.)
- **Assignment: HELM stops leaning to "take the shares" and advises closing or rolling before assignment; shares are taken only as a
  declared decision to buy.** Supersedes "assignment accepted by default while the name grades A–C". Whether covered calls on assigned
  shares stay with HELM is NOT decided — it is overtaken by Russ's "stock by one desk, options by the other" thought
  (`from-book/read/2026-11-27-1708-…`, seven questions, unanswered).
- **The two-of-three close line is shown on every open put and is HELM's advice on a put:** close when any two of three hold — the
  stock through the strike, the buy-back at twice the premium, the stock below break-even. Supersedes "no stop on puts" as advice (Russ
  still places every trade). **The proper replay (fills, each trigger alone) is run alongside as the re-check; the build does not wait
  on it.** The first-pass replay was mixed (s166: fired on 28 of 87, better 13, worse 15; −$21,192 → −$12,215, nearly all before
  mid-August; November's three puts about $1,750 worse) — Russ was told before and after he confirmed. The Book is told before
  `advice.json` changes.
- **Every close is labelled plan or discretion at booking, with the target and the "could lose" set at the open; a Friday list.**
- **HELM may read the Book's `~/Projects/book_of_books/for-desks/` folder, read-only** — the trades file, `account-limits.json` and the
  rest. HELM writes nothing there; everywhere else in the Book's folders the mailbox rule stands. (First read 17:40: `account-limits.json`
  `limits.one_trade_crash` 15163.98, `managed_book` 606559.23, `stale` not empty; `trades.csv` 522 rows; `stamp.json`.) The Book sends a
  note before any field is renamed, removed or moved.
- **The new reader (from the Book's `trades.csv`) is built in a copy; the test results come back to Russ before anything is installed.
  The switch date is set after a week of side-by-side dry runs.** Until the switch `helm fills` reads the website downloads as now.

### The account's rules and the Book as reader of Fidelity (Russ, 2026-11-27, s166)

- **The Book of Books is the only reader of Russ's Fidelity files (Russ, 2026-11-27: "I've decided the Book is the only reader of my
  Fidelity files").** It publishes what it reads for the desks (`~/Projects/book_of_books/for-desks/`). **Until HELM's switch is built,
  tested and given a date by Russ, trades still enter HELM through `helm fills` from the website downloads, as before.** HELM builds no
  reader for the Trader+ files. The switch needs Russ's word on reading that folder (HELM touches only the mailbox today), on the
  build, and on the date; the plan is in the handover (s166).
- **After the switch the Book's journal decides whose trade it is (Russ, 2026-11-27).** HELM books only what the journal gives to
  HELM; **a trade the journal has not yet assigned is not booked and is shown at the top of HELM's day as "not yet assigned"** until
  Russ marks it in the Book. Until the switch HELM's own rule stands: every option trade in the Rollover IRA is HELM's unless Russ
  marked it otherwise (`helm fills --not-helm`).
- *(Evening of 11-27: the two-of-three line, the assignment rule, the labels and the account's size were adopted — the block above; this line's second sentence no longer holds.)* **No test for "assignment looms" (Russ, 2026-11-27):** HELM builds none; the two-of-three close line speaks first. This settles the
  assignment test only — **the account's two-of-three close line, its size limits, its assignment rule and its plan-or-discretion
  labels are not HELM's rules until Russ says so here;** "no stop on puts" and "assignment accepted by default while the name grades
  A–C" still stand.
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
- **Covered calls:** strike ≥ the **effective basis** (strike paid − put premium); 0.20–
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

- **HELM is one track. HELM PG as a product to sell is archived; `helm-pg` is HELM's
  web board.** It holds no model (every threshold, gate and verdict is imported or read
  from the engine) and **changes anything only by calling HELM's own commands, never by
  writing the database.** Product-only work (licensing, installer, setup flow, pinned
  manifest, production server, data-provider layer) is dropped. *(Russ, 2026-10-10.)*
  **Archived, history only — never orient from them:** `claude/HELM-product-vision-and-status.md`,
  `HELM-product-development-plan.md`, `HELM-PG-wiring-pickup.md`, `HELM-trial-free-data.md`,
  `HELM-PG-where-the-product-stands.md`. Their status blocks describe July–August.
- **Diagonals stay in the model, as a rented long** — *for the three run-off real
  diagonals only (EQT, IBM, JPM; longs 12/18). New diagonal-family trades are PMCCs under
  the revision's rules (2026-10-24).* The long call is the asset; a
  short is sold against it, harvested, and the long waits as a plain long until the
  next short. *(Russ, 2026-09-21. Spec: W180.)* **A diagonal with no live short leg is
  a long call, and the long-call rules govern it.**
- **A LONG-ONLY diagonal's v3 percentages are the long's OWN move over its ORIGINAL
  debit, with no rent in them.** *(Russ, 2026-09-23.)* Rent would widen the stop with
  every harvest, which is a cap in reverse. Built into `exit_flags` (W180 step 5).
- **A leg added to an open position — a re-sold short — is live on its booking day only
  from its booking time; legs booked with the position are live all day.** *(Russ,
  2026-09-30 — W204, fixed in the rule, not in the chart.)* Day granularity had given
  re-sold shorts the long's mark on that morning's checks. The position's opening day is
  its legs' earliest `open_date`; `legs.created_at` is local time.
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
- **A diagonal shows BOTH legs' DTE.** *(Since W180 step 5, 2026-09-23: a diagonal's
  flags read the legs themselves — the short in SHORT ON, the long in LONG ONLY.)*
- **A diagonal card draws what the diagonal rule reads.** The W88 slice 5 panels take
  their readings from `exit_flags._legs`/`_diag_rows`/`_live_at`, never a second copy;
  a short with zero readings is a labelled grey band, never a guessed line. *(Russ,
  2026-09-30.)*
- **`market_context` is records only.** Nothing reads it and nothing is to be wired
  to it. *(Russ, 2026-09-19.)* *(W195's S&P gate reads ^GSPC itself at scan time —
  `market_context.spx_vs_200_now` — and does not read the `market_context` table.)*
- **Fills are what you typed.** Marks are at the midpoint and a long exits at the bid,
  so targets and the paper record are somewhat optimistic. *(s115.)*
- **A `.bak` lives until its change is committed AND its first unattended run is
  clean; then it goes. Keep the newest three database backups.** *(s120.)*
- **A breached diagonal may be closed WHOLE rather than re-sold.** *(Russ, 2026-09-23,
  on TSLA.)*
- **A control belongs on a surface that shows what the control acts on.** *(Russ +
  session, 2026-09-23.)*
- **Net rent banked = every short sale's credit minus every buy-back's cost, losing
  buy-backs included; a diagonal's effective cost = what the long cost − net rent banked.**
  Display only (the long's own rules keep its original price). *(Russ, 2026-10-01.)*
- **A diagonal's whole-trade stop is the LOSS LIMIT: the whole trade's dollar P&L at or
  below −half of what the long cost, in BOTH states.** It watches the money; the long's own
  rules (−50% stop, 20-point give-back, 21/7 days) watch the long against its original
  price. Replaced `pnl_pct ≤ −50` of the opening net debit, which mixed bases once a short
  was re-sold (AA "−72%" of $3,325 while $3,100 was in it). *(Russ, 2026-10-01; switch day:
  no new real flag.)*
- **The diagonal card is organised around the trader's questions, in dollars:** where I
  stand · what is asking for a decision · my moves · every dollar in and out · what the
  trade is · detail. Percentages only where a rule is defined in them, always with dollars
  beside. *(Russ, 2026-10-01, from three mockups; built in `thesis_diag.html`.)*
- **"Holding the long to keep renting it out" and "Holding for recovery" are legitimate
  reasons to keep a diagonal loss flag** — the card shows the test for each (rent vs decay;
  break-even against the expected move). *(Russ, 2026-10-01.)*

## Before building

- **Measure on the record, not on an example you construct.** 2026-11-30: four rounds of impact arithmetic were
  done on an invented strike "5% below the market" while 271 strikes the desk had actually proposed sat in
  `put_candidates`. Every round shrank the estimate; the real strikes (median 6% out, and 9% on the volatile names)
  reduced it to two rows. The desk records every run for exactly this reason -- an impact claim comes from those
  tables or it is not a claim. **State an impact's falsifier with it** ("this reverses if the real strikes are
  further out than X"), so one check settles it instead of four.
- **Re-measure the item first, and expect it to change what you build.** It has
  changed the build seventeen sessions running — on 09-27 a 9-year price test withdrew
  the session's own proposed long-call screen before anything was built; on 09-30 the
  re-measure showed the spec's "no readings" shorts were readable and found W204.
- **Re-read the constants, not your memory of them.** `TARGET_DEFAULT` was 25%, not
  the 50% an item assumed; that turned 8 flags into 11.
- **Find every reader of the thing you change** — the table, not the commands you
  happen to be thinking of.
- **Never save with `INSERT OR REPLACE` into a table other tables CASCADE from** (`positions`,
  `legs`, `checks`, `themes`). REPLACE deletes the row first, and the cascade deletes the
  children. `Leg.save` did this, so **every leg close wiped that leg's `leg_checks`**: 5,612
  rows in the s135 freeze (restored from its backup), and 161 of the 179 real option legs
  closed since 7/16 have no readings left. Fixed s135 to INSERT OR IGNORE + UPDATE, as
  `Position.save` already was. `Check.save` still REPLACEs; it is safe only because a check
  is never re-saved under the same id. *(2026-10-25.)*
- **Ten models map `SELECT *` into a constructor: `checks`, `entry_snapshots`,
  `iv_history`, `legs`, `lifecycle_events`, `pathways`, `settings`, `signals`,
  `themes`.** A new column on any of them breaks every path that builds the model.
  Check the list before any migration. *(W155.)*
- **A spec written by an earlier session is not authority to widen a decision the
  user has already made.**
- **A decision recorded in one line is narrower than the conversation behind it.**
  s123 built W160 from the standing-rules line, which named the one-contract decline
  for CSPs only; the conversation had also said a $16k one-lot long call "would have
  been a no." When a written rule and its source conversation could differ, check the
  archive/study doc — or ask — before choosing the narrower reading. *(2026-09-27.)*
- **Search the project before recommending a change.** `project_search` first.
- **The chain reader reads only strikes near the price** (`open_cmd.fetch_chain_from_ibkr`: ±3× the 14-day
  range) unless it is given a `strike_range`. On calm stocks that stops short of the bands: no 0.20–0.30
  short call on AAPL or XLE (s147), XLC/TGT/NVDA/VALE left off the put list with only a higher delta
  "nearest" (10-28 → 10-30). **Every proposal tool passes `helm/strikewindow.py`'s range, worked out from the
  stock's stored IV** (puts below the price, calls above, rolls always including the current contract;
  50% when no IV) — one function for `helm puts`, `helm calls`, `helm roll` and `helm pmcc`. *(s148.)*
- **The PMCC width test lives in one place: `helm/fillopens.py` `width_floor` / `width_test`.** The import, `helm advise`,
  `helm calls` and `helm roll` all call it; never write the arithmetic again. Three copies had grown; one let a strike
  exactly at the floor pass (a float: 62.900000000000006 > 62.9). *(s146, 2026-11-01.)*
- **A screen casts a wider net than its rules and applies the rules itself, so every
  rejection carries its true reason.** s138's put tool first borrowed `evaluate_contracts`
  with the rule band as its filter: an empty band read as "IBKR chain unavailable", fell back
  to Yahoo and was recorded "no live IBKR quote" — while IBKR was fine and the truth was
  "spread too wide" or "no 30–45 day expiry". A borrowed function brings its fallbacks.
- **A named contract is a record, not a selection.** `helm open --strike/--expiry` books a
  trade already made, so selection rules (strike window, delta band, entry DTE window) must
  never hide it; only the exchange listing and the money rules (spread, size, ceiling — each
  overridable, recorded) apply. Every filter between the chain and the pin is a place it can
  vanish: test the pin past each one. *(s130 strike window; s133 DTE window — JPM 11/20 at 28
  DTE was unbookable, 2026-10-23.)*
- **An insertion point is a decision.** Read the function's exits before choosing
  where to stand.
- **A `SELECT` with no `ORDER BY` is a decision made by insertion order.**
- **A gate that fires on a normal lifecycle state is not a gate, it is an outage.**
- **Name the mechanism from the code, not from a tool's output.** *(2026-09-21.)*
- **State the evidence tier when defending a number** — A (evidence), B
  (convention), C (folklore). *(HELM-129.)*
- **Before filling a never-written field, find every reader first.**
- **Do not assert a market fact you have not measured.**
- **A number that appears in three places was derived once.** Re-derive it where it
  is repeated, or say where it came from.
- **A rule written twice will drift, and the drift is silent.** When you find the same
  rule in two places, the fix is one module, not two patches. *(W181.)* **s123: the
  $5,000/trade sizing check was heading for a SIXTH copy — `suggest_contracts` plus
  four separate inline blocks in `display_spreads`/`confirm_spread`/`evaluate_condors`/
  `confirm_condor`/`display_condors`/`display_debit_spreads`, three of them hardcoding
  `0.05` directly rather than reading `risk_pct_per_trade`. One shared `helm/risk_cap.py`
  replaced all of them.**
- **A leg's P&L is not the position's.** *(W180 replay, 2026-09-21.)*
- **A long call's result is the stock's direction** (17/21 won when the stock rose,
  0/36 when it fell). **Test a stock-picking rule on years of stock prices, not on a
  few dozen option trades from one summer** — the summer's pattern (buying after a
  spike) did not hold over nine years. *(s122, 2026-09-27.)*
- **Check a proposal against trader practice as well as the literature.** The
  academic pass said "avoid strength"; traders and the 52-week-high research said
  "strength is fine, chasing a spike is not" — the distinction the first draft missed.
  *(s122.)*

## While verifying

- **Compare the rows, not the wording, before believing two sources differ.** 2026-11-30: the
  "the Book keeps same-contract sales apart where HELM merges them" worry read as a reader fault for two sessions. Field
  by field the Book's rows are identical to the download's (days, sizes, prices, commissions, fees) and BOTH readers
  raise the same report on that trade -- it was a replay artifact, because the booker matches against what is open now.

- **Build in a scratch copy, never in a live folder; send a file to `~/Projects/helm`, `helm-pg` or `options-screen` only after
  its tests have passed — never in the same step as the test.** *(s160, broken twice: a draft written straight into the live
  `helm/earnings.py` met Russ's command a minute later as a syntax error; a screen version was delivered alongside its own test
  run and didn't start. The working tree is production.)*

- **A harness handed code directories copies them through its own setup** (the `HELM_PYTHON` fix, the ignore list),
  never uses them as given: s157c's page harness did, and Today differed for that reason alone — a perturbation then
  "fails" for the wrong reason. Rerun the perturbations after fixing it. *(s157.)*
- **A harness that reads the CLI's words must set `COLUMNS` wide** (rich wraps at 80 and splits the
  phrase being looked for), and **space CLI runs a second apart** — the import's backup name and its
  IMPORT_RUN event id are stamped to the second, so two runs in one second collide. *(s142.)*
- **A table comparison must count a changed column set as a change**, not crash on it (`EXCEPT`
  needs equal columns; s142's `broker_fills.downloaded_at`). *(s142.)*

- **Start a test copy from a known state.** The live database moves under a harness: s154's "before any run" checks
  failed because Russ had run `helm recovery` that morning. Drop or reset what a live run may already have filled
  before comparing old and new. *(s154.)*
- **A write test compares EVERY table's rows, not only the ones the change is meant to touch.**
  The s135 freeze was tested on a copy against positions and legs and passed; it had deleted
  5,612 `leg_checks` rows. *(2026-10-25.)*
- **A command that has never been run has not been verified.** `VACUUM INTO` a copy,
  `HELM_DB=` the copy, run the real CLI, dump the rows.
- **Verify both ways.** Perturb the defect you most fear, confirm the suite fails;
  restore and confirm it passes; check the file is byte-identical after.
- **Run a perturbation with `python3 -B`.** A same-length `sed` edit inside the same second
  leaves the `.pyc` looking current, and the old code runs: s138's first delta break "passed"
  that way.
- **Aim a perturbation at a case the output can see.** A series that keeps one point
  per day hides an intraday defect whenever a later check that day overwrites it: W204's
  AA case passed with the fix switched off, EQT's (booked after the day's last check)
  failed as it should. *(2026-09-30.)*
- **A check on a copy must start from a fresh copy; run the unperturbed control
  LAST.**
- **A harness must say which code it loaded.**
- **START THE MODULE THE WAY PRODUCTION STARTS IT.** *(2026-09-23: 32 cases passed
  while every PG page was blank.)* *(s123: `helm-pg/app.py` re-run directly with
  `PORT`/`HELM_DB` overrides against a DB copy, same entry point production uses.)*
- **Test a cap at the edges, not only in the middle.** The s123 self-test passed
  20/20, but no case asked what happens when ONE contract already exceeds the cap on a
  non-CSP strategy — the one case the decision was about. *(2026-09-27, W201.)*
- **A new real-book flag changes every older harness that books a real trade.** W195's
  sleeve flag (the live real sleeve is over 5%) turned every real long call in
  `verify_w201.py` into a W194 decline; that harness now switches the W195 flags off and
  says so. *(2026-09-27.)*
- **A harness that runs `helm snapshot` must switch off `exit_alert`** — on the Mac it
  raises a real macOS notification (osascript). *(2026-09-27, `verify_w198.py`.)*
- **A refactor that replaces a line RANGE must diff the module's defined names,
  before and after.** *(2026-09-24.)*
- **A fixture that depends on live state breaks when the data moves, not when the
  code does.** *(Again 2026-09-30: `verify_w180_step6` fails 12 identically on old and
  new code — W205.)*
- **The harness is usually wrong before the code is.**
- **Assert the whole line, not a substring; assert on the parsed thing.**
- **A count of zero deserves a control. A uniform result deserves the same
  suspicion.**
- **Prefer counting events to summing dollars.** Report a sum four ways — sum,
  median, share, drop-the-top — before saying what it means.
- **Split every finding into the old sample and the new one before believing it.**
  s122: the 28-DTE "big-loss" benefit, the give-back-on-CSPs gain and the 15-point
  band each held in one half and failed in the other. *(2026-09-26.)*
- **A number is about a population, and the population is half the claim.**
- **A conclusion one week old is a claim.** Recompute from primary records.
- **A behaviour metric cannot answer a performance question.**
- **Any study that replays marks must trim `checks` to `closed_at`.** 15 paper CSPs
  closed 06-29 → 07-16 carry GOOD `checks` rows up to two weeks after close (the
  journal stopped doing this ~07-21). *(Found s122, 2026-09-26.)* **The same holds for
  `leg_checks`: the snapshot still writes rows for CLOSED legs (W185) — trim through
  `exit_flags._live_at`.**
- **A hand-copied payload needs a hash gate, not a length check.**
- **A rendered claim must name the input it read.**
- **Verify a new check against a day you already know is BAD.** Known-bad fixtures:
  07-29 (reboot) · 08-06/07 (outage) · 08-09 (Sunday) · 08-12 (broker outage) ·
  06-17 and 07-23 (sign-inverted rows). Known-clean: 08-11, 08-14.
- **Regime breaks — split any cross-month study on them:** 2026-07-27, 08-03, 08-05,
  08-11. Dirty days to exclude: 07-29, 08-06, 08-07, 08-12. June entries carry the DTE
  start-up fault. Full register: `claude/HELM-regime-break-register.md`.
- **A percentage needs one base.** A ratio whose numerator includes later cash (re-sold
  rent) and whose denominator does not (the opening debit) reads as "down X% from Y" and is
  neither. State it in dollars against a fixed reference. *(2026-10-01, AA.)*
- **A render harness reads more than the database copy.** PG's card nav (previous / next /
  "N of M on the board") comes from the live board cache; a baseline and a candidate rendered
  minutes apart differ there with no code change. Strip it before a byte compare.
  *(2026-10-01.)* **The cards' charts also draw their clipPath ids from a random number** (`ca21174`):
  normalise them too. *(s148.)*

## While operating

- **A thin proposal list is usually the calendar or the clock, not the reader** *(s149, 2026-11-03)*. Monthly expiries
  carry the tight spreads; weeklies in the delta bands often run 15–40%. When no monthly falls in the 30–60 day window
  (30–45 before 11-03), or a tool runs in the first half hour after the open, most names fail "spread 10% of mid or
  wider". The reader itself was tested: quotes read at 3 s equal those at 20 s (`_s149/spread_probe.py`). **Check first:**
  the expiries the shorts landed on (`*_candidates.short_expiry` / `expiry`) and the run's time. A gateway failure no
  longer hides as "no quotes": the tools record "not read: IB Gateway unreachable" and stop after 3 in a row.

- **The snapshot's timing is a contract with the Book of Books** *(Russ, 2026-11-05, s152)*. The installed
  `com.helm.snapshot.daily` runs through the Book's retry wrapper (`~/Projects/book_of_books/plumbing/retry-runs/run-with-retry.sh`):
  a slot whose `advice-status.json` says failed is retried every 5 minutes for 35 minutes. **Tell the Book before changing
  `advice.SLOT_WINDOW_MIN` (40), `advice-status.json`'s `ok`/`status` keys, or the slot times.** HELM owns the job file
  (refresh `launchd/` from `~/Library/LaunchAgents/` before any reinstall, or the wrapper is lost); the Book owns the wrapper.
  A retried run carries `RETRY_ATTEMPT` (1 = scheduled) and `RETRY_FIRST_START`; a manual run carries neither.

- **The handover and these rules are kept as a Mac mirror** in
  `~/Projects/helm/_records/`. At session end the handover (`HELM-handover.md`) is
  updated in place — what the desk is, where its files are, current state, open items,
  what to read first, readable in a minute — and published with `project_write
  local_path`, never re-typed whole and never as a dated copy. If the project copy
  differs from the mirror, someone edited it elsewhere: merge before publishing.
  *(Russ, 2026-09-30; handover replaces the live list and the checkpoint archive files
  2026-10-10.)* `HELM-live.md` is FROZEN at W209; W-numbers continue from W210 in the
  handover, never reused.
- **Status paragraphs are the least-checked claims in the project.** `0 0` after a
  fetch answers "pushed"; `git status --porcelain` answers "committed". Ask both.
- **Know what time it is before auditing a day.**
- **Never restart the engine 10:00–10:35, 12:30–13:05 or 15:15–15:50** — it killed a
  running snapshot through the shared client numbers. *(W103.)* *(s141: cause fixed — the snapshot runs on
  31–33; the rule is lifted only after a restart during a snapshot goes through cleanly, recorded here.)* *(From W198 the 10:00 and 12:30
  snapshot processes also run the paper exit pass, ~6 more minutes; still inside those
  windows.)*
- **The working tree on the Mac IS production.** A snapshot, scan or agent runs
  whatever is on disk, committed or not — an uncommitted change is live at its next
  run. *(Restated 2026-09-27 for W195/W198.)*
- **`helm restart pg` does not clear `.pos_cache.json`.** A change to how a ROW is
  built needs "Refresh marks" on each book, not a restart. *(W182.)*
- **Never hoist a `helm` import to module scope in `helm-pg`** — every PG page renders
  blank. *(2026-09-23.)*
- **`~/.helm/env` holds a live API key. Do not print it.**
- **Never touch `com.cots.*` or `cots.local:8765`.**
- **Never address a row by the tail of its id.** Leg-id suffixes are not unique.
- **A measurement that mutates a surface the user can see is not read-only.**
- **Save the script, or the re-run becomes a re-derivation.** Any study meant to be
  repeated needs a frozen `--selftest`, not a memory. *(s122 scripts are saved but not
  yet frozen with a self-test; `helm/risk_cap.py` ships with one from day one — s123.)*
- **`helm settle` prints every proposal and applies the batch on one `y/N`.** **`--date=D`
  settles legs that expired BEFORE D**, so one run dated the day after the latest expiry
  covers every earlier one; an expiry on D itself is not included. *(s135: the handover's
  "10-16, then 10-23" was two runs where one dated 10-24 was needed.)*
- **IB Gateway refuses a second connection on a client number already in use** (it does not drop the
  first). **A HELM process that calls `helm.ibkr.get_ib()` keeps client 11 open until it disconnects**, so
  any later `check_connection()` in the same process is refused and reads as "IBKR not connected" — release
  it (`disconnect_ib()`) first. The scheduled snapshot runs on its own numbers 31–33 (`use_snapshot_ids()`);
  every other command uses 11–15, 17, 21, 99. A new number is agreed with the Book first. *(s141, 2026-10-31.)*
- **Bridge rules:** `python3`, `git`, `helm` only · 45s timeout · responses truncate
  near 1,000 chars · **send plain readable `python3 -c`, and have the page JS return
  only `j.output`** · reading repo SOURCE is refused · a failed `open(path,'wb')` has
  already truncated the target · absolute paths only. *(s122: running a
  session-written script through the bridge was refused; ask Russ to run it.)*
- **Market data from here:** Yahoo is blocked from the cloud container and the device
  VM; IBKR's daily bars go back at least a year (s145: NVDA 10-20-2025 → 10-30-2026 on a
  one-year request; the old "at most 120 days" was wrong for daily bars) — enough for a 200-day average. **Longer
  history comes from `_s122/px/`, refreshed by Russ on the Mac.**
- **Device VM, s152: an audit harness needs `exchange_calendars`** — `pip3 install --target /tmp/pylib exchange_calendars`
  with `PYTHONPATH=/tmp/pylib`. Without it `market_calendar` fails OPEN: every weekday-or-weekend date reads as a session,
  the "previous audit" check finds no report for the Sunday before, and every replayed `helm audit eod` reads LOST — a
  verdict that hides whatever the harness is testing. Check a baseline day reads PASS before trusting a comparison.
- **Device VM, s163: `/tmp` does not survive the night** — the VM restarted and the tested trees, the harness and the scripts were gone before the install. Write harnesses, patch scripts and study scripts into `_sNNN/` as they are made (scratch TREES and DB copies stay in `/tmp`), and record the checksums of the files when their tests pass: a rebuilt file is the tested file only if its checksum matches.
- **Device VM, s146: run harnesses with `TMPDIR=/tmp`** — the session's TMPDIR is on a full disk, and SQLite's
  sort files for an `ORDER BY` over a big table fail there with "database or disk is full".
- **Device VM, s144:** its home disk can be full — put database copies in `/tmp`; install with
  `pip3 install --target /tmp/pylib rich flask` and run with `PYTHONPATH=/tmp/pylib` (s147: `--user`
  fails on the full disk); the board on a copy needs `~/.helm_profile` holding the account id
  (`get_active_account` reads it), or every page redirects to Setup.
- **Device-shell rules:** set `HELM_ROOT="$HOME/mnt/helm"` (without it `helm.config`
  falls back to a `~/Projects/helm` path that does not exist in the VM: "unable to
  open database file") · `pip3 install rich flask` first · it cannot delete · no git
  identity · clock is UTC · **a bare `git status` can strand `.git/index.lock` —
  `rm -f .git/index.lock` on the Mac before committing** · a `.bak` has no `.py`
  suffix, load it with `SourceFileLoader` · **a background process (e.g. a test server
  started with `&`) does NOT survive between separate device-shell calls — each call is
  its own sandboxed, unshared-PID invocation, so start it, use it, and stop it inside
  ONE call.** *(s123.)*
- **Sending a file from the session to the Mac: write it under a NEW name in the outputs folder each time, then check its
  checksum on the Mac.** s155: `device_commit_files` from the same outputs path delivered the previous version twice (the
  report said "written"); a fresh file name landed at once. *(s155, 2026-11-08.)*
- **The board's chain buttons run one at a time** — the put list, "Price covered calls" and "Run the PMCC search" share
  one lock (`helm_engine._chain_refusal`) because they share IB Gateway's chain reader (client 15); all three refuse in
  the snapshot windows. The PMCC search runs in a board thread (about an hour); a board restart stops it. *(s157.)*
- **The device shell never writes the live database.** `helm.db` is in WAL mode and open on
  the Mac; a write from the VM is unsafe. A write script is tested on a `VACUUM INTO` copy in
  the VM (dry run, apply, second apply must refuse, diff the tables), then Russ runs it on the
  Mac; the script backs up first and refuses unless the rows are exactly as expected.
  *(s130, CSCO backdate.)*
