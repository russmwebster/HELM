#!/usr/bin/env python3
"""s173 (Russ, 2026-12-03 "let's do a test using a scratch copy"): `helm fills --book` books from the Book of Books'
published trades file instead of a website download. The reader is _s169b/bookfills.py (built s169b, true days s170)
moved into the package as helm/bookfills.py, plus read_holdings() for dividends. The download path is unchanged
except for one guard. DEFAULT_SOURCE is "book" (Russ, 2026-12-03).
Usage: patch_book_switch.py HELM_DIR [--apply]       dry run by default; refuses a second run."""
import sys, os, shutil, py_compile, hashlib, tempfile
helm = sys.argv[1]; apply = '--apply' in sys.argv
SRC_READER = os.path.join(helm, '_s169b/bookfills.py')
NEW_READER = os.path.join(helm, 'helm/bookfills.py')
CMD = os.path.join(helm, 'helm/cli/fills_cmd.py')
if os.path.exists(NEW_READER): sys.exit('REFUSED: helm/bookfills.py already exists')
cmd = open(CMD, encoding='utf-8').read()
if 's173: the Book' in cmd: sys.exit('REFUSED: already applied')
reader = open(SRC_READER, encoding='utf-8').read()

def sub(text, old, new, label):
    assert text.count(old) == 1, '%s: anchor count %d != 1: %r' % (label, text.count(old), old[:70])
    return text.replace(old, new)

# ------------------------------------------------------------------ the reader: as tested, plus holdings
reader = sub(reader, '"""s169b (Russ, 2026-11-30): read the Book of Books',
             '"""s173: moved here unchanged from _s169b/bookfills.py, with read_holdings() added.\n\n'
             's169b (Russ, 2026-11-30): read the Book of Books', 'reader doc')
reader += '''

def read_holdings(folder, account=ACCOUNT):
    """s173: the account's shares from the Book's holdings.csv, in the shape brokerfills.read_positions gives
    -- HELM's share of a dividend on HELM-held shares is worked from it. None when the file or its download date
    can't be read (the dividend is then reported, as with no Positions download). Options, cash and the pending
    line are left out."""
    path = os.path.join(folder, "holdings.csv")
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    except OSError:
        return None
    try:
        with open(os.path.join(folder, "stamp.json"), encoding="utf-8") as handle:
            when = ((json.load(handle) or {}).get("holdings") or {}).get("downloaded") or ""
    except (OSError, ValueError):
        when = ""
    when = when.strip()[:10]
    if not ISO_DATE.match(when):
        return None
    shares, last = {}, {}
    for row in rows:
        if (row.get("account") or "").strip() != account or (row.get("option") or "").strip():
            continue
        sym = (row.get("symbol") or "").strip().upper()
        if not re.match(r"^[A-Z.]+$", sym):
            continue
        q = _num(row.get("quantity"))
        if q is None:
            continue
        shares[sym] = shares.get(sym, 0) + int(round(q))
        price = _num(row.get("price"))
        if price:
            last[sym] = price
    return {"path": path, "downloaded": when, "shares": shares, "last": last}
'''

# ------------------------------------------------------------------ the command
cmd = sub(cmd, '''    helm fills --not-helm TICKER    list''',
'''    helm fills --book               s173: book from the Book of Books' published trades file -- THE DEFAULT from
                                    2026-12-03 (trades the Book's journal gives to HELM, from BOOK_FROM on)
    helm fills --download           a website download instead (refused once anything is booked from the Book)
    helm fills --book --from DATE   the same, from another day (refused if a download already booked that day)
    helm fills --not-helm TICKER    list''', 'doc')

cmd = sub(cmd, '''def _pick(path):''', '''# s173: the Book of Books is the only reader of Russ's Fidelity files (Russ, 2026-11-27); it publishes the trades
# for the desks. HELM books from that file by default (Russ, 2026-12-03 06:41: "I want HELM to read fidelity downloads
# via The Book"); `--download` or `--file` reads a website download, refused once anything is booked from the Book.
DEFAULT_SOURCE = "book"
BOOK_FROM = "2026-12-03"     # the last website download imported (12-03 06:31) holds every trade to 12-02, none on 12-03
BOOK_FMT = "BOOK_TRADES"     # broker_fills.source for a row booked from the Book's file
MONEY_MARKET = ("SPAXX", "FDRXX", "FZFXX", "SPRXX", "FCASH", "CORE")


def _book_trades():
    return os.path.expanduser(os.environ.get("HELM_BOOK_TRADES", "~/Projects/book_of_books/for-desks/trades.csv"))


def _last_day(conn, book):
    """The latest trade day booked from the Book's file (book=True) or from a website download (book=False).
    The two sources key a row differently on purpose, so the same trade read from both would be booked twice."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='broker_fills'").fetchone():
        return None
    return conn.execute("SELECT MAX(as_of) FROM broker_fills WHERE source %s ?" % ("=" if book else "<>"),
                        (BOOK_FMT,)).fetchone()[0]


def _pick(path):''', 'constants')

cmd = sub(cmd, '''    path, apply_, yes, history, reasons = None, False, False, False, {}
    not_helm = []''', '''    path, apply_, yes, history, reasons = None, False, False, False, {}
    not_helm = []
    source, start = DEFAULT_SOURCE, BOOK_FROM      # s173: the Book's file''', 'vars')

cmd = sub(cmd, '''        elif a == "--history":
            history = True''', '''        elif a == "--history":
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
                return 1''', 'args')

cmd = sub(cmd, '''    path, others = _pick(path)  # s136b''', '''    if source == "book" and not path:              # s173: the Book's file (--file always means a download)
        return _run_book(apply_, yes, history, reasons, start, not_helm)

    path, others = _pick(path)  # s136b''', 'branch')

cmd = sub(cmd, '''        if learned and have is None:''', '''        booked = _last_day(conn, True)           # s173: never book a trade twice from the two sources
        if booked:
            console.print("[red]HELM has booked from the Book of Books' trades file (to %s), so a website download "
                          "would book those trades a second time -- nothing read.[/red] To go back to downloads, "
                          "restore the database from the backup taken before the first Book import." % booked)
            return 1
        if learned and have is None:''', 'guard')

cmd = sub(cmd, '''    sections = (("POSITION_CLOSE", "To book -- positions closed"),''',
'''    return _show_and_write(p, FI, DB_PATH, apply_, yes, history, ira, FI.CUTOFF)


def _show_and_write(p, FI, DB_PATH, apply_, yes, history, ira, cutoff):
    """The plan's sections, then the write -- one copy for both sources (s173: moved out of run, unchanged)."""
    sections = (("POSITION_CLOSE", "To book -- positions closed"),''', 'split')

cmd = sub(cmd, '''        console.print("\\n[bold]Before %s[/bold] -- %d difference(s) between HELM and Fidelity; report only, "
                      "closed positions are not corrected%s" % (FI.CUTOFF, len(p.history),''',
'''        console.print("\\n[bold]Before %s[/bold] -- %d difference(s) between HELM and Fidelity; report only, "
                      "closed positions are not corrected%s" % (cutoff, len(p.history),''', 'cutoff label')

cmd += '''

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
    console.print("\\n[bold]helm fills[/bold] -- the Book of Books' trades file  [dim](built %s)[/dim]"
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

    waiting = []
    for _, row in unassigned:
        day = ((row.get("true_trade_date") or "").strip() or (row.get("trade_date") or ""))[:10]
        sym = (row.get("symbol") or "").strip().upper()
        if day < start or ((row.get("event") or "").upper() == "DIVIDEND" and sym.rstrip("*") in MONEY_MARKET):
            continue
        waiting.append("%s  %s  %s %s x%s at %s" % (day, sym, (row.get("side") or "").lower(),
                                                    (row.get("open_close") or row.get("event") or "").lower(),
                                                    row.get("quantity"), row.get("price") or "—"))
    if waiting:
        console.print("\\n[bold]Not yet assigned in the Book -- not booked until its journal gives them to a desk[/bold]")
        for w in waiting:
            console.print("  " + w)
    if not history and p.history:              # the old trades' comparison is not this import's business
        console.print("\\n[dim]Trades before %s are not read here -- they came in from website downloads "
                      "(--history compares them with the Book's file).[/dim]" % start)
        p.history = []
    return _show_and_write(p, FI, DB_PATH, apply_, yes, history, ira, start)
'''

S = tempfile.mkdtemp(prefix='s173b-chk')
for name, text in (('bookfills.py', reader), ('fills_cmd.py', cmd)):
    t = os.path.join(S, name); open(t, 'w', encoding='utf-8').write(text)
    py_compile.compile(t, doraise=True, cfile=t + 'c')
    print('%-26s %s' % (name, hashlib.sha256(text.encode()).hexdigest()[:16]))
if not apply:
    print('DRY RUN - nothing written'); sys.exit(0)
b = CMD + '.bak-20261203-s173'; assert not os.path.exists(b), b; shutil.copy2(CMD, b)
open(NEW_READER, 'w', encoding='utf-8').write(reader)
open(CMD, 'w', encoding='utf-8').write(cmd)
assert open(NEW_READER, encoding='utf-8').read() == reader and open(CMD, encoding='utf-8').read() == cmd
print('APPLIED')
