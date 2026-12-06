# HELM — lessons

*Lessons that were paid for: what to check before building, while verifying and while operating. **Read this before any
build, test or change on the Mac.** Moved word for word from `claude/HELM-standing-rules.md` on 2026-11-30 (s172; Russ, 18:43)
so that both files can be read and published whole. The rules file is read at every session start and wins where the two
differ. A new line goes in only if it would change what a future session builds. Lessons about retired things (long calls,
the old flags, `helm settle`, the Chrome bridge) are in `claude/HELM-standing-rules-history.md`. **Kept as a mirror on the Mac
at `~/Projects/helm/_records/HELM-lessons.md` — edit that copy, publish with `project_write local_path`.***

---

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
- **Check a proposal against trader practice as well as the literature.** The
  academic pass said "avoid strength"; traders and the 52-week-high research said
  "strength is fine, chasing a spike is not" — the distinction the first draft missed.
  *(s122.)*

## While verifying

- **Compare the rows, not the wording, before believing two sources differ.** 2026-11-30: the
  "the Book keeps same-contract sales apart where HELM merges them" worry read as a reader fault for two sessions. Field
  by field the Book's rows are identical to the download's (days, sizes, prices, commissions, fees) and BOTH readers
  raise the same report on that trade -- it was a replay artifact, because the booker matches against what is open now.

- **A patch script's own checks run in `/tmp`, never beside the live file.** The device shell cannot delete: s173's
  first install compiled its check copy next to `helm/cli/puts_cmd.py`, failed on cleanup, and left two temp files in the
  live folder (moved to `_to_delete/`). Any scratch file belongs in a `tempfile.mkdtemp()` folder. *(s173.)*
- **A harness that books a new position needs a home folder holding `.helm_profile`** (the account id), as the board on a
  copy does: without it the open fails on a foreign key and reads like a booking fault. *(s173.)*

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

- **A figure from the Book in this project's records is that day's figure, not today's.** s174 opened by repeating the
  handover's "20% ceiling" to Russ; the Book's file said 40%, and that change was the whole reason the room had jumped. Read
  any account figure from `for-desks/` before saying it. *(s174.)*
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
- **IB Gateway refuses a second connection on a client number already in use** (it does not drop the
  first). **A HELM process that calls `helm.ibkr.get_ib()` keeps client 11 open until it disconnects**, so
  any later `check_connection()` in the same process is refused and reads as "IBKR not connected" — release
  it (`disconnect_ib()`) first. The scheduled snapshot runs on its own numbers 31–33 (`use_snapshot_ids()`);
  every other command uses 11–15, 17, 21, 99. A new number is agreed with the Book first. *(s141, 2026-10-31.)*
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
