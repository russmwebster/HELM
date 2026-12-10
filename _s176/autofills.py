"""s176 (Russ, 2026-12-10 07:26, "yes, go."): HELM books its own trades from the Book of Books' trades file, with no
command from Russ -- at the start of every scheduled reading (10:00, 12:30, 3:15) and once in the evening (7 pm,
`helm fills --auto`, its own launchd job). It is `helm fills --apply` without the yes/no question: the same reader,
the same booking (fillimport.plan / apply), the same backup before any write, the same refusals. Anything the import
cannot book stays on Today's "HELM's trades not booked" line for Russ.

Each run writes one status file beside the database (`autofills-status.json`) that Today reads: when it ran, from
where, what it booked, or why it stopped. Never raises: a failure is the status file's reason and one log line."""
import json
import os
import sqlite3
from datetime import datetime

STATUS = "autofills-status.json"


def status_path():
    from helm.config import DB_PATH
    return os.path.join(os.path.dirname(str(DB_PATH)), STATUS)


def _booked_since(db, since):
    """The Book's rows the import wrote at or after `since` (local time, seconds), oldest first."""
    c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    try:
        return [{"day": r[0], "symbol": r[1], "qty": r[2], "price": r[3], "what": r[4], "outcome": r[5]}
                for r in c.execute("SELECT as_of, symbol, qty, price, note, outcome FROM broker_fills "
                                   "WHERE source = 'BOOK_TRADES' AND imported_at >= ? ORDER BY as_of, symbol",
                                   (since,))]
    finally:
        c.close()


def run(where):
    """Book what the Book's file gives HELM. `where` names the caller ("10:00 reading", "evening"). Returns the status."""
    started = datetime.now().isoformat(timespec="seconds")
    st = {"ran_at": started, "where": where, "ok": False, "booked": [], "error": None}
    try:
        from helm.config import DB_PATH
        from helm.cli import fills_cmd as F
        print("trades from the Book (%s): importing" % where)
        rc = F._run_book(True, True, False, {}, F.BOOK_FROM, [])
        st["booked"] = [b for b in _booked_since(str(DB_PATH), started) if b["outcome"] != "MATCHED"]
        if rc:
            st["error"] = "the import stopped (exit %s) -- see the log, or run cd ~/Projects/helm && helm fills" % rc
        else:
            st["ok"] = True
    except BaseException as e:                     # noqa: BLE001 -- never costs the caller
        st["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
    prev = last() or {}
    st["last_booked"] = ({"at": started, "items": st["booked"]} if st["booked"]
                         else prev.get("last_booked"))   # Today keeps the last booking after quieter runs
    try:
        with open(status_path() + ".tmp", "w", encoding="utf-8") as h:
            json.dump(st, h, indent=1)
        os.replace(status_path() + ".tmp", status_path())
    except Exception as e:                         # noqa: BLE001
        print("trades from the Book: status not written: %s" % e)
    print("trades from the Book (%s): %s" % (where, ("booked %d" % len(st["booked"])) if st["ok"] else st["error"]))
    return st


def last():
    """The last run's status for Today, or None. Never raises."""
    try:
        with open(status_path(), encoding="utf-8") as h:
            return json.load(h)
    except Exception:                              # noqa: BLE001
        return None
