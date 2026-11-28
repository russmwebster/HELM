"""s167 (Russ, 2026-11-27): HELM's suggested size is the smaller of its own and the account's (read fresh from the
Book's account-limits.json); one spread trade's worst case <= the account's crash limit; the stale-file rule.
Usage: python3 patch_sizing_s167.py ENGINE_DIR   (adds helm/accountlimits.py; edits helm/puttool.py,
helm/spreadtool.py, helm/todayview.py)"""
import os, sys, shutil
ENG = sys.argv[1]; E = []
here = os.path.dirname(os.path.abspath(__file__))
def edit(rel, pairs):
    p = os.path.join(ENG, rel); s = open(p, encoding="utf-8").read()
    for old, new in pairs:
        if s.count(old) != 1:
            E.append((rel, s.count(old), old[:60])); continue
        s = s.replace(old, new)
    return p, s
out = []
out.append(edit("helm/puttool.py", [
    ('''    n, binding, note = S.size("CSP", t, best["strike"] * 100.0, db=db, b=b)\n''',
     '''    n, binding, note = S.size("CSP", t, best["strike"] * 100.0, db=db, b=b)
    from helm import accountlimits as AL                        # s167: the smaller of HELM's and the account's
    n, binding, note = AL.apply("CSP", best["strike"] * 100.0, (n, binding, note))\n'''),
    ('''def decision_text(c):
    if c.get("size_n"):
        return "%d contract%s fit the limits" % (c["size_n"], "" if c["size_n"] == 1 else "s")
    lab = {"sleeve_total": "sleeve full", "sleeve_name": "name over 20%",
           "sleeve_sector": "sector over 30%"}.get(c.get("size_binding"), "no room")''',
     '''def decision_text(c):
    from helm.accountlimits import both              # s167: HELM's and the account's sizes, side by side
    h, a = both(c)
    pair = "" if h is None else " (HELM %d, account %s)" % (h, "none" if a is None else a)
    if c.get("size_n"):
        return "%d contract%s fit the limits%s" % (c["size_n"], "" if c["size_n"] == 1 else "s", pair)
    lab = {"sleeve_total": "sleeve full", "sleeve_name": "name over 20%",
           "sleeve_sector": "sector over 30%", "account": "over the account's limits",
           "account_stale": "account limits stale", "account_missing": "account limits not readable"
           }.get(c.get("size_binding"), "no room")'''),
    ('''def _selftest():
    import sqlite3, tempfile, os
    fails = []
''', '''def _selftest():
    import sqlite3, tempfile, os
    os.environ.setdefault("HELM_ACCOUNT_LIMITS", "off")   # s167: this self-test is HELM's own sizing
    fails = []
'''),
]))
out.append(edit("helm/spreadtool.py", [
    ('''    n, binding, note = S.size(STRATEGY, t, s["max_loss"], db=db, b=b, ceiling=CEILING)\n''',
     '''    n, binding, note = S.size(STRATEGY, t, s["max_loss"], db=db, b=b, ceiling=CEILING)
    from helm import accountlimits as AL                        # s167: worst case <= the account's crash limit
    n, binding, note = AL.apply(STRATEGY, s["max_loss"], (n, binding, note))\n'''),
    ('''def _selftest():
    import sqlite3
    fails, n = [], [0]
''', '''def _selftest():
    import sqlite3, os
    os.environ.setdefault("HELM_ACCOUNT_LIMITS", "off")   # s167: this self-test is HELM's own sizing
    fails, n = [], [0]
'''),
]))
out.append(edit("helm/todayview.py", [
    ('''BINDING = {"sleeve_total": "sleeve full", "sleeve_name": "name over", "sleeve_sector": "sector over"}''',
     '''BINDING = {"sleeve_total": "sleeve full", "sleeve_name": "name over", "sleeve_sector": "sector over",
           "account": "account over", "account_stale": "account limits stale",
           "account_missing": "account limits unread"}      # s167'''),
    ('''    return ("fits ×%d" % c["size_n"]) if c.get("size_n") else BINDING.get(c.get("size_binding"), "no room")''',
     '''    if c.get("size_n"):                                  # s167: the account's size beside HELM's
        from helm.accountlimits import both
        h, a = both(c)
        return "fits ×%d" % c["size_n"] + ("" if h is None else " (HELM ×%d, account ×%s)" % (h, a))
    return BINDING.get(c.get("size_binding"), "no room")'''),
]))
if E:
    print("REFUSED:", E); sys.exit(1)
for p, s in out:
    open(p, "w", encoding="utf-8").write(s)
shutil.copy(os.path.join(here, "accountlimits.py"), os.path.join(ENG, "helm", "accountlimits.py"))
print("patched", [p for p, _ in out], "+ helm/accountlimits.py")
