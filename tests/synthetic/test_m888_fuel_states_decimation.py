"""M888 (analyses/M888_spec.md Rev 2): known answers for the fuel speed-state decimation bracket tool: the bracket definition, kinds, the flatten of the stored block (intervals absent, f03 check out), the capture anchor, and the
generic carry of BOTH fuel leaves (fuelStates and fuelWarmup) when the producer replaces both blocks."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuel_states_decimation as W
import fuel_warmup_decimation as W6

assert W._bracket if hasattr(W, "_bracket") else W6._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0
assert W6._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0
assert W.kind_of("g|all|stationaryShare|est") == "share" and W.kind_of("var|thr1|stationary") == "share" and W.kind_of("cov|lostSecondsShare") == "share" and W.kind_of("cov|integralOverCounter") == "share"
assert W.kind_of("g|all|litres") == "litres" and W.kind_of("cov|counterLitres") == "litres" and W.kind_of("chg|db0.1|all|stationary") == "litres" and W.kind_of("spdres|VCM") == "resolution"
assert W.kind_of("cov|partitionMaxAbsErrL") == "partition" and W.kind_of("g|all|nTrips") == "supportOnly" and W.kind_of("strata|nVcm") == "supportOnly"
assert open(W.SRC, encoding="utf-8").read().count(W6.ANCHOR) == 1

A = json.load(open("summary_arrays.json", encoding="utf-8"))
nums, strs = W.flatten({k: v for k, v in A["fuelStates"].items() if k != "decimationBracket"})
assert not any("ci95" in k or "f03" in k for k in list(nums) + list(strs)) and nums["top|nAnalysis"] == A["fuelStates"]["nAnalysis"] and any(k.startswith("stop|") for k in strs)

# the producer replaces BOTH blocks without their leaves: the generic carry re-attaches both (live rules)
import ingest_core as IC
prev = copy.deepcopy(A)
prev["fuelStates"]["decimationBracket"] = {"marker": 1}; prev["fuelWarmup"]["decimationBracket"] = {"marker": 2}
fresh = copy.deepcopy(prev); del fresh["fuelStates"]["decimationBracket"]; del fresh["fuelWarmup"]["decimationBracket"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "fuelStates/decimationBracket" in carried and "fuelWarmup/decimationBracket" in carried
assert fresh["fuelStates"]["decimationBracket"] == {"marker": 1} and fresh["fuelWarmup"]["decimationBracket"] == {"marker": 2}

leaf = A["fuelStates"].get("decimationBracket")
if leaf is not None:
    assert leaf["covers"] == ["fuelStates"] and leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"} and leaf["fullTable"]["sha256"]
print("test_m888_fuel_states_decimation OK")
