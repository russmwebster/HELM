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
