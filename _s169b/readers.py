"""s169b: reader against reader. For every trade both sources carry, do the Book's rows hand the booker the same
fields as a Fidelity download's rows? Pure comparison -- no database state, nothing booked."""
import os, sys, collections
sys.path.insert(0, "/tmp/s169b"); sys.path.insert(0, os.path.expanduser("~/mnt/helm"))
import bookfills
from helm import brokerfills as BF
dl = os.path.expanduser("~/mnt/Downloads")
paths = [os.path.join(dl, f) for f in sorted(os.listdir(dl)) if f.lower().startswith("accounts_history")]
web = []
for p in paths:
    try:
        e = BF.read_export(p)
        web.append(e)
        print("read %-26s %d rows, downloaded %s" % (os.path.basename(p), len(e.fills), e.downloaded))
    except Exception as ex:
        print("skip %-26s %s" % (os.path.basename(p), ex))
bk, _ = bookfills.read_trades(os.path.expanduser("~/mnt/for-desks/trades.csv"))
FIELDS = ("event", "is_option", "ticker", "option_type", "strike", "expiration",
          "leg_direction", "open_close", "qty", "price", "commission", "fees")
def key(f):
    return (f.as_of or "", f.ticker or "", f.expiration or "", f.option_type or "", f.strike or 0.0,
            abs(f.qty), -1.0 if f.price is None else round(f.price, 4))
W = {}
for e in web:
    for f in e.fills:
        W.setdefault(key(f), []).append(f)
B = {}
for f in bk.fills:
    B.setdefault(key(f), []).append(f)
common = sorted(set(W) & set(B))
print("\nweb rows %d (%d distinct), Book HELM rows %d (%d distinct), in both %d"
      % (sum(len(v) for v in W.values()), len(W), len(bk.fills), len(B), len(common)))
diffs = collections.Counter(); examples = {}
for k in common:
    a, b = W[k][0], B[k][0]
    for fld in FIELDS:
        x, y = getattr(a, fld), getattr(b, fld)
        if isinstance(x, float) and isinstance(y, float):
            same = abs(x - y) < 0.005
        else:
            same = x == y
        if not same:
            diffs[fld] += 1
            examples.setdefault(fld, (k, x, y))
print("\nfields that differ on a trade both sources carry:")
if not diffs:
    print("   none -- every field matches on all %d" % len(common))
for fld, n in diffs.most_common():
    k, x, y = examples[fld]
    print("   %-14s %d of %d   e.g. %s  web=%r  book=%r" % (fld, n, len(common), k[:2], x, y))
onlyw = sorted(set(W) - set(B)); onlyb = sorted(set(B) - set(W))
print("\nonly the download has: %d   only the Book has: %d" % (len(onlyw), len(onlyb)))
for k in onlyw[:8]:
    f = W[k][0]
    print("   web only : %s %-6s %-10s %-4s x%-4g @%-8s %s" % (k[0], k[1], k[2] or "-", str(k[3])[:4], k[5], k[6], f.event))
for k in onlyb[:8]:
    f = B[k][0]
    print("   book only: %s %-6s %-10s %-4s x%-4g @%-8s %s" % (k[0], k[1], k[2] or "-", str(k[3])[:4], k[5], k[6], f.event))
