# HELM — handover history, 2026-12-04 to 12-06 (s174)

*Moved word for word from `claude/HELM-handover.md` on 2026-12-10 (s176), when the handover passed 60 KB. Search it; don't read it through.*

## s174 (2026-12-04, Friday) -- the put and spread list redesign's first build; every close labelled plan or discretion; the balance rule.
- **Session start, from 12-04 (Russ):** after the mail, read the Book's market report (`for-desks/market-read/`: `read.txt`,
  `call.json`, `day-entry.md`) and lead with it; read any account figure fresh from `for-desks/account-limits.json`, never
  from this file. **The account's ceiling is 40% of the managed book in the Book's file (`rates.ceiling_pct` 40.0, $243,351 on
  12-04), not the 20% this file said on 12-03** -- the jump in room from $4,986 to about $126,000 was that change, not freed
  money. Russ did not take it further.
- **The balance (Russ, "let's give this approach a shot"; standing rules, Who does what):** Russ decides what; the session
  decides how inside agreed work, shows the result with a "choices I made" list, and asks only for a rule or limit change, a
  live-data write or something hard to undo, or a clash with his decisions. Why: every small decision put to him had become noise.
- **The redesign's first build, installed 09:45 (Russ: "go"; board restarted by Russ).** New `helm/putscreen.py` (the rules,
  pure, and the readers of the Book's watchlist, price table and market read); `helm/puttool.py` puts-v3: universe = every
  watchlist name and approved fund (the grade is shown, no longer the floor for puts and spreads; PMCCs keep it); gates --
  company $10bn+ (Book watchlist), $50m+ traded a day (Book price table, nightly), IV percentile 40+ (HELM's morning reading),
  extreme volatility (IV percentile 95+ AND IV over 2.5x the VIX), earnings as before, open interest 500+ at the strike with
  the size cut to a fifth of it (only when read), hard to borrow (IB under 1,000 shares available; only when read); ranked by
  premium per dollar of crash budget (yearly return / the Book's crash figure); the market light cuts new put sizes (the Book's
  `vix_vs_3m`: under 0.90 normal, 0.90-1.00 amber x0.75, above 1.00 red x0.5; one contract never cut to none; unreadable ->
  the last colour, said). Shown: health warning, how often the stock fell as far as the strike, trend, IV minus realized.
  Company figures over a week old -> an amber "due a refresh" note, never a fallback (Russ); a missing or unreadable company
  file -> the old screen, said. `HELM_PUTS_V2=1` runs the old list. The chain reader now reads open interest from
  `putOpenInterest` / `callOpenInterest` (it had always read 0) and, for the lists, IB's shares to borrow (tick 236). The
  spread list uses the same screen and is grouped by price condition; spread sizes are not cut by the light (the spec says
  puts). Today: the light line, "Per crash $", "Fell that far", "Health"; Reference entries for each. Files: helm
  `helm/putscreen.py` (new), `helm/puttool.py`, `helm/cli/puts_cmd.py`, `helm/spreadtool.py`, `helm/cli/spreads_cmd.py`,
  `helm/todayview.py`, `helm/boardview.py`, `helm/cli/open_cmd.py`; helm-pg `templates/today.html`, `templates/reference.html`
  (backups `.bak-20261204-s174`). `_s174/`: verify_s174.py (47 engine + 12 board checks), perturb.sh (11 breaks, each caught),
  install_s174.sh, CHECKSUMS.txt, probe_oi_borrow.py, replay_both_ways.py, samples.
- **The first live list (12:39):** 134 looked at, 61 passed the screen, 33 with a put inside every rule; open interest and
  shares-to-borrow read on every line (MU, PANW, XLK off for open interest). Top: SK Hynix (too new -- its crash figure is the
  one-third floor, so the ranking flatters it), ARM, SLV, SMH, DELL; seven of the top 13 chips/AI. Russ passed on SK Hynix and
  found nothing exciting -- the Book's read has options pricing ~18% of movement against ~31% realized. **Note sent to the Book
  12:50** (the list changed; asks whether names with a short price history should carry a heavier crash figure).
- **Every close labelled plan or discretion, and the Friday list (Russ's 11-27 rule; built and installed ~10:05).** New
  `helm/closelabels.py` (tables `close_labels`, `open_risk`), `helm/cli/week_cmd.py` (`helm week [--since DATE]`); `helm
  fills` labels new closes after it writes; Today's "This week's closes" (read-only). Plan = expired, target (bought back at
  half or less), time exit (21 days left, by the next trading day), loss line (a put's two of three close lines, from 11-27;
  a PMCC long at half its cost), called away; discretion = early or late (a plan line passed more than a trading day before
  the close; an assigned put). Could lose = the account's ordinary and crash figures, set when HELM first sees the position;
  older positions "worked out later". Russ ran `helm week --since 2026-10-24` (34 labelled): plan 19, +$882; discretion 15,
  -$27,127 (early 9, -$19,247; late 6, -$7,880). Files: helm `helm/closelabels.py`, `helm/cli/week_cmd.py` (new), `helm.py`,
  `helm/cli/fills_cmd.py`, `helm/todayview.py`; helm-pg `engine_store.py`, `templates/today.html`, `templates/reference.html`
  (backups `.bak-20261204-s174b`). `_s174/verify_s174_labels.py` (18 checks), `perturb_labels.sh` (4 breaks, caught).
- **Corteva is $5.5bn in the company file (Russ: correct)** -> off the put and spread lists by size.
- **Sunday 12-06 -- a covered call's floor counts all the income (Russ: "it should factor in total income"; "a nickel").**
  A call on HELM-held shares may be struck down to break-even on the whole trade + $0.05 a share: the effective basis (strike
  paid less the put's premium) less the net premium of covered calls already CLOSED on those shares since they arrived
  (`calltool.banked`; a PMCC's short is not counted), less this call's mid (`calltool.share_floor`). A covered-call roll counts
  the current call's premium less its buy-back and the new call at the bid (`rolltool`). "If called" and the roll's "let the
  shares go" show the whole trade. Before: strike >= the effective basis, no call income counted. No shares are held, so
  nothing changes until the next assignment. Files: helm `helm/calltool.py`, `helm/rolltool.py`, `helm/cli/calls_cmd.py`
  (backups `.bak-20261206-s174c`); both self-tests pass, four breaks caught; `helm calls --last` reads the same on a copy.
  Also seen, not changed: the roll tool's "take the shares -- HELM leans" line for a put still carries the assignment lean
  the 11-29 rules retired.
- **The PMCC search (Fri 15:37, run in the last hour):** 39 pairs; nine of the top ten in downtrends; chips dominate; Valero and
  PepsiCo the cleanest (not falling, real width room). Nothing bought. Nike's next call (Jan-15 40, about $0.58) waits for
  the 12-17 report (Russ, again 12-04).
- **Mail:** `from-book/` empty at the start; sent 12:50 (above).
- **Not committed:** everything above, these records and `_s174/`.

