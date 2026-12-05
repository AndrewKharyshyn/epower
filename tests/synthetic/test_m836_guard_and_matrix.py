"""M836: (1) Bash-command matcher of the live-run guard (false-positive-safe), (2) failure-class coverage matrix, (3) M610 exempt-finding guard (Director ruling 2), (4) winter_v2_support stage position,
(5) ack propose-then-finalize (Director conditions C1-C7 of the M836 review) including a real journal rollback."""
import copy, hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import guard_paths as GP
import failure_register as FR
import ack_finalize as AF
import release_journal as RJ


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def test_bash(tmp):
    root = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(root, "runs")); os.makedirs(os.path.join(root, "tools"))
    for f in ("ack_inputs.json", "release_journal.py"):
        shutil.copy(os.path.join(REPO, "tools", f), os.path.join(root, "tools", f))
    B = lambda c: GP.bash_block_reason(c, root, root)
    anchored = ["echo x > drive_master.csv", "echo x >> 'raw/2026-01-01 10-00-00.csv'", "sed -i s/a/b/ drive_master.csv", "sed -i -e s/a/b/ raw_manifest.json", "cp a.csv drive_master.csv",
                "mv t.tmp drive_master.csv", "python x.py 2>&1 | tee drive_master.csv", "git checkout -- drive_master.csv", "git restore raw_manifest.json", "rm drive_master.csv",
                "bash -c \"echo 1 > drive_master.csv\"", "echo 1 >| drive_master.csv", "truncate -s 0 drive_master.csv", "dd if=a of=drive_master.csv", "cat a > analyses/M717_winter_predictions.json",
                "bash -lc \"cp a drive_master.csv\"", "powershell -Command \"Set-Content drive_master.csv x\"", "env cp a drive_master.csv", "python -c \"open('drive_master.csv','w').write('x')\"",
                "echo \"<<A\"\ncp a drive_master.csv"]
    for c in anchored:
        assert B(c), "must block (integrity-anchored): " + c
    safe = ["cat drive_master.csv", "git status", "git diff --stat", "git log --oneline -3", "python tools/state.py", "head -3 drive_master.csv", "grep '>' drive_master.csv", "echo 'a>b'", "ls -la raw",
            "python -c \"print(1)\" > /dev/null", "python x.py 2>&1 | tail -3", "cat <<EOF\nfoo > drive_master.csv\nEOF", "git checkout -B work origin/main", "git fetch origin main", "wc -l drive_master.csv",
            "md5sum drive_master.csv > /dev/null", "echo ok > ../outside.txt", "python release_check.py --help-nothing-here-x".replace("release_check.py", "x.py"), "sed -n 1,5p drive_master.csv", "cp drive_master.csv /dev/null",
            "echo hi # > drive_master.csv", "touch -r raw/a.csv foo", "git stash list", "python3.11 -c \"print(1)\"", "python -c \"import pandas as pd; pd.read_csv('drive_master.csv')\""]
    for c in safe:
        assert not B(c), "must pass (read-only or unrelated): %r -> %s" % (c, B(c))
    # no live run: ordinary repo writes pass; with a live run they are blocked, decision inputs are not
    assert not B("echo x > tools/new_tool.py") and not B("git commit -m x") and not B("python run_ingest.py")
    w(os.path.join(root, "runs", ".release.lock"), json.dumps({"run": "R1", "pid": os.getpid()}))
    for c in ("echo x > tools/new_tool.py", "sed -i s/a/b/ tools/x.py", "cp a.py tools/b.py", "git commit -m x", "git stash", "git checkout other", "python tools/run_ingest.py --fresh", "python release_check.py",
              "touch analyses/x.json", "rm -f tools/x.py", "echo x > $TARGET", "powershell -Command \"Set-Content tools/x.py 1\"", "bash -c 'echo 1 > tools/x.py'"):
        assert B(c), "live run: must block " + c
    for c in ("cat tools/x.py", "git status", "git diff", "git log -1", "python tools/state.py", "echo x > tools/ack_inputs.json", "echo x > analyses/M999_gtr_flip_ack.json", "python x.py > /dev/null 2>&1",
              "echo x > /tmp/scratch.txt", "git fetch origin", "ls runs", "python -c 'import json'", "git stash list", "git apply --check p.diff", "python tools/run_ingest.py --help"):
        assert not B(c), "live run: must pass %r -> %s" % (c, B(c))
    # the hook entry point
    import subprocess
    hook = os.path.join(REPO, "tools", "guard_paths.py")
    r = subprocess.run([sys.executable, hook], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo x > drive_master.csv"}}), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "BLOCKED (Bash)" in r.stderr, r
    r = subprocess.run([sys.executable, hook], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}}), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r


def test_matrix():
    reg = FR.load()
    cov = FR.coverage(reg)
    assert cov["uncovered"] == [], cov["uncovered"]
    disk = json.load(open(FR.COVERAGE_FILE, encoding="utf-8"))
    assert disk == json.loads(json.dumps(cov)), "analyses/M836_failure_coverage.json is stale: python tools/failure_register.py --coverage --write"
    bad = copy.deepcopy(reg)
    bad["classes"].append({"id": "x_no_check", "title": "t", "stages": [], "checks": [], "status": "open", "residual": "r"})
    assert FR.coverage(bad)["uncovered"] == ["x_no_check"]
    bad["classes"][-1]["acceptedException"] = {"reason": "accepted", "ruling": "analyses/x_ruling.json"}
    assert FR.coverage(bad)["uncovered"] == [], "an explicit accepted exception covers a class"
    bad["classes"][-1]["checks"] = ["nonexistent"]
    bad["classes"][-1].pop("acceptedException")
    assert FR.coverage(bad)["uncovered"] == ["x_no_check"], "an unknown check is not a discovery layer"
    row = next(c for c in reg["classes"] if c["id"] == "leaf_guard_loss")
    assert "collect_pass" in row["checks"] and "never a stand-in" in row["collectPolicy"] and "ONLY inside" in row["collectPolicy"]


def test_m610_guard():
    for f, names in (("build_html.js", ("_precision_leaves.json", "release_identity.json")), ("validate_jsdom.js", ("_precision_leaves.json", "release_identity.json")),
                     ("xtrail_summary.jsx", ("_precision_leaves.json", "release_identity.json"))):
        txt = open(os.path.join(REPO, f), encoding="utf-8").read()
        for n in names:
            assert n not in txt, "%s gained a literal of %s: the M836 waiver (Director ruling 2) assumed it has none; re-review the reads_prior_state entry" % (f, n)
    st = {s["id"]: s for s in json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]}
    assert st["build_html"]["reads_prior_state"] == ["tabtext/_precision_leaves.json", "release_identity.json"]
    assert st["jsdom"]["reads_prior_state"] == ["release_identity.json"]
    for s in ("build_html", "jsdom"):
        assert "*" not in st[s]["reads_prior_state"] and st[s].get("reads_prior_state_reason")
    base = json.load(open(os.path.join(REPO, "analyses", "M610_stage_needs.json"), encoding="utf-8"))["fileLevelBaseline"]
    assert not [b for b in base if b["stage"] in ("build_html", "jsdom")], "waived findings must leave the baseline"


def test_stage():
    ids = [s["id"] for s in json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]]
    i = ids.index("winter_v2_support")
    assert ids.index("jsdom") < i < ids.index("release_identity") < ids.index("release_check")
    s = next(x for x in json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"] if x["id"] == "winter_v2_support")
    assert s["cmd"] == ["python3", "tools/winter_v2_support.py"] and s["outputs"] == ["analyses/M831_v2_support.json"] and not s.get("gate")


def make_root(tmp, master=b"d\n1\n"):
    root = os.path.join(tmp, "r_" + hashlib.md5(os.urandom(8)).hexdigest()[:6])
    os.makedirs(os.path.join(root, "runs", "T1")); os.makedirs(os.path.join(root, "analyses"))
    open(os.path.join(root, "drive_master.csv"), "wb").write(master)
    subprocess.run(["git", "init", "-q"], cwd=root, capture_output=True, check=True)
    w(os.path.join(root, ".gitignore"), "runs/\n")
    git(root, "add", ".gitignore"); git(root, "commit", "-q", "-m", "init")
    w(os.path.join(root, "analyses", "leaf_guard_rules.json"), json.dumps([{"id": "r1", "condition": "lost_leaf_ack", "ackFile": "analyses/M999_lost_leaf_ack.json"}]))
    return root


def draft_for(root, md5=None):
    md5 = md5 or hashlib.md5(open(os.path.join(root, "drive_master.csv"), "rb").read()).hexdigest()
    body = {"ruling": None, "masterMd5": md5, "leaves": {"a/b/0": {"previous": 1.5}}}
    return AF.propose("lost_leaf_ack", "analyses/M999_lost_leaf_ack.json", body, os.path.join(root, "runs", "T1"), md5, gate="leaf_guard", root=root), md5


def ruling_for(root, draft, md5, name="M999_director_ruling.json", decided="2999-01-01T00:00:00Z"):
    d = json.load(open(draft, encoding="utf-8"))
    w(os.path.join(root, "analyses", name), json.dumps({"approvedDrafts": [{"draftSha256": d["draftSha256"], "target": d["target"], "masterMd5": md5, "decidedAt": decided}]}))
    git(root, "add", "analyses/" + name)
    git(root, "commit", "-q", "-m", "ruling " + name)
    return "analyses/" + name


def git(root, *a):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t"] + list(a), cwd=root, capture_output=True, check=True)


def refused(fn, frag):
    try:
        fn()
    except AF.Refused as ex:
        assert frag in str(ex), (frag, str(ex))
        return
    raise AssertionError("expected Refused(%r)" % frag)


def test_ack(tmp):
    root = make_root(tmp)
    draft, md5 = draft_for(root)
    d = json.load(open(draft, encoding="utf-8"))
    assert d["proposed"] is True and d["active"] is False and not os.path.exists(os.path.join(root, "analyses", "M999_lost_leaf_ack.json")), "a draft is never active"
    refused(lambda: AF.finalize(draft, "analyses/M999_director_ruling.json", root), "does not exist")          # no ruling -> nothing
    # H1: an unrelated ruling that does not cite the draft
    w(os.path.join(root, "analyses", "M608_director_ruling.json"), json.dumps({"approvedDrafts": []}))
    git(root, "add", "analyses/M608_director_ruling.json"); git(root, "commit", "-q", "-m", "old ruling")
    refused(lambda: AF.finalize(draft, "analyses/M608_director_ruling.json", root), "does not cite this draft")
    # H2: tampered body after the ruling
    rul = ruling_for(root, draft, md5)
    t = json.load(open(draft, encoding="utf-8")); t["body"]["leaves"]["a/b/0"]["previous"] = 9.9
    tdraft = os.path.join(root, "runs", "T1", "ack_proposed", "tampered.json"); w(tdraft, json.dumps(t))
    refused(lambda: AF.finalize(tdraft, rul, root), "modified after it was proposed")
    # ruling dated before the draft
    early = ruling_for(root, draft, md5, "M998_director_ruling.json", decided="2000-01-01T00:00:00Z")
    refused(lambda: AF.finalize(draft, early, root), "decidedAt")
    # H3/H5: targets
    for tgt in ("analyses/leaf_guard_rules.json", "tools/ack_inputs.json", "analyses/M999_director_ruling.json", "analyses/../x_ack.json", "analyses/sub/x_ack.json", "runs/T1/x_ack.json", "analyses/M998_lost_leaf_ack.json"):
        bad = copy.deepcopy(d); bad["target"] = tgt; bad["draftSha256"] = AF.draft_digest(bad)
        bp = os.path.join(root, "runs", "T1", "ack_proposed", "bad.json"); w(bp, json.dumps(bad))
        refused(lambda: AF.finalize(bp, rul, root), "")
    # createdAt is inside the digest: back-dating the draft is detected
    bd = copy.deepcopy(d); bd["createdAt"] = "2000-01-01T00:00:00+00:00"
    bdp = os.path.join(root, "runs", "T1", "ack_proposed", "backdated.json"); w(bdp, json.dumps(bd))
    refused(lambda: AF.finalize(bdp, rul, root), "modified after it was proposed")
    # a ruling written but not committed is refused (H1/H4: a file written seconds ago is not a recorded ruling)
    w(os.path.join(root, "analyses", "M996_director_ruling.json"), open(os.path.join(root, rul), encoding="utf-8").read())
    refused(lambda: AF.finalize(draft, "analyses/M996_director_ruling.json", root), "not committed")
    # H6: stale master
    old_draft, old_md5 = draft_for(root, md5="0" * 32)
    refused(lambda: AF.finalize(old_draft, ruling_for(root, old_draft, "0" * 32, "M997_director_ruling.json"), root), "differs from the live")
    draft, md5 = draft_for(root)                                       # re-propose (fresh createdAt) and rule
    rul = ruling_for(root, draft, md5)
    # H7: live run
    w(os.path.join(root, "runs", ".release.lock"), json.dumps({"run": "R1", "pid": os.getpid()}))
    refused(lambda: AF.finalize(draft, rul, root), "release run is live")
    os.remove(os.path.join(root, "runs", ".release.lock"))
    # an existing ack without a master pin is never overwritten
    w(os.path.join(root, "analyses", "M999_lost_leaf_ack.json"), json.dumps({"x": 1}))
    refused(lambda: AF.finalize(draft, rul, root), "never overwritten")
    os.remove(os.path.join(root, "analyses", "M999_lost_leaf_ack.json"))
    # success
    rec = AF.finalize(draft, rul, root)
    ack = json.load(open(os.path.join(root, "analyses", "M999_lost_leaf_ack.json"), encoding="utf-8"))
    assert ack["ruling"] == rul and ack["masterMd5"] == md5 and ack["leaves"]["a/b/0"]["previous"] == 1.5
    assert ack["rulingSha256"] == rec["rulingSha256"] and ack["draftSha256"] == json.load(open(draft, encoding="utf-8"))["draftSha256"]
    # a second finalize for the same master never overwrites a valid ack
    refused(lambda: AF.finalize(draft, rul, root), "already exists for this master")
    # --recover (journal rollback) keeps the finalized ack and the ruling
    root2 = make_root(tmp)
    j = RJ.Journal(root2, os.path.join(root2, "runs", "r1")); j.begin({})
    lock = os.path.join(root2, "runs", ".release.lock")
    if os.path.exists(lock):
        os.remove(lock)                                              # the failed run has ended; the snapshot stays (finalize is refused while a run is live)
    dr2, m2 = draft_for(root2)
    r2 = ruling_for(root2, dr2, m2)
    AF.finalize(dr2, r2, root2)
    w(os.path.join(root2, "data", "new.txt"), "output")
    rep = j.rollback("test")
    assert rep["state"] == "rolled_back", rep
    assert os.path.exists(os.path.join(root2, "analyses", "M999_lost_leaf_ack.json")) and os.path.exists(os.path.join(root2, r2)), "finalized ack and ruling survive --recover"
    assert not os.path.exists(os.path.join(root2, "data", "new.txt"))
    # a superseded stale ack is archived, not destroyed
    root3 = make_root(tmp, master=b"d\n2\n")
    w(os.path.join(root3, "analyses", "M999_lost_leaf_ack.json"), json.dumps({"masterMd5": "f" * 32, "ruling": "x"}))
    dr3, m3 = draft_for(root3)
    rec3 = AF.finalize(dr3, ruling_for(root3, dr3, m3), root3)
    assert rec3["archivedSuperseded"] and os.path.exists(os.path.join(root3, rec3["archivedSuperseded"]))


def main():
    tmp = tempfile.mkdtemp(prefix="xt_m836_")
    try:
        test_bash(tmp); test_matrix(); test_m610_guard(); test_stage(); test_ack(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("test_m836_guard_and_matrix OK")


if __name__ == "__main__":
    main()
