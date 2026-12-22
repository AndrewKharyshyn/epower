"""M942 known-answer tests (analyses/M942_spec.md Rev 2): tools/changelog_io.py and tools/changelog_roll.py.
T1 the real split is byte-exact and intact (manifest); T5 roll-over on a synthetic changelog; T6 changelog_draft keeps prepending to the recent file after a roll."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import changelog_io as C
import changelog_roll as R

# ---- T1: the repository's own split
bad = C.verify(ROOT)
assert bad == [], bad
m = C.load_manifest(ROOT)
assert m["original"]["entryHeadings"] >= 800 and len(m["historyParts"]) >= 4
for part in m["historyParts"]:
    p = os.path.join(ROOT, *C.HIST_DIR.split("/"), part["file"])
    text = open(p, encoding="utf-8", newline="").read()
    assert len(R.parse(text)[1]) == part["entries"] and text.startswith("## M"), part["file"]
size = os.path.getsize(os.path.join(ROOT, "CHANGELOG.md"))
assert size <= 1_500_000, "CHANGELOG.md is %d bytes: roll closed months with tools/changelog_roll.py" % size
if size > 1_000_000:
    print("WARNING: CHANGELOG.md is %d bytes (cap 1.5 MB); run tools/changelog_roll.py" % size)
# every entry heading of the original is still reachable through read_all (count only grows)
assert len(C.heading_ids(ROOT)) >= m["original"]["entryHeadings"]
# the recent file starts with an entry or the preamble, never with a part of an entry
rec = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8", newline="").read()
assert rec.startswith("## M") or rec.startswith(C.PRE_BEGIN)

# R5: the closed months and CHANGELOG.md are documentation for the checkpoint code hash (a roll leaves stage hashes unchanged)
import ingest_checkpoint as ICP
assert ICP.no_code_hash("docs/history/changelog/CHANGELOG_2026-11.md") and ICP.no_code_hash("CHANGELOG.md") and not ICP.no_code_hash("tools/changelog_io.py")
assert not ICP.is_codelike("docs/history/changelog/CHANGELOG_2026-11.md") or ICP.no_code_hash("docs/history/changelog/CHANGELOG_2026-11.md")

# ---- T5: plan() known answers
def entry(i, date, extra=""):
    return "## M%d (%s): title %d\n\nbody %d%s\n\n" % (i, date, i, i, extra)

body = "".join([entry(9, "2027-01-03"), entry(8, "2026-12-30"), "## not an entry heading\n\nstill entry 8\n\n", entry(7, "2026-12-01"),
                "## M6 \u2014 2026-11-20 \u2014 dash style heading\n\nbody 6\n\n", entry(5, "2026-11-02"), "## M4 no date here\n\nbody 4\n\n", entry(3, "2026-10-09")])
pl = R.plan(body, keep_months=1)
assert len(pl["keep"]) == 1 and [p["month"] for p in pl["parts"]] == ["2026-12", "2026-11", "2026-10"], [p["month"] for p in pl["parts"]]
assert [len(p["entries"]) for p in pl["parts"]] == [2, 3, 1], [len(p["entries"]) for p in pl["parts"]]       # the undated M4 stays with November; the non-entry heading stays with M8
assert pl["head"] + "".join(pl["keep"]) + "".join("".join(p["entries"]) for p in pl["parts"]) == body, "bytes preserved"
pl2 = R.plan(body, keep_months=2)
assert [p["month"] for p in pl2["parts"]] == ["2026-11", "2026-10"] and len(pl2["keep"]) == 3
pl3 = R.plan("".join(pl["keep"]), keep_months=1)
assert pl3["parts"] == [], "a second roll is a no-op"
only_old = R.plan(entry(1, "2026-01-01"), keep_months=1)
assert len(only_old["keep"]) == 1 and only_old["parts"] == [], "never zero entries"

# ---- T5/T6 in a temporary git tree: the real scripts
tmp = tempfile.mkdtemp(prefix="m942_")
try:
    os.makedirs(os.path.join(tmp, "tools"))
    for f in ("changelog_io.py", "changelog_roll.py", "changelog_draft.py"):
        shutil.copy(os.path.join(ROOT, "tools", f), os.path.join(tmp, "tools", f))
    pre = C.PRE_BEGIN + " (test) -->\nre-cited sha deadbeef\n" + C.PRE_END + "\n\n"
    with open(os.path.join(tmp, "CHANGELOG.md"), "w", encoding="utf-8", newline="") as f:
        f.write(pre + body)
    orig = body
    git = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t"] + list(a), cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    git("init", "-q")
    with open(os.path.join(tmp, "CHANGELOG.md"), "w", encoding="utf-8", newline="") as f:
        f.write(orig)
    git("add", "CHANGELOG.md"); git("commit", "-q", "-m", "orig")
    with open(os.path.join(tmp, "CHANGELOG.md"), "w", encoding="utf-8", newline="") as f:
        f.write(pre + orig)
    run = lambda *a: subprocess.run([sys.executable, os.path.join(tmp, "tools", "changelog_roll.py")] + list(a), cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    r = run("--original-ref", "HEAD")
    assert r.returncode == 0 and "dry run" in r.stdout, r.stdout + r.stderr
    assert open(os.path.join(tmp, "CHANGELOG.md"), encoding="utf-8", newline="").read() == pre + orig, "dry run writes nothing"
    r = run("--original-ref", "HEAD", "--write")
    assert r.returncode == 0 and "intact" in r.stdout, r.stdout + r.stderr
    assert C.verify(tmp) == [] and C.read_all(tmp) == orig, "joined history equals the original, the preamble is stripped"
    rec = open(os.path.join(tmp, "CHANGELOG.md"), encoding="utf-8", newline="").read()
    assert rec.startswith(pre), "the preamble stays on top of the recent file"
    # a second roll does nothing and never rewrites a part
    before = {n: open(os.path.join(tmp, "docs", "history", "changelog", n), "rb").read() for n in os.listdir(os.path.join(tmp, "docs", "history", "changelog"))}
    r = run("--write")
    assert r.returncode == 0 and C.verify(tmp) == [] and before == {n: open(os.path.join(tmp, "docs", "history", "changelog", n), "rb").read() for n in os.listdir(os.path.join(tmp, "docs", "history", "changelog"))}
    # T6: changelog_draft prepends to the recent file, below the preamble; the head moves; the invariant still holds
    d = subprocess.run([sys.executable, os.path.join(tmp, "tools", "changelog_draft.py"), "--id", "M10", "--title", "t", "--rationale", "r", "--date", "2027-01-04"], cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    assert d.returncode == 0, d.stdout + d.stderr
    assert C.head(tmp).startswith("## M10 (2027-01-04)") and C.verify(tmp) == []
    assert open(os.path.join(tmp, "CHANGELOG.md"), encoding="utf-8", newline="").read().startswith(pre)
    # a month that already has a part is refused, and a changed part is detected
    hp = os.path.join(tmp, "docs", "history", "changelog")
    with open(os.path.join(tmp, "CHANGELOG.md"), "a", encoding="utf-8", newline="") as f:
        f.write("## M2 (2026-11-05): late entry appended below\n\nbody\n\n")
    r = run("--write")
    assert r.returncode != 0 and "already exists" in r.stdout, r.stdout + r.stderr
    p = os.path.join(hp, sorted(os.listdir(hp))[-1])
    if p.endswith(".json"):
        p = os.path.join(hp, [n for n in os.listdir(hp) if n.startswith("CHANGELOG_")][0])
    with open(p, "ab") as f:
        f.write(b"x")
    assert any("changed" in x for x in C.verify(tmp)), C.verify(tmp)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("test_changelog_split: OK")
