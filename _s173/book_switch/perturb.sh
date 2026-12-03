#!/bin/bash
# s173: each perturbation must FAIL the suite; the control (last) must pass and the file come back byte-identical.
S=/tmp/s173b; O=/tmp/s173old; H=$HOME/mnt/helm/_s173/book_switch; F=$S/helm/cli/fills_cmd.py; cp $F /tmp/s173b_fills_good.py
run(){ PYTHONPATH=/tmp/pylib python3 -B $H/verify_book_switch.py $S $O $HOME/mnt/for-desks $HOME/mnt/helm/data/helm.db >/tmp/s173b_out.txt 2>&1; echo "exit $? ($(grep -c '^FAIL' /tmp/s173b_out.txt) failed: $(grep '^FAIL' /tmp/s173b_out.txt | head -2 | cut -c6-60 | tr '\n' ';'))"; }
p(){ cp /tmp/s173b_fills_good.py $F; python3 - "$F" "$2" "$3" <<'PY'
import sys
f,a,b=sys.argv[1:4]; t=open(f).read(); assert t.count(a)==1,(a,t.count(a)); open(f,'w').write(t.replace(a,b))
PY
echo -n "$1 -> "; run; }
p "book from the old cutoff (no start date)" 'p = FI.plan(conn, [exp], cutoff=start,' 'p = FI.plan(conn, [exp], cutoff=FI.CUTOFF,'
p "no download-overlap guard"                'if over and over >= start:' 'if False:'
p "no Book-booked guard on downloads"        '        if booked:' '        if False:'
p "money-market dividends not filtered"      'and sym.rstrip("*") in MONEY_MARKET' 'and False'
p "unassigned rows not shown"                '    if waiting:' '    if False:'
p "--book ignored"                           '    if source == "book" and not path:' '    if False:'
p "default back to download"                'DEFAULT_SOURCE = "book"' 'DEFAULT_SOURCE = "download"'
cp /tmp/s173b_fills_good.py $F; echo -n "control -> "; run; cmp $F /tmp/s173b_fills_good.py && echo "file restored byte-identical"
