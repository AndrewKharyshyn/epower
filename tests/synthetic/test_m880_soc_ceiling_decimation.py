"""M880 (analyses/M880_spec.md): known answers for the socCeilingView decimation bracket tool: the bracket definition, the leaf kind classification (flags apply only to ratio / rate / contrast kinds), the flatten of the stored block
(intervals excluded, status strings tracked), the raw-read shim (identity at f = 1, k mod f per column, time untouched, other files untouched, other pandas attributes delegated) and the survival of a bracket leaf through the
producer's splice."""
import copy, json, os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import soc_ceiling_decimation as D

assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and D._bracket({(2, 0): None}, 10) is None
assert D.kind_of("cells|warm|55-60|seconds") == "supportOnly" and D.kind_of("cells|warm|55-60|motPrimaryPerEngineS|est") == "ratio"
assert D.kind_of("contrast|cold|motPrimaryPerEngineS|diff") == "contrast" and D.kind_of("contrast|cold|motPrimaryPerEngineS|referenceMassCovered") == "supportOnly"
assert D.kind_of("contrast|cold|motPrimaryPerEngineS|est|warm") == "ratio" and D.kind_of("cells|warm|55-60|motPrimaryPer100km|est") == "rate100"

A = json.load(open("summary_arrays.json", encoding="utf-8"))["socCeilingView"]
nums, strs = D.flatten(A)
assert nums and strs and not any("ci95" in k for k in nums) and all(k.endswith("status") for k in strs)
assert all(k.split("|")[0] in D.TOP for k in nums)

d = tempfile.mkdtemp(prefix="m880t_")
a = os.path.join(d, "a.csv"); b = os.path.join(d, "b.csv")
txt = "time,pp\n" + "\n".join("00:00:%02d.000,%s" % (i, ("" if i == 3 else str(10 + i))) for i in range(10)) + "\n"
for pth in (a, b):
    open(pth, "w", encoding="utf-8", newline="").write(txt)
orig = pd.read_csv(a)
S1 = D._Shim([os.path.normpath(a)], 1, 0)
pd.testing.assert_frame_equal(S1.read_csv(a, usecols=lambda c: True), orig, check_exact=True)       # f = 1 identity
S2 = D._Shim([os.path.normpath(a)], 2, 1)
th = S2.read_csv(a, usecols=lambda c: True)
assert list(th["time"]) == list(orig["time"]) and len(th) == len(orig)
assert sorted(th["pp"].dropna().tolist()) == [v for k, v in enumerate(orig["pp"].dropna().tolist()) if k % 2 == 1]
assert list(S2.read_csv(a, nrows=0).columns) == ["time", "pp"] and S2.read_csv(a, nrows=0).shape[0] == 0       # header reads are never thinned
pd.testing.assert_frame_equal(S2.read_csv(b, usecols=lambda c: True), orig, check_exact=True)       # a file outside the stratum is untouched
assert S2.DataFrame is pd.DataFrame

# the producer's splice keeps an existing bracket leaf
src = open("tools/m847_soc_ceiling.py", encoding="utf-8").read()
assert 'keep = (A.get(KEY) or {}).get("decimationBracket")' in src and 'A[KEY]["decimationBracket"] = keep' in src
print("test_m880_soc_ceiling_decimation OK")
