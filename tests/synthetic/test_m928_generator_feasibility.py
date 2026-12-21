"""M928 known-answer tests: the strict feasibility interval and the signed-gap convention, the drive classes, the support floors, the day-clustered share, the two-sample contrast, the crude generation-scale rule,
and the live reproduction layers (ID-set equality with the closure baseline infeasible set, partition of the closure drives, delta-report readings). Toy data for the kernels."""
import json, os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import generator_feasibility as G

# ---- strict interval 0 <= b <= dual, b = E_gen - g2t - eng_only; gap = allocated minus generated (binary-exact toy values: no floating-point edge at the boundaries)
#            inside   b == 0    b == dual  b < 0     b > dual   dual 0, b 0  dual 0, b > 0
E = [1.0,     0.75,    1.0,       0.5,      1.5,       0.75,        0.8125]
T = [0.5,     0.5,     0.5,       0.5,      0.5,       0.5,         0.5]
O = [0.25,    0.25,    0.25,      0.25,     0.25,      0.25,        0.25]
D = [0.375,   0.125,   0.25,      0.125,    0.25,      0.0,         0.0]
b, feas, r = G.feasibility(E, T, O, D)
assert np.allclose(b, [0.25, 0.0, 0.25, -0.25, 0.75, 0.0, 0.0625])
assert list(feas) == [True, True, True, False, False, True, False]
assert np.allclose(r, [0, 0, 0, 0.25, 0.25 - 0.75, 0, -0.0625])               # b < 0: the allocation exceeds the generation (+0.25); b > dual: the generation exceeds the maximum allocation (-0.5); dual 0 and b > 0: -0.0625

# ---- classes
cl = G.classes([0.0, 0.0, 0.5, 0.5, 0.0], [0.1, 0.0, 0.2, 0.2, 0.0], [0.1, 0.0, 0.1, 0.1, 0.0], [0.2, 0.0, 0.0, 0.3, 0.2])
assert list(cl) == ["Z", "D0", "D0", "PE", "P1other"]                           # Z: E_gen 0 with a positive allocation; D0: dual 0; PE: dual > 0 and E_gen > 0; P1other: dual > 0, no generation and no allocation

# ---- support floors: >= 7 days AND >= 10 drives for an interval, 5-6 days low-cluster, no events is 0/n without an interval
assert G.support(10, 20, 3) == "ci" and G.support(7, 10, 1) == "ci" and G.support(6, 10, 1) == "low-cluster CI" and G.support(5, 12, 2) == "low-cluster CI"
assert G.support(9, 8, 2) == "points only" and G.support(3, 30, 2) == "points only" and G.support(12, 30, 0).startswith("no events") and G.support(0, 0, 0) == "empty"

# ---- day-clustered share
rows = []
for d in range(1, 11):
    for k in range(3):
        rows.append({"day": f"2026-09-{d:02d}", "out": (k == 0 and d % 2 == 0)})
df = pd.DataFrame(rows)
s = G.share(df, "out")
assert s["n"] == 30 and s["nOutside"] == 5 and s["nDays"] == 10 and abs(s["share"] - 5 / 30) < 1e-4 and s["support"] == "ci" and s["ci95"][0] <= s["share"] <= s["ci95"][1]
few = G.share(df[df.day <= "2026-09-04"], "out")
assert few["support"] == "points only" and few["ci95"] is None
none = G.share(df.assign(out=False), "out")
assert none["nOutside"] == 0 and none["share"] == 0.0 and none["ci95"] is None and none["support"].startswith("no events")

# ---- two-sample contrast: days resampled within each period separately
a = pd.DataFrame([{"day": f"2026-09-{d:02d}", "out": (d % 5 == 0)} for d in range(1, 21) for _ in range(2)])
b2 = pd.DataFrame([{"day": f"2026-12-{d:02d}", "out": (d % 2 == 0)} for d in range(1, 15) for _ in range(2)])
df2 = G.two_sample_diff(a, b2, "out")
assert abs(df2["est"] - (0.5 - 0.2)) < 1e-9 and df2["ci95"][0] < df2["est"] < df2["ci95"][1]

# ---- sum of absolute gaps with a day-clustered interval
sg = G.sum_abs_ci(pd.DataFrame({"day": ["a", "a", "b", "c"], "x": [1.0, 2.0, 3.0, 4.0]}), "x")
assert sg[0] == 10.0 and sg[1] is not None

# ---- crude generation-scale rule: the feasible scale interval [(g2t + eng)/E_gen, (g2t + eng + dual)/E_gen] must intersect the envelope; E_gen = 0 never feasible
assert list(G.envelope_feasible([1.0, 1.0, 0.0], [0.5, 0.5, 0.1], [0.3, 0.3, 0.1], [0.1, 0.1, 0.1], 0.92, 1.07)) == [False, False, False]
assert list(G.envelope_feasible([1.0, 1.0], [0.5, 0.5], [0.3, 0.3], [0.1, 0.1], 0.85, 1.0)) == [True, True]                 # interval [0.8, 0.9] intersects [0.85, 1.0]
assert list(G.envelope_feasible([1.0], [0.5], [0.3], [0.1], 0.95, 1.1)) == [False]

# ---- constants and helpers
assert abs(G.RES_KWH - 1.5e-4) < 1e-12 and G.LATE_KEY_FROM == "20261201195500" and G.NONPHYSICAL == ("paux_0_nonphysical_bound",)
assert G.start_key("2026-12-01_19-55-00.csv") == "20261201195500"

# ---- live reproduction layers from the files (no raw access)
c = pd.read_csv(G.CLOSURE)
step2 = json.load(open(G.STEP2, encoding="utf-8"))
b_, feas_, r_ = G.feasibility(c.E_gen, c.g2t, c.eng_only, c.dual)
c["out"] = ~feas_
p1 = c[c.dual > 0]
assert set(p1.file[p1.out]) == set(step2["variants"]["baseline"]["infeasible_alpha_files"]), "R2: the strict test must equal the closure baseline infeasible set as an ID-set"
cls = G.classes(c.E_gen, c.g2t, c.eng_only, c.dual)
assert len(cls) == len(c) and set(cls) <= {"Z", "D0", "PE", "P1other"} and (cls == "D0").sum() == step2["variants"]["baseline"]["n_drives_dual_zero"]
blk = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8")).get("generatorFeasibility")
if blk:
    pops = blk["populations"]
    assert pops["Z"] + pops["D0"] + pops["PE"] + pops["P1other"] == pops["P0"] == len(c)
    assert blk["R2"]["equalSets"] is True and blk["R1"]["equal"] is True and blk["R3"]["equal"] is True
    assert all(x["class"] in ("Z", "D0", "PE") and abs(x["gapWh"]) > G.GAP_WH[1] for x in blk["list"])
    assert "paux_0_nonphysical_bound" not in blk["robustness"]["physicalVariants"] and len(blk["points"]) == len(c)

# ---- delta-report readings for the new block
import delta_report as DR
toy = {"generatorFeasibility": {"rows": {"PE": {"outside": {"nOutside": 65, "share": 0.11246}}}, "periods": {"byPeriod": {"LATE": {"outside": {"share": 0.3662}}}}, "R2": {"equalSets": True}}}
rd = DR.readings_of(toy)
assert rd["generatorFeasibility.PE.nOutside"] == "65" and rd["generatorFeasibility.PE.share"] == "0.112" and rd["generatorFeasibility.LATE.share"] == "0.366" and rd["generatorFeasibility.R2equalSets"] == "True"
fl = DR.reading_flags({"generatorFeasibility.PE.share": "0.112"}, {"generatorFeasibility.PE.share": "0.200"})
assert fl and fl[0].startswith("generatorFeasibility: changed")

print("test_m928_generator_feasibility: OK")
