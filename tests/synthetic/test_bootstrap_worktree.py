"""M913: tools/bootstrap_worktree.py (staged raw files into a fresh worktree, never overwriting) and tools/check_py_bom.py (BOM in new .py files), on toy git repositories."""
import io, contextlib, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import bootstrap_worktree as BW
import check_py_bom as CB

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]


def git(cwd, *a):
    return subprocess.run(GIT + list(a), cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def w(root, rel, data):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)


with tempfile.TemporaryDirectory() as td:
    main = os.path.join(td, "main")
    os.makedirs(main)
    git(main, "init", "-q", "-b", "main")
    w(main, "raw/tracked.csv", b"a,b\n1,2\n")
    w(main, "raw_manifest.json", b"{}")
    w(main, "tools/old.py", b"\xef\xbb\xbfx = 1\n")                         # an existing BOM file (legacy, committed before the check)
    w(main, "tools/fine.py", b"x = 1\n")
    git(main, "add", "-A"); git(main, "commit", "-q", "-m", "init")
    # staged, untracked raw files in the main checkout
    w(main, "raw/new1.csv", b"a,b\n3,4\n")
    w(main, "raw/new2.csv", b"a,b\n5,6\n")
    wt = os.path.join(td, "wt")
    git(main, "worktree", "add", "-q", "-b", "feature", wt)
    assert BW.main_checkout(wt) == os.path.abspath(main) or os.path.realpath(BW.main_checkout(wt)) == os.path.realpath(main)
    w(wt, "raw/new2.csv", b"DIFFERENT")                                     # same name, other bytes: a conflict, never overwritten
    plan = BW.plan_raw(main, wt)
    assert plan == {"copy": ["raw/new1.csv"], "same": [], "conflict": ["raw/new2.csv"]}, plan
    BW.apply_raw(main, wt, plan)
    assert open(os.path.join(wt, "raw", "new1.csv"), "rb").read() == b"a,b\n3,4\n" and open(os.path.join(wt, "raw", "new2.csv"), "rb").read() == b"DIFFERENT"
    assert BW.plan_raw(main, wt) == {"copy": [], "same": ["raw/new1.csv"], "conflict": ["raw/new2.csv"]}      # idempotent
    assert BW.plan_raw(main, main) == {"copy": [], "same": [], "conflict": []}                                  # the main checkout is never its own source
    assert set(os.listdir(os.path.join(wt, "raw"))) == {"tracked.csv", "new1.csv", "new2.csv"} and open(os.path.join(wt, "raw_manifest.json"), "rb").read() == b"{}"

    # BOM check in the worktree: a new BOM file fails, a new clean one passes, the old BOM file is not new
    w(wt, "tools/new_bad.py", b"\xef\xbb\xbfy = 2\n")
    w(wt, "tools/new_good.py", b"y = 2\n")
    res = CB.check(wt, base="main")
    assert res["bad"] == ["tools/new_bad.py"] and res["legacy"] == [] and res["checked"] == 2, res
    git(wt, "add", "-A"); git(wt, "commit", "-q", "-m", "add")
    assert CB.check(wt, base="main")["bad"] == ["tools/new_bad.py"], "committed additions are inspected against the base ref"
    allres = CB.check(wt, base="main", scan_all=True)
    assert "tools/new_bad.py" in allres["bad"] and "tools/old.py" in allres["bad"] and allres["legacy"] == []        # not in this repo's KNOWN_LEGACY list
    w(wt, "tools/new_bad.py", b"y = 2\n")
    assert CB.check(wt, base="main")["bad"] == []
    # the real repository: no new .py file of this branch carries a BOM
    real = CB.check(ROOT, base="origin/main")
    assert real["bad"] == [], real
print("test_bootstrap_worktree: OK")
