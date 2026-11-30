# HELM — standing rules, history

*Lines moved word for word from `claude/HELM-standing-rules.md` on 2026-10-31 (s142): decisions
about retired structures (the paper book, the old per-trade caps, long calls, spreads, the
pinned-diagonal booking) and decisions already marked superseded. Kept so the reasoning
behind today's rules can be found. **Nothing here is in force.** A line that is needed again
moves back to the current file unchanged. Mirror `~/Projects/helm/_records/`.*

## Who does what

- `book` is therefore also the actor field: a real close was a human, a paper close
  was a rule. The two books share an `exit_reason` vocabulary so they can be pooled —
  **but the same word means different things in each.**
- Rule-precedence questions were paper-book questions; with the paper book retired, a
  rule change is a change to what HELM TELLS Russ.
- Rule work has two possible products: a change to what the paper agent DOES, or a
  change to what HELM TELLS Russ. **Say which before building.**

## Settled decisions

- *(Superseded 2026-10-24: net of fees is now the P&L of record, from the Fidelity
  import — see the revision above. History: on 2026-08-26 a spec implemented fee capture
  as though decided and broke `helm close`; build net P&L from the import's fills, not by
  editing `helm close`.)*
- *(Superseded 2026-10-24 by "HELM advises in plain words" above.)* Exit flags were review
  triggers, not sell signals; the disposition is still a logged yes/no, never an
  auto-exit. *(s114/s115.)*

## Paper book

- **PAPER settles expiries by inference** from the last good expiry-day spot — OTM →
  0.00, ITM → intrinsic, within 1% of the strike or no mark → flagged. **REAL is
  asked, never inferred.** *(Russ, s110.)*
- **A paper leg with NO expiry-day mark settles from the official close**
  (`expiry.settlement_intrinsic`, yfinance) as an explicit fallback, and the ±1%
  guard cases settle the same way. *(Russ, 2026-09-20 — W177.)* **The guard that keeps
  W167 intact: the fallback WRITES `close_price`, and `settled_mark` keeps reading
  `close_price` first — so a settled leg still has exactly one value.**
- *(The paper rules in this list — inference settlement, the official-close fallback,
  hand-fired settlement, the paper exit agent — are history: the paper book was frozen on
  2026-10-24 and has no open positions. Their code stays.)*
- **Paper settlement stays hand-fired.** No agent, no tripwire. *(Russ, 2026-09-20.)*
  **Accepted consequence: every paper expiry Friday loses readings until a session
  runs `helm settle`, and the audit grades those days DEGRADED with the cause named.**
- *(Retired 2026-10-24 with the paper book: `PAPER_EXITS_RETIRED` in `paper_exit_agent.py`;
  the launchd job unloaded and its plist parked.)* **The paper exit agent decides after every snapshot, not once a day.** *(Russ,
  2026-09-27 — W198.)* **As built:** inside the snapshot process after the 10:00 and
  12:30 slots (any snapshot starting before 15:00 that covers PAPER); the scheduled
  15:35 run is the after-15:15 pass; a lock keeps two passes from overlapping; ledger
  note "after snapshot HH:MM"; off switch `HELM_W198_OFF=1`.

## Sizing

- *(Superseded 2026-10-24 by the sleeve limits above: the $5,000 per-trade cap and its
  one-contract decline (W160/W201), the 5% cash ceiling, the 5% long-premium sleeve
  (W194) and the long-call entry screen (W195, `lc-screen-v2`). Their code stays in
  `helm/risk_cap.py` / `helm/lc_screen.py` for the retired structures — long calls and
  puts, spreads, condors still size the old way until they are parked. Full text: this
  file's git history (`_records/`, before s134) and `HELM-archive-2026-09-27-s123*.md`.)*
  The long-call bar review is closed. *(Russ, 2026-10-27.)*

## Retired structures

- **The 20-point give-back line is the default exit on real long calls** (any that remain open). *(Russ,
  2026-09-27. Replayed on the real book: −$6,540 vs −$27,056 actual, 23 better / 6
  worse, consistent before and after the 25 Jul switch.)*
- **Credit spreads (bear call, bull put) close at 21 DTE, not 7.** *(Russ, 2026-09-26.
  The 7-day deadline's paper closes: 10 of 10 lost, median −363% of credit.)* **Only
  these two** *(Russ, 2026-09-27)*: the deadline is `strategy_settings.dte_exit_threshold`,
  one row per strategy, so changing it never moves condors, CSPs or covered calls.
  Switched on by `_s123/w192_apply.py` (W192), which refuses while an open spread sits
  inside the new window unless `--force`.
- **A REAL diagonal may be pinned from the chain, out of band**, booked as
  `MANUAL_PIN` with "PINNED OUT OF BAND" in its notes, permanently. *(Russ, s113.)*

## The last-updated line, as it stood on 2026-11-27 (moved word for word s167, when the file grew too long to publish whole)

Last updated 2026-11-27 (s166 evening: Russ's seven confirmations and two sizing choices — the account's size beside HELM's and the smaller suggested, a stale limits file, close before assignment, the two-of-three line as advice, labels, reading the Book's `for-desks/`, the new reader in a copy — none built; one spread trade's worst case capped at the account's 2.5% crash limit, no HELM number of its own — not built; s166: the Book of Books is the only reader of Russ's Fidelity files — HELM's side not built; no test for "assignment looms"; after the switch the Book's journal decides whose trade it is; the import does not book a plain sale of HELM-held shares). Before that 2026-11-24 (s165: bull put spreads back — the spread list's rules, no credit floor, sized by the most they can lose with the stock if all assigned shown; no spread trades until Russ approves the finished list). Before that 2026-11-22 (s164: the put exit replay re-run with real and paper apart; no stop on puts, a display-only heads-up at twice the premium). Before that 2026-11-21 (s163: the mailbox with the Book of Books, fact-finding notes answered by the desk, questions for Russ routed through the Book; whole-portfolio exposure is the Book's; the index-fund line and the premium count; the device VM's /tmp does not survive the night). Before that 2026-11-18 (s160: build in a scratch copy, a live folder gets a file only after its tests pass; the options screen is separate from HELM). Before that 2026-11-13 (s157: writing for Russ in trader terms — his rule for every desk; the import adds a later sale to the open position; the board's chain buttons run one at a time; a harness copies the code it is handed). Before that 2026-11-09 (s156: the board built to the display rules; explanations on the Reference page). Before that 2026-11-08 (s155: display rules for the board; sending files to the Mac under a new name). Before that 2026-11-08 (s154: the recovery and keep-vs-switch models are display only; start a test copy from a known state). Before that 2026-11-06 (s153: the put list also shows the best 5 that fit the limits). Before that 2026-11-05 (s152: the snapshot's timing is a contract with the Book of Books; an audit harness in the device VM needs `exchange_calendars`). Before that 2026-11-03 (s149: the back-burner list is not the universe; new shorts open 30–60 days out; a thin proposal list is usually the calendar or the clock). Before that 2026-11-02 (s148: the proposal tools read strikes from the stock's IV; a card shows the rules the advice applies; device-VM installs; random chart ids). Before that 2026-11-02 (s147: new PMCC entries rank by rent cover; the delta limit kept at half the sleeve, reviewed in January). Before that 2026-11-01 (s146: one width test; put rolls keep the earnings veto; TMPDIR in the device VM). Before that 2026-11-01 (s145: IBKR's daily bars reach a year, not 120 days). Before that 2026-11-01 (s144: the book's market exposure shown in dollars, display only; device-VM harness notes). Before that 2026-10-31 (s142: no double entry as built; partial closes; called-away shares and dividends; net of fees from 10/24; retired lines moved to the history file; two harness lessons). Before that 2026-10-31 (s141: a process that called `get_ib()` holds client 11; the snapshot is on its own client numbers). Before that 2026-10-30 (s140: HELM commands are shown with `cd ~/Projects/helm &&` in front). Before that 2026-10-28 (s138: proposal tools are commands, recorded; earnings fail closed; assignment accounting; three covered-call choices; book limits built; a screen casts a wider net than its rules; -B on a perturbation). Before that 2026-10-27 (s137: Greeks follow trader practice; quality is the main risk control; the book's theta range and delta limit). Before that 2026-10-27 (rank-bar review: real trades only; CSP band 0.30 included; long-call bar review closed). Before that 2026-10-25 (s135: never REPLACE a cascading parent; a write test compares every table; HELM advises in plain words and flags every rule overstepped; paper book frozen, paper exit agent retired; how `helm settle --date` reads its date). Before that 2026-10-24 (s134: the revision — rulebook v0.2 approved: strategy set, sleeve limits, paper book retired, universe, net P&L, no double entry). Before that 2026-10-23 (s133: a named contract is a record, not a selection). Before that 2026-10-14 (s130: the device shell never writes the live database). Before that 2026-10-12 (s129: plain language, no rule or task numbers when talking to Russ). Before that 2026-10-12 (s128: explain first, wait for the go-ahead). Before that 2026-10-10 (s127: PG archived as a product; the board is HELM's interface). Before that 2026-10-10 (s126: the handover replaces the live list). Before that 2026-10-01 (s125: net rent banked, the diagonal loss limit, the four-question
diagonal card, two keep reasons; one base per percentage; live state in render harnesses).

## Moved 2026-11-30 (s171), word for word, when the rules file again grew too long to publish (Russ, 18:37: "agree your lean on moving to the existing rules-history file")

*Nothing reworded, nothing dropped. The s166 block and the marked line are superseded or built; the "Earlier settled decisions" lines are still in force unless they say otherwise.*

### Russ's confirmations, evening of 2026-11-27 (s166) -- the whole block, as it stood in Settled decisions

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

### From "The account's rules and the Book as reader of Fidelity" (s166) -- the line that had marked itself superseded

- *(Evening of 11-27: the two-of-three line, the assignment rule, the labels and the account's size were adopted — the block above; this line's second sentence no longer holds.)* **No test for "assignment looms" (Russ, 2026-11-27):** HELM builds none; the two-of-three close line speaks first. This settles the
  assignment test only — **the account's two-of-three close line, its size limits, its assignment rule and its plan-or-discretion
  labels are not HELM's rules until Russ says so here;** "no stop on puts" and "assignment accepted by default while the name grades
  A–C" still stand.

### From "Earlier settled decisions" (September to 1 October) -- STILL IN FORCE unless a line says otherwise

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
- **Fills are what you typed.** Marks are at the midpoint and a long exits at the bid,
  so targets and the paper record are somewhat optimistic. *(s115.)*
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

### From "Before building", "While verifying" and "While operating" -- lessons about long calls, the W195 flags, `helm settle` and the Chrome bridge

- **A long call's result is the stock's direction** (17/21 won when the stock rose,
  0/36 when it fell). **Test a stock-picking rule on years of stock prices, not on a
  few dozen option trades from one summer** — the summer's pattern (buying after a
  spike) did not hold over nine years. *(s122, 2026-09-27.)*
- **A new real-book flag changes every older harness that books a real trade.** W195's
  sleeve flag (the live real sleeve is over 5%) turned every real long call in
  `verify_w201.py` into a W194 decline; that harness now switches the W195 flags off and
  says so. *(2026-09-27.)*
- **`helm settle` prints every proposal and applies the batch on one `y/N`.** **`--date=D`
  settles legs that expired BEFORE D**, so one run dated the day after the latest expiry
  covers every earlier one; an expiry on D itself is not included. *(s135: the handover's
  "10-16, then 10-23" was two runs where one dated 10-24 was needed.)*
- **Bridge rules:** `python3`, `git`, `helm` only · 45s timeout · responses truncate
  near 1,000 chars · **send plain readable `python3 -c`, and have the page JS return
  only `j.output`** · reading repo SOURCE is refused · a failed `open(path,'wb')` has
  already truncated the target · absolute paths only. *(s122: running a
  session-written script through the bridge was refused; ask Russ to run it.)*

### The last-updated line, the entries for s167 to s169c as they stood on 2026-11-30

s169c: a sold put's crash count is per name and per strike, not a flat share of the cash · s169: a sold put's exit advice is the three close lines, any two of three, the buy-back line at three times the premium; close or roll before assignment, no grade-based default · s167: no standing reminder to sell a call; the put and spread lists refuse stale prices; the smaller-of-two sizing, the spread cap and the stale limits file built; the put/spread selection redesign decided, not built; industry-standard terms · s168, the same afternoon: financial health on the put and spread lists is a warning, not a gate)
