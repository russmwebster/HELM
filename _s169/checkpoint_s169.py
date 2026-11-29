import os, sys
R = os.path.expanduser("~/mnt/helm/_records")
E = []
def edit(fn, pairs):
    p = os.path.join(R, fn); s = open(p, encoding="utf-8").read()
    for old, new in pairs:
        if s.count(old) != 1:
            E.append((fn, s.count(old), old[:60])); continue
        s = s.replace(old, new)
    return p, s

SR_BLOCK = '''## Settled decisions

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

### Built and decided 2026-11-27 night → 11-28 (s167, Russ working directly with HELM)'''

sr = edit("HELM-standing-rules.md", [
    ("Last updated 2026-11-28 (s167:",
     "Last updated 2026-11-29 (s169: a sold put's exit advice is the three close lines, any two of three, the buy-back line at three times the premium; close or roll before assignment, no grade-based default · s167:"),
    ("## Settled decisions\n\n### Built and decided 2026-11-27 night → 11-28 (s167, Russ working directly with HELM)", SR_BLOCK),
])

HO_BLOCK = '''## s169 (2026-11-29, Sunday) -- put exit advice built, checked against trading practice, installed. **Start the next session here, then s168.**
- **Installed on Russ's go at 13:26:** the three close lines as a sold put's exit advice, and close or roll before assignment.
  Nine files, each backed up `.bak-20261129-s169`: helm `helm/advice.py`, `helm/todayview.py`, `helm/boardview.py`,
  `helm/decide.py`; helm-pg `templates/put_card.html`, `put_closed.html`, `reference.html`, `thesis.html`, `today.html`. The
  patch is `_s169/patch_puts_s169.py` (dry run by default, refuses a tree that already carries it); a clean rebuild from the
  pre-session tree reproduces every installed file, and the installed files match the tested ones byte for byte.
  **Checksums and the whole test record: `_s169/CHECKSUMS.txt`.**
- **What changed at the desk.** A put closes when any two of three hold -- through the strike, the buy-back at three times the
  premium, below break-even. One line alone is amber, the put holds and the remaining line is shown as the price to watch. A
  put through its strike reads close or roll before assignment, and the grade-based assignment default is gone from the advice,
  from Today and from the cards. The 50% profit-take and the 21-day close-or-roll are untouched. **Tests:** `helm/advice.py
  --selftest` 87 checks (75 before), run from the installed tree; nine perturbations, each failing the suite, control passing;
  the board's Today, Book, Positions and Outcomes byte-identical; `advice.json` unchanged but for its timestamp (no open puts).
- **The check Russ asked for -- against trading practice, not just internally (13:00-13:25).** The published premium-selling
  research puts the loss exit at a loss of twice the credit, which is the option's price at three times it, and finds
  mechanical stops generally trail holding to expiration, with the 21-day exit the better control. HELM's line had been built
  at twice the PRICE. Russ took the three-times reading. **The replay of the built code over 87 closed real puts (stored mids,
  not fills, so every variant is flattered equally): closed by the lines on 25, booked -$21,192 against -$8,577 with the rule
  -- but split by universe, 14 firings on names the desk offers today COSTING $4,843, and 11 firings on names its grade filter
  now excludes SAVING $17,458.** The benefit sits almost entirely with trades the desk no longer makes; it is kept as tail
  insurance, not as a money-maker. 19 of the 25 firings came with more than 21 days left, so the lines are not redundant with
  the 21-day rule. The median firing costs about $350. Scripts: `_s169/replay_close_lines.py` (the built code over the closed
  puts), `_s169/replay_lines_context.py` (when they fire against the 21-day rule, and how concentrated the gain is),
  `_s169/replay_variants_s169.py` (five rule variants, split by universe), `_s169/words_s169.py` (what the advice reads on
  three real puts, reopened in a copy), `_s169/pages_s169.py` (the board's pages from a given tree).
- **The three November puts, re-read at the installed rule:** AVGO 330 closes on two lines ($20.56 below the strike and below
  break-even $318.38; its buy-back line is $34.86, so the mark does not contribute) · DELL 345 holds on one line and is
  carried by the 21-day rule, with the before-assignment lean (it read "tested -- take the shares" before) · PFE 28 x20 holds
  with nothing reached.
- **Sent to the Book:** `to-book/2026-11-29-1325-put-exit-advice-is-changing.md` -- the new advice, the 2x/3x reading, the
  three new figures in `advice.json`, and the replay split. Unread at the checkpoint. **No mail arrived from the Book:**
  `from-book/` was empty at session start, and HELM's two notes of 11-28 had both been picked up.
- **Not committed (s169):** helm `helm/advice.py`, `helm/todayview.py`, `helm/boardview.py`, `helm/decide.py`, `_s169/`;
  helm-pg the five templates; `_records/HELM-handover.md`, `_records/HELM-standing-rules.md`. The commit commands for both
  repos were given to Russ at 13:26. **Whether `helm restart pg` was run is not confirmed** (the engine changed, so the board
  needs it; the market was closed, so no snapshot window applied).
- **Next: step 2 of the build order -- the new reader from the Book's `trades.csv`, built in a copy, then the week of
  side-by-side dry runs before any switch date.**
- **Open with Russ from this session:** whether the account's own wording is corrected to the three-times reading (his to
  settle with the Book) · whether the two-of-three shape should simply read "close when the stock is below break-even", since
  at three times the buy-back line almost never binds first -- a shape change belongs to the account, not the desk · the
  hard-to-borrow walk-through, still owed.

## s168 (2026-11-28 afternoon, Saturday) -- company health becomes a warning; the Book answered.'''

ho = edit("HELM-handover.md", [
    ("*Last updated 2026-11-28 afternoon (s168:",
     "*Last updated 2026-11-29 (s169: **put exit advice built, checked against trading practice and installed -- the three close lines, any two of three, with the buy-back line at three times the premium; close or roll before assignment; the Book told; the replay split by universe**). Before that: 2026-11-28 afternoon (s168:"),
    ("## s168 (2026-11-28 afternoon, Saturday) — company health becomes a warning; the Book answered. **Start the next session here, then s167.**", HO_BLOCK),
    ("**s168 (11-28 afternoon): the build order is agreed (the s168 entry, first line); step 1, the exit advice on puts, is next.** Decided and not built: the two-of-three close line and close-before-assignment advice (tell the Book before `advice.json` changes) · ",
     "**s169 (11-29): step 1 of the build order is BUILT AND INSTALLED -- the three close lines are a put's exit advice and a put through its strike is closed or rolled before assignment (the s169 entry). Step 2 is next: the new reader from the Book's `trades.csv`, in a copy, then the dry-run week.** Decided and not built: "),
    ("## Current state (11-20 15:15, from the Today copy and the book)\n- **11-28 afternoon (s168):**",
     "## Current state (11-20 15:15, from the Today copy and the book)\n- **11-29 (s169):** book unchanged (market closed) -- PMCCs ABBV, CVX, NKE (Nike holds, no short); no puts, spreads or shares. The put exit advice installed; nine files and `_s169/` uncommitted; `helm restart pg` not confirmed.\n- **11-28 afternoon (s168):**"),
])
if E:
    print("REFUSED:", E); sys.exit(1)
for p, s in (sr, ho):
    open(p, "w", encoding="utf-8").write(s)
    print("written %-28s %d lines" % (os.path.basename(p), s.count("\n") + 1))
