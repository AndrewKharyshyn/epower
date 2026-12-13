#!/usr/bin/env python3
"""M902 addendum A (analyses/M902_spec_addendum_A.md): assumed cabin-HVAC proxy group G9 on the PRIMARY-7 sample.
Reads the per-drive feature cache written by tools/m902_warmup_factors.py (scratch); utf-8 everywhere."""
import os, sys, json, argparse, hashlib
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m902_warmup_factors as m  # noqa: E402

G9 = "G9_hvac_assumed"


def hvac_features(F, dm, cold_lt=10.0, warm_ge=20.0):
    d = dm.copy()
    d["_t"] = pd.to_timedelta(d["time_start"].astype(str), errors="coerce")
    first = d.sort_values(["date", "_t"]).groupby("date")["file"].first()
    isfirst = F["file"].map(lambda f: first.get(F.loc[F["file"] == f, "date"].iloc[0]) == f)
    cold = F["T_amb_start"] < cold_lt
    warm = F["T_amb_start"] >= warm_ge
    heat_first = (F["dur_min"] - F["t_first_on_min"]).clip(lower=0)
    out = F.copy()
    out["hvac_heat_min"] = np.where(cold, np.where(isfirst, heat_first, F["dur_min"]), 0.0)
    out["hvac_ac_min"] = np.where(warm, F["dur_min"], 0.0)
    out["_isfirst"] = isfirst.astype(float)
    return out


def prep(cache, dm, cold_lt, warm_ge):
    F = pd.read_csv(cache, encoding="utf-8")
    F["gap0"] = F["T0"] - F["T_amb_start"]
    F["park_missing"] = F["park_gap_h"].isna().astype(float)
    F["park_gap_h"] = F["park_gap_h"].fillna(F["park_gap_h"].median())
    core = [c for g, cs in m.FEATS.items() if g not in ("G7_cooling_air", G9) for c in cs]
    F = F.dropna(subset=core + ["T1", "T0"]).reset_index(drop=True)
    # Rev 3 (P6/P8): primary features unclipped; sentinel samples already removed upstream
    return hvac_features(F, dm, cold_lt, warm_ge)


def run(F, boot, seedsB, extra_sens=False, resp="dT"):
    strip = lambda d: {k: v for k, v in d.items() if k not in m.NONSCALAR}
    y = m.RESP[resp](F); days = F["date"].to_numpy(); folds = m.make_folds(days, 42)
    g7 = [g for g in m.ALL_GROUPS if g != "G7_cooling_air"]
    # 7-group reference R2 (same sample)
    m.use_groups(g7)
    p7 = m.point(F, y, folds, "ols")
    m.use_groups(g7 + [G9])
    p8 = m.point(F, y, folds, "ols")
    res = {"R2_7": p7["R2_full"], "R2_8": p8["R2_full"], "incrementalR2_G9": p8["R2_full"] - p7["R2_full"]}
    if not extra_sens:
        bs = m.refit_boot(F, y, days, boot, 42, "ols")
        res["pathA_8"] = m.summarise(p8, bs)
        ud = np.unique(days); by = {d: np.where(days == d)[0] for d in ud}
        rng = np.random.default_rng(42); inc = []; bundle_move = []
        for i in range(min(boot, 1000)):
            pick = rng.integers(0, len(ud), len(ud))
            idx = np.concatenate([by[ud[j]] for j in pick]); dl = np.concatenate([np.full(len(by[ud[j]]), j) for j in pick])
            fo = m.make_folds(dl, 42 + i); Fb = F.iloc[idx].reset_index(drop=True); yb = y[idx]
            m.use_groups(g7 + [G9]); r8 = m.point(Fb, yb, fo, "ols")["R2_full"]
            m.use_groups(g7); r7 = m.point(Fb, yb, fo, "ols")["R2_full"]
            inc.append(r8 - r7)
        res["incrementalR2_G9_ci95"] = m.ci(inc)
        m.use_groups(g7 + [G9])
        reps = [m.point(F, y, m.make_folds(days, 100 + s), "gb") for s in range(seedsB)]
        keys = [k for k in reps[0] if k not in m.NONSCALAR]
        res["pathB_8"] = {"median": {k: float(np.median([r[k] for r in reps])) for k in keys},
                          "range": {k: [float(np.min([r[k] for r in reps])), float(np.max([r[k] for r in reps]))] for k in keys},
                          "phiMedian": {g: float(np.median([r["phi"][i] for r in reps])) for i, g in enumerate(m.GROUPS)}}
    res["phi_8"] = dict(zip(m.GROUPS, p8["phi"]))
    res["point_8"] = strip(p8)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.join(ROOT, "audit", "tmp", "m902_feats.csv"))
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M902_hvac_proxy.json"))
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--seedsB", type=int, default=20)
    a = ap.parse_args()
    m.FEATS[G9] = ["hvac_heat_min", "hvac_ac_min"]
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), encoding="utf-8-sig")
    md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
    spec = os.path.join(ROOT, "analyses", "M902_spec_addendum_A.md")
    F = prep(a.cache, dm, 10.0, 20.0)
    res = {"milestone": "M902-addendum-A", "masterMd5": md5, "scriptSha256": m.sha256(__file__), "addendumSha256": m.sha256(spec),
           "n": int(len(F)), "nDays": int(F["date"].nunique()), "nFirstDrive": int(F["_isfirst"].sum()),
           "nColdAssumed": int((F["T_amb_start"] < 10).sum()), "nWarmAssumed": int((F["T_amb_start"] >= 20).sum()),
           "label": "G9 = assumed HVAC proxy (owner assumption), not measured; collinear with ambient, engine timing and duration"}
    res["primary"] = {}
    res["sens"] = {}
    for resp in ("dT", "T_end"):
        res["primary"][resp] = run(F, a.boot, a.seedsB, resp=resp)
        res["sens"][resp] = {}
        for nm, (c, w) in {"thr_8_22": (8.0, 22.0), "thr_12_18": (12.0, 18.0)}.items():
            res["sens"][resp][nm] = run(prep(a.cache, dm, c, w), 0, 0, extra_sens=True, resp=resp)
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps({r: {k: res["primary"][r][k] for k in ("R2_7", "R2_8", "incrementalR2_G9", "incrementalR2_G9_ci95")} for r in res["primary"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
