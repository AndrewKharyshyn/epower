"""M887 (analyses/M887_spec.md Rev 2): known answers for the heat-soak gap sensitivity decimation bracket tool: the bracket definition, kinds and flags, the flatten of the registered result (incl. the displayed word),
the flip typing (point-threshold / interval-exclusion / supported), the premechanism margins, the producer's leaf-keeping helpers, the stored leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import heatsoak_gap_decimation as W
import heatsoak_gap_payload as HP

assert W._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and W._bracket({(2, 0): None}, 10) is None
assert W.kind_of("e2|6|B|med") == "fraction" and W.kind_of("e2|6|B|shiftPp") == "pp" and W.kind_of("e3|B|decayRateK") == "kRel" and W.kind_of("e3|B|tauH") == "kRel"
assert W.kind_of("e3|B|kShiftVsA") == "kAbs" and W.kind_of("e2|6|B|relativeShift") == "ratio" and W.kind_of("e1|0-1|n") == "supportOnly"

# flip typing: native |shift| 6.06 with an interval excluding zero; variant 4.8 with the same exclusion -> point-threshold; variant 6.1 with an interval including zero -> interval-exclusion; both -> both
nat = {"supported": True, "shiftPp": 6.06, "ci95Pp": [0.4, 12.0], "mdePp": 11.0}
assert W.flip_type(nat, {"supported": True, "shiftPp": 4.8, "ci95Pp": [0.5, 9.0], "mdePp": 9.0}) == "point-threshold"
assert W.flip_type({"supported": True, "shiftPp": 6.06, "ci95Pp": [0.4, 12.0]}, {"supported": True, "shiftPp": 6.1, "ci95Pp": [-0.3, 12.0]}) == "interval-exclusion"
assert W.flip_type({"supported": True, "shiftPp": 6.06, "ci95Pp": [0.4, 12.0]}, {"supported": True, "shiftPp": 4.0, "ci95Pp": [-0.3, 8.0]}) == "both"
assert W.flip_type(nat, {"supported": False, "shiftPp": None, "ci95Pp": None}) == "supported"
k = {"kShiftCI95": [0.001, 0.02], "kRatioAOverSet": 0.7}
assert W.flip_type(k, {"kShiftCI95": [0.001, 0.02], "kRatioAOverSet": 0.9}) == "point-threshold"

# flatten of the registered result: displayed word included; intervals absent
R = json.load(open(W.REGISTERED, encoding="utf-8"))
nums, strs = W.flatten(R)
assert any(k_.endswith("|word") for k_ in strs) and "overall" in strs and not any("ci95" in k_ or "CI" in k_ for k_ in list(nums) + list(strs))
assert nums["e3|A|nFit"] == R["E3_tau"]["A"]["nFit"] and nums["rec|pairs"] == R["reconciliation"]["pairs"]
c = W.cells(R)
assert "e2|6|B" in c and c["e2|6|B"]["word"] == HP.verdict_word(R["E2_retained_fraction_shift"]["primaryArrivalDay"][3]["B"])

# the producer keeps the leaf
assert HP.with_leaf({"x": 1, "decimationBracket": {"m": 1}}, {"x": 2}) == {"x": 2, "decimationBracket": {"m": 1}} and HP.without_leaf({"x": 2, "decimationBracket": {"m": 1}}) == {"x": 2}

# the stored leaf layout and the generic carry (M651)
A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["heatSoakGapSensitivity"].get("decimationBracket")
if leaf is not None:
    assert leaf["covers"] == ["heatSoakGapSensitivity"] and leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"} and leaf["fullTable"]["sha256"]
import ingest_core as IC
prev = copy.deepcopy(A); prev["heatSoakGapSensitivity"]["decimationBracket"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["heatSoakGapSensitivity"]["decimationBracket"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "heatSoakGapSensitivity/decimationBracket" in carried and fresh["heatSoakGapSensitivity"]["decimationBracket"] == {"marker": 1}
print("test_m887_heatsoak_gap_decimation OK")
