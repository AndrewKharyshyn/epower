"""M881 (analyses/M881_spec.md): known answers for the heat-soak pair delta decimation bracket tool: the bracket definition, the leaf kinds, the flatten of the stored block (intervals excluded; the carried bracket leaf skipped),
the text-level thinning of raw bytes (f = 1 identity, k mod f per column, time untouched, kept cells keep their text) and the diagnostic grid replica on a hand-built one-sensor file (thinning moves the first and the last valid second
and changes pm_start / pm_end by the hand-computed amounts at one phase and not at the other), and the producer's splice / check keeping the leaf."""
import io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import heatsoak_delta_decimation as D
import compute_summary_arrays as C

assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and D._bracket({(2, 0): None}, 10) is None
assert D.kind_of("bins|bin0|sets|A|median") == "temperature" and D.kind_of("bins|bin0|sets|A|n") == "supportOnly" and D.kind_of("coverage|A|pairs") == "supportOnly"

A = json.load(open("summary_arrays.json", encoding="utf-8"))["heatSoakDelta"]
A2 = dict(A); A2["decimationBracket"] = {"marker": 1}
n1, s1 = D.flatten(A); n2, s2 = D.flatten(A2)
assert n1 == n2 and s1 == s2 and n1 and s1 and not any("ci95" in k for k in n1)                   # the carried leaf and the intervals are not leaves

col = C._T_SENS_RAW[0]
vals = list(range(20, 30))
raw = ("time," + col + "\n" + "\n".join("00:00:%02d.000,%d" % (i, v) for i, v in enumerate(vals)) + "\n").encode("utf-8")
orig = pd.read_csv(io.BytesIO(raw))
pd.testing.assert_frame_equal(pd.read_csv(io.BytesIO(D.thin_bytes(raw, 1, 0))), orig, check_exact=True)       # f = 1 identity
t0 = pd.read_csv(io.BytesIO(D.thin_bytes(raw, 2, 0))); t1 = pd.read_csv(io.BytesIO(D.thin_bytes(raw, 2, 1)))
assert list(t0["time"]) == list(orig["time"]) and list(t1["time"]) == list(orig["time"])
assert t0[col].dropna().tolist() == [20, 22, 24, 26, 28] and t1[col].dropna().tolist() == [21, 23, 25, 27, 29]
e = D.grid_edges(raw); e0 = D.grid_edges(D.thin_bytes(raw, 2, 0)); e1 = D.grid_edges(D.thin_bytes(raw, 2, 1))
assert (e[3], e[4], e[5]) == (20, 29, 29) and (e0[3], e0[4]) == (20, 28) and (e1[3], e1[4]) == (21, 29)          # phase 0: the start value cannot move, the end value is carried from the older sample; phase 1: the start second and value move, the end cannot
assert e[0] == e0[0] and e1[0] - e[0] == 1.0 and e[1] == e0[1] == e1[1]        # first never earlier, last never later; all rows are kept, so the grid still ends at the last row and the older value is carried forward
assert e0[2] <= e[2] and e1[2] <= e[2]                                                                         # valid seconds cannot increase

src = open("tools/heatsoak_delta.py", encoding="utf-8").read()
assert 'keep = (A2.get("heatSoakDelta") or {}).get("decimationBracket")' in src and 'k not in ("provenance", "decimationBracket")' in src
leaf = json.load(open("summary_arrays.json", encoding="utf-8"))["heatSoakDelta"].get("decimationBracket")
if leaf:                                                                                                          # the carried leaf names no raw file and states its basis
    ltxt = json.dumps(leaf)
    assert ".csv" not in ltxt and all(not d["lostDrives"] for s in leaf["strata"].values() for d in s["diagnostics"].values()), "no drive file name may enter the payload"
    assert leaf["basis"]["registeredPairs"] == 785 and leaf["gates"]["G1"]["passed"] and leaf["gates"]["G2a"]["passed"]
print("test_m881_heatsoak_delta_decimation OK")
