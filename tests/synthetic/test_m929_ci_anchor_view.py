"""M929 (D4, analyses/M929_spec.md Rev 2): the stage ci_anchor reads exactly one line of .github/workflows/ci.yml, the master anchor, and rewrites its value. Its input hash must therefore be
unchanged by (a) a new test line anywhere in the file and (b) a changed anchor VALUE (the key at save time, after the rewrite, must equal the key at restore time); it must change when the
anchor line itself is removed. (Before: only the 32-hex value was masked, so any other edit of the file changed the key of ci_anchor and of every later stage.)"""
import os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import ingest_checkpoint as CP

root = tempfile.mkdtemp(prefix="m929_ci_")
os.makedirs(os.path.join(root, ".github", "workflows"))
ci = os.path.join(root, CP.CI_YML)
A = "0" * 32
B = "f" * 32


def text(anchor, extra=""):
    return "name: ci\njobs:\n  x:\n    steps:\n      - run: python tools/verify_import.py --quick --expect-master-md5 %s\n      - run: python tests/a.py\n%s" % (anchor, extra)


def view(content):
    open(ci, "w", encoding="utf-8", newline="").write(content)
    cp = CP.Checkpoints(root, [])
    pat = CP.MASKED_INPUTS["ci_anchor"][CP.CI_YML]
    return cp._masked_sha(CP.CI_YML, pat)


base = view(text(A))
assert view(text(A, "      - run: python tests/new_test.py\n")) == base            # a new test line: same key
assert view(text(B)) == base                                                     # a changed anchor value: same key
assert view(text(B, "      - run: node test_x.js\n")) == base
assert view("name: ci\njobs: {}\n") != base                                      # the anchor line removed: the key changes
print("OK test_m929_ci_anchor_view")
