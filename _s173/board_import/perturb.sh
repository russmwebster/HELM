#!/bin/bash
# s173 board import: each perturbation must FAIL the board harness; the control (last) must pass, files byte-identical after.
# perturb.sh N   runs perturbation N only (1-7), or "control".
B=/tmp/s173c; H=$HOME/mnt/helm/_s173/board_import
run(){ S173_SKIP_IMPORT=1 PYTHONPATH=/tmp/pylib TMPDIR=/tmp timeout 170 python3 -B $H/verify_board_import.py $B/new $B/new/helm-pg $B/old $B/old/helm-pg $HOME/mnt/for-desks $HOME/mnt/helm/data/helm.db >/tmp/s173c_out.txt 2>&1; echo "exit $? ($(grep -c '^FAIL' /tmp/s173c_out.txt) failed: $(grep '^FAIL' /tmp/s173c_out.txt | head -2 | cut -c6-70 | tr '\n' ';'))"; }
p(){ F=$1; cp $F /tmp/s173c_good; python3 - "$F" "$3" "$4" <<'PY'
import sys
f,a,b=sys.argv[1:4]; t=open(f).read(); assert t.count(a)==1,(a,t.count(a)); open(f,'w').write(t.replace(a,b))
PY
echo -n "$2 -> "; run; cp /tmp/s173c_good $F; }
BK=$B/new/helm/bookfills.py; TV=$B/new/helm/todayview.py; EN=$B/new/helm-pg/helm_engine.py; ES=$B/new/helm-pg/engine_store.py; TP=$B/new/helm-pg/templates/today.html
case "$1" in
1) p $BK "money market not filtered" 'and sym.rstrip("*") in MONEY_MARKET' 'and False';;
2) p $BK "no start date"             'if day < start or ' 'if ';;
3) p $EN "no file-time check on write" 'if path is None or name != expect_name or mtime != int(expect_mtime or -1):' 'if path is None:';;
4) p $EN "preview still reads a download" '    r = _run_cli(["fills"], timeout=120)' '    r = _run_cli(["fills", "--download"], timeout=120)';;
5) p $ES "Today not given the list"  'v["unassigned"] = todayview.unassigned_view()' 'v["unassigned"] = None';;
6) p $TP "block never shown"         '{% if ua and ua.rows %}' '{% if False %}';;
7) p $TV "a bad file breaks Today"   'except Exception as exc:          # noqa: BLE001 -- Today must still render
        return {"error": "%s: %s" % (type(exc).__name__, exc)}' 'except ZeroDivisionError as exc:
        return {"error": "%s: %s" % (type(exc).__name__, exc)}';;
control) for f in $BK $TV $EN $ES $TP; do sha256sum $f | cut -c1-16; done > /tmp/s173c_sums_before; echo -n "control -> "; run; for f in $BK $TV $EN $ES $TP; do sha256sum $f | cut -c1-16; done | diff - /tmp/s173c_sums_before && echo "files byte-identical";;
esac
