# HELM — handover history, 2026-11-30 morning (s169b-c)

*Moved word for word out of `claude/HELM-handover.md` at the s171 checkpoint (2026-11-30), when that
file passed 60 KB. Nothing reworded, nothing dropped. Search it; don't read it through.*

---

## s169b-c (2026-11-30, Monday) -- the crash count per name (installed), the Book's trades reader (built, not installed).
- **Installed on Russ's word at 07:19 (s169c): a sold put's crash count is per name and per strike.** The account's
  crash test now uses the name's own crash figure from the Book's `prices/figures.csv` and where the put was sold,
  instead of a flat 30% of the cash; the premium is not subtracted. Five files, each backed up
  `.bak-20261130-s169c`: helm `helm/accountlimits.py`, `helm/puttool.py`, `helm/boardview.py`, `helm/todayview.py`;
  helm-pg `templates/reference.html`. Patch `_s169c/patch_crash_s169c.py` (dry run by default; its sentinel checks
  all four code files -- it double-inserted the reference entry once when only the engine was guarded). Checksums
  and the test record: `_s169c/NOTES.txt`.
- **What it changes: two of the 271 put candidates the desk has ever proposed.** Both Vertiv, two contracts to one.
  The room under the account's ceiling binds on 266 of 271; the crash test on five. Script: `_s169c/impact_s169c.py`
  (runs the installed code, not a copy of its arithmetic).
- **Two defects the build found in itself, both only visible against the Book's real files.** (1) The rule-text
  guard compared the Book's whole sentence and read its real field as a rewritten rule -- it would have put a false
  warning on every put line; it now compares the arithmetic clause only. (2) The patch's already-applied sentinel
  covered the engine but not the board. Both fixed, both pinned by tests.
- **Tests:** account limits 47 checks (13 new, then two more for the rule-clause check); the same **3 failures as
  the unpatched control** -- this VM has no trading calendar package, the install was blocked, so the stale-download
  session counting cannot run and is **unverified here**; put list, Today and advice self-tests all pass; five
  perturbations each fail the suite with the control holding; the board byte-identical but for the new reference
  entry, on the same database on the same day.
- **Owed before trusting the first live list:** the one line inside the put list that passes the name, strike and
  price has never run in a real `helm puts` -- it needs the gateway and market hours. Everything around it is tested.
- **Russ settled three things with the Book (s169b, the morning).** (1) A sold put's crash count moves to the
  per-name arithmetic. (2) The premium taken in is NOT subtracted -- the cautious reading. (3) The calm/middle/wild
  split for the ORDINARY rate comes from the fall-frequency columns, not the worst month; decided, not published.
  Also settled, in answer to the Book's one question: **HELM's buy-back line fires at three times the premium (a
  loss of twice the credit) and never closes a put on its own** -- the account's text is to carry both the price and
  the two-of-three shape.
- **Mail.** Read and moved: the Book's company-health page (the crash figure rule, where it is published, and the
  three questions), its answer on which field carries the rule, and its one question on the buy-back line. Sent:
  Russ's three answers, the buy-back answer with his words on record, and HELM now sizing per name. **`from-book/`
  empty at the checkpoint.** HELM may read `for-desks/` read-only; its folder is mounted elsewhere in the session VM,
  so `HELM_ACCOUNT_LIMITS` and `HELM_CRASH_FIGURES` need pointing at the mounted copies there (on the Mac both
  resolve natively).
- **Built and NOT installed (s169b): the reader for the Book's published trades file** (`_s169b/bookfills.py`,
  nothing imports it). It turns `for-desks/trades.csv` into the same shape HELM's Fidelity reader produces, so the
  booking logic is untouched. **Reader against reader: every field matches on all 59 trades both sources carry.**
  The Book's file is a superset (127 HELM rows 09-02 to 11-25 against HELM's 90 distinct fills; the extra rows are
  September and October trades in the retired strategies, booked by hand before the import was the only path) and it
  already tags its rows with HELM's own position ids (34 of the 35 it names). **With the cutoff at the switch date
  the plan proposes nothing, so the switch is a date and not a migration.** One defect found and fixed: Fidelity
  labels the share leg of an assignment "YOU BOUGHT ASSIGNED PUTS" and the booker finds the share row by that text,
  so the reader now derives the label from the facts the booker itself checks. Notes: `_s169b/NOTES.txt`.
- **What the dry-run week still has to settle (s169b):** replaying history is not a fair test, because the booker
  matches against legs open NOW; the Book keeps same-contract sales separate where HELM merges a later sale into the
  open position (PFE, 10 + 10); and **an assignment is dated a day later in the Book's file than HELM books it
  (GOOGL 11-06 against 11-05) -- one has to win, and it moves the day the sleeve changes. Russ's call, not built.**
- **Next: step 3, the put and spread list redesign.** The Book's `prices/figures.csv` (185 names) now carries much of
  what its screens were waiting on: average dollar volume for the size floor, the fall-frequency columns, the 50- and
  200-day averages for trend, three support levels, realized volatility, and the crash figure the new ranking needs.
- **Open with Russ:** the assignment date above · whether the account's own text is corrected to the three-times
  reading and the two-of-three shape (with the Book) · whether the two-of-three should simply read "close below
  break-even", a shape change that belongs to the account · the hard-to-borrow walk-through, still owed · a
  pre-existing wording slip on the put list, "1 contract fit the limits" where it should read "fits" (not touched).
- **Not committed (s169b-c):** helm `helm/accountlimits.py`, `helm/puttool.py`, `helm/boardview.py`,
  `helm/todayview.py`, `_s169b/`, `_s169c/`, `_records/HELM-handover.md`, `_records/HELM-standing-rules.md`;
  helm-pg `templates/reference.html`. Commands were given to Russ at 08:26. **`helm restart pg` not confirmed.**

