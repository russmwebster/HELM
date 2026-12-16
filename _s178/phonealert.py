"""s178 (Russ, 2026-12-16): a text to Russ's phone when a position's advice turns to close.
NOTIFY ONLY, NEVER ACTS.

Runs after each scheduled reading, once advice.json is written (check_cmd.run_snapshot). It asks
helm.advice.advise() -- the same call that feeds Today and advice.json -- and, for each REAL position
whose recommendation is one of ALERT_VERBS, sends one iMessage through the Mac's Messages app:

    HELM 12:30 -- CVX PMCC: Loss limit reached. The whole trade is -$2,780, past the limit of
    -$2,755 (half the long's cost). Close the whole trade, or log why you're holding it.

Quiet rules: at most one text per (position, day, kind), counted from the texts that went out; a send
that fails is recorded with its error and tried again at the next reading.

Where it sends: the one line in ~/.helm/phone-alert (a phone number or Apple ID). No file -> nothing is
sent, and the reading's log says so. HELM_PHONE_ALERT_OFF=1 switches it off.

    python3 -m helm.phonealert --test       send a test text now (records nothing)
    python3 -m helm.phonealert --dry-run    what would be sent from the latest readings (sends nothing,
                                             records nothing)
Writes only the phone_alerts table.
"""
import os
import subprocess
from datetime import date, datetime
from pathlib import Path

ALERT_VERBS = ("LOSS_LIMIT", "CLOSE")     # the advice says close: a PMCC's loss limit, a put's two of three lines
HANDLE_FILE = Path.home() / ".helm" / "phone-alert"
MAX_LEN = 600

DDL = """CREATE TABLE IF NOT EXISTS phone_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    position_id TEXT NOT NULL,
    alert_date TEXT NOT NULL,
    verb TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    ok INTEGER NOT NULL,
    message TEXT,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_phone_alerts_pos_day ON phone_alerts(position_id, alert_date, verb);"""

_SCRIPT = ['on run argv',
           'tell application "Messages"',
           'set s to 1st account whose service type = iMessage',
           'send (item 1 of argv) to participant (item 2 of argv) of s',
           'end tell',
           'end run']


def handle():
    """The phone number or Apple ID to text, or None."""
    try:
        h = HANDLE_FILE.read_text().strip().splitlines()[0].strip()
        return h or None
    except Exception:
        return None


def send_imessage(text, to):
    """Send through Messages. Returns None when sent, else the error text. Never raises."""
    try:
        args = ["osascript"]
        for line in _SCRIPT:
            args += ["-e", line]
        r = subprocess.run(args + [text, to], capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return (r.stderr or r.stdout or "osascript exit %d" % r.returncode).strip()[:300]
        return None
    except Exception as exc:      # noqa: BLE001
        return "%s: %s" % (type(exc).__name__, exc)


def pick(recs):
    """The recommendations that ask for a close. Position rows only, in advice's order."""
    return [r for r in recs if r.get("position_id") and r.get("verb") in ALERT_VERBS]


def message(r, slot):
    parts = ["HELM %s -- %s %s: %s." % (slot, r["ticker"], r.get("strategy") or "", r.get("label") or r["verb"])]
    if r.get("reason"):
        parts.append(r["reason"].strip())
    if r.get("act"):
        a = r["act"].strip()
        parts.append(a[0].upper() + a[1:] + ("" if a.endswith(".") else "."))
    return " ".join(p.replace("  ", " ") for p in parts)[:MAX_LEN]


def _sent_already(conn, pid, day, verb):
    return conn.execute("SELECT 1 FROM phone_alerts WHERE position_id=? AND alert_date=? AND verb=? AND ok=1",
                        (pid, day, verb)).fetchone() is not None


def run(conn=None, today=None, now=None, sender=None, recs=None):
    """The post-pass. Returns a list of (position_id, verb, outcome) -- outcome 'sent', 'already sent today',
    'no handle' or 'failed: ...'. Never raises past its caller's try."""
    if os.environ.get("HELM_PHONE_ALERT_OFF") == "1":
        return [("-", "-", "switched off")]
    now = now or datetime.now()
    today = today or now.date()
    sender = sender or send_imessage
    if recs is None:
        from helm import advice as A
        recs = A.advise(today=today, book_limits=False)
    hits = pick(recs)
    if not hits:
        return []
    own = conn is None
    if own:
        import sqlite3
        from helm.config import DB_PATH
        conn = sqlite3.connect(str(DB_PATH))
    out = []
    try:
        conn.executescript(DDL)
        to = handle()
        day = today.isoformat()
        for r in hits:
            pid, verb = r["position_id"], r["verb"]
            if _sent_already(conn, pid, day, verb):
                out.append((pid, verb, "already sent today"))
                continue
            if not to:
                out.append((pid, verb, "no handle -- put a phone number or Apple ID in ~/.helm/phone-alert"))
                continue
            text = message(r, now.strftime("%H:%M"))
            err = sender(text, to)
            conn.execute("INSERT INTO phone_alerts (position_id, alert_date, verb, sent_at, ok, message, error) "
                         "VALUES (?,?,?,?,?,?,?)",
                         (pid, day, verb, now.isoformat(timespec="seconds"), 0 if err else 1, text, err))
            conn.commit()
            out.append((pid, verb, "sent" if not err else "failed: %s" % err))
        return out
    finally:
        if own:
            conn.close()


def line(results):
    """One line for the reading's log."""
    if not results:
        return "phone alert: nothing asks for a close"
    return "phone alert: " + "; ".join("%s %s %s" % (p, v, o) for p, v, o in results)


def _cli():
    import sys
    if "--test" in sys.argv:
        to = handle()
        if not to:
            print("No handle: put a phone number or Apple ID on one line in %s" % HANDLE_FILE)
            return 1
        err = send_imessage("HELM: test text -- phone alerts are set up (%s)." % datetime.now().strftime("%H:%M"), to)
        print("sent to %s" % to if not err else "FAILED: %s" % err)
        return 1 if err else 0
    if "--dry-run" in sys.argv:
        from helm import advice as A
        hits = pick(A.advise(today=date.today(), book_limits=False))
        if not hits:
            print("Nothing asks for a close at the latest readings.")
        for r in hits:
            print(message(r, datetime.now().strftime("%H:%M")))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
