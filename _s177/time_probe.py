"""s177: where does the put list's time go? READ-ONLY timing probe.

Run on the Mac, outside 10:00-10:35, 12:30-13:05 and 15:15-15:50, and not while the board's put list,
"Price covered calls" or the PMCC search is running (they share IB Gateway client 15):

    cd ~/Projects/helm && python3 _s177/time_probe.py IWM AAPL XOM

It calls the put list's own reader (puttool.fetch_contracts) for each name, exactly as `helm puts` does,
and times each step. It records nothing, writes no table and places nothing. Output: one block per name
and a summary; it also writes _s177/time_probe_out.json for the session to read.
"""
import json, os, sys, time
from collections import defaultdict
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("HELM_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

T = defaultdict(float)       # seconds per step, this name
N = defaultdict(int)         # calls per step, this name


def wrap(cls, name, key):
    import inspect
    static = isinstance(inspect.getattr_static(cls, name), staticmethod)   # IB.sleep is a staticmethod
    orig = getattr(cls, name)

    def timed(call):
        t0 = time.perf_counter()
        try:
            return call()
        finally:
            T[key] += time.perf_counter() - t0
            N[key] += 1
    if static:
        setattr(cls, name, staticmethod(lambda *a, **k: timed(lambda: orig(*a, **k))))
    else:
        setattr(cls, name, lambda self, *a, **k: timed(lambda: orig(self, *a, **k)))


def main(names):
    import ib_insync
    IB = ib_insync.IB
    for meth, key in (("connect", "connect"), ("qualifyContracts", "qualify"),
                      ("reqSecDefOptParams", "strike list"), ("reqMktData", "quote requests"),
                      ("sleep", "fixed waits"), ("disconnect", "disconnect"),
                      ("reqMarketDataType", "other ib")):
        wrap(IB, meth, key)
    from helm import puttool as P
    out, today = [], date.today()
    print("put list timing probe -- %s -- reader: %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                                          P.fetch_contracts.__module__))
    for t in names:
        T.clear(); N.clear()
        t0 = time.perf_counter()
        rows, spot, err = P.fetch_contracts(t, today)
        total = time.perf_counter() - t0
        ib_time = sum(T.values())
        rec = {"ticker": t, "total": round(total, 2), "outside_ib": round(total - ib_time, 2),
               "steps": {k: round(v, 2) for k, v in T.items()}, "calls": dict(N),
               "contracts": len(rows or []), "spot": spot, "err": err}
        out.append(rec)
        print("\n%s  total %.1fs  (Yahoo and other work outside the broker %.1fs)" % (t, total, total - ib_time))
        for k in sorted(T, key=lambda k: -T[k]):
            print("   %-15s %5.1fs  (%d calls)" % (k, T[k], N[k]))
        print("   contracts read %d%s" % (len(rows or []), ("  -- " + err) if err else ""))
    if out:
        avg = sum(r["total"] for r in out) / len(out)
        print("\naverage %.1fs a name; quote lines a name: %s"
              % (avg, ", ".join("%s %d" % (r["ticker"], r["calls"].get("quote requests", 0)) for r in out)))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "time_probe_out.json"), "w") as f:
        json.dump({"run_at": datetime.now().isoformat(timespec="seconds"), "names": out}, f, indent=1)


if __name__ == "__main__":
    main([a.upper() for a in sys.argv[1:]] or ["IWM", "AAPL", "XOM"])
