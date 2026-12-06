"""M734 known-answer tests (analyses/M734_spec.md Rev 2): planted offset, movement and drift rules, F3 closed form vs numerical integration,
F0 = F2 on identical forcing, split-conformal index, audit list, absent store skipped, frozen-file write refused."""
import json, os, subprocess, sys, tempfile
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mynissan_thermal as th

# optional stage: no store -> skipped with exit 0
tmp = tempfile.mkdtemp()
assert th.main(["--store", os.path.join(tmp, "nostore"), "--out-dir", tmp]) == 0

# trapezoid: a linear ramp 10 -> 20 over 100 s sampled every 20 s has mean 15; a hole above 35 s is not bridged
ramp = [(t, 10 + 0.1 * t) for t in range(0, 101, 20)]
m, cov, span, n = th.trap(ramp)
assert abs(m - 15.0) < 1e-9 and cov == 100 and n == 6
m2, cov2, _, _ = th.trap([(0, 10.0), (20, 10.0), (100, 10.0), (120, 10.0)])
assert cov2 == 40 and abs(m2 - 10.0) < 1e-9

# movement start: needs 3 consecutive samples above the threshold with gaps <= 35 s
sp = [(0, 0.0), (30, 3.0), (60, 4.0), (90, 0.0), (120, 8.0), (150, 9.0), (180, 10.0)]
assert th.movement_start(sp, 0.0) == 120          # the first run (30, 60) has only two samples
assert th.movement_start([(0, 6.0), (30, 7.0), (60, 8.0)], 5.0) == 0 and th.movement_start([(0, 6.0), (30, 7.0), (60, 4.0)], 5.0) is None
assert th.movement_start([(0, 6.0), (100, 7.0), (130, 8.0)], 0.0) is None

# planted +1 C offset: an early warm bias of +4 C decaying over 150 s is removed by the 180 s cutoff, the remainder is the planted +1 C
amb = [(t, 12.0 + 1.0 + (4.0 * np.exp(-t / 60.0) if t < 150 else 0.0)) for t in range(0, 900, 30)]
s = th.screened_mean(amb, 0.0, 900.0, 180.0)
assert abs(s["mean"] - 13.0) < 1e-9 and not s["drift"] and s["n"] >= 5
assert th.screened_mean(amb, 0.0, 200.0, 180.0) is None                       # fewer than 5 samples after the cutoff
assert th.screened_mean(amb, None, 900.0, 180.0) is None                      # no sustained movement
drifting = [(t, 10.0 + (3.0 if t > 840 else 0.0)) for t in range(0, 900, 30)]
assert th.screened_mean(drifting, 0.0, 900.0, 180.0)["drift"] is True         # last minute spans 3 C > 1 C and > one quantum
assert th.screened_mean([(t, 10.0 + (1.0 if t > 840 else 0.0)) for t in range(0, 900, 30)], 0.0, 900.0, 180.0)["drift"] is False   # exactly one quantum: not flagged

# F3 closed form against numerical integration of dT/dt = -k (T - A(t))
T0, A0, A1, g, tau = 30.0, 10.0, 16.0, 5.0, 3.0
b, k, T, dt = (A1 - A0) / g, 1.0 / tau, T0, 1e-5
for i in range(int(g / dt)):
    t = i * dt
    T += dt * (-k * (T - (A0 + b * t)))
assert abs(th.f3_pred(T0, A0, A1, g, tau) - T) < 1e-3
# F0 = F2 on identical forcing (constant ambient, A0 = A1): the linear model collapses to the constant-forcing model
assert abs(th.f3_pred(T0, 12.0, 12.0 + 1e-9, g, tau) - th.f_const_pred(T0, 12.0, g, tau)) < 1e-6
# planted cooling: tau recovered by the L1 fit
rng = np.random.default_rng(3)
g_ = rng.uniform(0.5, 12, 200); A_ = rng.uniform(5, 20, 200); T0_ = A_ + rng.uniform(5, 15, 200)
y = th.f_const_pred(T0_, A_, g_, 7.0)
assert abs(th.fit_tau(lambda tt: th.f_const_pred(T0_[:, None], A_[:, None], g_[:, None], tt[None, :]), y) - 7.0) < 0.05

# split-conformal: index ceil((n+1)(1-a)) of the sorted absolute residuals
r = np.arange(1, 20) / 10.0                        # n = 19
assert abs(th.conformal_q(r, 0.1) - 1.8) < 1e-9    # ceil(20 * 0.9) = 18 -> the 18th value
assert th.conformal_q(r[:5], 0.1) == float("inf")  # ceil(6 * 0.9) = 6 > n = 5: no finite quantile

# closed audit list: a case with an ambient rise, a late first probe, a probe spread or gap activity is explained; the rest is unexplained
a = th.audit_case({"dA": 0.0, "first_probe_lag_s": 5.0, "spread": 0.5, "gap_speed_max": 0.0})
assert a["unexplained"] is True
assert th.audit_case({"dA": 2.5, "first_probe_lag_s": 5.0, "spread": 0.5, "gap_speed_max": 0.0})["unexplained"] is False
assert th.audit_case({"dA": 0.0, "first_probe_lag_s": 5.0, "spread": 3.0, "gap_speed_max": 0.0})["A3_probe_spread_gt_2C"] is True
assert th.audit_case({"dA": 0.0, "first_probe_lag_s": 5.0, "spread": 0.5, "gap_speed_max": 12.0})["unexplained"] is False
assert th.audit_case({"dA": None, "first_probe_lag_s": 5.0, "spread": 0.5, "gap_speed_max": 0.0})["unexplained"] is False

# the tool never writes a frozen winter file: the guard hook blocks an Edit on it
guard = os.path.join(ROOT, "tools", "guard_paths.py")
payload = json.dumps({"tool_input": {"file_path": "analyses/M717_winter_predictions.json"}})
rc = subprocess.run([sys.executable, guard], input=payload, text=True, capture_output=True).returncode
assert rc == 2
# ---- M842 (analyses/M842_spec.md Rev 2): strata edges, support ladder, leaf comparison, E1 not a stop, planted sub-zero offset in one stratum
assert [th.stratum_of(x) for x in (-5.0, -0.001, 0.0, 4.999, 5.0, 14.999, 15.0, 30.0)] == ["below 0 C", "below 0 C", "0 to 5 C", "0 to 5 C", "5 to 15 C", "5 to 15 C", "15 C or warmer", "15 C or warmer"]
assert th.stratum_of(None) is None and th.stratum_of(float("nan")) is None
assert th.support_status(9, 9, 9.0) == "not estimable" and th.support_status(10, 4, 9.0) == "not estimable"
assert th.support_status(10, 5, 9.99) == "exploratory" and th.support_status(10, 5, 10.0) == "supported" and th.support_status(10, 5, None) == "exploratory"
mt = th.missing_to_support(4, 2, 1.5)
assert mt == {"units": 6, "days": 3, "essDays": 8.5}
cs = th.cell_support(["2026-01-%02d" % (i % 12 + 1) for i in range(36)])
assert cs["status"] == "supported" and cs["nDays"] == 12 and cs["n"] == 36
cs2 = th.cell_support(["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"] * 3)
assert cs2["status"] == "not estimable" and cs2["missingToSupported"]["days"] == 1        # 4 days < 5
# heavily clustered days: >= 10 drives on >= 5 days but one day dominates -> exploratory
cs3 = th.cell_support(["2026-02-01"] * 40 + ["2026-02-02", "2026-02-03", "2026-02-04", "2026-02-05", "2026-02-06"])
assert cs3["status"] == "exploratory" and cs3["essDays"] < 10
# leaf comparison: tolerance, skipped keys, additions allowed only with extra_ok, loose F4 subtree
A = {"a": 1.0, "b": [1, 2, {"c": 0.5}], "gates": {"x": 1}, "models": {"F4_cloud_diurnal": {"mae": 0.5}}}
B = {"a": 1.0 + 1e-12, "b": [1, 2, {"c": 0.5}], "gates": {"x": 2}, "new": 1, "models": {"F4_cloud_diurnal": {"mae": 0.5 + 5e-7}}}
assert th.compare_leaves(A, B, skip=("gates",), extra_ok=True) == []
assert th.compare_leaves(A, B, skip=("gates",), extra_ok=False) == ["/new (missing)"]
B["b"][2]["c"] = 0.5001
assert th.compare_leaves(A, B, skip=("gates",), extra_ok=True) == ["/b[2]/c"]
# stratum_report on a planted set: sub-zero gaps (6 gaps on 3 days) are not estimable, the 0-5 band has 30 gaps on 8 days
import pandas as pd
rng = np.random.default_rng(1)
n = 70
Ac = np.concatenate([np.full(6, -2.0), np.full(30, 2.0), np.full(34, 20.0)])
dates = np.array(["2026-03-%02d" % (1 + i % 3) for i in range(6)] + ["2026-03-%02d" % (1 + i % 8) for i in range(30)] + ["2026-04-%02d" % (1 + i % 12) for i in range(34)])
G = pd.DataFrame({"date": dates, "Ac": Ac, "Am": Ac, "A0c": Ac, "A1c": Ac})
T0 = Ac + 8.0; T1v = Ac + 3.0; g = np.full(n, 4.0)
names = ["F0_manual_const", "F2_cloud_const", "persistence", "full_relaxation"]
err = {k: np.abs(rng.normal(0.5, 0.1, n)) for k in names}
sgn = {k: rng.normal(0, 0.2, n) for k in names}
hit = {k: (rng.random(n) < 0.85).astype(float) for k in names}
# planted: F2 better than F0 only in the warm stratum
err["F2_cloud_const"][70 - 34:] -= 0.3
rep = th.stratum_report(G, "Ac", err, sgn, hit, hit, np.ones(n, bool), np.zeros(n, int), 200, T0, T1v, g)
assert rep["strata"]["below 0 C"]["status"] == "not estimable" and "models" not in rep["strata"]["below 0 C"]
assert rep["strata"]["below 0 C"]["gapsWithEndpointBelow0"] == 6 and rep["strata"]["15 C or warmer"]["status"] in ("supported", "exploratory")
assert rep["strata"]["15 C or warmer"]["F2_minus_F0"]["mean_abs_error_difference"] < -0.2
assert rep["allSupported"] is False and rep["strata"]["5 to 15 C"]["n"] == 0 and rep["strata"]["5 to 15 C"]["status"] == "not estimable"
# E1 is information, not a stop: the source no longer contains a stop on the exposure log
src = open(os.path.join(ROOT, "tools", "mynissan_thermal.py"), encoding="utf-8").read()
assert "E1_stop_check" not in src.split("def main")[1].split("res[\"E1_info\"]")[0] and '"stop": False' in src
assert not hasattr(th, "PINNED_MD5") and th.REGISTERED_717_MD5 == "d514d6009d6d9a0a168ad4fb09b9bb98"       # Rev 3: live master, no fixed pin

# ---- arming path (Rev 3): a corpus that gains sub-zero drives moves the sub-zero stratum not estimable -> exploratory -> supported by itself; the escalation block follows
def planted(n_sub, days_sub, n_warm=60, days_warm=20):
    Ac = np.concatenate([np.full(n_sub, -3.0), np.full(n_warm, 20.0)])
    dates = np.array(["2026-12-%02d" % (1 + i % days_sub) for i in range(n_sub)] + ["2026-06-%02d" % (1 + i % days_warm) for i in range(n_warm)])
    G = pd.DataFrame({"date": dates, "Ac": Ac, "Am": Ac, "A0c": Ac, "A1c": Ac}); n_ = len(G)
    r_ = np.random.default_rng(5)
    e = {k: np.abs(r_.normal(0.5, 0.1, n_)) for k in names}; e["F2_cloud_const"] = e["F2_cloud_const"] - 0.2
    sg = {k: r_.normal(0, 0.2, n_) for k in names}; h = {k: (r_.random(n_) < 0.85).astype(float) for k in names}
    return th.stratum_report(G, "Ac", e, sg, h, h, np.ones(n_, bool), np.zeros(n_, int), 100, Ac + 8, Ac + 3, np.full(n_, 4.0))
r0 = planted(6, 3)          # data as of now: few sub-zero gaps on few days
r1 = planted(30, 5)         # first winter data: enough units and days, few effective days
r2 = planted(60, 20)        # enough winter data
assert [r["strata"]["below 0 C"]["status"] for r in (r0, r1, r2)] == ["not estimable", "exploratory", "supported"]
assert "F2_minus_F0" not in r0["strata"]["below 0 C"] and "F2_minus_F0" in r1["strata"]["below 0 C"] and r1["strata"]["below 0 C"]["reading"].startswith("exploratory")
assert r0["strata"]["below 0 C"]["missingToSupported"]["units"] == 4 and r0["strata"]["below 0 C"]["missingToSupported"]["days"] == 2
# the rules did not move: identical input in the warm stratum gives identical status in all three states
assert r0["strata"]["15 C or warmer"]["status"] == r1["strata"]["15 C or warmer"]["status"] == r2["strata"]["15 C or warmer"]["status"]
def res_of(rep_):
    fr = {"T3": {"fullRangeClaim": bool(rep_["allSupported"] and not rep_["anySignDisagreement"])}, "T1": {"fullRangeClaim": False}}
    return {"fullRangeClaim": fr, "T3_parked_forcing": {"strata_Ac_primary": rep_, "contrasts": {"F2_cloud_const_minus_F0": {"mean_abs_error_difference": -0.06, "verdict": "difference supported"}}}, "T2_Q1_Q2": {}}
reg = {"T3_parked_forcing": {"contrasts": {"F2_cloud_const_minus_F0": {"ci95_day_bootstrap": [-0.109, -0.019], "verdict": "difference supported"}}}}
assert th.escalation(res_of(r0), reg)["triggers"] == [] and th.escalation(res_of(r0), reg)["escalate_to_Director"] is False              # sub-zero hours do not stop or escalate while not estimable
assert th.escalation(res_of(r1), reg)["escalate_to_Director"] is True and any("sub-zero" in t for t in th.escalation(res_of(r1), reg)["triggers"])
r2["strata"]["5 to 15 C"] = dict(r2["strata"]["15 C or warmer"]); r2["strata"]["0 to 5 C"] = dict(r2["strata"]["15 C or warmer"]); r2["allSupported"] = all(c["status"] == "supported" for c in r2["strata"].values())
assert th.escalation(res_of(r2), reg)["escalate_to_Director"] is True
acc = {"statuses": {"T1": {}, "T3": {nm: c["status"] for nm, c in r0["strata"].items()}}, "pooledF2F0": {"ci95": [-0.109, -0.019]}, "T2escalateFlag": False}
assert th.escalation(res_of(r0), reg, acc)["triggers"] == [] and th.escalation(res_of(r0), reg, acc)["keyedTo"] == "accepted state"
assert any("changed status not estimable -> exploratory" in t for t in th.escalation(res_of(r1), reg, acc)["triggers"])
r1b = planted(30, 5); acc1 = {"statuses": {"T1": {}, "T3": {nm: c["status"] for nm, c in r1b["strata"].items()}}, "pooledF2F0": {"ci95": [-0.109, -0.019]}, "T2escalateFlag": False}
assert th.escalation(res_of(r1b), reg, acc1)["triggers"] == []        # once the exploratory state is accepted it does not escalate again at every run
out_of = res_of(r0); out_of["T3_parked_forcing"]["contrasts"]["F2_cloud_const_minus_F0"]["mean_abs_error_difference"] = 0.5
assert any("outside the registered 717 interval" in t for t in th.escalation(out_of, reg)["triggers"])
# stage skip rules: no store -> skipped (exit 0) in stage mode too
assert th.main(["--stage", "--store", os.path.join(tmp, "nostore"), "--out-dir", tmp]) == 0

print("test_mynissan_thermal: OK")
