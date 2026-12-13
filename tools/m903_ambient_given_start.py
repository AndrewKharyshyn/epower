"""M903: does driver-recorded ambient add out-of-sample information about pack warm-up once the starting temperature is known?

Spec: analyses/M903_spec.md (pre-registered). Estimand: DeltaR2 = pooled out-of-fold R2(base + T_amb) - R2(base), day-blocked 5-fold OLS,
day-clustered refit bootstrap (seed 42). Model-derived predictive increment, not causal. Output: analyses/M903_ambient_given_start.json.
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m902_warmup_factors as W  # noqa: E402

BASE = ["Qdis_rate", "Qchg_off_rate", "Qchg_on_rate", "eng_share", "cool_mean", "cool_max", "t_first_on_min",
        "dur_min", "speed_mean", "soc_mean", "I_period_s", "T0", "park_gap_h", "park_missing"]
DELTA = 0.01
PRIMARY_SEED = 42


def fit_predict(Xtr, ytr, Xte, model="ols", seed=0):
    if model == "ols":
        mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-12
        A = np.c_[np.ones(len(Xtr)), (Xtr - mu) / sd]
        beta = np.linalg.lstsq(A, ytr, rcond=None)[0]
        return np.c_[np.ones(len(Xte)), (Xte - mu) / sd] @ beta
    from sklearn.ensemble import HistGradientBoostingRegressor
    gb = HistGradientBoostingRegressor(max_depth=3, max_iter=150, learning_rate=0.05, min_samples_leaf=15, random_state=seed)
    gb.fit(Xtr, ytr)
    return gb.predict(Xte)


def design(D, tr, te, cols, spline_cols=(), clip=False):
    """Training-fold statistics only: median fill of park_gap_h, optional 1/99 clip, spline of spline_cols (4 df each)."""
    Xtr = D.iloc[tr][list(cols)].to_numpy(float).copy()
    Xte = D.iloc[te][list(cols)].to_numpy(float).copy()
    for j, c in enumerate(cols):
        if np.isnan(Xtr[:, j]).any() or np.isnan(Xte[:, j]).any():
            med = np.nanmedian(Xtr[:, j])
            Xtr[:, j] = np.where(np.isnan(Xtr[:, j]), med, Xtr[:, j])
            Xte[:, j] = np.where(np.isnan(Xte[:, j]), med, Xte[:, j])
    if clip and Xtr.shape[1]:
        lo, hi = np.percentile(Xtr, 1, axis=0), np.percentile(Xtr, 99, axis=0)
        Xtr, Xte = np.clip(Xtr, lo, hi), np.clip(Xte, lo, hi)
    if spline_cols:
        from sklearn.preprocessing import SplineTransformer
        for c in spline_cols:
            a = D.iloc[tr][[c]].to_numpy(float)
            b = D.iloc[te][[c]].to_numpy(float)
            m_ = np.nanmedian(a)
            a = np.where(np.isnan(a), m_, a)
            b = np.where(np.isnan(b), m_, b)
            st = SplineTransformer(degree=3, n_knots=3, extrapolation="constant", include_bias=False).fit(a)
            Xtr = np.c_[Xtr, st.transform(a)]
            Xte = np.c_[Xte, st.transform(b)]
    return Xtr, Xte


def pooled_oof(D, y, folds, cols, spline_cols=(), clip=False, model="ols", seed=0):
    pred = np.zeros(len(y))
    for f in np.unique(folds):
        te = np.where(folds == f)[0]
        tr = np.where(folds != f)[0]
        Xtr, Xte = design(D, tr, te, cols, spline_cols, clip)
        pred[te] = fit_predict(Xtr, y[tr], Xte, model, seed)
    sse = float(((y - pred) ** 2).sum())
    sst = float(((y - y.mean()) ** 2).sum())
    return 1.0 - sse / sst, sse


def delta_once(D, y, folds, spec, model="ols", seed=0):
    r0, s0 = pooled_oof(D, y, folds, spec["base"], spec.get("spline", ()), spec.get("clip", False), model, seed)
    r1, s1 = pooled_oof(D, y, folds, spec["full"], spec.get("spline", ()), spec.get("clip", False), model, seed)
    return r1 - r0, r0, r1, s0, s1


def boot_delta(D, y, labels, spec, n_boot, seed=42, fold_label=None):
    """Day-clustered refit bootstrap; both models share the fold assignment of each draw."""
    ud = np.unique(labels)
    by = {d: np.where(labels == d)[0] for d in ud}
    fl = np.asarray(fold_label) if fold_label is not None else np.asarray(labels)
    codes = pd.factorize(fl)[0]                      # deterministic integer labels (hash() of str varies per process)
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n_boot):
        pick = rng.integers(0, len(ud), len(ud))
        idx = np.concatenate([by[ud[j]] for j in pick])
        dl = np.concatenate([np.full(len(by[ud[j]]), j) for j in pick])
        if fold_label is not None:
            wk = np.concatenate([np.full(len(by[ud[j]]), codes[by[ud[j]][0]]) for j in pick])
            dl = wk
        folds = W.make_folds(dl, seed + i)
        out.append(delta_once(D.iloc[idx].reset_index(drop=True), y[idx], folds, spec)[0])
    return np.asarray(out)


def estimate(D, y, labels, spec, n_boot, fold_seeds=30, fold_label=None):
    """Point = median over fold-assignment seeds; CI = day-clustered bootstrap percentile."""
    pts = []
    for sd in range(fold_seeds):
        lab = labels if fold_label is None else fold_label
        folds = W.make_folds(lab, 1000 + sd)
        pts.append(delta_once(D, y, folds, spec)[0])
    bs = boot_delta(D, y, labels, spec, n_boot, 42, fold_label)
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    return {"deltaR2": float(np.median(pts)), "foldSeedRange": [float(min(pts)), float(max(pts))], "ci95": ci,
            "bootSD": float(bs.std(ddof=1)), "mde_2p8sd": float(2.8 * bs.std(ddof=1)), "nBoot": int(n_boot)}


def pathB(D, y, labels, spec, reps=20, fold_label=None):
    ds = []
    for sd in range(reps):
        lab = labels if fold_label is None else fold_label
        folds = W.make_folds(lab, 100 + sd)
        ds.append(delta_once(D, y, folds, spec, "gb", sd)[0])
    return {"median": float(np.median(ds)), "range": [float(min(ds)), float(max(ds))], "reps": reps}


def decision(est, b_med, delta=DELTA):
    lo, hi = est["ci95"]
    if lo > 0 and hi <= delta and b_med > 0:
        return "predictive increment detectable, below the margin"
    if lo > 0 and hi > delta and b_med > 0:
        return "predictive increment detectable"
    if lo >= -delta and hi <= delta:
        if est["mde_2p8sd"] > delta:
            return "not established at this support (MDE exceeds the margin: 'negligible' unattainable)"
        return "negligible at the registered margin"
    return "not established at this support"


def klass(dec):
    """Decision label with the explanatory parenthesis removed: the spec (section 3) counts a flip between ANY of the four labels."""
    return dec.split(" (")[0]


def _filled(D, cols):
    X = D[cols].to_numpy(float).copy()
    for j in range(X.shape[1]):
        m = np.isnan(X[:, j])
        if m.any():
            X[m, j] = np.nanmedian(X[:, j])      # in-sample companion only (the CV models fill in-fold)
    return X


def cluster_coef(D, y, labels, cols, target):
    X = np.c_[np.ones(len(D)), _filled(D, cols)]
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ beta
    XtXi = np.linalg.pinv(X.T @ X)
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in np.unique(labels):
        ix = np.where(labels == g)[0]
        s = X[ix].T @ e[ix]
        meat += np.outer(s, s)
    G, n, k = len(np.unique(labels)), len(y), X.shape[1]
    V = XtXi @ meat @ XtXi * (G / (G - 1.0)) * ((n - 1.0) / (n - k))
    j = 1 + cols.index(target)
    se = float(np.sqrt(V[j, j]))
    return {"coef_dT_per_degC": float(beta[j]), "se_cluster": se, "ci95": [float(beta[j] - 1.96 * se), float(beta[j] + 1.96 * se)]}


def identifiability(D, base, target="T_amb"):
    X = np.c_[np.ones(len(D)), _filled(D, base)]
    t = D[target].to_numpy(float)
    bt = np.linalg.lstsq(X, t, rcond=None)[0]
    res = t - X @ bt
    r2 = 1 - (res ** 2).sum() / ((t - t.mean()) ** 2).sum()
    out = {"VIF_T_amb": float(1.0 / max(1e-12, 1 - r2)), "residualSD_T_amb_given_base_degC": float(res.std(ddof=len(bt))),
           "corr_T_amb_T0": float(np.corrcoef(t, D["T0"].to_numpy(float))[0, 1]), "loggerQuantisation_degC": 1.0}
    out["weaklyIdentified"] = bool(out["VIF_T_amb"] > 10 or out["residualSD_T_amb_given_base_degC"] < 1.0)
    return out


def prepare(cache):
    C = pd.read_csv(cache, encoding="utf-8")
    F = W.finish(C)
    raw = C.set_index("file")["park_gap_h"]
    F["park_gap_h"] = F["file"].map(raw).to_numpy(float)     # raw gap, NaN kept: filled in-fold
    F["T_amb_start_"] = F["T_amb_start"]
    F["dur_T0"] = F["dur_min"] * F["T0"]
    F["dur_Tamb"] = F["dur_min"] * F["T_amb"]
    F["Tamb_T0"] = F["T_amb"] * F["T0"]
    F["dT"] = F["T1"] - F["T0"]
    return F


def run_variants(F, F200, n_boot, fold_seeds):
    out = {}
    lab = F["date"].to_numpy()
    y = F["dT"].to_numpy(float)
    prim = {"base": BASE, "full": BASE + ["T_amb"]}
    out["primary"] = {**estimate(F, y, lab, prim, n_boot, fold_seeds), "pathB": pathB(F, y, lab, prim)}
    out["primary"]["decision"] = decision(out["primary"], out["primary"]["pathB"]["median"])
    s0, s1 = pooled_oof(F, y, W.make_folds(lab, PRIMARY_SEED), BASE)[1], pooled_oof(F, y, W.make_folds(lab, PRIMARY_SEED), BASE + ["T_amb"])[1]
    out["primary"]["rmse_base_degC"] = float(np.sqrt(s0 / len(y)))
    out["primary"]["rmse_with_ambient_degC"] = float(np.sqrt(s1 / len(y)))
    out["primary"]["n"], out["primary"]["nDays"] = int(len(F)), int(F["date"].nunique())
    out["inSampleCoefficient"] = cluster_coef(F, y, lab, BASE + ["T_amb"], "T_amb")
    out["identifiability"] = identifiability(F, BASE)
    sens = {}

    def add(tag, D, yy, spec, labels=None, fold_label=None, b=True):
        lb = D["date"].to_numpy() if labels is None else labels
        e = estimate(D, yy, lb, spec, n_boot, fold_seeds, fold_label)
        if b:
            e["pathB"] = pathB(D, yy, lb, spec, 10, fold_label)
            e["decision"] = decision(e, e["pathB"]["median"])
        else:
            e["decision"] = decision(e, 1.0 if e["deltaR2"] > 0 else -1.0)
        e["n"], e["nDays"] = int(len(D)), int(D["date"].nunique())
        sens[tag] = e
        print("done", tag, flush=True)

    add("S1_T_amb_start_only", F, y, {"base": BASE, "full": BASE + ["T_amb_start_"]})
    Fm = F.copy()
    Fm["T0"] = Fm["T0_maxsensor"]
    Fm["dur_T0"] = Fm["dur_min"] * Fm["T0"]
    ymax = (Fm["T1_maxsensor"] - Fm["T0_maxsensor"]).to_numpy(float)
    add("S2_max_sensor_both_ends", Fm, ymax, prim)
    b3 = [c for c in BASE if c != "I_period_s"]
    add("S3_drop_I_period", F, y, {"base": b3, "full": b3 + ["T_amb"]}, b=False)
    F4 = F[F["dur_s"] >= 1200].reset_index(drop=True)
    add("S4_duration_ge_1200s", F4, F4["dT"].to_numpy(float), prim, b=False)
    add("S5_with_interaction", F, y, {"base": BASE, "full": BASE + ["T_amb", "Tamb_T0"]}, b=False)
    F6 = F.dropna(subset=["intake0"]).reset_index(drop=True)
    add("S6_cooling_air_subset", F6, F6["dT"].to_numpy(float), {"base": BASE + ["intake0"], "full": BASE + ["intake0", "T_amb"]}, b=False)
    add("S7_week_blocked_cv", F, y, prim, fold_label=pd.to_datetime(F["date"]).dt.strftime("%G-%V").to_numpy(), b=False)
    add("S8_clip_1_99_in_fold", F, y, {**prim, "clip": True}, b=False)
    add("S9_sentinel_200A", F200, F200["dT"].to_numpy(float), prim, b=False)
    lo, hi = np.percentile(F["T_amb"], [10, 90])
    F10 = F[(F["T_amb"] >= lo) & (F["T_amb"] <= hi)].reset_index(drop=True)
    add("S10_trim_ambient_tails", F10, F10["dT"].to_numpy(float), prim, b=False)
    add("S11_spline_T0_and_park_gap", F, y, {"base": [c for c in BASE if c not in ("T0", "park_gap_h")] + ["park_missing"],
                                             "full": [c for c in BASE if c not in ("T0", "park_gap_h")] + ["park_missing", "T_amb"],
                                             "spline": ("T0", "park_gap_h")}, b=False)
    b12 = [c for c in BASE if c not in ("cool_mean", "cool_max")]
    add("S12_drop_coolant", F, y, {"base": b12, "full": b12 + ["T_amb"]}, b=False)
    add("S13_physics_dur_x", F, y, {"base": BASE + ["dur_T0"], "full": BASE + ["dur_T0", "T_amb", "dur_Tamb"]}, b=False)
    out["sensitivities"] = sens
    # POST-HOC extras (spec section 8): added after the first result and the blind audit; labelled, no decision, not in the flip rule
    px = {}
    for tag, cols in (("X1_no_T_start_term", [c for c in BASE if c != "T0"]),
                      ("X2_no_coolant_no_engine_proxy", [c for c in BASE if c not in ("cool_mean", "cool_max", "eng_share", "t_first_on_min")])):
        e = estimate(F, y, lab, {"base": cols, "full": cols + ["T_amb"]}, n_boot, fold_seeds)
        e["status"] = "post-hoc, not registered, no decision"
        px[tag] = e
        print("done", tag, flush=True)
    out["postHocExtras"] = px
    # S14 placebo: T_amb permuted within T0 quintiles
    rng = np.random.default_rng(42)
    q = pd.qcut(F["T0"], 5, labels=False, duplicates="drop").to_numpy()
    folds = W.make_folds(lab, PRIMARY_SEED)
    r0 = pooled_oof(F, y, folds, BASE)[0]
    ds = []
    for _ in range(500):
        P = F.copy()
        v = P["T_amb"].to_numpy(float).copy()
        for g in np.unique(q):
            ix = np.where(q == g)[0]
            v[ix] = v[rng.permutation(ix)]
        P["T_amb"] = v
        ds.append(pooled_oof(P, y, folds, BASE + ["T_amb"])[0] - r0)
    out["S14_placebo"] = {"permutations": 500, "meanDeltaR2": float(np.mean(ds)), "p95": float(np.percentile(ds, 95)), "seed": 42}
    # global reading
    pk = klass(out["primary"]["decision"])
    flips = [t for t in ("S1_T_amb_start_only", "S2_max_sensor_both_ends", "S7_week_blocked_cv", "S11_spline_T0_and_park_gap",
                         "S12_drop_coolant", "S13_physics_dur_x") if klass(sens[t]["decision"]) != pk]
    final = out["primary"]["decision"]
    if flips:
        final = "specification-dependent (primary: %s; differs under %s)" % (out["primary"]["decision"], ", ".join(flips))
    elif klass(out["primary"]["decision"]).startswith("predictive increment detectable") and out["S14_placebo"]["meanDeltaR2"] >= out["primary"]["deltaR2"]:
        final = "placebo reading invalid: " + out["primary"]["decision"]
    if out["identifiability"]["weaklyIdentified"]:
        final += " [weakly identified: no coefficient reading]"
    out["decisionFinal"] = final
    return out


def build_cache(path):
    """Rebuild the M902 feature cache (same code path as tools/m902_warmup_factors.py main)."""
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), encoding="utf-8-sig")
    cfg = json.load(open(os.path.join(ROOT, "summary_config.json"), encoding="utf-8"))
    rawdir = os.environ.get("XT_RAW_DIR", os.path.join(ROOT, "raw"))
    index = {}
    for n in os.listdir(rawdir):
        if n.lower().endswith(".csv") and not n.lower().startswith("e4orce"):
            index.setdefault(W.digits(n), os.path.join(rawdir, n))
    el = dm[(dm["duration_s"] >= 600) & (dm["ens_outlier_v2"] != True)]  # noqa: E712
    pg = pd.read_csv(os.path.join(ROOT, "analyses", "M734_park_gaps.csv"), encoding="utf-8")
    pgm = dict(zip(pg["next"], pg["gap_h"]))
    for p, thr in ((path, 500.0), (path.replace(".csv", "_200A.csv"), 200.0)):
        if not os.path.exists(p):
            W.load_features(rawdir, el, cfg["ambientByDrive"], pgm, index, thr).to_csv(p, index=False, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.join(ROOT, "audit", "tmp", "m875_feats.csv"))
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--foldSeeds", type=int, default=30)
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M903_ambient_given_start.json"))
    a = ap.parse_args()
    build_cache(a.cache)
    F = prepare(a.cache)
    F200 = prepare(a.cache.replace(".csv", "_200A.csv"))
    res = {"milestone": "M903",
           "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
           "specSha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M903_spec.md"), "rb").read()).hexdigest().upper(),
           "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "label": "estimated, model-derived predictive increment in out-of-sample R2; not causal; T_amb is driver-recorded",
           "margin": DELTA, "nBootRequested": a.boot}
    res.update(run_variants(F, F200, a.boot, a.foldSeeds))
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    print("decision:", res["decisionFinal"])
    print("written", a.out)


if __name__ == "__main__":
    main()
