"""M883 (analyses/M883_spec.md): known answers for the inter-drive carryover decimation bracket tool: the bracket definition, the frozen IN / OUT path list (intervals, fitQuality, draw-based leaves, mixed-effects se and bootstrap
interval widths are NOT leaves; presence statuses are), the flag scales, the frame wrapper on a hand-built frame in which thinning CREATES an engine-start trigger by removing a ramp sample (so the first start is detected earlier or
newly defined: monotonicity is not implied), the cached frame is never mutated, and the generic carry of the leaf."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import interdrive_carryover_decimation as D
import powerduration_decimation as PDD
import compute_summary_arrays as C

assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and D._bracket({(2, 0): None}, 10) is None

A = json.load(open("summary_arrays.json", encoding="utf-8"))["interDriveCarryover"]
A2 = copy.deepcopy(A); A2["decimationBracket"] = {"marker": 1}
n1, s1 = D.flatten(A); n2, s2 = D.flatten(A2)
assert n1 == n2 and s1 == s2 and n1 and s1
assert not any(k.endswith("|se") or "ciHalfWidth" in k or "fitQuality" in k or "tauCI" in k or "Draw" in k or "methodTable" in k for k in n1)
assert "coolant|tau" in n1 and "reg|boot|arrivalPmC|estimate" in n1 and "reg|mixed|arrivalPmC|estimate" in n1 and s1["present|coolant|tau"] == "True"
assert D.kind_of("coolant|tau") == "tau" and D.kind_of("coolant|decayRateK") == "fitTransform" and D.kind_of("reg|boot|arrivalPmC|estimate") == "regCoef" and D.kind_of("coolant|nfit") == "supportOnly" and D.kind_of("reg|mixed|reVariance") == "reVar"
sc = D.native_scales(A)
assert set(sc["mixedSe"]) == set(D.COEF_TERMS) and all(v > 0 for v in sc["bootScale"].values()) and sc["reVarianceIdentified"] is True

# a hand-built frame: a ramp sample (500 rpm) sits between 0 and 900 rpm; thinning at phase 1 removes it and CREATES a trigger (0 -> 900)
col = C._BUFIMP_RPM_COL
rpm = [0, 0, 0, 0, 500, 900, 900, 900, 0, 0]
fr = pd.DataFrame({"time": ["00:00:%02d.000" % i for i in range(10)], col: rpm})
nat = C._first_window_engine_metrics(fr)
th1 = PDD.thin_frame(fr, 2, 1)
snap = fr.copy(deep=True)
got = C._first_window_engine_metrics(th1)
pd.testing.assert_frame_equal(fr, snap)                                              # the wrapper-style thinning never mutates its input
assert list(th1["time"]) == list(fr["time"])
assert nat["timeToFirstStartS"] is None and got["timeToFirstStartS"] is not None, (nat, got)      # monotonicity is NOT implied: a trigger can be created by thinning

# the generic carry (M651): no pipeline edit
import ingest_core as IC
prev = json.load(open("summary_arrays.json", encoding="utf-8")); prev[D.KEY]["decimationBracket"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh[D.KEY]["decimationBracket"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "interDriveCarryover/decimationBracket" in carried and fresh[D.KEY]["decimationBracket"] == {"marker": 1} and not any(c.startswith("_artifactStamps") for c in carried)
print("test_m883_interdrive_decimation OK")
