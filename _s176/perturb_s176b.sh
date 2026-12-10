#!/bin/bash
# s176b: each break must make verify_s176b.py fail; the unbroken tree must pass (control last).
S=/tmp/s176; V=$HOME/mnt/helm/_s176/verify_s176b.py; D=$HOME/mnt/for-desks
run() { (cd /tmp && TMPDIR=/tmp python3 -B $V $1 $2 $S/base/helm $S/base/helm-pg $S/db.sqlite $D > $S/pb.out 2>&1); echo $?; }
brk() { name=$1; file=$2; old=$3; new=$4
  rm -rf $S/p; mkdir -p $S/p; cp -r $S/helm $S/p/helm; cp -r $S/helm-pg $S/p/helm-pg
  python3 -c "import sys;p,o,n=sys.argv[1:];t=open(p).read();assert t.count(o)==1,p;open(p,'w').write(t.replace(o,n))" "$S/p/$file" "$old" "$new"
  rc=$(run $S/p/helm $S/p/helm-pg); f=$(grep -c FAIL $S/pb.out)
  [ "$rc" != 0 ] && echo "caught  $name ($f failing)" || echo "MISSED  $name"; }
brk "reading does not import"   helm/helm/cli/check_cmd.py '    _autofills_before_snapshot()
    try:' '    try:'
brk "import runs as a dry run"  helm/helm/autofills.py 'F._run_book(True, True,' 'F._run_book(False, True,'
brk "off switch ignored"        helm/helm/cli/check_cmd.py 'if _os.environ.get("HELM_AUTOFILLS_OFF") == "1":' 'if False:'
brk "last booking dropped"      helm/helm/autofills.py 'else prev.get("last_booked"))' 'else None)'
brk "a failure stops the reading" helm/helm/cli/check_cmd.py '    except Exception as _e:     # noqa: BLE001
        print("trades from the Book: FAILED' '    except ZeroDivisionError as _e:     # noqa: BLE001
        print("trades from the Book: FAILED'
brk "Today line missing"        helm-pg/templates/today.html '{% if au %}<div' '{% if False %}<div'
rm -rf $S/p
rc=$(run $S/helm $S/helm-pg); [ "$rc" = 0 ] && echo "control passes" || { echo "CONTROL FAILED"; grep FAIL $S/pb.out; }
