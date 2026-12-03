#!/bin/bash
# s173: each perturbation must FAIL the suite; the control (last) must pass and the file must be byte-identical after.
S=${1:-/tmp/s173}; F=$S/helm/helm/cli/puts_cmd.py; H=$HOME/mnt/helm/_s173; cp $F /tmp/s173_puts_good.py
run(){ PYTHONPATH=/tmp/pylib python3 -B $H/verify_reading_unlock.py $S/helm $S/helm-pg >/tmp/s173_out.txt 2>&1; echo "exit $? ($(grep -c '^FAIL' /tmp/s173_out.txt) failed: $(grep '^FAIL' /tmp/s173_out.txt | head -2 | cut -c6-70 | tr '\n' ';'))"; }
p(){ cp /tmp/s173_puts_good.py $F; python3 - "$F" "$2" "$3" <<'PY'
import sys
f,a,b=sys.argv[1:4]; t=open(f).read(); assert t.count(a)==1,(a,t.count(a)); open(f,'w').write(t.replace(a,b))
PY
echo -n "$1 -> "; run; }
p "drop the date test"   'and str(st.get("run_at") or "")[:10] == today)' ')'
p "drop the slot test"   'and st.get("slot") == slot' ''
p "drop the ok test"     'st.get("ok") is True and st.get("status") == "ok"' 'True'
p "drop the source test" 'and str(st.get("source") or "").startswith("helm snapshot")' ''
p "drop the finished test" 'and (st.get("snapshot") or {}).get("finished")' ''
p "never unlock"         'if w and _reading_done(w.split("-")[0], now):' 'if False:'
p "always unlock"        'if w and _reading_done(w.split("-")[0], now):' 'if w:'
cp /tmp/s173_puts_good.py $F; echo -n "control -> "; run; cmp $F /tmp/s173_puts_good.py && echo "file restored byte-identical"
