"""M882 (analyses/M882_spec.md): known answers for the heat-soak carryover decimation bracket tool: the bracket definition, the matched-sensor bracket, the leaf kinds and the frozen IN / OUT path list (soakFitQuality, intervals and draw-based
leaves excluded; presence statuses present), the per-sensor edge values on a hand-built two-sensor file, the fit-set rule, and the generic carry of a previous bracket leaf through ingest_core.carry_lost_leaves with the live leaf_guard rules
(no compute_summary_arrays edit)."""
import copy, io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import heatsoak_carryover_decimation as D
import compute_summary_arrays as C

assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and D._bracket({(2, 0): None}, 10) is None
assert D._matched_b({(2, 0): 11, (2, 1): 9, (3, 0): 13}, {(2, 0): 10, (2, 1): 10, (3, 0): 10}) == 3.0          # f = 2: mean(1, 1) = 1; f = 3: 3 -> max 3

A = json.load(open("summary_arrays.json", encoding="utf-8"))["heatSoakCarryover"]
A2 = copy.deepcopy(A); A2["decimationBracket"] = {"marker": 1}
n1, s1 = D.flatten(A); n2, s2 = D.flatten(A2)
assert n1 == n2 and s1 == s2                                                                       # the carried leaf is not a leaf of this analysis
assert not any(k.startswith("soakFitQuality") or "CI" in k or "Draw" in k for k in n1)             # OUT by name
assert "soakTauH" in n1 and "gapBins|i0|medShedC" in n1 and "soakTauLeaveOneDay|tauRange|lo" in n1
assert s1["present|soakTauH"] == "True" and s1["present|gapSplit|gap < 1 h|tau"] == "False"       # presence statuses; the native gap < 1 h stratum has no tau
assert D.kind_of("soakTauH") == "fit" and D.kind_of("soakHalfLifeH") == "fitTransform" and D.kind_of("tauFitIntercept") == "interceptAbs" and D.kind_of("gapBins|i1|medShedC") == "temperature" and D.kind_of("tauFitN") == "supportOnly"

# per-sensor edge values on a hand-built two-sensor file: sensor 2 first reports at second 2
c1, c2 = C._T_SENS_RAW[0], C._T_SENS_RAW[1]
rows = ["00:00:%02d.000,%s,%s" % (i, 20 + i, (30 + i) if i >= 2 else "") for i in range(8)]
raw = ("time,%s,%s\n" % (c1, c2) + "\n".join(rows) + "\n").encode("utf-8")
first, last = D.edge_sensor_values(raw)
assert np.isnan(first[1]) and first[0] == 20 and last[0] == 27 and last[1] == 37                  # at the first second only sensor 1 reports; at the last both
th_first, th_last = D.edge_sensor_values(D.HDD.thin_bytes(raw, 2, 1))
assert th_first[0] == 21 or np.isnan(th_first[0])                                                  # thinning at phase 1 drops the first sample of sensor 1 (k = 0)

# the fit-set rule: initial excess > 3 strict, residual excess > 0.5
src = open("tools/heatsoak_carryover_decimation.py", encoding="utf-8").read()
assert "ie <= min_excess" in src and "re_ <= 0.5" in src

# the generic carry (M651): a fresh block without the leaf plus the previous payload with it -> the leaf is carried, the stamps never
import ingest_core as IC
prev = copy.deepcopy(json.load(open("summary_arrays.json", encoding="utf-8")))
prev["heatSoakCarryover"]["decimationBracket"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["heatSoakCarryover"]["decimationBracket"]
rules = json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8"))
carried = IC.carry_lost_leaves(fresh, prev, rules)
assert "heatSoakCarryover/decimationBracket" in carried and fresh["heatSoakCarryover"]["decimationBracket"] == {"marker": 1}
assert not any(c.startswith("_artifactStamps") for c in carried)
print("test_m882_heatsoak_carryover_decimation OK")
