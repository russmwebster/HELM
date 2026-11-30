"""s169c: what the per-name crash count does to the sizes HELM actually proposed, run through the patched code
itself (helm.accountlimits.apply) rather than a copy of its arithmetic. Read-only. Usage: ENG=<tree> impact_s169c.py DB"""
import collections
import os
import sqlite3
import sys

sys.path.insert(0, os.environ.get("ENG", "/tmp/s169c/helm"))
from helm import accountlimits as AL      # noqa: E402

print("loaded %s\n  %s" % (AL.__file__, AL.RULE_VERSION))
A = AL.read()
print("  the account's file: %s · flat share %.2f · room under the ceiling %s"
      % (A["state"], A["put_crash_share"], AL._money(A["room_ceiling"])))
db = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
db.row_factory = sqlite3.Row
rows = db.execute("SELECT * FROM put_candidates WHERE strike IS NOT NULL AND spot IS NOT NULL").fetchall()
chg, same, binds = [], 0, collections.Counter()
for r in rows:
    helm = (int(r["size_n"] or 0) or 1, "sleeve_name", "x")      # HELM's own size as it was run (min 1 to compare)
    cash = float(r["strike"]) * 100.0
    flat = AL.apply("CSP", cash, helm, A=A)
    name = AL.apply("CSP", cash, helm, A=A, ticker=r["ticker"], strike=float(r["strike"]), spot=float(r["spot"]))
    share, _ = AL.put_crash_share(A, r["ticker"], float(r["strike"]), float(r["spot"]))
    lab, _amt = AL.cash_cap(A, "CSP", share)
    binds[lab] += 1
    if flat[0] != name[0]:
        chg.append((r["ticker"], float(r["spot"]), float(r["strike"]), share, flat[0], name[0], name[2]))
    else:
        same += 1
print("\n%d recorded candidates: unchanged %d, CHANGED %d" % (len(rows), same, len(chg)))
print("the limit that binds, per name:", dict(binds))
seen = set()
for t, px, k, sh, a, b, note in chg:
    print("  %-5s spot %8.2f strike %7g (%4.1f%% out) crash share %5.1f%%  flat %d -> per name %d"
          % (t, px, k, (px - k) / px * 100, sh * 100, a, b))
    if t not in seen:
        seen.add(t)
        print("        %s" % note[:150])
