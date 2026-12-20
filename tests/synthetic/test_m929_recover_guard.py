"""M929 (D5, analyses/M929_spec.md Rev 2): a rollback / recovery never silently reverts code edits made after the snapshot. Constructed tree and journal.
Run writes (a declared output, the ci.yml anchor value alone) are restored; edits by a person (a changed code file, a created code file, a deleted doc) make recover STOP unless
code_edits is "keep" (they stay, are reported) or "discard" (restored like any file); the automatic rollback keeps them by default; with no edits the behaviour is unchanged."""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import release_journal as RJ

RJ.pid_alive = lambda pid: False
ANCHOR_OLD, ANCHOR_NEW = "a" * 32, "b" * 32
CI = ".github/workflows/ci.yml"


def w(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="").write(text)


def r(root, rel):
    p = os.path.join(root, rel)
    return open(p, encoding="utf-8", newline="").read() if os.path.exists(p) else None


def build():
    root = tempfile.mkdtemp(prefix="m929_rj_")
    w(root, "tools/ingest_stages.json", json.dumps({"stages": [{"id": "s", "cmd": ["python3", "-c", "pass"], "outputs": ["data.txt", CI]}]}))
    w(root, "tools/x.py", "v1")
    w(root, "data.txt", "d1")
    w(root, "docs/a.md", "doc")
    w(root, CI, "run: verify --expect-master-md5 %s\nrun: tests\n" % ANCHOR_OLD)
    j = RJ.Journal(root, os.path.join(root, "runs", "20260101T000000Z"))
    j.begin()
    # the run writes a declared output and the anchor; a person edits code, creates a file, deletes a doc
    w(root, "data.txt", "d2")
    w(root, CI, "run: verify --expect-master-md5 %s\nrun: tests\n" % ANCHOR_NEW)
    w(root, "tools/x.py", "v2 edited")
    w(root, "tools/new.py", "created after the snapshot")
    os.remove(os.path.join(root, "docs", "a.md"))
    j.keep_for_debug("test")
    return root


# 1. recovery without a decision STOPs, lists the edits, touches nothing
root = build()
try:
    RJ.Journal.recover(root)
    raise AssertionError("recover must stop")
except RJ.ReleaseError as ex:
    msg = str(ex)
assert "tools/x.py" in msg and "tools/new.py" in msg and "docs/a.md" in msg and "data.txt" not in msg and CI not in msg, msg
assert r(root, "tools/x.py") == "v2 edited" and r(root, "data.txt") == "d2"
# 2. keep: edits stay and are reported; run output restored (including the anchor value)
rep = RJ.Journal.recover(root, code_edits="keep")
assert rep[0]["state"] == "rolled_back", rep
assert r(root, "tools/x.py") == "v2 edited" and r(root, "tools/new.py") == "created after the snapshot" and r(root, "docs/a.md") is None
assert r(root, "data.txt") == "d1" and ANCHOR_OLD in r(root, CI)
# 3. discard: everything restored
root = build()
rep = RJ.Journal.recover(root, code_edits="discard")
assert rep[0]["state"] == "rolled_back"
assert r(root, "tools/x.py") == "v1" and r(root, "tools/new.py") is None and r(root, "docs/a.md") == "doc" and r(root, "data.txt") == "d1"
# 4. no edits: recover with no flag works as before
root = tempfile.mkdtemp(prefix="m929_rj2_")
w(root, "tools/ingest_stages.json", json.dumps({"stages": []}))
w(root, "data.txt", "d1")
j = RJ.Journal(root, os.path.join(root, "runs", "20260101T000001Z"))
j.begin()
w(root, "data.txt", "d2")
j.keep_for_debug("test")
rep = RJ.Journal.recover(root)
assert rep[0]["state"] == "rolled_back" and r(root, "data.txt") == "d1"
# 5. the automatic rollback keeps code edits by default
root = build()
j = RJ.Journal(root, os.path.join(root, "runs", "20260101T000000Z"))
j.data = json.load(open(os.path.join(root, "runs", "20260101T000000Z", "journal", "journal.json"), encoding="utf-8"))
out = j.rollback("stage failed")
assert out["state"] == "rolled_back" and "tools/x.py" in out["restored"]["keptCodeEdits"] and r(root, "tools/x.py") == "v2 edited" and r(root, "data.txt") == "d1"
print("OK test_m929_recover_guard")
