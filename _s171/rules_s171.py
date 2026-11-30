#!/usr/bin/env python3
"""s171 (2026-11-30): add one Settled-decisions block to _records/HELM-standing-rules.md.
Dry run by default; --apply writes.  Records only."""
import sys, os, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "_records", "HELM-standing-rules.md")
BAK = SRC + ".bak-20261130-s171"
SENTINEL = "### Decided 2026-11-30 evening (s171)"
def sha(b): return hashlib.sha256(b).hexdigest()
def once(s, a):
    n = s.count(a)
    if n != 1: sys.exit("ABORT: anchor found %d times, wanted 1: %r" % (n, a[:70]))

BLOCK = """### Decided 2026-11-30 evening (s171) -- the condition of the price, and who sorts a name (Russ, with the Book)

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

"""

def main():
    apply = "--apply" in sys.argv
    raw = open(SRC, "rb").read(); s = raw.decode("utf-8")
    if SENTINEL in s: sys.exit("already applied -- nothing to do")
    a = "### Decided 2026-11-30 (s170) -- the day a trade happened"; once(s, a)
    new = s.replace(a, BLOCK + a)
    b = "Last updated 2026-11-30 (s170: a trade is dated the day it happened"; once(new, b)
    new = new.replace(b, "Last updated 2026-11-30 (s171: the Book owns how a name is sorted and HELM owns the list; the condition of "
        "the price is shown, never a gate; one reader of the morning volatility reading, the Book, on a date Russ sets · "
        "s170: a trade is dated the day it happened")
    print("rules: %d -> %d bytes | before %s | after %s" % (len(raw), len(new.encode()), sha(raw)[:16], sha(new.encode())))
    if not apply: print("DRY RUN -- nothing written."); return
    if not os.path.exists(BAK): shutil.copy2(SRC, BAK)
    if open(BAK, "rb").read() != raw: sys.exit("ABORT: the backup does not match the original")
    tmp = SRC + ".tmp-s171"; open(tmp, "w", encoding="utf-8", newline="").write(new); os.replace(tmp, SRC)
    print("WRITTEN, read back", "OK" if sha(open(SRC, "rb").read()) == sha(new.encode()) else "MISMATCH")

if __name__ == "__main__": main()
