"""s178b (Russ, 2026-12-17/18; Option A, the Book agreeing): HELM's morning volatility figures come from the Book of
Books' 9:42 table, not from HELM's own 9:35 broker reading.

The Book's `for-desks/iv-rank/iv-rank.csv` is copied into HELM's own daily record (`iv_history`), row for row, at the
start of every scheduled reading (10:00, 12:30, 3:15) and of every list run (puts, spreads, calls, PMCCs, rolls, open,
recovery), so every reader stays as it is and sees the Book's figures, never older than the run using them. The same
pattern as trades: the Book's file is the source, HELM books it. Each copy run is logged in `bookiv_runs`.

The Book's notes (2026-12-18 13:15), each handled here:
  * a row is filed under its own `asof`, never under today -- a name the Book could not read keeps its earlier date;
  * a reading the Book's guard marks suspect today is copied as it is (the last good figure); its note goes in the log;
  * the last row per name per day wins;
  * a day once published is never rewritten by the Book, so a row is rewritten here only when the Book's figure for
    that name and day differs from the stored one (a same-day rerun).
Only the Book's names listed for HELM (`lists` contains "helm"), and only days on or after BOOK_FROM: HELM's own
readings before then stay as they are.

    python3 -m helm.bookiv            copy now and print what was done
    python3 -m helm.bookiv --check    what a copy would do (writes nothing)
HELM_BOOKIV_FROM=YYYY-MM-DD moves the first day (tests). Writes only iv_history (days >= BOOK_FROM) and bookiv_runs.
"""
import csv
import json
import os
import sqlite3
from datetime import date, datetime

BOOK_FROM_DEFAULT = "2026-12-21"
FIELDS = ("iv_current", "iv_rank", "iv_percentile", "iv_52wk_high", "iv_52wk_low", "days_history")

DDL = """CREATE TABLE IF NOT EXISTS bookiv_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT NOT NULL,
    why TEXT,
    book_date TEXT,
    book_built TEXT,
    read INTEGER,
    written INTEGER,
    unchanged INTEGER,
    before_from INTEGER,
    missing TEXT,
    noted TEXT,
    error TEXT
);"""


def book_from():
    return os.environ.get("HELM_BOOKIV_FROM") or BOOK_FROM_DEFAULT


def active(today=None):
    """True once the Book's table is HELM's source (from BOOK_FROM)."""
    return (today or date.today()).isoformat() >= book_from()


def root():
    return os.environ.get("HELM_FOR_DESKS") or os.path.expanduser("~/Projects/book_of_books/for-desks")


def _num(x, cast=float):
    try:
        return cast(float(x)) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


def read_table(path=None):
    """(rows, stamp): the Book's rows for HELM, last row per (ticker, asof), and its stamp.json (or {})."""
    d = os.path.join(root(), "iv-rank")
    path = path or os.path.join(d, "iv-rank.csv")
    with open(path, newline="") as h:
        raw = list(csv.DictReader(h))
    try:
        with open(os.path.join(os.path.dirname(path), "stamp.json")) as h:
            stamp = json.load(h)
    except Exception:
        stamp = {}
    rows = {}
    for r in raw:
        if "helm" not in (r.get("lists") or "").split():
            continue
        t, a = (r.get("ticker") or "").strip().upper(), (r.get("asof") or "").strip()
        if not t or not a:
            continue
        rows[(t, a)] = {"ticker": t, "date": a, "fresh": r.get("fresh"), "note": (r.get("iv_note") or "").strip(),
                        "iv_current": _num(r.get("iv_current")), "iv_rank": _num(r.get("iv_rank")),
                        "iv_percentile": _num(r.get("iv_percentile")), "iv_52wk_high": _num(r.get("iv_52wk_high")),
                        "iv_52wk_low": _num(r.get("iv_52wk_low")),
                        "days_history": _num(r.get("days_history"), int)}
    return list(rows.values()), stamp


def _same(a, b):
    return all((a[i] is None and b[i] is None) or (a[i] is not None and b[i] is not None and abs(a[i] - b[i]) < 1e-9)
               for i in range(len(FIELDS)))


def sync(conn=None, why="", today=None, write=True, path=None):
    """Copy the Book's table into iv_history. Returns a summary dict. Never raises (the error is in the summary)."""
    today = today or date.today()
    out = {"why": why, "active": active(today), "read": 0, "written": 0, "unchanged": 0, "before_from": 0,
           "missing": [], "noted": [], "book_date": None, "book_built": None, "error": None}
    if not out["active"]:
        return out
    own = conn is None
    try:
        if own:
            from helm.config import DB_PATH
            conn = sqlite3.connect(str(DB_PATH), timeout=30)
        rows, stamp = read_table(path)
        out["book_date"], out["book_built"] = stamp.get("date"), stamp.get("built")
        out["read"] = len(rows)
        frm = book_from()
        names = {r[0] for r in conn.execute("SELECT ticker FROM watchlist")}
        have = {r["ticker"] for r in rows}
        out["missing"] = sorted(names - have)
        for r in rows:
            if r["date"] < frm:
                out["before_from"] += 1
                continue
            if r["note"]:
                out["noted"].append("%s %s" % (r["ticker"], r["note"]))
            new = tuple(r[f] for f in FIELDS)
            old = conn.execute("SELECT %s FROM iv_history WHERE ticker=? AND date=?" % ", ".join(FIELDS),
                               (r["ticker"], r["date"])).fetchone()
            if old is not None and _same(tuple(old), new):
                out["unchanged"] += 1
                continue
            if write:
                conn.execute("INSERT INTO iv_history (ticker, date, %s, updated_at) VALUES (?, ?, %s, datetime('now')) "
                             "ON CONFLICT(ticker, date) DO UPDATE SET %s, updated_at=datetime('now')"
                             % (", ".join(FIELDS), ", ".join("?" * len(FIELDS)),
                                ", ".join("%s=excluded.%s" % (f, f) for f in FIELDS)),
                             (r["ticker"], r["date"]) + new)
            out["written"] += 1
        if write:
            conn.executescript(DDL)
            conn.execute("INSERT INTO bookiv_runs (run_at, why, book_date, book_built, read, written, unchanged, "
                         "before_from, missing, noted, error) VALUES (?,?,?,?,?,?,?,?,?,?,NULL)",
                         (datetime.now().isoformat(timespec="seconds"), why, out["book_date"], out["book_built"],
                          out["read"], out["written"], out["unchanged"], out["before_from"],
                          "; ".join(out["missing"]) or None, "; ".join(out["noted"]) or None))
            conn.commit()
    except Exception as exc:      # noqa: BLE001 -- a failed copy leaves the last good figures; the caller logs it
        out["error"] = "%s: %s" % (type(exc).__name__, exc)
        try:
            if write and conn is not None:
                conn.rollback()
                conn.executescript(DDL)
                conn.execute("INSERT INTO bookiv_runs (run_at, why, error) VALUES (?,?,?)",
                             (datetime.now().isoformat(timespec="seconds"), why, out["error"]))
                conn.commit()
        except Exception:
            pass
    finally:
        if own and conn is not None:
            conn.close()
    return out


def line(s):
    """One line for a log."""
    if not s.get("active"):
        return "volatility from the Book: not yet (HELM's own reading until %s)" % book_from()
    if s.get("error"):
        return "volatility from the Book: FAILED (%s) -- the last figures stand" % s["error"]
    bits = ["Book's table of %s (built %s)" % (s["book_date"], (s["book_built"] or "?")[-5:]),
            "%d names" % s["read"], "%d written" % s["written"], "%d unchanged" % s["unchanged"]]
    if s["missing"]:
        bits.append("not in the Book's table: %s" % ", ".join(s["missing"][:12]))
    if s["noted"]:
        bits.append("noted: %s" % "; ".join(s["noted"][:6]))
    return "volatility from the Book: " + ", ".join(bits)


def _cli():
    import sys
    s = sync(why="by hand", write="--check" not in sys.argv)
    print(line(s) + ("  (check only, nothing written)" if "--check" in sys.argv else ""))
    return 1 if s.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(_cli())
