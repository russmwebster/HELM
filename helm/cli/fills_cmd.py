"""helm fills -- book the real book's trades from a Fidelity activity download (s136).

    helm fills                      dry run on the newest activity download in ~/Downloads
    helm fills --file PATH          name the download yourself
    helm fills --apply              write it: backup first, then one y/N
    helm fills --apply --yes        no prompt (the board, later)
    helm fills --reason ID=NAME     the exit reason for one position close (repeatable)
    helm fills --history            also list every pre-10/24 difference (report only)
    helm fills --book               s173: book from the Book of Books' published trades file -- THE DEFAULT from
                                    2026-12-03 (trades the Book's journal gives to HELM, from BOOK_FROM on)
    helm fills --download           a website download instead (refused once anything is booked from the Book)
    helm fills --book --from DATE   the same, from another day (refused if a download already booked that day)
    helm fills --not-helm TICKER    list that ticker's rows the import leaves unbooked (trades outside HELM);
                                    with --apply, record them as not HELM's so the import skips them from then
                                    on (s157). Nothing else is written. Comma-separated or repeatable.

Reads both download formats -- History_for_Account_<n>.csv and Accounts_History.csv --
keeps the Rollover IRA's rows only, and never stores or prints the account number
(HELM keeps a fingerprint of it). Fills from 2026-10-24 are booked; earlier ones are
compared and reported. OPEN positions get their entry prices corrected to the fill;
closed positions are never changed. Assigned short puts are booked (s138: the put
closes at 0.00, the shares go in at the strike). New opens and rolls are booked (s141);
partial closes, called-away shares and dividends on HELM-held shares (s142) too --
a dividend reads the account's shares from the Portfolio_Positions download in
Downloads dated nearest it (within a week; otherwise it asks for one). The planner
and writer are helm/fillimport.py.

(`helm import` is HELM's original positions-onboarding import -- a different job.)
"""
from __future__ import annotations

import glob
import os
import sqlite3
import sys
from datetime import datetime

from rich.console import Console

console = Console()


def _downloads():
    return os.path.expanduser(os.environ.get("HELM_DOWNLOADS", "~/Downloads"))


# s173: the Book of Books is the only reader of Russ's Fidelity files (Russ, 2026-11-27); it publishes the trades
# for the desks. HELM books from that file by default (Russ, 2026-12-03 06:41: "I want HELM to read fidelity downloads
# via The Book"); `--download` or `--file` reads a website download, refused once anything is booked from the Book.
DEFAULT_SOURCE = "book"
BOOK_FROM = "2026-12-03"     # the last website download imported (12-03 06:31) holds every trade to 12-02, none on 12-03
BOOK_FMT = "BOOK_TRADES"     # broker_fills.source for a row booked from the Book's file


def _book_trades():
    return os.path.expanduser(os.environ.get("HELM_BOOK_TRADES", "~/Projects/book_of_books/for-desks/trades.csv"))


def _last_day(conn, book):
    """The latest trade day booked from the Book's file (book=True) or from a website download (book=False).
    The two sources key a row differently on purpose, so the same trade read from both would be booked twice."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='broker_fills'").fetchone():
        return None
    return conn.execute("SELECT MAX(as_of) FROM broker_fills WHERE source %s ?" % ("=" if book else "<>"),
                        (BOOK_FMT,)).fetchone()[0]


def _pick(path):
    if path:
        return os.path.expanduser(path), []
    d = _downloads()
    cands = glob.glob(os.path.join(d, "History_for_Account_*.csv")) + glob.glob(os.path.join(d, "Accounts_History*.csv"))
    cands.sort(key=os.path.getmtime, reverse=True)
    return (cands[0] if cands else None), cands[1:]


def _positions(B):
    """s142: every Portfolio_Positions download in Downloads, read (the account's shares)."""
    out = []
    for c in glob.glob(os.path.join(_downloads(), "Portfolio_Positions*.csv")):
        try:
            out.append(B.read_positions(c))
        except Exception:      # noqa: BLE001 -- an unreadable file is simply not used
            continue
    return out


def _learn_hash(B):
    d = _downloads()
    cands = glob.glob(os.path.join(d, "Portfolio_Positions*.csv")) + glob.glob(os.path.join(d, "Accounts_History*.csv"))
    cands.sort(key=os.path.getmtime, reverse=True)
    for c in cands:
        h = B.learn_ira_hash(c)
        if h:
            return h, os.path.basename(c)
    return None, None


def run():
    args = sys.argv[2:] if len(sys.argv) > 1 and sys.argv[1] == "fills" else sys.argv[1:]
    if "-h" in args or "--help" in args:
        console.print(__doc__)
        return
    from helm import brokerfills as B
    from helm import fillimport as FI
    from helm.config import DB_PATH

    path, apply_, yes, history, reasons = None, False, False, False, {}
    not_helm = []
    source, start = DEFAULT_SOURCE, BOOK_FROM      # s173: the Book's file
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--file" and i + 1 < len(args):
            path = args[i + 1]; i += 1
        elif a == "--apply":
            apply_ = True
        elif a == "--auto":                        # s176: the evening job -- book from the Book's file, no question
            from helm import autofills as AF
            st = AF.run("evening")
            return 0 if st.get("ok") else 1
        elif a == "--yes":
            yes = True
        elif a == "--history":
            history = True
        elif a == "--book":                        # s173: the Book's file
            source = "book"
        elif a == "--download":
            source = "download"
        elif a == "--from" and i + 1 < len(args):
            start = args[i + 1]; i += 1
            try:
                datetime.strptime(start, "%Y-%m-%d")
            except ValueError:
                console.print("[red]--from %s: a date, YYYY-MM-DD[/red]" % start)
                return 1
        elif a == "--not-helm" and i + 1 < len(args):
            not_helm += [t.strip().upper() for t in args[i + 1].split(",") if t.strip()]; i += 1
        elif a == "--reason" and i + 1 < len(args):
            k, _, v = args[i + 1].partition("=")
            from helm.cli.close_cmd import EXIT_REASONS
            if v.strip().upper() not in EXIT_REASONS:
                console.print("[red]--reason %s: one of %s[/red]" % (args[i + 1], ", ".join(EXIT_REASONS)))
                return 1
            reasons[k.strip()] = v.strip().upper(); i += 1
        else:
            console.print("[red]unknown argument %s[/red] (helm fills --help)" % a)
            return 1
        i += 1

    if source == "book" and not path:              # s173: the Book's file (--file always means a download)
        return _run_book(apply_, yes, history, reasons, start, not_helm)

    path, others = _pick(path)  # s136b: every printed file name goes through mask_name
    if not path or not os.path.exists(path):
        console.print("[red]No Fidelity activity download found in %s.[/red] Download Activity & Orders "
                      "(History) as CSV, or give --file." % _downloads())
        return 1

    conn = sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        have = FI.stored_ira_hash(conn) if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='helm_meta'").fetchone() else None
        learned, learned_from = (None, None)
        ira = have
        if ira is None:
            learned, learned_from = _learn_hash(B)
            ira = learned
        exp = B.read_export(path, ira)
        console.print("\n[bold]helm fills[/bold] -- %s  [dim](%s%s)[/dim]" % (
            B.mask_name(os.path.basename(path)), exp.fmt.lower().replace("_", " "),
            ("; also in Downloads: " + ", ".join(B.mask_name(os.path.basename(o)) for o in others[:3]))
            if others else ""))
        if exp.hash_unknown:
            console.print("[red]HELM doesn't know which account is the Rollover IRA yet.[/red] Put a "
                          "Portfolio_Positions or Accounts_History download in Downloads (it names the account), "
                          "then run again.")
            return 1
        if exp.other_account:
            console.print("[red]This download is for an account that isn't the Rollover IRA -- nothing read.[/red]")
            return 1
        booked = _last_day(conn, True)           # s173: never book a trade twice from the two sources
        if booked:
            console.print("[red]HELM has booked from the Book of Books' trades file (to %s), so a website download "
                          "would book those trades a second time -- nothing read.[/red] To go back to downloads, "
                          "restore the database from the backup taken before the first Book import." % booked)
            return 1
        if learned and have is None:
            console.print("[dim]Rollover IRA identified from %s; HELM will keep a fingerprint of its number, "
                          "never the number.[/dim]" % B.mask_name(learned_from))
        p = FI.plan(conn, [exp], reasons=reasons, positions=_positions(B))
        nh = FI.not_helm_rows(conn, [exp], p, not_helm) if not_helm else None
    finally:
        conn.close()

    if not_helm:   # s157: only the marking; nothing is booked on this run
        console.print("\n[bold]Not HELM's -- %s[/bold]  [dim](rows the import leaves unbooked; recorded, they are "
                      "skipped from then on)[/dim]" % ", ".join(not_helm))
        if not nh:
            console.print("  none -- nothing unbooked on %s in this download\n" % ", ".join(not_helm))
            return 0
        for f, _ in nh:
            console.print("  %s  %s  %s x%s at %s" % (f.as_of, f.symbol.strip(), f.raw_action.split(" (")[0].lower(),
                                                    abs(f.qty or 0), "—" if f.price is None else "%.2f" % f.price))
        if not apply_:
            console.print("\n[dim]Dry run -- nothing written. Run with --apply to record %d row(s) as not HELM's.[/dim]\n"
                          % len(nh))
            return 0
        if not yes:
            from rich.prompt import Confirm
            if not Confirm.ask("  Record these %d row(s) as not HELM's?" % len(nh), default=False):
                console.print("[dim]  Cancelled -- nothing written.[/dim]\n")
                return 0
        n = FI.mark_not_helm(nh, "outside HELM (helm fills --not-helm %s)" % ",".join(not_helm), db_path=str(DB_PATH))
        console.print("  [green]%d row(s) recorded as not HELM's[/green] -- `helm fills` skips them from now on.\n" % n)
        return 0

    opts = sum(1 for f in exp.fills if f.is_option)
    console.print("[dim]Rollover IRA: %d rows (%d option fills), %s to %s; booking from %s. "
                  "Share rows are read only to book an assignment or a call-away; dividend rows only on HELM-held shares; "
                  "cash rows aren't read.[/dim]" % (
                      len(exp.fills), opts, min((f.as_of for f in exp.fills), default="—"),
                      max((f.as_of for f in exp.fills), default="—"), FI.CUTOFF))
    for n in p.notes:
        console.print("[dim]%s[/dim]" % n)

    return _show_and_write(p, FI, DB_PATH, apply_, yes, history, ira, FI.CUTOFF)


def _show_and_write(p, FI, DB_PATH, apply_, yes, history, ira, cutoff):
    """The plan's sections, then the write -- one copy for both sources (s173: moved out of run, unchanged)."""
    sections = (("POSITION_CLOSE", "To book -- positions closed"),
                ("PARTIAL_CLOSE", "To book -- part of a position closed (the closed part becomes its own position)"),
                ("LEG_CLOSE", "To book -- legs closed"),
                ("ASSIGN", "To book -- puts assigned (shares into HELM)"),
                ("CALL_AWAY", "To book -- covered calls assigned (shares called away)"),
                ("DIVIDEND", "To book -- dividends on HELM-held shares (counted in the sleeve)"),
                ("OPEN", "To book -- opened at Fidelity (new positions, PMCC shorts, rolls)"),
                ("ADD_ON", "To book -- more sold of a contract HELM holds open (added to that position)"),
                ("PRICE_FIX", "To correct -- entry prices on open positions"),
                ("FEE_FILL", "To record -- opening fees of trades already in HELM (net of fees from 10/24)"),
                ("MATCHED", "Already in HELM (recorded so they aren't checked again)"),
                ("REPORT", "Not booked -- for you to look at"))
    for kind, title in sections:
        rows = [it for it in p.items if it.kind == kind]
        if rows:
            console.print("\n[bold]%s[/bold]" % title)
            for it in rows:
                console.print("  " + it.text + (("   [dim]%s[/dim]" % it.position_id) if kind in ("POSITION_CLOSE", "PARTIAL_CLOSE") else ""))
    if p.history:
        console.print("\n[bold]Before %s[/bold] -- %d difference(s) between HELM and Fidelity; report only, "
                      "closed positions are not corrected%s" % (cutoff, len(p.history),
                                                                 "" if history else " (--history lists them)"))
        if history:
            for h in p.history:
                console.print("  " + h)

    w = p.writes
    if not w:
        console.print("\n[green]Nothing to write.[/green]\n")
        return 0
    if not apply_:
        console.print("\n[dim]Dry run -- nothing written. %d change(s). Run with --apply to write them.[/dim]\n" % len(w))
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = str(DB_PATH) + ".bak-fills-" + stamp
    console.print()
    if not yes:
        from rich.prompt import Confirm
        if not Confirm.ask("  Write these %d change(s)? (backup first)" % len(w), default=False):
            console.print("[dim]  Cancelled -- nothing written.[/dim]\n")
            return 0
    c = sqlite3.connect(str(DB_PATH))
    try:
        c.execute("VACUUM INTO ?", (bak,))
    finally:
        c.close()
    console.print("  [dim]backup: %s[/dim]" % bak)
    try:
        done = FI.apply(p, ira_hash=ira)
    except Exception as e:
        console.print("\n[red]Stopped: %s[/red]\n  Anything written before this point stays; the backup above "
                      "is the database as it was before this run.\n" % e)
        return 1
    console.print("\n[green]Written:[/green] %d" % len(done))
    try:                                         # s174: label the new closes plan or discretion (the Friday list)
        from helm import closelabels as CL
        lc = sqlite3.connect(str(DB_PATH))
        try:
            nl = CL.label_new(lc)
        finally:
            lc.close()
        if nl:
            console.print("[dim]Labelled %d close(s) plan or discretion -- cd ~/Projects/helm && helm week[/dim]" % nl)
    except Exception as e:                       # noqa: BLE001 -- never costs the import
        console.print("[yellow]Closes not labelled (%s) -- helm week labels them[/yellow]" % str(e)[:80])
    console.print("[dim]Run helm fills again: it should propose nothing.[/dim]\n")
    return 0


def _run_book(apply_, yes, history, reasons, start, not_helm):
    """s173: book from the Book of Books' trades file -- only the rows its journal gives to HELM, from `start` on.
    The booking itself is fillimport.plan / apply, the same as for a download."""
    from helm import bookfills as BK
    from helm import fillimport as FI
    from helm.config import DB_PATH
    if not_helm:
        console.print("[red]--not-helm is for website downloads.[/red] With the Book's file a trade is HELM's only "
                      "when the Book's journal gives it to HELM -- mark it there.")
        return 1
    path = _book_trades()
    if not os.path.exists(path):
        console.print("[red]The Book's trades file isn't at %s.[/red]" % path)
        return 1
    try:
        exp, unassigned = BK.read_trades(path)
    except Exception as e:                      # noqa: BLE001 -- say why, book nothing
        console.print("[red]The Book's trades file could not be read -- %s[/red]" % e)
        return 1
    holdings = BK.read_holdings(os.path.dirname(path))

    conn = sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        over = _last_day(conn, False)
        if over and over >= start:
            console.print("[red]A website download booked trades up to %s; this import would start on %s and book "
                          "some of them a second time -- nothing read.[/red] Start the day after with --from, once "
                          "you've checked nothing after %s is missing." % (over, start, over))
            return 1
        ira = FI.stored_ira_hash(conn) if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='helm_meta'").fetchone() else None
        p = FI.plan(conn, [exp], cutoff=start, reasons=reasons, positions=[holdings] if holdings else [])
    finally:
        conn.close()

    mine = [f for f in exp.fills if f.as_of >= start]
    console.print("\n[bold]helm fills[/bold] -- the Book of Books' trades file  [dim](built %s)[/dim]"
                  % (exp.downloaded or "time unknown"))
    console.print("[dim]Rollover IRA, given to HELM by the Book's journal: %d rows, %d from %s; booking from %s. "
                  "Share rows are read only to book an assignment or a call-away; dividend rows only on HELM-held "
                  "shares%s.[/dim]" % (len(exp.fills), len(mine), start, start,
                                       "" if holdings else " (no holdings date read -- a dividend would be reported)"))
    if exp.dating:
        console.print("[yellow]%s[/yellow]" % exp.dating)
    for f in exp.pair_faults:
        console.print("[yellow]%s[/yellow]" % f)
    for f in mine:
        if f.dated_from_as_of:
            console.print("[dim]  dated the day it happened: %s %s, happened %s, Fidelity posted it %s[/dim]"
                          % (f.ticker, f.event.lower(), f.as_of, f.run_date))
    for n in p.notes:
        console.print("[dim]%s[/dim]" % n)

    waiting = ["%s  %s  %s %s x%s at %s" % (w["day"], w["symbol"], w["side"], w["what"], w["qty"], w["price"])
               for w in BK.waiting(unassigned, start)]           # s173: one rule, shared with Today
    if waiting:
        console.print("\n[bold]Not yet assigned in the Book -- not booked until its journal gives them to a desk[/bold]")
        for w in waiting:
            console.print("  " + w)
    if not history and p.history:              # the old trades' comparison is not this import's business
        console.print("\n[dim]Trades before %s are not read here -- they came in from website downloads "
                      "(--history compares them with the Book's file).[/dim]" % start)
        p.history = []
    return _show_and_write(p, FI, DB_PATH, apply_, yes, history, ira, start)
