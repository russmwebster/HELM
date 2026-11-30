"""HELM -- the daily side-by-side dry run (s170, Russ 2026-11-30).

Two ways into the book, one day's book: what WOULD the Fidelity downloads book, and what WOULD the Book of
Books' published trades file book? Same cutoff, same database, item by item. Nothing is applied and the live
database is never written -- the comparison runs on a VACUUM INTO copy.

Run it after each import, through the switch date:

    cd ~/Projects/helm && python3 _s170/daily_dryrun.py

Exit 0 = the two agree. Exit 1 = they differ (the report says where). Exit 2 = a side could not be read.
Each run writes _s170/dryruns/YYYY-MM-DD-HHMM.txt and prints the same thing.
"""
import os
import sqlite3
import sys
from datetime import datetime

HELM = os.environ.get("HELM_ROOT") or os.path.expanduser("~/Projects/helm")
sys.path.insert(0, HELM)
sys.path.insert(0, os.path.join(HELM, "_s169b"))
os.environ.setdefault("HELM_ROOT", HELM)

import bookfills                                        # noqa: E402  (_s169b, the candidate reader)
from helm import brokerfills as BF                      # noqa: E402
from helm import fillimport as FI                       # noqa: E402

BOOK_FILE = os.environ.get("HELM_BOOK_TRADES") or os.path.expanduser(
    "~/Projects/book_of_books/for-desks/trades.csv")
DOWNLOADS = os.environ.get("HELM_DOWNLOADS") or os.path.expanduser("~/Downloads")
LIVE = os.environ.get("HELM_DB") or os.path.join(HELM, "data", "helm.db")
COPY = os.path.join(os.environ.get("TMPDIR", "/tmp"), "helm-dryrun-copy.db")
OUTDIR = os.path.join(HELM, "_s170", "dryruns")
# From this day on a difference matters: both sides are replaying the same history before it, and a
# difference there is the replay's own (the booker matches against what is open NOW), not the reader's.
WATCH_FROM = os.environ.get("HELM_DRYRUN_FROM") or "2026-11-30"

FIELDS = ("kind", "text", "position_id", "ticker", "as_of", "reason", "pnl")


def copy_book():
    if os.path.exists(COPY):
        os.remove(COPY)
    conn = sqlite3.connect("file:" + LIVE + "?mode=ro", uri=True)
    try:
        conn.execute("VACUUM INTO '%s'" % COPY)
    finally:
        conn.close()
    return COPY


def downloads():
    if not os.path.isdir(DOWNLOADS):
        return [], ["the downloads folder is not there: %s" % DOWNLOADS]
    out, notes = [], []
    for name in sorted(os.listdir(DOWNLOADS)):
        if not name.lower().startswith("accounts_history"):
            continue
        path = os.path.join(DOWNLOADS, name)
        try:
            out.append(BF.read_export(path))
        except Exception as e:                           # a half-written or unrelated file
            notes.append("skipped %s (%s)" % (name, e))
    if not out:
        notes.append("no Fidelity activity download found in %s" % DOWNLOADS)
    return out, notes


def shape(item):
    return tuple(("%s" % getattr(item, f, None)) for f in FIELDS) + \
           (tuple(sorted(str(l) for l in (getattr(item, "legs", None) or []))),)


def run():
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = ["HELM -- side-by-side dry run, %s" % stamp,
             "the book: %s (read-only; compared on a copy)" % LIVE,
             "the Book's file: %s" % BOOK_FILE,
             "downloads: %s" % DOWNLOADS,
             "differences counted from %s; before that both sides replay the same history" % WATCH_FROM, ""]
    web, notes = downloads()
    for n in notes:
        lines.append("note: %s" % n)
    try:
        bk, unassigned = bookfills.read_trades(BOOK_FILE)
    except Exception as e:
        lines.append("STOPPED: the Book's file could not be read -- %s" % e)
        return 2, lines
    lines.append("the Book's file: %d rows for this desk, %d not yet assigned to a desk, built %s"
                 % (len(bk.fills), len(unassigned), bk.downloaded))
    if bk.dating:
        lines.append("WARNING: %s" % bk.dating)
    for f in bk.pair_faults:
        lines.append("WARNING: %s" % f)
    for m in bk.moved_days:
        lines.append("  dated the day it happened: %s" % m)
    if not web:
        lines.append("")
        lines.append("STOPPED: nothing to compare against -- download the activity file first.")
        return 2, lines
    lines.append("the downloads: %d file(s), %d rows" % (len(web), sum(len(e.fills) for e in web)))

    db = copy_book()
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        a = FI.plan(conn, web)
        b = FI.plan(conn, [bk])
    finally:
        conn.close()

    def dated(items):
        """Only what either side would book from the watch date on. Before it both sides are replaying the
        same old history against a book that has moved on, and -- because a row read from the Book carries a
        different key from the same row read from a download -- the Book's side re-plans all of it as
        \"already booked\". None of that is applied, and none of it says anything about the reader."""
        now, old, undated = set(), 0, set()
        for i in items:
            s = shape(i)
            when = getattr(i, "as_of", None)
            if not when:
                undated.add(s)
            elif when >= WATCH_FROM:
                now.add(s)
            else:
                old += 1
        return now, old, undated

    A, old_a, und_a = dated(a.items)
    B, old_b, und_b = dated(b.items)
    lines += ["", "from %s on -- the part that matters:" % WATCH_FROM,
              "   the downloads would book %d item(s); the Book's file %d" % (len(A), len(B)),
              "   they agree on %d" % len(A & B),
              "before %s (replay, nothing applied): downloads %d, the Book's file %d"
              % (WATCH_FROM, old_a, old_b), ""]
    only_a, only_b = sorted(A - B), sorted(B - A)
    recent = only_a + only_b
    if not recent:
        lines.append("AGREED -- the two ways in would book the same thing from %s on." % WATCH_FROM)
    else:
        for tag, rows in (("only the downloads would book", only_a),
                          ("only the Book's file would book", only_b)):
            for x in rows:
                lines.append("** %s: [%s] %s" % (tag, x[0], x[1][:150]))
    for tag, rows in (("undated, downloads", sorted(und_a - und_b)),
                      ("undated, the Book's file", sorted(und_b - und_a))):
        for x in rows:
            lines.append("   %s: [%s] %s" % (tag, x[0], x[1][:150]))
    return (1 if recent else 0), lines


def main():
    code, lines = run()
    text = "\n".join(lines) + "\n"
    try:
        os.makedirs(OUTDIR, exist_ok=True)
        path = os.path.join(OUTDIR, datetime.now().strftime("%Y-%m-%d-%H%M") + ".txt")
        with open(path, "w", encoding="utf-8") as h:
            h.write(text)
        text += "\nwritten to %s\n" % path
    except OSError as e:
        text += "\n(could not write the report: %s)\n" % e
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
