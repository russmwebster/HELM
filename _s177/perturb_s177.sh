#!/bin/bash
# s177: each break must make verify_s177 FAIL; the unbroken control (last) must PASS.
# usage: perturb_s177.sh OLD_TREE NEW_TREE MASTER_DB
OLD=$1; NEW=$2; DB=$3; V=$(dirname "$0")/verify_s177.py; R=0
run() { PYLIB=${PYLIB:-/tmp/pylib} python3 -B "$V" "$OLD" "$1" "$DB" "$2" > /tmp/s177_p_$2.log 2>&1; echo $?; }
brk() {  # name, sed expression on open_cmd.py
  local T=/tmp/s177_brk_$1; rm -rf $T; cp -a "$NEW" $T
  python3 - "$T/helm/cli/open_cmd.py" "$2" "$3" <<'PY'
import sys; p, a, b = sys.argv[1:4]; s = open(p).read(); assert s.count(a) == 1, a; open(p, "w").write(s.replace(a, b))
PY
  rc=$(run $T $1); rm -rf $T; if [ "$rc" != 0 ]; then echo "caught  $1"; else echo "MISSED  $1"; R=1; fi
}
rc=$(run "$NEW" no-cancel);      if [ "$rc" != 0 ]; then echo "caught  no-cancel"; else echo "MISSED  no-cancel"; R=1; fi
rc=$(run "$NEW" no-borrow-new);  if [ "$rc" != 0 ]; then echo "caught  no-borrow-new"; else echo "MISSED  no-borrow-new"; R=1; fi
brk delta-band "if (delta is None or not (delta_min <= delta <= delta_max)) and not _is_pin:" "if (delta is None or not (delta_min <= delta < delta_max - 0.02)) and not _is_pin:"
brk line-cap "def fetch_chains_batched(reqs, line_cap=40, client_id=15):" "def fetch_chains_batched(reqs, line_cap=400, client_id=15):"
brk batch-window '                    filtered = _strike_window(all_strikes, r["spot"], r["atr"], r.get("strike_range"))' '                    filtered = _strike_window(all_strikes, r["spot"], r["atr"], None)'
rc=$(run "$NEW" control);        if [ "$rc" == 0 ]; then echo "passes  control (last)"; else echo "FAILED  control"; R=1; fi
exit $R
