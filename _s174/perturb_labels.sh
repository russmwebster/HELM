#!/bin/bash
N=/tmp/s174; H=$HOME/mnt/helm/_s174
run(){ PYTHONPATH=/tmp/pylib TMPDIR=/tmp timeout 175 python3 -B $H/verify_s174_labels.py $N/helm $N/helm-pg $N/live/helm $N/live/helm-pg $HOME/mnt/for-desks $HOME/mnt/helm/data/helm.db >/tmp/s174l_out.txt 2>&1; echo "exit $? ($(grep -c '^FAIL' /tmp/s174l_out.txt) failed: $(grep '^FAIL' /tmp/s174l_out.txt | head -2 | cut -c6-80 | tr '\n' ';')) $(grep -m1 Traceback /tmp/s174l_out.txt)"; }
p(){ F=$1; cp $F /tmp/s174l_good; python3 - "$F" "$3" "$4" <<'PY'
import sys
f,a,b=sys.argv[1:4]; t=open(f).read(); assert t.count(a)==1,(a,t.count(a)); open(f,'w').write(t.replace(a,b))
PY
echo -n "$2 -> "; run; cp /tmp/s174l_good $F; }
CL=$N/helm/helm/closelabels.py; TP=$N/helm-pg/templates/today.html
case "$1" in
1) p $CL "an assignment reads as plan" '        return "discretion", "late", "assigned' '        return "plan", "late", "assigned';;
2) p $CL "closes labelled twice" "AND l.id NOT IN (SELECT leg_id FROM close_labels) ORDER BY l.close_date, l.id" "ORDER BY l.close_date, l.id";;
3) p $TP "no week section on Today" "{% if wk and not wk.error %}" "{% if False %}";;
4) p $CL "late never detected" "    if closed_on > sessions(first[0]):" "    if False:";;
control) sha256sum $CL $TP | cut -c1-16 > /tmp/s174l_sums; echo -n "control -> "; run; sha256sum $CL $TP | cut -c1-16 | diff - /tmp/s174l_sums && echo "files byte-identical";;
esac
