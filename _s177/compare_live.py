"""s177: the put list, old reader against the new batched one, on the LIVE market. Records nothing.

Run on the Mac, after 13:05 and outside 15:15-15:50, with nothing else reading chains (the board's put list,
"Price covered calls", the PMCC search):

    cd ~/Projects/helm && python3 _s177/compare_live.py

It runs the installed put list (one name at a time, ~20-25 minutes), then the new one from
_s177/newtree (in batches), each in its own process, reading the live database and recording nothing.
Then it compares them name by name and writes _s177/compare_live_out.json. Quotes move between the two
runs, so a few contracts may differ at the edges; the summary says which and why.
"""
import json, os, subprocess, sys, time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHILD = r'''
import json, os, sys, time, datetime as dt
tree, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree)
from helm import puttool as P
from helm.db import get_conn
t0 = time.time()
run = P.build(get_conn(), dt.date.today())
el = time.time() - t0
json.dump({"code": P.__file__, "seconds": round(el, 1), "batched": getattr(P, "batched", lambda: False)(),
           "n_checked": run["n_checked"], "n_found": run["n_found"], "stopped": run.get("stopped"),
           "rejects": run["rejects"],
           "found": {c["ticker"]: {k: c.get(k) for k in ("rank", "expiry", "strike", "mid", "delta", "spread_pct",
                                                         "ann_return", "size_n", "shortable_shares")}
                     for c in run["candidates"]},
           "index": [{k: x.get(k) for k in ("ticker", "expiry", "strike", "mid", "note")} for x in run["index"]]},
          open(out, "w"), indent=1, default=str)
'''


def one(tree, tag):
    out = os.path.join(HERE, "compare_%s.json" % tag)
    env = dict(os.environ, HELM_ROOT=ROOT)
    env.pop("HELM_PUTS_SERIAL", None)
    print("%s  running the %s put list (%s)..." % (datetime.now().strftime("%H:%M:%S"), tag, tree), flush=True)
    p = subprocess.run([sys.executable, "-B", "-c", CHILD, tree, out], env=env, cwd=ROOT)
    if p.returncode != 0:
        sys.exit("the %s run failed (above)" % tag)
    r = json.load(open(out))
    print("          done in %.1f minutes: %d names read, %d with a put" % (r["seconds"] / 60, r["n_checked"], r["n_found"]))
    return r


def kind(why):
    return (why or "").split("(")[0].split(",")[0].rstrip("0123456789.% ").strip()[:60]


old = one(ROOT, "installed")
new = one(os.path.join(HERE, "newtree"), "new")
fo, fn = old["found"], new["found"]
both = sorted(set(fo) & set(fn))
same = [t for t in both if (fo[t]["expiry"], fo[t]["strike"]) == (fn[t]["expiry"], fn[t]["strike"])]
diff = {t: [fo[t], fn[t]] for t in both if t not in same}
only_old = {t: new["rejects"].get(t) for t in sorted(set(fo) - set(fn))}
only_new = {t: old["rejects"].get(t) for t in sorted(set(fn) - set(fo))}
rk = sorted(set(old["rejects"]) | set(new["rejects"]))
reason_diff = {t: [old["rejects"].get(t), new["rejects"].get(t)] for t in rk
               if t in old["rejects"] and t in new["rejects"] and kind(old["rejects"][t]) != kind(new["rejects"][t])}
borrow = [sum(1 for v in f.values() if v.get("shortable_shares") is None) for f in (fo, fn)]
summary = {"minutes": [round(old["seconds"] / 60, 1), round(new["seconds"] / 60, 1)],
           "with_a_put": [len(fo), len(fn)], "same_contract": len(same), "different_contract": diff,
           "found_only_by_installed": only_old, "found_only_by_new": only_new,
           "left_off_for_a_different_kind_of_reason": reason_diff,
           "borrow_not_read": borrow, "new_code": new["code"], "new_batched": new["batched"]}
json.dump({"installed": old, "new": new, "summary": summary}, open(os.path.join(HERE, "compare_live_out.json"), "w"),
          indent=1, default=str)
print("\ninstalled %.1f min · new %.1f min" % tuple(summary["minutes"]))
print("with a put: installed %d · new %d · same contract chosen on %d of %d found by both"
      % (len(fo), len(fn), len(same), len(both)))
print("different contract: %d · found by one only: %d / %d · left off for a different kind of reason: %d"
      % (len(diff), len(only_old), len(only_new), len(reason_diff)))
print("borrow figure not read: installed %d · new %d" % tuple(borrow))
print("details: _s177/compare_live_out.json")
