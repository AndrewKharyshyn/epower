# Blind reproduction of powerFade cadence-covariate specification sensitivity (E0, A0, A1, A3, A4, A5).
# Auditor's own code. Day-clustered percentile bootstrap (resample calendar days), seed 42 (+43..50 for endpoint spread), 4000 draws.
import os, sys, json
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.dirname(__file__)
MONTH = 30.4375
B = 4000
SEEDS = [42, 43, 44, 45, 46, 47, 48, 49, 50]

def load(density="sidecar"):
    m = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), encoding="utf-8")
    m["row"] = np.arange(len(m))
    if density == "sidecar":
        s = pd.read_csv(os.path.join(ROOT, "powerfade_density.csv"), encoding="utf-8")[["file", "eff_dt_s", "coverage_frac"]]
        t = pd.read_csv(os.path.join(ROOT, "powerfade_density_alt.csv"), encoding="utf-8")[["file", "n_I", "n_rows", "duration_s"]]
        d = s.merge(t, on="file")
    else:
        d = pd.read_csv(os.path.join(OUT, "density_independent.csv"), encoding="utf-8")[["file", "eff_dt_s", "coverage_frac", "n_I", "n_rows", "duration_s"]]
    d = d.rename(columns={"duration_s": "dur"})
    m = m.merge(d.drop(columns=[c for c in ["duration_s"] if c in d.columns]), on="file", how="left")
    m["nI_per_s"] = m["n_I"] / m["dur"]
    m["fast"] = (m["I_sample_period_s"] < 1.10).astype(float)
    m.loc[m["I_sample_period_s"].isna(), "fast"] = np.nan
    return m

SPECS = {
    "E0": ["eff_dt_s", "coverage_frac"],
    "A0": [],
    "A1": ["eff_dt_s", "nI_per_s"],
    "A3": ["coverage_frac"],
    "A4": ["eff_dt_s"],
    "A5": ["fast"],
}
BASE = ["T_pack_mean_avg", "vreg_I_p95_A"]

def boot(X, y, day_codes, seed):
    nd = day_codes.max() + 1
    p = X.shape[1]
    XtX = np.zeros((nd, p, p)); Xty = np.zeros((nd, p))
    for k in range(nd):
        idx = day_codes == k
        XtX[k] = X[idx].T @ X[idx]; Xty[k] = X[idx].T @ y[idx]
    rng = np.random.default_rng(seed)
    out = np.empty(B); bad = 0
    for b in range(B):
        c = np.bincount(rng.integers(0, nd, nd), minlength=nd)
        A = np.tensordot(c, XtX, 1); v = c @ Xty
        try:
            beta = np.linalg.solve(A, v); out[b] = beta[1]
        except np.linalg.LinAlgError:
            out[b] = np.nan; bad += 1
    return out, bad

def fit(df, spec, cols_extra, seeds=SEEDS, subset_name=""):
    cols = BASE + cols_extra
    d = df.dropna(subset=["vreg_R_pack_mohm"] + BASE + cols_extra).copy()
    return d, cols

def run(m, mask, common_cols, label, month=MONTH):
    # common set = rows finite on every covariate of every spec (spec rule i)
    allc = ["vreg_R_pack_mohm"] + BASE + ["eff_dt_s", "coverage_frac", "nI_per_s", "fast"]
    clean = (m["ens_outlier_v2"] == False) & mask
    d = m[clean].dropna(subset=allc).copy()
    d["day"] = pd.to_datetime(d["date"])
    d["months"] = (d["day"] - d["day"].min()).dt.days / month
    codes = pd.factorize(d["day"])[0]
    res = {"label": label, "n": int(len(d)), "nDays": int(codes.max() + 1), "specs": {}}
    y = d["vreg_R_pack_mohm"].to_numpy(float)
    for sid, extra in SPECS.items():
        cols = ["months"] + BASE + extra
        X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in cols])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        lo, hi = [], []
        for sd in SEEDS:
            bs, bad = boot(X, y, codes, sd)
            q = np.nanpercentile(bs, [2.5, 97.5]); lo.append(q[0]); hi.append(q[1])
        nearest = lo if (lo[0] > 0) else (hi if hi[0] < 0 else None)
        # three-state reading per spec-doc rule
        lo0, hi0 = lo[0], hi[0]
        if lo0 > 0:
            ends = lo
        elif hi0 < 0:
            ends = hi
        else:
            ends = lo if abs(lo0) <= abs(hi0) else hi
        rng_ = max(ends) - min(ends); band = max(0.1, 2 * rng_)
        e0 = ends[0]
        if lo0 <= 0 <= hi0:
            reading = "withinSeedNoiseOfZero" if abs(e0) <= band else "includesZero"
        else:
            reading = "withinSeedNoiseOfZero" if abs(e0) <= band else "excludesZero"
        res["specs"][sid] = dict(slope=round(float(beta[1]), 4), ci95=[round(float(lo0), 4), round(float(hi0), 4)],
                                 lowerBySeed=[round(float(v), 4) for v in lo], band=round(float(band), 4), reading=reading,
                                 plainReading=("excludesZero" if (lo0 > 0 or hi0 < 0) else "includesZero"))
    return res

if __name__ == "__main__":
    dens = sys.argv[1] if len(sys.argv) > 1 else "sidecar"
    m = load(dens)
    results = {}
    results["796"] = run(m, m["row"] >= 0, None, "796 drives")
    results["717"] = run(m, m["row"] < 717, None, "first 717 drives")
    json.dump(results, open(os.path.join(OUT, f"results_{dens}.json"), "w", encoding="utf-8"), indent=1)
    for k, r in results.items():
        print(k, r["n"], r["nDays"])
        for sid, s in r["specs"].items():
            print("  ", sid, s["slope"], s["ci95"], s["reading"], s["plainReading"], "band", s["band"])
