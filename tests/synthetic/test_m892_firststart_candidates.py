"""M892 (analyses/M892_spec.md Rev 2): known answers for the first-start candidates: the onset functions D1-D4 on hand-built rpm series (ramp, first sample above 400, gap, ignored ramp samples, off run shorter than 3 s,
engine already on), the interpolated crossing hand-computed, the code facts under thinning, the verdict arithmetic, the leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import firststart_candidates as W

S = 10 ** 9
def on(ts_s, rs):
    return W.onsets_of_series(np.array([int(x * S) for x in ts_s], dtype=np.int64), np.array(rs, float))

# ramp 0, 50, 300, 900 at 0, 2, 4, 6 s
o = on([0, 2, 4, 6], [0, 50, 300, 900])
assert o["D1"] == 6 * S and o["D2"] == 6 * S and o["i1"] == 3
assert abs(o["D3"] - int(round((4 + (400 - 300) / (900 - 300) * 2) * S))) <= 1                      # 4 s + 100/600 x 2 s = 4.3333 s
assert o["D4"] == 6 * S                                                                              # off run from t = 0 (>= 3 s before 6 s); the ramp samples are ignored
# first sample already above 400: D1 = D3 = t0 (outcome 0); D4 has no off run -> undefined
o = on([0, 2, 4], [1500, 1400, 1300])
assert o["D1"] == 0 and o["D3"] == 0 and o["D2"] == 0 and o["D4"] is None
# a gap: 0, 1, 20 s with rpm 0, 0, 1000: D1 = D2 = D4 at 20 s, D3 interpolates between 1 s and 20 s
o = on([0, 1, 20], [0, 0, 1000])
assert o["D1"] == 20 * S and o["D4"] == 20 * S and abs(o["D3"] - int(round((1 + (400 - 0) / 1000 * 19) * S))) <= 1
# off run shorter than 3 s: 0, 1 s at rpm 0 then 900 at 2 s: no start event (the engine was off for 2 s only); D1, D2 defined
o = on([0, 1, 2], [0, 0, 900])
assert o["D4"] is None and o["D1"] == 2 * S and o["D2"] == 2 * S
# an off run of >= 3 s after a first high stretch: engine already on, off 5 s, on again
o = on([0, 1, 2, 3, 4, 5, 6, 7], [1000, 1000, 0, 0, 0, 0, 0, 900])
assert o["D1"] == 0 and o["D4"] == 7 * S
# no onset at all
o = on([0, 1, 2], [0, 10, 20])
assert all(o[k] is None for k in ("D1", "D2", "D3", "D4"))

# code fact: a level-rule onset of a subsample is a sample of the native series, never earlier
ts = [0, 1, 2, 3, 4, 5, 6, 7, 8]; rs = [0, 0, 0, 450, 500, 900, 900, 900, 900]
full = on(ts, rs)
for p in (0, 1):
    sub = on(ts[p::2], rs[p::2])
    assert sub["D1"] >= full["D1"] and sub["D2"] >= full["D2"]
    assert full["D3"] <= full["D1"] and sub["D3"] <= sub["D1"]

# outcome arithmetic and verdict
assert W.outcome(0, 5 * S) == 5.0 and W.outcome(0, None) is None and W.outcome(5 * S, 4 * S, d0=True) is None and W.outcome(5 * S, 4 * S) == -1.0
m = {"shiftAbs": {"shareWithin10s": 0.995, "shareOver60s": 0.0005}, "lostCreatedShare": 0.004, "regression": {"estimateN": -2.0, "change": 0.05, "signChange": False}}
v = W.verdict(m, 0.39); assert v["passed"] and v["coefficientGated"]
m2 = {**m, "regression": {"estimateN": -2.0, "change": 3.7, "signChange": True}}
v2 = W.verdict(m2, 0.39); assert (not v2["passed"]) and v2["criteria"]["i_within10s"] and (not v2["criteria"]["iii_coefficient"])
m3 = {**m, "regression": {"estimateN": 0.01, "change": 3.7, "signChange": True}}
assert W.verdict(m3, 0.39)["passed"] and not W.verdict(m3, 0.39)["coefficientGated"]           # not gated when the native estimate is below 0.25 x scale
assert not W.verdict({**m, "shiftAbs": {"shareWithin10s": 0.98, "shareOver60s": 0.0005}}, 0.39)["passed"]
assert not W.verdict({**m, "lostCreatedShare": 0.02}, 0.39)["passed"]
assert not W.verdict({**m, "shiftAbs": {"shareWithin10s": 0.995, "shareOver60s": 0.01}}, 0.39)["passed"]

A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["interDriveCarryover"].get("firstStartCandidates")
if leaf is not None:
    assert leaf["displayStatus"].startswith("not displayed") and set(leaf["candidates"]) == set(W.CANDS) and leaf["fullTable"]["sha256"]
import ingest_core as IC
prev = copy.deepcopy(A); prev["interDriveCarryover"]["firstStartCandidates"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["interDriveCarryover"]["firstStartCandidates"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "interDriveCarryover/firstStartCandidates" in carried and fresh["interDriveCarryover"]["firstStartCandidates"] == {"marker": 1}
print("test_m892_firststart_candidates OK")
