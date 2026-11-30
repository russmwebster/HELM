#!/usr/bin/env python3
"""s171 (2026-11-30, Russ 18:37): move the oldest settled decisions and a few retired lessons, WORD FOR WORD,
from _records/HELM-standing-rules.md to _records/HELM-standing-rules-history.md, so the rules file can be
published again.  Dry run by default; --apply writes.  Records only."""
import sys, os, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); REC = os.path.join(os.path.dirname(HERE), "_records")
SRC = os.path.join(REC, "HELM-standing-rules.md"); HIS = os.path.join(REC, "HELM-standing-rules-history.md")
EXPECT = "d7718bbc0d73a732803da3bc983a4802f6c7ce46d88a9af69a2ade27d6fadbea"
SENT = "## Moved 2026-11-30 (s171)"
def sha(b): return hashlib.sha256(b).hexdigest()
def rng(a, z): return list(range(a - 1, z))          # 1-based inclusive -> indices

CHECKS = {233: "### Russ's confirmations", 265: "### The account's rules", 276: "- *(Evening of 11-27", 280: "- **The account's limits",
          476: "### Earlier settled", 478: "- **HELM is one track", 503: "- **Gate on facts", 505: "- **The 21-DTE", 532: "- **`market_context`",
          535: "- **Fills are", 537: "- **A `.bak`", 539: "- **A breached", 558: "  break-even against", 634: "- **A long call's",
          638: "- **Check a proposal", 690: "- **A new real-book", 694: "- **A harness that runs", 782: "- **`helm settle`",
          786: "- **IB Gateway refuses", 791: "- **Bridge rules", 796: "- **Market data"}
BLANK = [264, 559]
PARTS = [("### Russ's confirmations, evening of 2026-11-27 (s166) -- the whole block, as it stood in Settled decisions", rng(233, 263)),
         ("From \"The account's rules and the Book as reader of Fidelity\" (s166) -- the line that had marked itself superseded", rng(276, 279)),
         ("From \"Earlier settled decisions\" (September to 1 October) -- STILL IN FORCE unless a line says otherwise", rng(478, 502) + rng(505, 531) + rng(535, 536) + rng(539, 558)),
         ("From \"Before building\", \"While verifying\" and \"While operating\" -- lessons about long calls, the W195 flags, `helm settle` and the Chrome bridge", rng(634, 637) + rng(690, 693) + rng(782, 785) + rng(791, 795))]
P1 = ("*s171 (2026-11-30): \"Russ's confirmations, evening of 2026-11-27 (s166)\" moved word for word to "
      "`claude/HELM-standing-rules-history.md` (\"Moved 2026-11-30\"). Its lines are built or restated above (sizing s167, exit advice and "
      "assignment s169, the reader and reading `for-desks/` s170); still decided and NOT built from it: every close labelled plan or "
      "discretion at booking, and the Friday list. Where a line below says \"Russ's confirmations\", look there.*\n")
P2 = ("*s171 (2026-11-30): the rest of this block moved word for word to `claude/HELM-standing-rules-history.md` (\"Moved 2026-11-30\") and is "
      "STILL IN FORCE unless marked there: HELM is one track · every diagonal line (none is open) · a one-sided quote is a market · the "
      "21-day deadline as insurance · CSPs 50% target with the record of the no-stop evidence and the 10% spread refusal · tilt to "
      "premium selling · fills are what you typed · a control belongs on a surface that shows what it acts on. Search it before building "
      "on any of these.*\n")
TAIL_A, TAIL_Z = " · s169c: a sold put's crash count", "a warning, not a gate)"

def main():
    apply = "--apply" in sys.argv
    raw = open(SRC, "rb").read(); hraw = open(HIS, "rb").read()
    if SENT.encode() in hraw: sys.exit("already applied -- nothing to do")
    if sha(raw) != EXPECT: sys.exit("ABORT: the rules file is not the one this was written against")
    L = raw.decode("utf-8").split("\n")
    for n, t in CHECKS.items():
        if not L[n - 1].startswith(t): sys.exit("ABORT: line %d is not %r" % (n, t))
    for n in BLANK:
        if L[n - 1] != "": sys.exit("ABORT: line %d is not blank" % n)
    moved = set(i for _, idx in PARTS for i in idx) | {263}          # 263 = the blank line 264 after the s166 block
    # the last-updated line: move its s169c..s168 tail
    l10 = L[9]; a = l10.index(TAIL_A); z = l10.index(TAIL_Z) + len(TAIL_Z)
    if l10.count(TAIL_A) != 1 or l10.count(TAIL_Z) != 1 or not a < z: sys.exit("ABORT: line 10 anchors")
    tail = l10[a + 3:z]                                               # without the leading ' · '
    new10 = l10[:a] + l10[z:]
    new10 = new10.replace("Last updated 2026-11-30 (s171: ", "Last updated 2026-11-30 (s171: the oldest settled decisions moved word for word to the "
                          "history file so this file can be published · ", 1)
    out = []
    for i, line in enumerate(L):
        if i == 9: out.append(new10); continue
        if i == 232: out.append(P1)
        if i in moved: continue
        out.append(line)
        if i == 476: out.append(P2)                                   # after the blank line under '### Earlier settled decisions'
    new = "\n".join(out)
    h = hraw.decode("utf-8").rstrip("\n") + "\n\n" + SENT + ", word for word, when the rules file again grew too long to publish (Russ, 18:37: \"agree your lean on moving to the existing rules-history file\")\n\n"
    h += "*Nothing reworded, nothing dropped. The s166 block and the marked line are superseded or built; the \"Earlier settled decisions\" lines are still in force unless they say otherwise.*\n"
    for title, idx in PARTS:
        h += "\n### " + title.lstrip("# ") + "\n\n" + "\n".join(L[i] for i in idx) + "\n"
    h += "\n### The last-updated line, the entries for s167 to s169c as they stood on 2026-11-30\n\n" + tail + "\n"
    # every moved line must be in the history text and gone from the rules
    for _, idx in PARTS:
        for i in idx:
            if L[i].strip() and (L[i] not in h): sys.exit("ABORT: a moved line is missing from the history")
    for probe in ("- **HELM is one track", "- **Fills are what you typed", "- **Bridge rules", "### Russ's confirmations"):
        if probe in new: sys.exit("ABORT: %r still in the rules" % probe)
    for keep in ("- **Gate on facts", "- **`market_context` is records only", "- **A `.bak` lives", "### Decided 2026-11-30 evening (s171)", "### Earlier settled decisions"):
        if new.count(keep) != 1: sys.exit("ABORT: %r not kept once" % keep)
    print("rules %d -> %d bytes | history %d -> %d bytes" % (len(raw), len(new.encode()), len(hraw), len(h.encode())))
    print("rules sha", sha(new.encode()), "| history sha", sha(h.encode()))
    if not apply: print("DRY RUN -- nothing written."); return
    for p, b in ((SRC, raw), (HIS, hraw)):
        bak = p + ".bak-20261130-s171b"
        if not os.path.exists(bak): shutil.copy2(p, bak)
        if open(bak, "rb").read() != b: sys.exit("ABORT: backup mismatch for " + p)
    for p, t in ((HIS, h), (SRC, new)):
        tmp = p + ".tmp-s171"; open(tmp, "w", encoding="utf-8", newline="").write(t); os.replace(tmp, p)
    ok = sha(open(SRC, "rb").read()) == sha(new.encode()) and sha(open(HIS, "rb").read()) == sha(h.encode())
    print("WRITTEN, read back", "OK" if ok else "MISMATCH")

if __name__ == "__main__": main()
