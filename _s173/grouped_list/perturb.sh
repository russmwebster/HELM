#!/bin/bash
# s173 grouped list: each perturbation must FAIL its part of the harness; "control" must pass both parts, files byte-identical.
B=/tmp/s173d; H=$HOME/mnt/helm/_s173/grouped_list
run(){ PYTHONPATH=/tmp/pylib TMPDIR=/tmp timeout 170 python3 -B $H/verify_grouped_list.py $1 $B/new $B/new/helm-pg $B/old $B/old/helm-pg $HOME/mnt/for-desks $HOME/mnt/helm/data/helm.db >/tmp/s173d_out.txt 2>&1; echo "exit $? ($(grep -c '^FAIL' /tmp/s173d_out.txt) failed: $(grep '^FAIL' /tmp/s173d_out.txt | head -2 | cut -c6-70 | tr '\n' ';'))"; }
p(){ F=$1; cp $F /tmp/s173d_good; python3 - "$F" "$4" "$5" <<'PY'
import sys
f,a,b=sys.argv[1:4]; t=open(f).read(); assert t.count(a)==1,(a,t.count(a)); open(f,'w').write(t.replace(a,b))
PY
echo -n "$2 -> "; run $3; cp /tmp/s173d_good $F; }
PC=$B/new/helm/pricecond.py; AL=$B/new/helm/accountlimits.py; PT=$B/new/helm/puttool.py; TP=$B/new/helm-pg/templates/today.html
case "$1" in
1) p $PC "a stale table still groups"      engine 'if n is not None and n > 1:' 'if False:';;
2) p $PC "a name behind the rest not marked" engine 'elif r["as_of"] and T["as_of"] and r["as_of"] < T["as_of"]:' 'elif False:';;
3) p $PC "groups show names that don't fit" engine '"rows": fit[:per_group]' '"rows": mem[:per_group]';;
4) p $AL "the group rate ignored"           engine 'if g and g in by:' 'if False:';;
5) p $PT "the condition not recorded"       engine 'tuple(c.get(k) for k in CAND_COLS + COND_COLS))' 'tuple(None if k in COND_COLS else c.get(k) for k in CAND_COLS + COND_COLS))';;
6) p $PT "reader breaks on an old table"    engine 'cols = CAND_COLS + tuple(k for k in COND_COLS if k in have)' 'cols = CAND_COLS + COND_COLS';;
7) p $TP "Today never groups"               board "{% set G = pu.cond if (pu.cond and pu.cond.state == 'grouped') else None %}" "{% set G = None %}";;
control) for f in $PC $AL $PT $TP; do sha256sum $f | cut -c1-16; done > /tmp/s173d_sums; echo -n "control engine -> "; run engine; echo -n "control board -> "; run board; for f in $PC $AL $PT $TP; do sha256sum $f | cut -c1-16; done | diff - /tmp/s173d_sums && echo "files byte-identical";;
esac
