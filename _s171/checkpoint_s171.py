#!/usr/bin/env python3
"""s171 checkpoint (2026-11-30): update _records/HELM-handover.md in place and move the s169b-c
entry, word for word, to a history file.  Dry run by default; --apply writes.  Records only."""
import sys, os, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(os.path.dirname(HERE), "_records")
SRC = os.path.join(REC, "HELM-handover.md")
BAK = SRC + ".bak-20261130-s171"
HIST = os.path.join(REC, "HELM-handover-history-2026-11-30.md")
EXPECT = "0c21e09eed59caf403e8d9ccdf6620371d12e400b2c46f49830a4fad91a81787"
SENTINEL = "## s171 (2026-11-30, Monday afternoon)"

def sha(b): return hashlib.sha256(b).hexdigest()

def once(s, a):
    n = s.count(a)
    if n != 1:
        sys.exit("ABORT: anchor found %d times, wanted 1: %r" % (n, a[:70]))

S171 = """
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
  `_s171/checkpoint_s171.py`. Nothing in the engine, the board or the database was touched by this session. The project memory
  note is `areas/put-list-price-condition.md`.
"""

OPEN = """**s171 (11-30 evening): a joint HELM / Book build is agreed and waits on the Book's `price_condition` column (after 12-01's close, on Russ's word to the Book). Then: the put list grouped by the Book's sorting, in a scratch copy; the layout to Russ on a real list; installed only on his word (the s171 entry). It is the first piece of step 3, the put and spread list redesign. Later and separately staged: HELM reads the Book's morning IV file in place of its own reading, on a date Russ sets. First thing 12-01: QQQ's `iv_52wk_high`. The dry-run week and the 7 December switch target are unchanged.**

"""

STATE = ("- **11-30 evening (s171):** book unchanged -- PMCCs ABBV, CVX, NKE; no puts, spreads or shares; all three readings in "
         "(10:00, 12:30, 15:15); last import Wed 11-26, no trades. One put list run (11:41, 29 offered); Russ sat tight. "
         "Nothing in the engine, the board or the database touched. helm still `0971544`; s170's and s171's files uncommitted; "
         "`helm restart pg` still unconfirmed.\n")

FORDESKS = (" **From 11-30 16:53 the folder is linked at the project level (Russ), so a session should find it already mounted "
            "as `$HOME/mnt/for-desks`; ask Russ only if it is missing. It also holds `iv-rank/iv-rank.csv` (the Book's own "
            "morning IV rank, same broker, about 09:42), `market-read/numbers.json` (`vix_vs_3m`) and `watchlist/`.**")

HIST_HEAD = """# HELM — handover history, 2026-11-30 morning (s169b-c)

*Moved word for word out of `claude/HELM-handover.md` at the s171 checkpoint (2026-11-30), when that
file passed 60 KB. Nothing reworded, nothing dropped. Search it; don't read it through.*

---
"""

def build(s):
    a = "*Last updated 2026-11-30 (s170: "; once(s, a)
    s = s.replace(a, "*Last updated 2026-11-30 evening (s171: **today's put list read with Russ -- he sat tight; the Book's read "
        "of the list reviewed, the two reads agree; a joint HELM / Book solution agreed for showing the condition of the price "
        "on the put list and for the morning volatility reading -- nothing built; the Book's published folder linked to the "
        "project**). Before that: 2026-11-30 (s170: ")
    a = "Older sessions: `claude/HELM-handover-history-2026-11-27to29.md` (s167–s169)"; once(s, a)
    s = s.replace(a, "Older sessions: `claude/HELM-handover-history-2026-11-30.md` (s169b-c), "
        "`claude/HELM-handover-history-2026-11-27to29.md` (s167–s169)")
    a = "Session entries before s169 and the older state snapshots are in "; once(s, a)
    s = s.replace(a, "Session entries before s170 and the older state snapshots are in "
        "`claude/HELM-handover-history-2026-11-30.md` (s169b-c, moved s171), ")
    a = " **Start the next session here.**"; once(s, a)
    s = s.replace(a, "")
    a = "\n## s170 (2026-11-30, Monday)"; once(s, a)
    s = s.replace(a, S171 + a)
    b0 = "\n## s169b-c (2026-11-30, Monday)"; b1 = "\n## The revision — read this before any rule or build work"
    once(s, b0); once(s, b1)
    i, j = s.index(b0), s.index(b1)
    if not i < j: sys.exit("ABORT: s169b-c is not before The revision")
    moved = s[i + 1:j + 1]            # the section, from its '## ' to the newline before the next '## '
    s = s[:i + 1] + s[j + 1:]
    a = "A file read from here is never copied into HELM — read it fresh at every run."; once(s, a)
    s = s.replace(a, a + FORDESKS)
    a = "- **11-30 (s170):** book unchanged"; once(s, a)
    s = s.replace(a, STATE + a)
    a = "\n## Open items\n"; once(s, a)
    s = s.replace(a, a + OPEN)
    return s, moved

def main():
    apply = "--apply" in sys.argv
    raw = open(SRC, "rb").read()
    s = raw.decode("utf-8")
    if SENTINEL in s: sys.exit("already applied (s171 entry present) -- nothing to do")
    if sha(raw) != EXPECT: sys.exit("ABORT: the handover is not the file this was written against: " + sha(raw))
    if os.path.exists(HIST): sys.exit("ABORT: the history file already exists")
    new, moved = build(s)
    hist = HIST_HEAD + "\n" + moved
    assert moved.startswith("## s169b-c (2026-11-30, Monday)") and moved in s and moved not in new
    assert new.count("**Start the next session here.**") == 1 and SENTINEL in new
    print("handover: %d -> %d bytes; moved %d bytes to %s" % (len(raw), len(new.encode()), len(moved.encode()), os.path.basename(HIST)))
    print("new handover sha256", sha(new.encode()), "| history sha256", sha(hist.encode()))
    if not apply:
        print("DRY RUN -- nothing written. Re-run with --apply."); return
    if not os.path.exists(BAK): shutil.copy2(SRC, BAK)
    if sha(open(BAK, "rb").read()) != EXPECT: sys.exit("ABORT: the backup does not match the original")
    open(HIST, "w", encoding="utf-8", newline="").write(hist)
    tmp = SRC + ".tmp-s171"
    open(tmp, "w", encoding="utf-8", newline="").write(new)
    os.replace(tmp, SRC)
    ok = sha(open(SRC, "rb").read()) == sha(new.encode()) and sha(open(HIST, "rb").read()) == sha(hist.encode())
    print("WRITTEN, read back", "OK" if ok else "MISMATCH")
    if not ok: sys.exit(1)

if __name__ == "__main__":
    main()
