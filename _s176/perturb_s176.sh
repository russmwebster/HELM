#!/bin/bash
# s176: each break must make verify_s176.py fail; then the unbroken tree must pass (control last).
S=/tmp/s176; V=$HOME/mnt/helm/_s176/verify_s176.py; D=$HOME/mnt/for-desks
run() { (cd /tmp && TMPDIR=/tmp python3 -B $V $1 $2 $S/old/helm $S/old/helm-pg $S/db.sqlite $D > /tmp/s176/p.out 2>&1); echo $?; }
brk() { name=$1; file=$2; old=$3; new=$4
  rm -rf $S/p; mkdir -p $S/p; cp -r $S/helm $S/p/helm; cp -r $S/helm-pg $S/p/helm-pg
  python3 -c "import sys;p,o,n=sys.argv[1:];t=open(p).read();assert t.count(o)==1,p;open(p,'w').write(t.replace(o,n))" "$S/p/$file" "$old" "$new"
  rc=$(run $S/p/helm $S/p/helm-pg); f=$(grep -c FAIL /tmp/s176/p.out)
  [ "$rc" != 0 ] && echo "caught  $name ($f failing)" || echo "MISSED  $name"; }
brk "booked rows still listed" helm/helm/bookfills.py 'if f.as_of < start or k in known:' 'if f.as_of < start:'
brk "no start date"            helm/helm/bookfills.py 'if f.as_of < start or k in known:' 'if k in known:'
brk "line not on the board"    helm-pg/templates/today.html '{% if ua and ua.unbooked %}' '{% if False %}'
brk "wrong date shown"         helm/helm/bookfills.py '"day": f.as_of,' '"day": f.run_date[:4] + "-01-01",'
rm -rf $S/p
rc=$(run $S/helm $S/helm-pg); [ "$rc" = 0 ] && echo "control passes" || { echo "CONTROL FAILED"; tail -5 /tmp/s176/p.out; }
