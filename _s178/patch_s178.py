"""s178: install the phone alert. Copies _s178/phonealert.py to helm/phonealert.py and adds the post-pass
to helm/cli/check_cmd.py. Usage: python3 _s178/patch_s178.py ROOT [--apply]. Refuses a second run."""
import hashlib, shutil, sys
from pathlib import Path

root = Path(sys.argv[1]); apply = "--apply" in sys.argv
cc = root / "helm/cli/check_cmd.py"; src = cc.read_text()
SENT = "_phone_after_snapshot"
if SENT in src:
    sys.exit("already patched -- refusing")
A1 = "        _advice_after_snapshot(_err)\n        _today_copy_after_snapshot()\n"
B1 = "        _advice_after_snapshot(_err)\n        _phone_after_snapshot(_err)\n        _today_copy_after_snapshot()\n"
A2 = "def _today_copy_after_snapshot():\n"
B2 = '''def _phone_after_snapshot(err=None):
    """s178 (Russ, 2026-12-16): after the advice, text Russ's phone for any position whose advice is to
    close -- a PMCC past its loss limit, a put with two of its three close lines (helm.phonealert). Once per
    position a day. Not on a stood-down day, a failed reading or one that read nothing. Never costs the
    snapshot. HELM_PHONE_ALERT_OFF=1 switches it off."""
    if err or SNAPSHOT_INFO.get("stood_down"):
        return
    if (SNAPSHOT_INFO.get("attempted") or 0) > 0 and SNAPSHOT_INFO.get("journaled") == 0:
        return
    try:
        from helm import phonealert as _pa
        print(_pa.line(_pa.run()))
    except Exception as _e:     # noqa: BLE001
        print("phone alert post-pass FAILED: %s: %s" % (type(_e).__name__, _e))


def _today_copy_after_snapshot():
'''
for a in (A1, A2):
    n = src.count(a)
    if n != 1:
        sys.exit("anchor found %d times, expected 1: %r" % (n, a[:50]))
new = src.replace(A1, B1).replace(A2, B2)
import py_compile, tempfile
d = tempfile.mkdtemp(); p = Path(d) / "check_cmd.py"; p.write_text(new); py_compile.compile(str(p), doraise=True)
mod = Path(__file__).parent / "phonealert.py"
print("check_cmd.py: +%d lines; phonealert.py %s" % (new.count("\n") - src.count("\n"),
      hashlib.sha256(mod.read_bytes()).hexdigest()[:12]))
if not apply:
    print("dry run -- add --apply"); sys.exit(0)
tag = ".bak-20261216-s178"
shutil.copy2(cc, str(cc) + tag)
cc.write_text(new)
shutil.copy2(mod, root / "helm/phonealert.py")
for f in (cc, root / "helm/phonealert.py"):
    print("%s %s" % (hashlib.sha256(f.read_bytes()).hexdigest(), f.relative_to(root)))
