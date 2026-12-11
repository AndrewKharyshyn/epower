"""M889 (analyses/M889_spec.md Rev 2): known answers for the crossed / matched-sensor regression tool: the cell construction on a hand-built pair table (column crossing, common complete-case set, matched-sensor exclusion count),
the decomposition arithmetic and the reading rule on hand-computed numbers, the stored leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import interdrive_matched_regression as W

assert W.CELLS == ("N", "Ppm", "O", "T", "Nm", "Pm", "PmO")
assert W.cell_columns("T") == ("v", "n", "v") and W.cell_columns("Pm") == ("mv", "n", "n") and W.cell_columns("O") == ("n", "n", "v")

# hand-built pair tables (native / variant); pair (c, d) loses its outcome in the variant; drive 'e' has no common sensor (matched None)
cols = ["prevFile", "nextFile", "parkingGapH", "arrivalPmC", "arrivalSocPct", "followingTimeToFirstStartS", "day"]
nat = {"prevFile": ["a", "b", "c", "d"], "nextFile": ["b", "c", "d", "e"], "parkingGapH": [1.0, 2.0, 3.0, 4.0], "arrivalPmC": [20, 22, 24, 26], "arrivalSocPct": [60.0, 61.0, 62.0, 63.0],
       "followingTimeToFirstStartS": [100.0, 110.0, 120.0, 130.0], "day": ["d1", "d1", "d2", "d3"]}
var = {"prevFile": ["a", "b", "c", "d"], "nextFile": ["b", "c", "d", "e"], "parkingGapH": [1.0, 2.0, 3.0, 4.0], "arrivalPmC": [21, 22, 25, 26], "arrivalSocPct": [60.0, 61.0, 62.0, 63.0],
       "followingTimeToFirstStartS": [90.0, 115.0, None, 150.0], "day": ["d1", "d1", "d2", "d3"]}
mt = {"b": [20, 21], "e": [None, None]}                       # matched values for drive b; drive e: no common sensor
cross, n_nat, n_both, n_nomatch = W.build_cross(nat, var, mt)
assert n_nat == 4 and n_both == 4 and n_nomatch == 1
assert list(cross["nextFile"]) == ["b", "c"]                   # d: outcome lost in the variant; e: matched None; native order kept
assert list(cross["pm_mn"]) == [20, 22] and list(cross["pm_mv"]) == [21, 22]
t = W.cell_table(cross, "T")
assert list(t["arrivalPmC"]) == [21, 22] and list(t["followingTimeToFirstStartS"]) == [90.0, 115.0] and list(t["arrivalSocPct"]) == [60.0, 61.0]
assert list(W.cell_table(cross, "O")["arrivalPmC"]) == [20, 22] and list(W.cell_table(cross, "O")["followingTimeToFirstStartS"]) == [90.0, 115.0]
assert list(W.cell_table(cross, "N")["followingTimeToFirstStartS"]) == [100.0, 110.0]
assert list(W.cell_table(cross, "Pm")["arrivalPmC"]) == [21, 22] and list(W.cell_table(cross, "Nm")["arrivalPmC"]) == [20, 22]

# reading rule on hand-computed numbers (scale 0.4 -> threshold 0.1)
base = {"N": -2.0, "Ppm": -2.0, "O": 1.5, "T": 1.6, "Nm": -2.0, "Pm": -2.0, "PmO": 1.6}
r = W.classify(base, -2.0, 1.6, 0.4, 0)
assert r["dP"] == 0.0 and r["dO"] == 3.5 and r["dT"] == 3.6 and r["reading"] == "outcome-led" and r["dPZeroByConstruction"] is True and r["sensorComposition"] is False
r = W.classify({**base, "Ppm": 1.4, "O": -2.0, "T": 1.6, "Pm": 1.4, "Nm": -2.0}, -2.0, 1.6, 0.4, 1)
assert r["reading"] == "predictor-led" and r["sensorComposition"] is False
r = W.classify({**base, "Ppm": -1.5, "O": -1.5, "T": 1.0}, -2.0, 1.0, 0.4, 1)
assert r["reading"] == "interaction-dominated" and r["interaction"] == 2.0 and r["oAfterP"] == 2.5 and r["pAfterO"] == 2.5
r = W.classify({**base, "N": -2.0, "Ppm": -2.0, "O": -2.0, "T": -2.0}, -2.0, -2.0, 0.4, 1)
assert r["reading"].startswith("no material change")
r = W.classify({**base, "N": -2.0, "Ppm": -2.05, "O": -2.05, "T": -2.1}, -1.0, -2.1, 0.4, 1)         # native on the common set differs from the 725 set by 1.0: selection-led
assert r["reading"] == "selection-led" and r["selectionS"] == -1.0
r = W.classify({**base, "Ppm": -1.9, "Pm": -1.7, "Nm": -2.0, "O": -2.0, "T": -1.5}, -2.0, -1.5, 0.4, 1)
assert r["sensorComposition"] is True and r["plainPredictorEffect"] == 0.1 and abs(r["matchedPredictorEffect"] - 0.3) < 1e-9

A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["interDriveCarryover"].get("matchedRegression")
if leaf is not None:
    assert leaf["cells"] == list(W.CELLS) and leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"} and leaf["fullTable"]["sha256"]
import ingest_core as IC
prev = copy.deepcopy(A); prev["interDriveCarryover"]["matchedRegression"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["interDriveCarryover"]["matchedRegression"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "interDriveCarryover/matchedRegression" in carried and fresh["interDriveCarryover"]["matchedRegression"] == {"marker": 1}
print("test_m889_matched_regression OK")
