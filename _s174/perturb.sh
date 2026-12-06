#!/bin/bash
# s174: each perturbation must FAIL the harness part named; "control" must pass both, files byte-identical after.
N=/tmp/s174; H=$HOME/mnt/helm/_s174
run(){ PYTHONPATH=/tmp/pylib TMPDIR=/tmp timeout 175 python3 -B $H/verify_s174.py $1 $N/helm $N/helm-pg $N/old/helm $N/old/helm-pg $HOME/mnt/for-desks $HOME/mnt/helm/data/helm.db >/tmp/s174_out.txt 2>&1; echo "exit $? ($(grep -c '^FAIL' /tmp/s174_out.txt) failed: $(grep '^FAIL' /tmp/s174_out.txt | head -2 | cut -c6-80 | tr '\n' ';')) $(grep -m1 Traceback /tmp/s174_out.txt)"; }
p(){ F=$1; cp $F /tmp/s174_good; python3 - "$F" "$4" "$5" <<'PY'
import sys
f,a,b=sys.argv[1:4]; t=open(f).read(); assert t.count(a)==1,(a,t.count(a)); open(f,'w').write(t.replace(a,b))
PY
echo -n "$2 -> "; run $3; cp /tmp/s174_good $F; }
PS=$N/helm/helm/putscreen.py; PT=$N/helm/helm/puttool.py; TP=$N/helm-pg/templates/today.html
case "$1" in
1) p $PS "the light never cuts"            engine 'if not n or factor >= 1.0:' 'if True:';;
2) p $PT "ranked by yearly return again"   engine 'for r in (rank_v3(bests) if screen_ver == "v3" else rank(bests)):' 'for r in rank(bests):';;
3) p $PS "no size gate"                    engine 'CAP_MIN_BN = 10.0' 'CAP_MIN_BN = 0.0';;
4) p $PT "the old-rules switch ignored"    engine 'return os.environ.get("HELM_PUTS_V2") != "1"' 'return True';;
5) p $PS "open interest never checked"     engine 'if oi_read and (oi or 0) < OI_MIN:' 'if False:';;
6) p $PS "old figures never flagged"       engine 'if asof and _d(asof) and (today - _d(asof)).days > WATCHLIST_NOTE_DAYS:' 'if False:';;
10) p $PT "trading read from the company file" engine '(figs.get(t) or {}).get("dvol"))' 'None)';;
7) p $TP "no market light on Today"        board  "{% if V3 and pu.light %}" "{% if False %}";;
8) p $TP "group rows too narrow"           board  "{% set nc = (16 if G else 15) + (3 if V3 else 0) %}" "{% set nc = (16 if G else 15) %}";;
9) p $PS "hard to borrow never checked"    engine 'if shares is not None and shares < BORROW_MIN_SHARES:' 'if False:';;
11) p $TP "no refresh reminder on Today"   board "{% if V3 and pu.company_note %}" "{% if False %}";;
control) for f in $PS $PT $TP; do sha256sum $f | cut -c1-16; done > /tmp/s174_sums; echo -n "control engine -> "; run engine; echo -n "control board -> "; run board; for f in $PS $PT $TP; do sha256sum $f | cut -c1-16; done | diff - /tmp/s174_sums && echo "files byte-identical";;
esac
