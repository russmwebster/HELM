# HELM — handover history: s175 (2026-12-06 evening -> 12-09)

*Moved word for word from `claude/HELM-handover.md` at the s177 checkpoint (2026-12-14), when the handover passed 60 KB.*

## s175 (2026-12-06 evening -> 12-09) -- charter v0.14; calls only on HELM's own shares. 
- **Calls only on HELM's own shares (Russ, 12-09 15:01: "your desk (HELM) writes calls only on shares it holds itself, never
  on Factor Lab's stock or the on-purpose names").** Standing rules, new s175 block; supersedes the 11-27 direction (HELM
  scanning calls on every long position in the account, the on-purpose names CIFR, FRVO, SPMO, DBMF, GLD included) and s167's
  "only at Russ's direction". PMCC shorts unchanged. No code change: `helm calls` reads only `stock_positions` and PMCC longs,
  never `for-desks/holdings.csv`. **Charter v0.14 still says calls on Factor Lab's stock at Russ's direction -- correct it in
  v0.15** (a new file).
- **Charter v0.14 written 12-06** (Russ: "yes go on write"): `~/Projects/charters/desk-charter-helm-v0.14.md`, published as
  `claude/desk-charter-HELM-v0.14.md`, the Book told (`to-book/2026-12-06-1500-helm-charter-v0-14.md`). New form: states
  what is true now and leaves the history in v0.13 (untouched); §4a (diagonals) not carried. Pays the s160-s163 debt (the
  options screen, the mailbox, the one-book page).
- **The Book's note 12-06 10:35 (read, filed): a name with under two years of prices carries a crash figure of at least a
  half** (Russ's decision in the Book; SK Hynix a third -> a half). Nothing for HELM to change; the list reads it fresh.
- **Mon 12-07:** the account's ceiling is **back to 20%** in the Book's limits file (built 12-07 14:59: $120,870 on a
  $604,352 managed book; room under it **-$1,041**; under the crash budget $28,576) -- Friday's 40% has gone; why is the
  Book's (only if Russ asks). **Market light amber** (Friday's `vix_vs_3m` 0.961; VIX 21.67, 84th percentile of the year;
  options pricing ~22% of movement against ~28% realized). Russ ran the put list (15:20: 134 read, 69 through the screen, 38
  with a put; every size declined -- no room) and switched to calls. **Calls priced 12-08 13:17 and 12-09 14:59:** Chevron has
  its January short; Nike nothing on 12-08 (width floor / delta), and on 12-09 Nike and AbbVie off on the spread (11%, the
  rule is under 10%); AbbVie had a choice on 12-08. Nothing sold. Nike's next call still waits for its 12-17 report.
- **Seen, not changed:** `call_runs.rule_version` still reads "strike >= effective basis" -- the 12-06 floor change didn't
  update the version text (`calltool` RULE_VERSION; bump it with the next calls change). The roll tool's retired "take the
  shares" lean on a put (from s174) is still there.
- **Book (12-09):** PMCCs ABBV (long only), CVX (short Jan-15 230), NKE (long only); no puts, spreads or shares.
- **Mail:** `from-book/` empty 12-09. **Committed:** s174 is in (helm `9993453`, helm-pg `b50bdbb`, pushed); s175's records
  are not (Russ: `_records/HELM-standing-rules.md`, `_records/HELM-handover.md`).

