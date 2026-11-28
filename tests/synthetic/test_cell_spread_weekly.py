"""M798 known-answer tests (analyses/M798_spec.md Rev 2) for tools/cell_spread_weekly.py: OLS kernels, the two-stage first stage, week table rules, bootstrap determinism, and the identity of the published block with S.cellHealthTrend."""
import json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import cell_spread_weekly as X

# 1. slopes: exact on noiseless lines; the step term is recovered
m = np.arange(0, 12, 0.5); assert abs(X.fit_L(m, 2.0 * m + 1.0) - 2.0) < 1e-9
step = (m >= 6).astype(float); s, st = X.fit_S(m, step, 0.5 * m + 3.0 * step + 1.0); assert abs(s - 0.5) < 1e-9 and abs(st - 3.0) < 1e-9
# 2. first stage: a series that is exactly b0 + bT*T + bI*I maps to the constant reference value for every row; residuals are kept
rng = np.random.default_rng(0); T = rng.uniform(15, 40, 50); I = rng.uniform(200, 400, 50); y = 2 + 0.3 * T + 0.01 * I
adj, beta, Iref = X.first_stage(T, I, y); assert np.allclose(adj, adj[0]) and abs(adj[0] - (2 + 0.3 * X.T_REF + 0.01 * np.median(I))) < 1e-9 and abs(Iref - np.median(I)) < 1e-12
adj2, _, _ = X.first_stage(T, I, y + np.where(np.arange(50) == 3, 5.0, 0.0)); assert adj2.max() - np.median(adj2) > 3.0
# 3. week table: thin / support-only rules and ISO weeks
df = pd.DataFrame({"date": ["2026-05-11"] * 12 + ["2026-05-19", "2026-05-20"], "adj": list(range(12)) + [5.0, 7.0]})
wk = X.week_table(df); assert wk[0]["n"] == 12 and wk[0]["days"] == 1 and wk[0]["thin"] and wk[0]["median"] == 5.5 and wk[0]["weekStart"] == "2026-05-11"
assert wk[1]["n"] == 2 and wk[1]["supportOnly"] and wk[1]["median"] is None
# 4. bootstrap is deterministic (seed 42) and clusters whole days
f = pd.DataFrame({"date": [f"2026-06-{1 + i // 4:02d}" for i in range(40)], "T": rng.uniform(15, 40, 40), "I": rng.uniform(200, 400, 40), "y": rng.normal(10, 2, 40)})
mo = np.arange(40) / 10.0; stp = (np.arange(40) >= 20).astype(float); lab = f["date"].values
a, ka = X.boot_fits(f, stp, mo, lab, nb=200); b, kb = X.boot_fits(f, stp, mo, lab, nb=200); assert a == b and ka == kb == 200
# 5. the published block reproduces cellHealthTrend and carries the Director's required parts
A = json.load(open("summary_arrays.json", encoding="utf-8")); B = A["cellSpreadWeekly"]; cht = A["cellHealthTrend"]
assert B["reconciliation"]["identityOk"] is True and B["frame"]["n"] == cht["n"] and abs(B["fits"]["L"]["slopeMvPerMonth"] - cht["olsSlopeMvPerMo"]) <= 0.005
assert all(abs(x - y) <= 0.005 for x, y in zip(B["control"]["reproducedConditionalCi95"], cht["ci95"]))
for k in ("stepMv", "stepCi95TwoStageDay", "ci95TwoStageWeekBlock"): assert k in B["fits"]["S"]
assert B["preStepFirstStage"]["nOutsidePreStepTRange"] >= 0 and B["authoritative"]["object"] == "degradationTrends.cellSpread" and B["stepDate"] == "2026-10-01"
assert sum(w["n"] for w in B["weeks"]) == B["frame"]["n"] and all((w["median"] is None) == w["supportOnly"] for w in B["weeks"])
assert B["chartFloor"]["drawChart"] == (B["chartFloor"]["nonThinWeeks"] >= B["chartFloor"]["required"])
txt = json.dumps(B); assert len(txt) < 20000 and ".csv\"" not in txt.replace("cell_spread_weekly_frame.csv", "")
print("ok test_cell_spread_weekly")
