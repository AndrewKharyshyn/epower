"""M797 known-answer tests (analyses/M797_spec.md Rev 2) for tools/heatsoak_delta.py: bins, set masks, cell rules, day-clustered interval, and the identity of the published block with the M751 set sizes."""
import json, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import heatsoak_delta as X

# 1. gap bins: half-open, last bin open
assert [X.bin_index(g) for g in (0, 0.99, 1, 2.9, 3, 6, 11.99, 12, 23.9, 24, 187.5)] == [0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5]
# 2. sets: C = A minus D (U and X stay), B = S only
m = {k: X.set_mask(["S", "D", "U", "X", "S"], k).tolist() for k in X.SETS}
assert m["A"] == [True] * 5 and m["C"] == [True, False, True, True, True] and m["B"] == [True, False, False, False, True]
# 3. quartiles (linear percentiles, 2 decimals)
q = X.quartiles([-10, -8, -6, -4, -2]); assert q == {"median": -6.0, "p25": -8.0, "p75": -4.0}, q
# 4. cell rules: n < 10 count list only; 10 <= n < 20 spread without interval; n >= 20 on >= 10 days gets the interval
c0 = X.cell([], []); assert c0["n"] == 0 and c0["median"] is None
c5 = X.cell([-3, -1, 0, -2, -5], [0, 1, 2, 3, 4]); assert c5["countListOnly"] and c5["values"] == [-5.0, -3.0, -2.0, -1.0, 0.0] and c5["median"] is None and c5["ci95"] is None
c15 = X.cell(list(range(-15, 0)), list(range(15))); assert not c15["countListOnly"] and c15["median"] == -8.0 and c15["ci95"] is None and not c15["supported"]
c30 = X.cell([-4.0] * 30, list(range(30))); assert c30["supported"] and c30["ci95"] == [-4.0, -4.0]
c_fewdays = X.cell([-4.0] * 30, [i % 5 for i in range(30)]); assert not c_fewdays["supported"] and c_fewdays["ci95"] is None   # 30 pairs but 5 days
# 5. the interval is clustered by day and deterministic (seed 42): same input, same output; one dominant day widens it
rng = np.random.default_rng(1); v = rng.normal(-8, 4, 60).round(); d = np.repeat(np.arange(12), 5)
a = X.cluster_ci(v, d, 500); b = X.cluster_ci(v, d, 500); assert a == b and a[0] <= np.median(v) <= a[1]
# 6. the published block reproduces the M751 set sizes and the published bins
A = json.load(open("summary_arrays.json", encoding="utf-8")); B = A["heatSoakDelta"]; S = A["heatSoakGapSensitivity"]
assert B["reconciliation"]["identityOk"] is True and B["reconciliation"]["pairs"] == S["pairsRegistered"] >= 706
assert B["coverage"]["B"]["pairs"] == S["unloggedPairCounts"]["S"] and B["coverage"]["C"]["pairs"] == S["pairsRegistered"] - S["unloggedPairCounts"]["D"]
for i, b in enumerate(B["bins"]):
    assert b["sets"]["A"]["n"] == S["bins"][i]["pairsInBin"] and b["sets"]["B"]["n"] == S["bins"][i]["pairsStationaryConsistent"], i
    assert b["sets"]["C"]["n"] <= b["sets"]["A"]["n"] and b["sets"]["B"]["n"] <= b["sets"]["A"]["n"], i
assert sum(b["sets"]["A"]["n"] for b in B["bins"]) == S["pairsRegistered"]
SA = B["sensitivityAllSensors"]; assert SA["pairsUsed"] + SA["pairsExcludedNoAllSensorValue"] == S["pairsRegistered"] and len(SA["bins"]) == 6
for i, sb in enumerate(SA["bins"]):
    assert sb["sets"]["A"]["n"] + 0 <= B["bins"][i]["sets"]["A"]["n"] and 0 <= sb["pairsChangedVsPrimary"] <= sb["pairsInBinWithBoth"], i
assert SA["pairsChangedTotal"] == sum(sb["pairsChangedVsPrimary"] for sb in SA["bins"]) and not any(w in json.dumps(SA).lower() for w in ("corrected", "more accurate", "true value"))
txt = json.dumps({k: v for k, v in B.items() if k != "decimationBracket"}); assert len(txt) < 20000 and ".csv" not in txt.replace("heatsoak_pair_delta.csv", "") and "2026" not in txt      # M881: the carried decimation bracket leaf is a separate sensitivity leaf (its own size and wording rules: tests/synthetic/test_m881_heatsoak_delta_decimation.py)
print("ok test_heatsoak_delta")
