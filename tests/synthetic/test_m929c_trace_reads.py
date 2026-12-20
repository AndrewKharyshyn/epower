"""M929c (analyses/M929bc_spec.md Rev 2, item c2): known-answer test of tools/trace_reads.py on a toy stage in a temporary root.
The toy stage opens data/in.txt (read), writes data/out.txt, lists data/ with os.scandir, and starts a Python CHILD process that reads data/child.txt (the hook must reach it
through the inherited PYTHONPATH). A file the stage never touches (data/untouched.txt) must not appear; the live tree is refused."""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import trace_reads as TR


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(s)


tmp = tempfile.mkdtemp(prefix="xt_tr_")
root = os.path.join(tmp, "copy")
write(os.path.join(root, "data", "in.txt"), "in")
write(os.path.join(root, "data", "child.txt"), "child")
write(os.path.join(root, "data", "untouched.txt"), "never read")
write(os.path.join(root, "data", "declared_not_read.txt"), "declared but the stage never opens it")
write(os.path.join(root, "tools", "child.py"), "print(open('data/child.txt', encoding='utf-8').read())\n")
write(os.path.join(root, "tools", "toy.py"),
      "import os, subprocess, sys\n"
      "s = open('data/in.txt', encoding='utf-8').read()\n"
      "list(os.scandir('data'))\n"
      "subprocess.run([sys.executable, 'tools/child.py'], check=True, capture_output=True)\n"
      "open('data/out.txt', 'w', encoding='utf-8').write(s)\n")
stages = [{"id": "toy", "cmd": ["python3", "tools/toy.py"], "outputs": ["data/out.txt"], "reads": ["data/in.txt", "data/declared_not_read.txt", "arrays:someKey"]}]
write(os.path.join(root, "tools", "ingest_stages.json"), json.dumps({"stages": stages}))
write(os.path.join(root, "analyses", "M610_stage_needs.json"),
      json.dumps({"fileLevelBaseline": [{"stage": "toy", "file": "data/child.txt", "status": "unreviewed"}, {"stage": "toy", "file": "data/untouched.txt", "status": "unreviewed"}]}))

res = TR.trace_stage(root, "toy")
assert res["returncode"] == 0, res
s = res["summary"]
assert "data/in.txt" in s["reads"], s                                          # the stage's own open
assert "data/child.txt" in s["reads"], s                                       # a Python child process: the hook reached it
assert "data/out.txt" in s["writes"] and "data/out.txt" not in s["reads"], s    # write mode classified as a write
assert "data" in s["listed"], s                                                # os.scandir
assert "data/untouched.txt" not in s["reads"] + s["writes"], s                 # a file that is not opened never appears (negative control)
assert "tools/toy.py" in s["code"] and "tools/child.py" in s["code"], s        # code is separated from data
assert res["declaredUnread"] == ["data/declared_not_read.txt"], res            # 'arrays:' declarations are not files
assert res["undeclaredReads"] == ["data/child.txt"], res                       # read, declared nowhere
assert res["writesNotDeclared"] == [], res
ev = {b["file"]: b for b in res["baselineEvidence"]}
assert ev["data/child.txt"]["observedRead"] and not ev["data/untouched.txt"]["observedRead"], ev

# the live tree is refused unless --allow-live is given
try:
    TR.trace_stage(ROOT, "toy")
    raise AssertionError("the live tree must be refused")
except SystemExit as ex:
    assert "refusing" in str(ex), ex
try:
    TR.trace_stage(root, "nope")
    raise AssertionError("an unknown stage must stop")
except SystemExit as ex:
    assert "unknown stage" in str(ex), ex
print("test_m929c_trace_reads: OK")
