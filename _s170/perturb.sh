set -u
run() {  # name, sed-expression(s)
  name="$1"; shift
  cp bookfills.py /tmp/p.py
  for ex in "$@"; do python3 - /tmp/p.py "$ex" <<'PY'
import sys
path, spec = sys.argv[1], sys.argv[2]
old, new = spec.split("@@@")
t = open(path).read()
assert t.count(old) == 1, "anchor %r appears %d times" % (old[:40], t.count(old))
open(path, "w").write(t.replace(old, new))
PY
  done
  out=$(python3 -B verify_truedays.py /tmp/p.py 2>&1 | tail -4)
  code=$(python3 -B verify_truedays.py /tmp/p.py >/dev/null 2>&1; echo $?)
  echo "--- $name -> exit $code"
  echo "$out" | sed -n '2,4p'
}
run "P1 always use the posted day" '    return text, text != posted@@@    return posted, False'
run "P2 label an exercise as an assignment" '        if arrived == "exercise":@@@        if False:'
run "P3 trust the Book without checking the facts" '        fault = _pair_fault(share, opt)@@@        fault = None'
run "P4 let the key move with the true day" 'base = "book|%s|%s|%s|%s|%s" % (row.get("fill_id"), (row.get("trade_date") or "")[:10],@@@base = "book|%s|%s|%s|%s|%s" % (row.get("fill_id"), (row.get("true_trade_date") or "")[:10],'
run "P5 no fallback when the columns are absent" '    missing = [c for c in TRUE_COLUMNS if rows and c not in rows[0]]@@@    missing = []'
run "P6 halves need not share a day" '    if opt.as_of != share.as_of:@@@    if False:'
echo "=== control, unperturbed ==="
python3 -B verify_truedays.py bookfills.py | tail -2
