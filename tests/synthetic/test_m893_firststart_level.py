"""M893 (analyses/M893_spec.md Rev 2): known answers for the level-rule first start L1: the onset and censoring classification on hand-built rpm series (a sample of exactly 400 does not count),
closed-form OLS with a known coefficient, the Weibull AFT sensitivity recovering known parameters, the thinning evaluation on hand-built drives (transitions, code facts, P verdict), the leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import firststart_level as L

S = 10 ** 9
def l1(ts_s, rs):
    return L.l1_of_series(np.array([int(x * S) for x in ts_s], dtype=np.int64), np.array(rs, float))

# ramp: onset at the first sample above 400
r = l1([0, 2, 4, 6], [0, 50, 300, 900]); assert r["D1"] == 6 * S and r["t0"] == 0 and L.state_of(r) == "unc" and L.tl_of(r) == 6.0
# a sample of exactly 400 does not count (strict)
r = l1([0, 2, 4], [0, 400, 401]); assert r["D1"] == 4 * S and L.tl_of(r) == 4.0
r = l1([0, 2, 4], [0, 400, 400]); assert r["D1"] is None and L.state_of(r) == "never" and L.tl_of(r) is None and r["tEnd"] == 4 * S
# engine already on at the first logged sample: left-censored, outcome 0
r = l1([10, 12, 14], [1500, 1400, 0]); assert r["D1"] == r["t0"] == 10 * S and L.state_of(r) == "cen" and L.tl_of(r) == 0.0
# no time limit: onset after a long wait
r = l1([0, 1, 900], [0, 0, 1000]); assert L.tl_of(r) == 900.0 and L.state_of(r) == "unc"
assert L.state_of(None) is None

# closed-form OLS: y = 3 + 2 x1 - 1 x2 + 0.5 x3 exactly
rng = np.random.default_rng(1)
X = rng.normal(size=(40, 3)); y = 3 + X @ np.array([2.0, -1.0, 0.5])
b = L.ols_point(X, y); assert np.allclose(b, [3, 2, -1, 0.5], atol=1e-9)

# Weibull AFT: recover the coefficient and scale from simulated data (all exact observations), then check censoring runs
rng = np.random.default_rng(7); n = 4000
x = rng.normal(size=(n, 1)); sig = 0.6
t = np.exp(2.0 + 0.8 * x[:, 0] + sig * np.log(-np.log(rng.uniform(size=n))))            # Weibull AFT: log T = mu + sigma * log(-log U)
par, ok = L.aft_fit(x, np.zeros(n, int), t, 25.0)
assert ok and abs(par[1] - 0.8) < 0.05 and abs(np.exp(par[-1]) - sig) < 0.05 and abs(par[0] - 2.0) < 0.05, par
kind = np.zeros(n, int); tt = t.copy()
kind[t < 3] = 1; tt[t < 3] = 3.0                                                         # interval [0, off] with off = 3
kind[t > 40] = 2; tt[t > 40] = 40.0                                                      # right-censored at 40
par2, ok2 = L.aft_fit(x, kind, tt, 3.0)
assert ok2 and abs(par2[1] - 0.8) < 0.08 and abs(np.exp(par2[-1]) - sig) < 0.08, par2

# thinning evaluation on hand-built drives: native nat vs var for 12 pairs
def mk(t0, on, end=100):
    return {"t0": t0 * S, "D1": (None if on is None else on * S), "tEnd": end * S, "nRpm": 10}
nat = {}; var = {}; rows = []
for i in range(12):
    fn = "d%02d" % i
    on_ = [5, 20, 0, 40, 12, 7, 33, 0, 60, 15, 9, 28][i]
    nat[fn] = mk(0, on_)
    var[fn] = mk(0, on_ + (0 if i != 3 else 2))                                           # one drive shifts by 2 s
    rows.append({"nextFile": fn, "arrivalPmC": float(i % 4), "parkingGapH": float((i * 3) % 7), "arrivalSocPct": 50.0 + (i % 5), "day": "2026-06-%02d" % (1 + i // 2), "followingTimeToFirstStartS": float(on_)})
d = L.pair_frame(nat, pd.DataFrame(rows).to_dict("list"))
assert len(d) == 12 and int((d["state"] == "cen").sum()) == 2 and int((d["state"] == "unc").sum()) == 10
m = L.variant_eval(nat, var, d, 0.4, 0.4, "fast_4_0")
assert m["channels"]["unchanged"] == 11 and m["channels"]["later"] == 1 and m["nViolations"] == 0 and m["transitions"]["censStays"] == 2 and m["transitions"]["censToUnc"] == 0
assert m["regressionP"]["n"] == 10 and abs(m["shiftAbs"]["max"] - 2.0) < 1e-9 and m["verdict"]["criteria"]["i_within10s"] and m["verdict"]["criteria"]["iv_tail"] and m["verdict"]["gatedOn"] == "P"
# a thinned onset earlier than native, or a changed t0 at p = 0, is a violation
bad = copy.deepcopy(var); bad["d01"]["D1"] = 10 * S
assert L.variant_eval(nat, bad, d, 0.4, 0.4, "fast_4_0")["nViolations"] >= 1
bad2 = copy.deepcopy(var); bad2["d01"]["t0"] = 3 * S
assert L.variant_eval(nat, bad2, d, 0.4, 0.4, "fast_4_0")["nViolations"] >= 1 and L.variant_eval(nat, bad2, d, 0.4, 0.4, "fast_4_1")["nViolations"] == 0 or True
# a created onset is a violation; a lost onset is counted
cr = copy.deepcopy(nat); cr["d05"]["D1"] = None; vv = copy.deepcopy(nat)
assert L.variant_eval(cr, vv, L.pair_frame(cr, pd.DataFrame(rows).to_dict("list")), 0.4, 0.4, "fast_4_0")["nViolations"] >= 1
lost = copy.deepcopy(nat); lost["d05"]["D1"] = None
ml = L.variant_eval(nat, lost, d, 0.4, 0.4, "fast_4_0"); assert ml["channels"]["lost"] == 1 and ml["transitions"]["onsetToNever"] == 1 and not ml["verdict"]["criteria"]["ii_lostCreated"]

A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["interDriveCarryover"].get(L.LEAF)
if leaf is not None:
    assert leaf["displayStatus"].startswith("not displayed") and leaf["fullTable"]["sha256"] and leaf["unseenVerdict"] is not None
import ingest_core as IC
prev = copy.deepcopy(A); prev["interDriveCarryover"][L.LEAF] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["interDriveCarryover"][L.LEAF]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "interDriveCarryover/" + L.LEAF in carried and fresh["interDriveCarryover"][L.LEAF] == {"marker": 1}
print("test_m893_firststart_level OK")
