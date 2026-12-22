"""M939 Director condition C3: tools/m939_rebind_acks.py stops on another changed column, an 11th changed row, altered axes or altered bands; and passes the allowed change."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m939_rebind_acks as R

FILES = ["f%02d.csv" % i for i in range(12)]
HDR = "file,eng_load_abs_mean,eng_load_abs_max,eng_load_abs_p95,other\n"


def master(over=None):
    over = over or {}
    out = [HDR]
    for i, f in enumerate(FILES):
        row = [f, "10", "100", "50", "x"]
        for k, v in over.get(f, {}).items():
            row[k] = v
        out.append(",".join(row) + "\n")
    return "".join(out).encode("utf-8")


OLD = master()
DRIVES = set(FILES[:10])


def run(new, drives=DRIVES):
    problems = []
    cols, n = R.compare(OLD, new, drives, problems)
    return problems, cols, n


# allowed: engine-load columns of the 10 listed rows only
p, cols, n = run(master({f: {2: "90"} for f in FILES[:10]}))
assert p == [] and n == 10 and cols == ["eng_load_abs_max"], (p, cols, n)
# another column changed in a listed row
p, _, _ = run(master({FILES[0]: {4: "y"}}))
assert any("outside eng_load_abs" in x for x in p), p
# an 11th changed row (not in the listed drives, and the count is 11)
p, _, _ = run(master({f: {2: "90"} for f in FILES[:11]}))
assert any("!= 10" in x for x in p) and any("engineLoadDrives" in x for x in p), p
# a change in an unlisted row with the count still 10
alt = {f: {2: "90"} for f in FILES[1:11]}
p, _, _ = run(master(alt))
assert any("engineLoadDrives" in x for x in p), p

# altered axes sha / flipped set
prev = {"sensitivityAxesSha256": "aa", "acknowledged": [{"axis": "A", "fgen": 0.51}, {"axis": "B", "fgen": 0.52}]}
flips = [{"axis": "B", "fgen": 0.52}, {"axis": "A", "fgen": 0.51}]
assert R.check_flip(prev, "aa", flips) == []
assert R.check_flip(prev, "bb", flips)
assert R.check_flip(prev, "aa", flips[:1])
assert R.check_flip(prev, "aa", [{"axis": "A", "fgen": 0.53}, flips[0]])

# altered bands / verdict / allow list
pu = {"bands": [{"b": 1, "v": "unchanged"}], "overallVerdict": "depends on the resampling unit"}
rec = {"bands": [{"b": 1, "v": "unchanged"}], "overallVerdict": "depends on the resampling unit", "outsideAllowList": []}
assert R.check_urban(pu, rec) == []
assert R.check_urban(pu, dict(rec, bands=[{"b": 1, "v": "changed"}]))
assert R.check_urban(pu, dict(rec, overallVerdict="unchanged"))
assert R.check_urban(pu, dict(rec, outsideAllowList=["a/b"]))
assert R.check_urban(pu, None)
print("test_m939_rebind_acks: OK")
