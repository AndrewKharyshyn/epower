"""M1001: the shard splitter runs every command exactly once, keeps list order inside a shard, balances by weight, and ci.yml's shard numbers match its matrices."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ci_shard as S
import ci_local as L

cmds = ["a", "b", "c", "d", "e", "new"]
p = S.split(cmds, {"a": 10, "b": 1, "c": 1, "d": 5, "e": 5}, 2)
assert sorted(p[0] + p[1]) == sorted(cmds) and all(x == sorted(x, key=cmds.index) for x in p)
assert p == S.split(cmds, {"a": 10, "b": 1, "c": 1, "d": 5, "e": 5}, 2)
assert p[0] == ["a", "new"] and p[1] == ["b", "c", "d", "e"], p          # "new" weighs the median (5): a, then d and e to the lighter side, then new on the tie

ci = open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8").read().replace("\r\n", "\n")
parsed = L.parse_ci(ci)
assert len(parsed["python"]) > 400 and len(parsed["js"]) > 60
for job, listfile, key in (("python-tests", "ci_python_tests.txt", "python"), ("js-tests", "ci_js_tests.txt", "js")):
    block = ci[ci.index("\n  %s:\n" % job):]
    matrix = [int(x) for x in re.search(r"matrix: \{shard: \[([0-9, ]+)\]\}", block).group(1).split(",")]
    n = int(re.search(r'python tools/ci_shard\.py %s "\$SHARD" (\d+)' % listfile.replace(".", r"\."), block).group(1))
    assert matrix == list(range(n)), (job, matrix, n)
    got = sum((S.split(parsed[key], {}, n)), [])
    assert sorted(got) == sorted(parsed[key]), job
print("OK test_m1001_ci_shard")
