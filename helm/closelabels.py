"""helm/closelabels.py -- every close labelled plan or discretion, and the Friday list (s174, 2026-12-04).

Russ, 2026-11-27 (the account's rules; "Russ's confirmations" in the standing-rules history): every close is labelled
PLAN or DISCRETION at booking, recorded against the target and the "could lose" set at the open, and reviewed at the
Friday sit-down. Plan = the target, the time exit, the loss line, a flag rule. Discretion = early by choice or late
by hand -- allowed, labelled.

How a close is labelled (one label per closed leg, so a call bought back at target and shares sold by choice on one
position get one each). The plan lines are read from HELM's own readings before the close:
  * plan / expired      -- a short that expired worthless;
  * plan / target       -- a short bought back at or below half its premium;
  * discretion / late   -- a plan line was reached on an earlier trading day and the close came after the next
                           trading day (the 21-day line; two of a put's three close lines; a long's loss limit);
                           an assigned put (the account's rule is close or roll before assignment);
  * plan / time exit    -- closed with 21 days or fewer left, by the trading day after the line;
  * plan / loss line    -- a put closed by the trading day after two of its three close lines were first lit;
                           a long closed by the trading day after it first marked at half its cost or less;
  * plan / called away  -- shares that left through an assigned covered call;
  * discretion / early  -- everything else: closed before any plan line was reached, shares sold by choice.
"Could lose" is set when HELM first sees an open position, from the account's own measures (the Book's rates, read
fresh): a sold put's ordinary and crash losses, a long call's cost, a spread's most it can lose. Positions open before
this was built get it worked out later from the rates of that day, and say so.

Writes only its own two tables (close_labels, open_risk) -- from `helm week` and after `helm fills` writes. Nothing
else reads them except the Friday list and Today. HELM informs, never acts.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

RULE_VERSION = "labels-v1 (s174, Russ 2026-11-27)"
LABEL_FROM = "2026-10-24"          # the revision: the rules these labels measure against start here
TIME_EXIT_DTE = 21
TARGET_FRAC = 0.50
LONG_LOSS_FRAC = 0.50              # a PMCC long's loss limit: half its cost
PUT_LOSS_LINE_FROM = date(2026, 11, 27)   # Russ adopted the two-of-three close line as a put's advice on 11-27; before
                                          # it a put had no loss line, so a loser closed by hand reads "early"

TABLES_SQL = """
CREATE TABLE IF NOT EXISTS close_labels (
    leg_id        TEXT PRIMARY KEY,
    position_id   TEXT NOT NULL,
    ticker        TEXT,
    strategy      TEXT,
    leg_role      TEXT,
    closed_on     TEXT NOT NULL,             -- the trade's day (YYYY-MM-DD)
    label         TEXT NOT NULL,             -- plan | discretion
    kind          TEXT NOT NULL,             -- expired, target, time exit, loss line, called away, early, late, assigned
    detail        TEXT,                      -- the reading behind it, in words
    result        REAL,                      -- this leg's result, $ (before fees)
    target_price  REAL,                      -- a short's 50% buy-back price
    labelled_at   TEXT NOT NULL,
    rule_version  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS open_risk (
    position_id   TEXT PRIMARY KEY,
    ordinary      REAL,                      -- the account's ordinary bad case, $
    crash         REAL,                      -- the account's crash loss, $
    basis         TEXT NOT NULL,             -- "at open" | "worked out later"
    set_on        TEXT NOT NULL,
    note          TEXT
);
"""


def ensure_tables(conn):
    conn.executescript(TABLES_SQL)


def _day(x):
    return date.fromisoformat(str(x)[:10]) if x else None


# ---------------------------------------------------------------- trading days
def next_session(d):
    """The trading day after `d` (XNYS; weekdays if the calendar can't be built)."""
    try:
        from helm import market_calendar as MC
        cal = MC._calendar()
    except Exception:                          # noqa: BLE001
        cal = None
    if cal is not None:
        try:
            import pandas as pd
            for s in cal.sessions_in_range(pd.Timestamp(d + timedelta(days=1)), pd.Timestamp(d + timedelta(days=10))):
                return s.date()
        except Exception:                      # noqa: BLE001
            pass
    n = d + timedelta(days=1)
    while n.weekday() >= 5:
        n += timedelta(days=1)
    return n


# ---------------------------------------------------------------- pure: the label
def leg_result(direction, open_price, close_price, contracts, mult=100):
    if open_price is None or close_price is None:
        return None
    q = (contracts or 0) * (mult or 100)
    return ((open_price - close_price) if direction == "SHORT" else (close_price - open_price)) * q


def put_lines_lit(spot, strike, credit, mark):
    """How many of a sold put's three close lines a reading lights (helm.advice's rule, its own constants)."""
    from helm import advice as A
    rows = A.put_close_rows(spot, strike, credit, mark)
    return int(rows[0]["reading"].split()[0])


def classify(leg, readings, closed_on, assigned=False, called_away=False, sessions=next_session):
    """(label, kind, detail) for one closed leg. Pure but for `sessions`.
    leg: dict(option_type, direction, strike, expiration, open_price, close_price, strategy).
    readings: [(day, spot, mark)] for this leg BEFORE OR ON the close day, oldest first (mark = the leg's mid)."""
    ot, dr = leg.get("option_type"), leg.get("direction")
    op, cp = leg.get("open_price"), leg.get("close_price")
    exp = _day(leg.get("expiration"))
    if ot == "STOCK":
        if called_away:
            return "plan", "called away", "shares left through the assigned covered call"
        return "discretion", "early", "shares sold by choice"
    if assigned:
        return "discretion", "late", "assigned -- the account's rule is to close or roll before assignment"
    if dr == "SHORT" and cp is not None and cp <= 0.0 + 1e-9 and exp and closed_on >= exp:
        return "plan", "expired", "expired worthless"
    if dr == "SHORT" and cp is not None and op and cp <= TARGET_FRAC * op + 1e-9:
        return "plan", "target", "bought back at %.2f, at or under half the %.2f premium" % (cp, op)
    lines = []                                  # (first day reached, plan kind, words)
    if exp and dr == "SHORT":
        t = exp - timedelta(days=TIME_EXIT_DTE)
        if closed_on >= t:
            lines.append((t, "time exit", "21 days left on %s" % t))
    if dr == "SHORT" and ot == "PUT" and op and closed_on >= PUT_LOSS_LINE_FROM:
        f = next((d for d, s, m in readings if s is not None and put_lines_lit(s, leg["strike"], op, m) >= 2), None)
        if f:
            lines.append((f, "loss line", "two of the three close lines lit on %s" % f))
    if dr == "LONG" and op and leg.get("strategy") == "PMCC":    # the run-off diagonals had a whole-trade limit
        f = next((d for d, s, m in readings if m is not None and m <= LONG_LOSS_FRAC * op + 1e-9), None)
        if f:
            lines.append((f, "loss line", "marked at half its cost or less on %s" % f))
    if not lines:
        return "discretion", "early", "closed before any plan line was reached"
    first = min(lines, key=lambda x: x[0])
    if closed_on > sessions(first[0]):
        return "discretion", "late", first[2] + "; closed %s" % closed_on
    return "plan", first[1], first[2]


# ---------------------------------------------------------------- database
def _readings(conn, leg, single):
    """[(day, spot, mark)] oldest first, up to the close day. One-leg positions read `checks`; others `leg_checks`."""
    end = str(leg["close_date"])[:10] + "T23:59:59"
    if single:
        q = ("SELECT substr(checked_at,1,10), spot_price, current_price FROM checks WHERE position_id=? "
             "AND checked_at>=? AND checked_at<=? ORDER BY checked_at")
        args = (leg["position_id"], str(leg["open_date"])[:10], end)
    else:
        q = ("SELECT substr(lc.checked_at,1,10), c.spot_price, lc.current_price FROM leg_checks lc "
             "LEFT JOIN checks c ON c.id=lc.check_id WHERE lc.leg_id=? AND lc.checked_at>=? AND lc.checked_at<=? "
             "ORDER BY lc.checked_at")
        args = (leg["id"], str(leg["open_date"])[:10], end)
    return [(_day(d), s, m) for d, s, m in conn.execute(q, args)]


def unlabelled(conn, since=LABEL_FROM):
    ensure_tables(conn)
    conn.row_factory = sqlite3.Row
    return conn.execute(
        "SELECT l.*, p.ticker, p.strategy, p.exit_reason, p.book FROM legs l JOIN positions p ON p.id=l.position_id "
        "WHERE p.book='REAL' AND l.status='CLOSED' AND l.close_date IS NOT NULL AND substr(l.close_date,1,10)>=? "
        "AND l.id NOT IN (SELECT leg_id FROM close_labels) ORDER BY l.close_date, l.id", (since,)).fetchall()


def label_new(conn, now=None, since=LABEL_FROM):
    """Label every closed real leg from `since` not yet labelled, and set "could lose" on any position without
    one. Returns the number labelled. Commits."""
    ensure_tables(conn)
    now = now or datetime.now()
    rf = conn.row_factory
    rows = unlabelled(conn, since)
    n = 0
    for leg in rows:
        legs_of = conn.execute("SELECT COUNT(*) FROM legs WHERE position_id=?", (leg["position_id"],)).fetchone()[0]
        closed_on = _day(leg["close_date"])
        assigned = (leg["exit_reason"] == "ASSIGNED" and leg["option_type"] == "PUT" and leg["direction"] == "SHORT")
        called = False
        if leg["option_type"] == "STOCK":
            c = conn.execute("SELECT close_price, strike FROM legs WHERE position_id=? AND option_type='CALL' "
                             "AND direction='SHORT' AND substr(close_date,1,10)=?",
                             (leg["position_id"], str(leg["close_date"])[:10])).fetchone()
            called = bool(c and (c[0] or 0) <= 1e-9 and c[1] and abs((leg["close_price"] or 0) - c[1]) < 1e-6)
        rd = [] if leg["option_type"] == "STOCK" else _readings(conn, leg, legs_of == 1)
        label, kind, detail = classify(dict(leg), rd, closed_on, assigned, called)
        res = leg_result(leg["direction"], leg["open_price"], leg["close_price"], leg["contracts"], leg["multiplier"])
        tgt = None
        if leg["direction"] == "SHORT" and leg["open_price"] and leg["option_type"] != "STOCK":
            from helm.bookview import _half_up
            tgt = _half_up(leg["open_price"] * (1 - TARGET_FRAC))
        conn.execute("INSERT INTO close_labels (leg_id, position_id, ticker, strategy, leg_role, closed_on, label, kind, "
                     "detail, result, target_price, labelled_at, rule_version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (leg["id"], leg["position_id"], leg["ticker"], leg["strategy"], leg["leg_role"], str(closed_on),
                      label, kind, detail, res, tgt, now.strftime("%Y-%m-%d %H:%M:%S"), RULE_VERSION))
        n += 1
    set_risk(conn, now, since)
    conn.commit()
    conn.row_factory = rf
    return n


def _risk_of(conn, pos, A):
    """(ordinary, crash, note) for one position, by the account's measures; Nones when it has none."""
    from helm import accountlimits as AL
    legs = conn.execute("SELECT * FROM legs WHERE position_id=? ORDER BY open_date, id", (pos["id"],)).fetchall()
    st = pos["strategy"]
    if st == "CSP":
        lg = next((l for l in legs if l["option_type"] == "PUT" and l["direction"] == "SHORT"), None)
        if not lg or not lg["strike"] or not A or A.get("state") in ("missing", "off"):
            return None, None, "account's rates not readable" if lg else "no put leg"
        cash = lg["strike"] * 100 * (lg["contracts"] or 0)
        rate, grp = AL.put_ordinary_rate(A, pos["ticker"])
        r = conn.execute("SELECT spot_price FROM checks WHERE position_id=? AND spot_price IS NOT NULL "
                         "ORDER BY checked_at LIMIT 1", (pos["id"],)).fetchone()
        spot = r[0] if r else lg["strike"]
        share, _how = AL.put_crash_share(A, pos["ticker"], lg["strike"], spot)
        return cash * rate, cash * (share or 0), "cash $%s%s" % (format(int(cash), ",d"), (" · %s" % grp) if grp else "")
    if st == "PMCC":
        lg = next((l for l in legs if l["option_type"] == "CALL" and l["direction"] == "LONG"), None)
        if not lg:
            return None, None, "no long leg"
        paid = (lg["open_price"] or 0) * 100 * (lg["contracts"] or 0)
        return paid, paid, "what the long call cost"
    if st in ("BULL_PUT_SPREAD", "PUT_SPREAD") and pos["max_loss"]:
        return pos["max_loss"], pos["max_loss"], "the most the spread can lose"
    return None, None, "nothing at risk by the account's measures (%s)" % st.lower().replace("_", " ")


def set_risk(conn, now=None, since=LABEL_FROM):
    """"Could lose" for every real position open on or after `since` without one: "at open" when it is set on the
    day the position opened (or the next trading day -- the import books a day late), else "worked out later"."""
    from helm import accountlimits as AL
    ensure_tables(conn)
    conn.row_factory = sqlite3.Row
    now = now or datetime.now()
    A = None
    try:
        A = AL.read()
    except Exception:                          # noqa: BLE001
        A = None
    todo = conn.execute("SELECT * FROM positions WHERE book='REAL' AND (status='OPEN' OR substr(closed_at,1,10)>=?) "
                        "AND id NOT IN (SELECT position_id FROM open_risk)", (since,)).fetchall()
    for p in todo:
        o, c, note = _risk_of(conn, p, A)
        opened = _day(p["opened_at"])
        basis = "at open" if opened and now.date() <= next_session(opened) else "worked out later"
        conn.execute("INSERT INTO open_risk (position_id, ordinary, crash, basis, set_on, note) VALUES (?,?,?,?,?,?)",
                     (p["id"], o, c, basis, now.strftime("%Y-%m-%d"), note))


def week_of(d):
    """(Monday, Friday) of the week holding `d`."""
    mon = d - timedelta(days=d.weekday())
    return mon, mon + timedelta(days=4)


def friday_list(conn, start, end):
    """The labelled closes from `start` to `end` (inclusive) with their target and "could lose", and the totals.
    Read-only. {"rows": [...], "totals": {...}, "unlabelled": n}."""
    has = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='close_labels'").fetchone()
    if not has:                                 # nothing labelled yet: count the closes waiting for `helm week`
        n = conn.execute(
            "SELECT COUNT(*) FROM legs l JOIN positions p ON p.id=l.position_id WHERE p.book='REAL' AND l.status='CLOSED' "
            "AND l.close_date IS NOT NULL AND substr(l.close_date,1,10)>=? AND substr(l.close_date,1,10)<=?",
            (str(start), str(end))).fetchone()[0]
        return {"rows": [], "totals": {}, "unlabelled": n}
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(
        "SELECT cl.*, r.ordinary, r.crash, r.basis FROM close_labels cl LEFT JOIN open_risk r ON r.position_id=cl.position_id "
        "WHERE cl.closed_on>=? AND cl.closed_on<=? ORDER BY cl.closed_on, cl.ticker, cl.leg_role",
        (str(start), str(end)))]
    tot = {}
    for lab in ("plan", "discretion"):
        sel = [r for r in rows if r["label"] == lab]
        tot[lab] = (len(sel), sum(r["result"] or 0 for r in sel))
    for k in ("early", "late"):
        sel = [r for r in rows if r["label"] == "discretion" and r["kind"] == k]
        tot["discretion " + k] = (len(sel), sum(r["result"] or 0 for r in sel))
    n_un = conn.execute(
        "SELECT COUNT(*) FROM legs l JOIN positions p ON p.id=l.position_id WHERE p.book='REAL' AND l.status='CLOSED' "
        "AND l.close_date IS NOT NULL AND substr(l.close_date,1,10)>=? AND substr(l.close_date,1,10)<=? "
        "AND l.id NOT IN (SELECT leg_id FROM close_labels)", (str(start), str(end))).fetchone()[0]
    return {"rows": rows, "totals": tot, "unlabelled": n_un}


# ---------------------------------------------------------------- self-test
def _selftest():
    F = []

    def ok(c, m):
        print(("  ok   " if c else "  FAIL ") + m)
        if not c:
            F.append(m)

    D = date.fromisoformat
    wk = lambda d: next_session.__wrapped__(d) if hasattr(next_session, "__wrapped__") else None
    sess = lambda d: d + timedelta(days=1) if d.weekday() < 4 else d + timedelta(days=7 - d.weekday())
    put = {"option_type": "PUT", "direction": "SHORT", "strike": 100.0, "expiration": "2026-12-18",
           "open_price": 2.0, "close_price": 1.0}
    ok(classify(put, [], D("2026-11-20"), sessions=sess)[:2] == ("plan", "target"), "bought back at half -> plan, target")
    ok(classify(dict(put, close_price=1.01), [], D("2026-11-20"), sessions=sess)[:2] == ("discretion", "early"),
       "1.01 on a 2.00 premium, no line reached -> discretion, early")
    ok(classify(dict(put, close_price=0.0), [], D("2026-12-18"), sessions=sess)[:2] == ("plan", "expired"), "expired worthless")
    ok(classify(dict(put, close_price=1.5), [], D("2026-11-27"), sessions=sess)[:2] == ("plan", "time exit"),
       "closed on the 21-day day (11-27) -> plan, time exit")
    ok(classify(dict(put, close_price=1.5), [], D("2026-11-30"), sessions=sess)[:2] == ("plan", "time exit"),
       "closed the next trading day (Mon 11-30 after Fri 11-27) -> plan")
    ok(classify(dict(put, close_price=1.5), [], D("2026-12-01"), sessions=sess)[:2] == ("discretion", "late"),
       "closed two trading days after the 21-day line -> discretion, late")
    rd = [(D("2026-12-10"), 101.0, 2.5), (D("2026-12-11"), 97.0, 4.5), (D("2026-12-14"), 96.0, 5.0)]
    # 11-12: spot 97 < strike 100 (1), < break-even 98 (2) -> two lines lit
    put2 = dict(put, expiration="2027-01-15")
    ok(classify(dict(put2, close_price=5.0), rd, D("2026-12-14"), sessions=sess)[:2] == ("plan", "loss line"),
       "closed the trading day after two close lines first lit -> plan, loss line")
    ok(classify(dict(put2, close_price=5.0), rd, D("2026-12-16"), sessions=sess)[:2] == ("discretion", "late"),
       "closed three trading days after -> discretion, late")
    rd0 = [(D("2026-11-10"), 97.0, 4.5)]
    ok(classify(dict(put2, close_price=5.0), rd0, D("2026-11-20"), sessions=sess)[:2] == ("discretion", "early"),
       "before 11-27 a put had no loss line: a loser closed by hand reads early")
    ok(classify(dict(put, close_price=3.0), [(D("2026-11-12"), 99.0, 2.8)], D("2026-11-13"), sessions=sess)[:2]
       == ("discretion", "early"), "one line lit (through the strike only) -> no plan line -> early")
    ok(classify(dict(put, close_price=0.0), [], D("2026-11-05"), assigned=True, sessions=sess)[:2] == ("discretion", "late"),
       "assigned -> discretion, late")
    lng = {"option_type": "CALL", "direction": "LONG", "strike": 160.0, "expiration": "2027-12-17", "open_price": 60.0,
           "close_price": 28.0, "strategy": "PMCC"}
    ok(classify(lng, [(D("2026-11-17"), 1, 31.0), (D("2026-11-18"), 1, 29.5)], D("2026-11-19"), sessions=sess)[:2]
       == ("plan", "loss line"), "a long closed the day after marking at half its cost -> plan, loss line")
    ok(classify(lng, [(D("2026-11-10"), 1, 29.0)], D("2026-11-19"), sessions=sess)[:2] == ("discretion", "late"),
       "a long closed a week after its loss limit -> late")
    ok(classify({"option_type": "STOCK", "direction": "LONG"}, [], D("2026-11-25"))[:2] == ("discretion", "early"),
       "shares sold by choice -> discretion, early")
    ok(classify({"option_type": "STOCK", "direction": "LONG"}, [], D("2026-11-25"), called_away=True)[:2] == ("plan", "called away"),
       "shares called away -> plan")
    ok(classify(dict(lng, strategy="DIAGONAL"), [(D("2026-11-10"), 1, 29.0)], D("2026-11-19"), sessions=sess)[:2]
       == ("discretion", "early"), "a run-off diagonal's long has no long-alone loss line")
    ok(leg_result("SHORT", 2.0, 1.0, 3) == 300.0 and leg_result("LONG", 60.0, 28.0, 1) == -3200.0, "leg results")
    ok(week_of(D("2026-12-04")) == (D("2026-11-30"), D("2026-12-04")), "the week of Friday 12-04 starts Monday 11-30")
    print("closelabels self-test: %s" % (("%d FAIL" % len(F)) if F else "all passed"))
    return not F


if __name__ == "__main__":
    import sys
    sys.exit(0 if _selftest() else 1)
