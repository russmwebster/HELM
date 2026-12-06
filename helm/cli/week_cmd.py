"""helm week -- the Friday list: the week's closes, each labelled plan or discretion (s174; Russ, 2026-11-27).

  cd ~/Projects/helm && helm week                 this week (Monday to Friday)
  cd ~/Projects/helm && helm week --since 2026-10-24   every close from that day

Labels any close not yet labelled first (the import does this too, after it writes), then shows the list: the day,
the name, what closed, plan or discretion and why, the result, the target and what it could lose (set at the open).
"""
import sqlite3
import sys
from datetime import date

from rich import box
from rich.console import Console
from rich.table import Table

console = Console()


def _usd(x):
    return "—" if x is None else ("-$" if x < 0 else "$") + format(int(round(abs(float(x)))), ",d")


def show(fl, start, end):
    console.print()
    console.print("[bold]Closes %s to %s[/bold]  [dim](plan = the target, the 21-day exit, the loss line, expiry; "
                  "discretion = early by choice or late by hand)[/dim]" % (start, end))
    rows = fl["rows"]
    if not rows:
        console.print("  no closes")
    else:
        t = Table(box=box.SIMPLE_HEAD, pad_edge=False)
        for h, j in (("Day", "left"), ("Name", "left"), ("What closed", "left"), ("Label", "left"), ("Why", "left"),
                     ("Result", "right"), ("Target", "right"), ("Could lose", "right")):
            t.add_column(h, justify=j, no_wrap=(h != "Why"))
        for r in rows:
            lab = ("[green]plan[/green] · " if r["label"] == "plan" else "[yellow]discretion[/yellow] · ") + r["kind"]
            cl = "—" if r.get("ordinary") is None else (
                "%s / %s crash" % (_usd(r["ordinary"]), _usd(r["crash"])) + (" *" if r.get("basis") != "at open" else ""))
            t.add_row(r["closed_on"][5:], r["ticker"], (r["leg_role"] or "").replace("_", " ").lower(), lab,
                      r["detail"] or "", _usd(r["result"]), ("$%.2f" % r["target_price"]) if r.get("target_price") else "—", cl)
        console.print(t)
        T = fl["totals"]
        console.print("Plan: %d closes, %s  ·  Discretion: %d closes, %s (early %d, %s · late %d, %s)" % (
            T["plan"][0], _usd(T["plan"][1]), T["discretion"][0], _usd(T["discretion"][1]),
            T["discretion early"][0], _usd(T["discretion early"][1]), T["discretion late"][0], _usd(T["discretion late"][1])))
        if any(r.get("basis") and r["basis"] != "at open" for r in rows):
            console.print("[dim]* could lose worked out later from the account's rates, not set at the open[/dim]")
    if fl.get("unlabelled"):
        console.print("[yellow]%d close(s) in this span are not labelled[/yellow]" % fl["unlabelled"])
    console.print()


def run():
    args = sys.argv[2:] if len(sys.argv) > 1 and sys.argv[1] == "week" else sys.argv[1:]
    if "-h" in args or "--help" in args:
        console.print(__doc__)
        return
    from helm import closelabels as CL
    if "--selftest" in args:
        sys.exit(0 if CL._selftest() else 1)
    from helm.config import DB_PATH
    today = date.today()
    start, end = CL.week_of(today)
    if "--since" in args:
        i = args.index("--since")
        start, end = date.fromisoformat(args[i + 1]), today
    conn = sqlite3.connect(str(DB_PATH))
    try:
        n = CL.label_new(conn)
        if n:
            console.print("[dim]labelled %d close(s)[/dim]" % n)
        show(CL.friday_list(conn, start, end), start, end)
    finally:
        conn.close()


if __name__ == "__main__":
    run()
