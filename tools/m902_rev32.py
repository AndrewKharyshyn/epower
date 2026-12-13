"""M902 Rev 3.2 add-on (spec sec.13): unique (drop-one) R2, partition variants, T_start definition sensitivity.

Reuses the Rev 3.1 estimator pieces (day-blocked 5-fold OLS, Shapley, day-clustered refit bootstrap).
Output: analyses/M902_rev32.json. All estimates are model-derived shared attributions, not causal.
"""
import argparse
import hashlib
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m902_warmup_factors as W  # noqa: E402

BASE = {
    "G1_discharge": ["Qdis_rate"],
    "G2_charge_engoff": ["Qchg_off_rate"],
    "G3_charge_engon": ["Qchg_on_rate"],
    "G4_ambient": ["T_amb"],
    "G5_engine_proxy": ["eng_share", "cool_mean", "cool_max", "t_first_on_min"],
    "G6_other": ["dur_min", "speed_mean", "soc_mean", "I_period_s"],
    "G8_initial_state": ["T0", "gap0", "park_gap_h", "park_missing"],
}


def partition(kind):
    g = {k: list(v) for k, v in BASE.items()}
    if kind in ("P1", "P2"):
        cur = g.pop("G1_discharge") + g.pop("G2_charge_engoff") + g.pop("G3_charge_engon")
        g = {"current": cur, **g}
    if kind == "P2":
        th = g.pop("G4_ambient") + g.pop("G8_initial_state")
        g = {"thermal_state": th, **g}
    return g


def subsets_r2(D, y, folds, groups):
    names = list(groups)
    k = len(names)
    r2s = {frozenset(): 0.0}
    sse = {}
    for r in range(1, k + 1):
        for S in itertools.combinations(range(k), r):
            cols = [c for i in S for c in groups[names[i]]]
            p = W.oof_predictions(D[cols].to_numpy(float), y, folds, "ols")
            r2s[frozenset(S)] = float(W.r2(y, p))
            sse[frozenset(S)] = float(((y - p) ** 2).sum())
    return names, r2s, sse


def one(D, y, folds, groups):
    names, r2s, sse = subsets_r2(D, y, folds, groups)
    k = len(names)
    phi = W.shapley(r2s, k)
    full = frozenset(range(k))
    return {"R2_full": r2s[full], "phi": dict(zip(names, map(float, phi))),
            "unique": {n: float(r2s[full] - r2s[full - {i}]) for i, n in enumerate(names)},
            "sse_full": sse[full]}


def boot(D, y, days, groups, n_boot, seed=42):
    ud = np.unique(days)
    by = {d: np.where(days == d)[0] for d in ud}
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n_boot):
        pick = rng.integers(0, len(ud), len(ud))
        idx = np.concatenate([by[ud[j]] for j in pick])
        dl = np.concatenate([np.full(len(by[ud[j]]), j) for j in pick])
        out.append(one(D.iloc[idx].reset_index(drop=True), y[idx], W.make_folds(dl, seed + i), groups))
    return out


def block(D, y, days, groups, n_boot):
    pt = one(D, y, W.make_folds(days, 42), groups)
    bs = boot(D, y, days, groups, n_boot) if n_boot > 0 else []
    res = {"R2_full": pt["R2_full"], "R2_full_ci95": W.ci([b["R2_full"] for b in bs]) if bs else None, "groups": {}}
    for g in groups:
        e = {"shapley": pt["phi"][g], "unique": pt["unique"][g]}
        if bs:
            e["shapley_ci95"] = W.ci([b["phi"][g] for b in bs])
            e["unique_ci95"] = W.ci([b["unique"][g] for b in bs])
            e["unique_separately_identified"] = bool(e["unique_ci95"][0] > 0)
        res["groups"][g] = e
    if bs and "current" in groups:
        d = [b["phi"]["current"] - b["phi"].get("G4_ambient", np.nan) for b in bs]
        if "G4_ambient" in groups:
            res["current_minus_ambient"] = {"point": pt["phi"]["current"] - pt["phi"]["G4_ambient"], "ci95": W.ci(d)}
    return res, pt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.join(ROOT, "audit", "tmp", "m902_feats.csv"))
    ap.add_argument("--boot", type=int, default=1500)
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M902_rev32.json"))
    a = ap.parse_args()
    F = W.finish(pd.read_csv(a.cache, encoding="utf-8"))
    days = F["date"].to_numpy()
    out = {"milestone": "M902-Rev3.2",
           "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
           "specSha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M902_spec.md"), "rb").read()).hexdigest().upper(),
           "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "n": int(len(F)), "nDays": int(F["date"].nunique()), "nBoot": a.boot,
           "label": "shared attribution of an estimated relation (model-derived), not causal"}
    resp = {"dT": (F["T1"] - F["T0"]).to_numpy(float), "T_end": F["T1"].to_numpy(float)}
    sse_ = {}
    for rn, y in resp.items():
        out[rn] = {}
        for pk in ("P0", "P1", "P2"):
            groups = BASE if pk == "P0" else partition(pk)
            res, pt = block(F, y, days, groups, a.boot)
            out[rn][pk] = res
            if pk == "P0":
                sse_[rn] = pt["sse_full"]
            print(rn, pk, "done", flush=True)
    out["sameModelCheck"] = {"sse_full_dT": sse_["dT"], "sse_full_T_end": sse_["T_end"],
                             "identical": bool(abs(sse_["dT"] - sse_["T_end"]) < 1e-6 * sse_["T_end"])}
    # R3.2-4 T_start definition sensitivity
    Fm = F.copy()
    Fm["T0"] = Fm["T0_maxsensor"]
    Fm["gap0"] = Fm["T0"] - Fm["T_amb_start"]
    g_noT = {k: list(v) for k, v in BASE.items()}
    g_noT["G8_initial_state"] = ["park_gap_h", "park_missing"]
    sens = {}
    for tag, D_, grp in (("T0_median3_primary", F, BASE), ("T0_max_sensor", Fm, BASE), ("no_start_temperature_term", F, g_noT)):
        y = (D_["T1"] - D_["T0"]).to_numpy(float) if tag != "no_start_temperature_term" else resp["dT"]
        if tag == "T0_max_sensor":
            y = (D_["T1"] - D_["T0"]).to_numpy(float)
        pt = one(D_, y, W.make_folds(days, 42), grp)
        cur = pt["phi"]["G1_discharge"] + pt["phi"]["G2_charge_engoff"] + pt["phi"]["G3_charge_engon"]
        sens[tag] = {"R2_full": pt["R2_full"], "current_share": cur, "ambient_share": pt["phi"]["G4_ambient"],
                     "initial_state_share": pt["phi"]["G8_initial_state"]}
        print("T_start sens", tag, flush=True)
    out["T_start_definition_sensitivity_dT"] = sens
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("written", a.out)


if __name__ == "__main__":
    main()
