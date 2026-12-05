"""M832 known-answer tests for tools/scenario_gate_intervals.py (spec analyses/M832_spec.md Rev 1)."""
import os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scenario_engine as SE
import scenario_gate_intervals as GI
import scenario_fixture as FX

M, D = FX.build_model()
allm = np.ones(M.nd, bool)
# 1. the trace changes nothing and its per-day increments sum to the totals
seq = np.flatnonzero(M.ok)[None, :]
pad = np.zeros((1, 365), int); pad[0, :seq.shape[1]] = seq[0]
empty = np.flatnonzero((M.P["valid"].sum(axis=1) == 0) & M.ok)
pad[0, seq.shape[1]:] = empty[0] if len(empty) else seq[0, 0]
par = dict(M.params, f_s=1.0, f_a=1.0)
a0 = SE.simulate(M, pad, 0.0, par, M.SRC_SUMMER[pad], use_transform=False)
tr = []
a1 = SE.simulate(M, pad, 0.0, par, M.SRC_SUMMER[pad], use_transform=False, trace=tr)
assert all(np.array_equal(a0[k], a1[k]) for k in a0) and len(tr) == 365
sim, days = GI.replay_days(M, M.params, allm)
# (the fixture has no empty day, so the padding repeats a real day: compare with the cumulative trace at replayed day 6)
assert len(days) == 6 and np.allclose(sim["ahT"].sum(axis=0), tr[5]["ahT"][0]) and abs(sim["ws15"].sum() - tr[5]["ws15"][0]) < 1e-9 and abs(sim["ah"].sum() - tr[5]["ah"][0]) < 1e-9
assert abs(sim["ah"].sum() - D["ah"].sum()) < 1e-9 and sim["ws15"].sum() > 0
# 2. observed tallies equal the frame sums
obs = GI.observed_days(M, days)
assert obs["starts"].sum() == (D["T_start"] < 15).sum() and abs(obs["bins"].sum() - D["ah"].sum()) < 1e-9
# 3. a constructed case with a known answer: starts sim 3 per day vs obs 2 per day over 10 days -> relative error 0.5, degenerate interval; hot share known
n = 10
S = {"ahT": np.zeros((n, 10)), "ws15": np.full(n, 3.0), "arr_cyc": np.ones((n, 3)) * 2.2, "ah": np.full(n, 2.0)}
S["ahT"][:, 9] = 1.0; S["ahT"][:, 2] = 1.0          # hot share 0.5
O = {"bins": np.zeros((n, 10)), "starts": np.full(n, 2.0), "af": np.full(n, 2.0), "ahT": np.full(n, 2.0)}
O["bins"][:, 9] = 0.5; O["bins"][:, 2] = 1.5        # hot share 0.25
sc = GI.scores(S, O)
assert abs(sc["D1"] - 0.5) < 1e-12 and abs(sc["D2"] - 25.0) < 1e-9 and abs(sc["D2h"] - 1.0) < 1e-12 and abs(sc["D3"] - 0.1) < 1e-12
b = GI.day_bootstrap(S, O, nboot=200)
assert b["D1"] == [0.5, 0.5] and b["D2"] == [25.0, 25.0], b
# 4. a known day-sum ratio: one day carries all the excess; the interval must widen and contain the point
S2 = {k: v.copy() for k, v in S.items()}; S2["ws15"] = np.r_[10.0, np.full(n - 1, 2.0)]
b2 = GI.day_bootstrap(S2, O, nboot=400)
p2 = GI.scores(S2, O)["D1"]
assert b2["D1"][0] < p2 < b2["D1"][1] and b2["D1"][0] >= -1e-9
assert GI.day_bootstrap(S2, O, nboot=400) == b2, "seeded: deterministic"
bl = GI.block_bootstrap(S2, O, 7, nboot=100)
assert bl["gating"] is False and bl["D1"][0] <= bl["D1"][1]
# 5. fragility rule: Monte Carlo SE margin and the sweep points
many = np.zeros(400); hot = np.zeros(400)
assert GI.fragility_indicators(many, hot, [True, True, True])["fragile"] is False
assert GI.fragility_indicators(many, hot, [True, False, True])["fragile"] is True
d1 = np.r_[np.zeros(358), np.full(42, 0.5)]; d2 = np.zeros(400)             # share 0.895 < 0.90
assert GI.fragility_indicators(d1, d2, [True] * 3)["fragile"] is True
d1 = np.r_[np.zeros(380), np.full(20, 0.5)]                                 # 0.95: margin 2 SE = 0.022 -> not fragile
assert GI.fragility_indicators(d1, d2, [True] * 3)["fragile"] is False
d1 = np.r_[np.zeros(364), np.full(36, 0.5)]                                 # 0.91: inside 2 SE of 0.90 -> fragile
assert GI.fragility_indicators(d1, d2, [True] * 3)["fragile"] is True
# 6. credit indicators
ci = GI.credit_indicators({"D1": 0.01, "D2": -2.0}, {"D1": [-0.2, 0.2], "D2": [-5, 1]}, False, 150, 30)
assert ci["C1_pointWithinTolerances"] and not ci["C2_intervalsInsideToleranceBands"] and not ci["allHold"]
ci = GI.credit_indicators({"D1": 0.01, "D2": -2.0}, {"D1": [-0.1, 0.1], "D2": [-5, 1]}, False, 150, 30)
assert ci["allHold"]
assert not GI.credit_indicators({"D1": 0.01, "D2": -2.0}, {"D1": [-0.1, 0.1], "D2": [-5, 1]}, False, 99, 30)["allHold"]
print("test_scenario_gate_intervals: ok")
