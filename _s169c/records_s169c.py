import os, sys
R = os.path.expanduser("~/mnt/helm/_records")
E = []
def edit(fn, pairs):
    p = os.path.join(R, fn); s = open(p, encoding="utf-8").read()
    for old, new in pairs:
        if s.count(old) != 1:
            E.append((fn, s.count(old), old[:70])); continue
        s = s.replace(old, new)
    return p, s

SR = '''## Settled decisions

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

### Built 2026-11-29 (s169) -- exit advice on puts'''

sr = edit("HELM-standing-rules.md", [
    ("Last updated 2026-11-29 (s169:",
     "Last updated 2026-11-30 (s169c: a sold put's crash count is per name and per strike, not a flat share of the cash · s169:"),
    ("## Settled decisions\n\n### Built 2026-11-29 (s169) -- exit advice on puts", SR),
    ("""- **Re-measure the item first, and expect it to change what you build.** It has""",
     """- **Measure on the record, not on an example you construct.** 2026-11-30: four rounds of impact arithmetic were
  done on an invented strike "5% below the market" while 271 strikes the desk had actually proposed sat in
  `put_candidates`. Every round shrank the estimate; the real strikes (median 6% out, and 9% on the volatile names)
  reduced it to two rows. The desk records every run for exactly this reason -- an impact claim comes from those
  tables or it is not a claim. **State an impact's falsifier with it** ("this reverses if the real strikes are
  further out than X"), so one check settles it instead of four.
- **Re-measure the item first, and expect it to change what you build.** It has"""),
])

HO = '''## s169b-c (2026-11-30, Monday) -- the crash count per name (installed), the Book's trades reader (built, not installed). **Start the next session here, then s169.**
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

## s169 (2026-11-29, Sunday) -- put exit advice built, checked against trading practice, installed.'''

ho = edit("HELM-handover.md", [
    ("*Last updated 2026-11-29 (s169:",
     "*Last updated 2026-11-30 (s169b-c: **a sold put's crash count is per name and per strike, installed; the reader for the Book's published trades file built and tested, not installed; Russ settled the crash-count questions and the buy-back line with the Book**). Before that: 2026-11-29 (s169:"),
    ("## s169 (2026-11-29, Sunday) -- put exit advice built, checked against trading practice, installed. **Start the next session here, then s168.**", HO),
    ("## Current state (11-20 15:15, from the Today copy and the book)\n- **11-29 (s169):**",
     "## Current state (11-20 15:15, from the Today copy and the book)\n- **11-30 (s169b-c):** book unchanged -- PMCCs ABBV, CVX, NKE; no puts, spreads or shares; last reading Fri 11-27 12:30, last import Wed 11-26. The per-name crash count installed; the Book's trades reader built, not installed; five files and `_s169b/`, `_s169c/` uncommitted.\n- **11-29 (s169):**"),
])
if E:
    print("REFUSED:", E); sys.exit(1)
for p, s in (sr, ho):
    open(p, "w", encoding="utf-8").write(s)
    print("written %-26s %d lines" % (os.path.basename(p), s.count("\n") + 1))
