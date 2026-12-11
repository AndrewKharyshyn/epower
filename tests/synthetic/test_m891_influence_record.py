"""M891 (analyses/M891_spec.md Rev 2): known answers for the influence record: closed-form OLS, dfbeta against explicit leave-one-out refits, the exact decomposition by pair, the revert cell, the reading rule on a hand-built
common set, the leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import influence_record as W

rng = np.random.default_rng(7)
n = 60
C = pd.DataFrame({"prevFile": ["p%d" % i for i in range(n)], "nextFile": ["n%d" % i for i in range(n)], "day": ["d%d" % (i // 3) for i in range(n)],
                  "arrivalPmC": rng.integers(10, 35, n).astype(float), "parkingGapH": rng.uniform(0.5, 12, n), "arrivalSocPct": rng.uniform(40, 80, n)})
X = W.design(C)
yn = 100 - 2.0 * C["arrivalPmC"].to_numpy() + 0.5 * C["parkingGapH"].to_numpy() + 3.0 * C["arrivalSocPct"].to_numpy() + rng.normal(0, 5, n)
yv = yn.copy()
s60 = np.zeros(n, bool); s60[[3, 10, 20, 30, 41, 50]] = True
yv[s60] += 400.0 + 20.0 * (C["arrivalPmC"].to_numpy()[s60] - 22.0)                      # minute-scale shifts at pairs with extreme arrival temperature
C["yn"], C["yv"] = yn, yv
C["shift"] = np.where(s60, 300.0, 1.5); C["chan"] = "later"
C["S60"] = s60; C["S10"] = s60

# lstsq equals the normal equations; dfbeta equals the explicit leave-one-out change (exact identity)
b = W.ols(X, yn)
assert np.allclose(b, np.linalg.solve(X.T @ X, X.T @ yn))
d, cook, h, _ = W.dfbeta(X, yn)
for i in (0, 7, 31):
    keep = np.ones(n, bool); keep[i] = False
    assert np.allclose(b - W.ols(X[keep], yn[keep]), d[i], atol=1e-9)
assert (h > 0).all() and (h < 1).all() and cook.min() >= 0

# exact decomposition: the contributions sum to dB, and the reverted cell removes the S60 change
r = W.analyse(C, 0.4)
assert r["decomposition"]["sumEqualsDB"] and abs(r["decomposition"]["S60"] + r["decomposition"]["nonS60"] - r["dB_arrivalPmC"]) < 1e-9
assert r["nS60"] == 6 and r["days"]["nDays"] == 20
assert abs(r["O_rS60"] - r["N_C"]["arrivalPmC"]) < 1e-9                                   # reverting all shifted outcomes is the native fit (no other shift exists)
assert r["reading"] == "S60-associated" or r["nS60"] < 15                                  # |S60| = 6 < 15: not classified
assert r["reading"] == "not classified"
C2 = C.copy(); C2["S60"] = False
r2 = W.analyse(C2, 0.4)
assert r2["nS60"] == 0 and r2["reading"] == "not classified" and "S60only" not in r2

# larger S60 (>= 15) gives a label
n2 = 90
C3 = pd.DataFrame({"prevFile": ["p%d" % i for i in range(n2)], "nextFile": ["n%d" % i for i in range(n2)], "day": ["d%d" % (i // 3) for i in range(n2)],
                   "arrivalPmC": rng.integers(10, 35, n2).astype(float), "parkingGapH": rng.uniform(0.5, 12, n2), "arrivalSocPct": rng.uniform(40, 80, n2)})
y3 = 100 - 2.0 * C3["arrivalPmC"].to_numpy() + rng.normal(0, 5, n2)
s3 = np.zeros(n2, bool); s3[:20] = True
v3 = y3.copy(); v3[s3] += 300.0 + 15.0 * (C3["arrivalPmC"].to_numpy()[s3] - 20.0)
C3["yn"], C3["yv"], C3["shift"], C3["chan"], C3["S60"], C3["S10"] = y3, v3, np.where(s3, 200.0, 1.0), "later", s3, s3
r3 = W.analyse(C3, 0.4)
assert r3["nS60"] == 20 and r3["reading"] == "S60-associated" and abs(r3["decomposition"]["nonS60"]) < 1e-9 and "S60only" in r3
assert r3["trimByDfbeta"] and r3["alternativeEstimators"]["N_C"]["statsmodelsVersion"]

A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["interDriveCarryover"].get("influenceRecord")
if leaf is not None:
    assert leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"} and leaf["fullTable"]["sha256"] and "nativeLeverage" in leaf
import ingest_core as IC
prev = copy.deepcopy(A); prev["interDriveCarryover"]["influenceRecord"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["interDriveCarryover"]["influenceRecord"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "interDriveCarryover/influenceRecord" in carried and fresh["interDriveCarryover"]["influenceRecord"] == {"marker": 1}
print("test_m891_influence_record OK")
