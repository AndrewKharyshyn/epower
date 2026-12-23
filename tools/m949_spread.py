#!/usr/bin/env python3
"""M949 (spec analyses/M949_spec.md Rev 1): cell-spread rest and load parts, frozen warm and cold references, one reversal test in spring 2027.

  python tools/m949_spread.py freeze            # writes M949_dev_drives.csv, M949_freeze.json, M949_dev_result.json
  python tools/m949_spread.py score [--final]   # once, when the data reach 2027-05-11 (or at the last ingestion): M949_score.json

Cell spread = logged maximum minus minimum cell voltage (two readings). No ageing or temperature-gradient claim. No dashboard change.
"""
import argparse, datetime as dt, json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
import m948_r_map as M                          # noqa: E402  (frozen reader, weights and fold helpers)

OUT = os.path.join(REPO, "analyses")
CELL_COLS = {"[BMS] Max Cell Voltage (V)": "Vcell_max", "[BMS] Min Cell Voltage (V)": "Vcell_min"}
SEED, NBOOT = 42, 4000
WARM = ("2026-05-11", "2026-09-30")
COLD = ("2026-11-01", "2026-12-14")
WINDOW = ("2027-03-01", "2027-05-11")
STEADY_A, VMIN_AWAY_S = 5.0, 1.0
MIN_STEADY, HI_A, MIN_HI, CHG_A, MIN_CHG = 60, 20.0, 5, 5.0, 5
SOAK_GAP_H, SOAK_S, SOAK_STEADY, SOAK_HI = 6.0, 240.0, 20, 3
OPTIONAL = ("T2", "soc", "lnrms", "dt")
ENDPOINTS = ("bd", "rest")
QUANT = (1.25, 98.75)
FLOOR_DRIVES, FLOOR_DAYS = 30, 15
SPLIT_DT = 1.1
MODULES = M.READER_MODULES + ("tools/m948_r_map.py",)
COVARS = ("T", "soc", "lnrms", "dt")


# ---------------------------------------------------------------- per drive

def read(data):
    old = M.COLS
    M.COLS = dict(old, **CELL_COLS)
    try:
        return M.read_channels(data)
    finally:
        M.COLS = old


def fit_drive(spread, I, T, soc, step_dt, mask, min_n, min_hi):
    """rest, bd, bc over the samples in mask; {} with a reason if the floors are not met."""
    n, hi = int(mask.sum()), int((mask & (I < -HI_A)).sum())
    if n < min_n or hi < min_hi:
        return {"n": n, "reason": "few_samples"}
    with_charge = int((mask & (I > CHG_A)).sum()) >= MIN_CHG
    if not with_charge:
        mask = mask & (I <= 0)
    y, i = spread[mask], I[mask]
    X = np.c_[np.ones(len(y)), np.clip(-i, 0, None)] if not with_charge else np.c_[np.ones(len(y)), np.clip(-i, 0, None), np.clip(i, 0, None)]
    if np.linalg.matrix_rank(X) < X.shape[1]:
        return {"n": n, "reason": "not_identified"}
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    cov = np.linalg.inv(X.T @ X) * float(e @ e) / max(len(y) - X.shape[1], 1)
    d = step_dt[mask]
    return {"n": n, "reason": "", "rest": float(b[0]), "bd": float(b[1]), "bc": float(b[2]) if with_charge else np.nan,
            "se_rest": float(np.sqrt(cov[0, 0])), "se_bd": float(np.sqrt(cov[1, 1])), "T": float(T[mask].mean()), "soc": float(soc[mask].mean()),
            "lnrms": float(np.log(max(np.sqrt(np.mean(i ** 2)), 1e-9))), "dt": float(np.median(d[np.isfinite(d)])), "nNegative": int((y < 0).sum())}


def drive_features(data):
    """{'steady': fit, 'all': fit, 'soak': fit} for one drive."""
    ch = read(data)
    need = ("I", "Vcell_max", "Vcell_min", "soc", "T1", "T2", "T3", "T4")
    if any(c not in ch or len(ch[c][0]) < 2 for c in need):
        miss = {"n": 0, "reason": "missing_channel"}
        return {"steady": miss, "all": dict(miss), "soak": dict(miss)}
    t, vmax = ch["Vcell_max"]
    I, _ = M.interp_current(t, ch["I"])
    tmin, vmin_v = ch["Vcell_min"]
    j = np.minimum(np.searchsorted(tmin, t), len(tmin) - 1)
    k = np.where(np.abs(tmin[np.maximum(j - 1, 0)] - t) <= np.abs(tmin[j] - t), np.maximum(j - 1, 0), j)
    vmin = np.where(np.abs(tmin[k] - t) <= VMIN_AWAY_S, vmin_v[k], np.nan)
    Imin, _ = M.interp_current(tmin[k], ch["I"])
    ti, vi = ch["I"]
    b = np.searchsorted(ti, t, side="left")          # the bracket is (previous, next-or-coincident)
    step = np.full(len(t), np.nan)
    inside = (b > 0) & (b < len(ti))
    step[inside] = np.abs(vi[b[inside]] - vi[b[inside] - 1])
    T = np.mean([M.nearest(t, ch[f"T{i}"], M.T_MAX_AWAY_S) for i in (1, 2, 3, 4)], axis=0)
    soc = M.nearest(t, ch["soc"], M.SOC_MAX_AWAY_S)
    spread = 1000.0 * (vmax - vmin)
    step_dt = np.r_[np.nan, np.diff(t)]
    ok = np.isfinite(I) & np.isfinite(vmin) & np.isfinite(T) & np.isfinite(soc)
    with np.errstate(invalid="ignore"):
        steady = ok & (step < STEADY_A) & (np.abs(Imin - I) < STEADY_A)
    return {"steady": fit_drive(spread, I, T, soc, step_dt, steady, MIN_STEADY, MIN_HI),
            "all": fit_drive(spread, I, T, soc, step_dt, ok, MIN_STEADY, MIN_HI),
            "soak": fit_drive(spread, I, T, soc, step_dt, steady & (t - t[0] < SOAK_S), SOAK_STEADY, SOAK_HI)}


def master_table():
    cols = ["file", "date", "time_start", "time_end", "ens_outlier_v2"]
    return pd.read_csv(os.path.join(REPO, "drive_master.csv"), usecols=cols, dtype=str, encoding="utf-8")


def soak_starts(m):
    """files that begin more than SOAK_GAP_H after the previous drive ended."""
    start = pd.to_datetime(m["date"] + " " + m["time_start"])
    end = pd.to_datetime(m["date"] + " " + m["time_end"])
    end = end.where(end >= start, end + pd.Timedelta(days=1))
    order = start.sort_values(kind="stable").index
    gap = (start[order] - end[order].shift(1)).dt.total_seconds() / 3600.0
    return set(m.loc[gap.index[gap > SOAK_GAP_H], "file"])


def extract(files):
    m = master_table()
    soak = soak_starts(m)
    m = m.set_index("file")
    amb = M.ambient_means()
    rows = []
    for f in files:
        r = m.loc[f]
        row = {"file": f, "date": r["date"], "time_start": r["time_start"], "ens_ok": str(r["ens_outlier_v2"]).strip() == "False",
               "ambient": amb.get(f, np.nan), "soakStart": f in soak}
        p = M.resolve_raw_any(f)
        if p is None:
            row.update(reason="raw_missing", raw_sha256="")
        else:
            with open(p, "rb") as fh:
                data = fh.read()
            row["raw_sha256"] = M.hashlib.sha256(data).hexdigest()
            fits = drive_features(data)
            row.update({k: v for k, v in fits["steady"].items()})
            for v in ("all", "soak"):
                row.update({f"{v}_{k}": x for k, x in fits[v].items()})
        if not row["ens_ok"]:
            row["reason"] = "ens_outlier_or_flag_missing"
        row["eligible"] = row["reason"] == ""
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame(columns=["file", "date", "time_start", "reason", "eligible", "ens_ok", "soakStart", "ambient"])
    return finish(df)


def finish(df):
    for v in ("", "all_", "soak_"):
        for c in ("rest", "bd", "bc", "se_rest", "se_bd", "T", "soc", "lnrms", "dt", "n"):
            df[v + c] = pd.to_numeric(df[v + c], errors="coerce") if v + c in df.columns else np.nan
    df["ambient"] = pd.to_numeric(df["ambient"], errors="coerce")
    df["dTa"] = df["T"] - df["ambient"]
    df["month"] = (pd.to_datetime(df["date"]) - pd.Timestamp(M.START)).dt.days / M.DPM
    return df


def variant(df, name):
    """The eligible drive table of a sample variant: 'steady', 'all' or 'soak'."""
    if name == "steady":
        return df[df["eligible"].astype(bool)].reset_index(drop=True)
    p = name + "_"
    reason = df[p + "reason"].fillna("") if p + "reason" in df.columns else pd.Series("missing", index=df.index)
    ok = df["ens_ok"].astype(bool) & reason.eq("") & df[p + "bd"].notna()
    if name == "soak":
        ok &= df["soakStart"].astype(bool)
    out = df[ok].copy()
    for c in ("rest", "bd", "se_rest", "se_bd", "T", "soc", "lnrms", "dt"):
        out[c] = out[p + c]
    out["dTa"] = out["T"] - out["ambient"]
    return out.reset_index(drop=True)


# ---------------------------------------------------------------- model

def design(df, terms, month=False):
    x = (df["T"].to_numpy(float) - 25.0) / 10.0
    cols, names = [np.ones(len(df)), x], ["const", "T"]
    if month:
        cols.append(df["month"].to_numpy(float))
        names.append("month")
    for t in terms:
        cols.append(x ** 2 if t == "T2" else df[t].to_numpy(float))
        names.append(t)
    return np.column_stack(cols), names


def cv_rmse(df, y_name, terms, folds):
    y = df[y_name].to_numpy(float)
    fold = df["date"].map(folds).to_numpy()
    out = []
    for f in sorted(set(fold)):
        tr, te = fold != f, fold == f
        b = M.wls(design(df[tr], terms, True)[0], y[tr], M.day_weights(df["date"][tr]))
        err = y[te] - design(df[te], terms, True)[0] @ b
        out.append(float(np.sqrt(np.average(err ** 2, weights=M.day_weights(df["date"][te])))))
    return np.array(out)


def choose_terms(df, y_name):
    folds = M.fold_assignment(df["date"])
    subsets = [c for n in range(len(OPTIONAL) + 1) for c in M.itertools.combinations(OPTIONAL, n)]
    cv = {s: cv_rmse(df, y_name, s, folds) for s in subsets}
    best = min(subsets, key=lambda s: cv[s].mean())
    within = [s for s in subsets if (cv[s] - cv[best]).mean() <= (cv[s] - cv[best]).std(ddof=1) / np.sqrt(len(cv[s])) + 1e-12]
    chosen = min(within, key=lambda s: (len(s), cv[s].mean()))
    table = [{"terms": list(s), "cvRmse": float(cv[s].mean()), "within1se": s in within} for s in subsets]
    return list(chosen), list(best), table, folds


def weights(df, y_name, inverse_variance):
    w = M.day_weights(df["date"])
    if inverse_variance:
        se = df["se_" + y_name].to_numpy(float)
        w = w / (se ** 2 + np.nanmedian(se) ** 2)
    return w


def in_window(df, span):
    return df[(df["date"] >= span[0]) & (df["date"] <= span[1])].reset_index(drop=True)


def support_limits(warm, cold):
    """Cells with >= 10 drives on >= 5 days in BOTH references; covariate ranges inside the 1-99 percentiles of both; dTa inside the warm range."""
    def cells(d):
        c = (np.floor(d["T"] / 5.0) * 5).astype(int)
        g = d.groupby(c).agg(n=("file", "size"), days=("date", "nunique"))
        return set(int(k) for k in g.index[(g.n >= 10) & (g.days >= 5)])
    ranges = {}
    for v in ("soc", "lnrms", "dt"):
        lo = max(np.percentile(warm[v], 1), np.percentile(cold[v], 1))
        hi = min(np.percentile(warm[v], 99), np.percentile(cold[v], 99))
        ranges[v] = [float(lo), float(hi)]
    wd = warm["dTa"].dropna()
    return {"cells": sorted(cells(warm) & cells(cold)), "ranges": ranges,
            "dTaWarm": [float(np.percentile(wd, 1)), float(np.percentile(wd, 99))] if len(wd) else None}


def supported(df, sup, use_dta=True):
    ok = (np.floor(df["T"] / 5.0) * 5).isin(sup["cells"])
    for v, (lo, hi) in sup["ranges"].items():
        ok &= df[v].between(lo, hi)
    if use_dta:
        ok &= df["dTa"].between(*sup["dTaWarm"])
    return ok


def reversal(warm, cold, sc, y_name, terms, cluster="day", inverse_variance=False):
    """Point values and bootstrap draws of G, H, obs-warm and obs-cold for one endpoint."""
    key = (lambda d: d["date"].to_numpy()) if cluster == "day" else (lambda d: M.iso_week(d["date"]))
    rng = np.random.default_rng(SEED)
    betas, draws = [], []
    for ref in (warm, cold):
        X, _ = design(ref, terms)
        y, w = ref[y_name].to_numpy(float), weights(ref, y_name, inverse_variance)
        betas.append(M.wls(X, y, w))
        draws.append(M.boot_beta(X, y, w, key(ref), nboot=NBOOT, rng=rng))
    Xs, _ = design(sc, terms)
    day = pd.DataFrame(Xs).assign(_y=sc[y_name].to_numpy(float), _d=sc["date"].to_numpy()).groupby("_d").mean()
    xbar, ybar = day.drop(columns="_y").to_numpy(float), day["_y"].to_numpy(float)
    wp, cp = xbar @ betas[0], xbar @ betas[1]
    G, H = float(np.mean(cp - wp)), float(np.mean(ybar - (wp + cp) / 2.0))
    groups = day.index.to_numpy() if cluster == "day" else M.iso_week(day.index.to_numpy())
    u, inv = np.unique(groups, return_inverse=True)
    ysum, xsum, cnt = np.zeros(len(u)), np.zeros((len(u), xbar.shape[1])), np.zeros(len(u))
    np.add.at(ysum, inv, ybar)
    np.add.at(xsum, inv, xbar)
    np.add.at(cnt, inv, 1.0)
    C = rng.multinomial(len(u), np.full(len(u), 1.0 / len(u)), size=NBOOT).astype(float)
    n = C @ cnt
    Gd = np.einsum("bj,bj->b", C @ xsum, draws[1] - draws[0]) / n
    Hd = (C @ ysum - np.einsum("bj,bj->b", C @ xsum, draws[0] + draws[1]) / 2.0) / n
    return {"G": G, "H": H, "Gd": Gd, "Hd": Hd, "nDrives": int(len(sc)), "nDays": int(len(day))}


def interval(d):
    return [float(np.percentile(d, QUANT[0])), float(np.percentile(d, QUANT[1]))]


def outcome(res):
    out = {"nDrives": res["nDrives"], "nDays": res["nDays"]}
    G, H, Gd, Hd = res["G"], res["H"], res["Gd"], res["Hd"]
    out.update(G=G, H=H, obsMinusWarm=H + G / 2, obsMinusCold=H - G / 2, G_ci=interval(Gd), H_ci=interval(Hd),
               obsMinusWarm_ci=interval(Hd + Gd / 2), obsMinusCold_ci=interval(Hd - Gd / 2))
    if res["nDrives"] < FLOOR_DRIVES or res["nDays"] < FLOOR_DAYS:
        out["outcome"] = "not attainable"
        return out
    if not out["G_ci"][0] > 0:
        name = "no development rise to test"
    elif interval(Hd + Gd / 4)[1] < 0:
        name = "mostly returned"
    elif interval(Hd - Gd / 4)[0] > 0:
        name = "mostly retained"
    else:
        name = "not resolved"
    out["outcome"] = name
    if out["obsMinusWarm_ci"][1] < 0:
        out["also"] = "below the warm reference"
    if out["obsMinusCold_ci"][0] > 0:
        out["also"] = "above the cold reference"
    return out


# ---------------------------------------------------------------- tables of one endpoint

def score_endpoint(dev_all, new_all, y_name, terms):
    def refs(name, warm_span=WARM, cold_span=COLD):
        d = variant(dev_all, name)
        return in_window(d, warm_span), in_window(d, cold_span)

    def one(name, sc_all, extra=(), use_dta=True, restrict=False, group=None, sensitivity=True, **kw):
        warm, cold = refs(name)
        if group is not None:
            warm, cold = (r[(r["dt"] < SPLIT_DT) == group].reset_index(drop=True) for r in (warm, cold))
            sc_all = sc_all[(sc_all["dt"] < SPLIT_DT) == group]
        t = terms + list(extra)
        if extra:
            warm, cold, sc_all = (r[r["dTa"].notna()].reset_index(drop=True) for r in (warm, cold, sc_all))
        if len(warm) < 30 or len(cold) < 30 or not len(sc_all):
            return {"outcome": "not supported" if sensitivity else "not attainable", "nDrives": int(len(sc_all))}
        sup = support_limits(warm, cold)
        sc = sc_all[supported(sc_all, sup, use_dta)].reset_index(drop=True)
        if restrict:
            warm, cold = (r[(np.floor(r["T"] / 5.0) * 5).isin(sup["cells"])].reset_index(drop=True) for r in (warm, cold))
        if len(sc) < 2 or sc["date"].nunique() < 2 or len(warm) < 10 or len(cold) < 10:
            return {"outcome": "not supported" if sensitivity else "not attainable", "nDrives": int(len(sc))}
        o = outcome(reversal(warm, cold, sc, y_name, t, **kw))
        if sensitivity and o["outcome"] == "not attainable":
            o["outcome"] = "not supported"
        return o

    primary_set = variant(new_all, "steady")
    prim = one("steady", primary_set, sensitivity=False)
    sens = {"S1_packMinusAmbient": one("steady", primary_set, extra=("dTa",)),
            "S2_allSamples": one("all", variant(new_all, "all")),
            "S3_soakStarts": one("soak", variant(new_all, "soak")),
            "S4_fast": one("steady", primary_set, group=True),
            "S4_slow": one("steady", primary_set, group=False),
            "S5_inverseVariance": one("steady", primary_set, inverse_variance=True),
            "S6_noAmbientSupport": one("steady", primary_set, use_dta=False),
            "S7_commonCellReferences": one("steady", primary_set, restrict=True),
            "S8_weekClusters": one("steady", primary_set, cluster="week")}
    if any(sens[k]["outcome"] != prim["outcome"] for k in ("S2_allSamples", "S7_commonCellReferences", "S8_weekClusters")):
        prim["qualification"] = "depends on the model form"
    warm, cold = refs("steady")
    sup = support_limits(warm, cold)
    n_sup = int(supported(primary_set, sup).sum()) if len(primary_set) else 0
    sc = primary_set[supported(primary_set, sup)] if len(primary_set) else primary_set
    c_dta = cold["dTa"].dropna()
    c_amb = cold["ambient"].dropna()      # S1 extrapolates in ambient temperature; the dTa share alone does not show it
    counts = {"nEligible": int(len(primary_set)), "nSupported": n_sup, "excludedShare": float(1 - n_sup / len(primary_set)) if len(primary_set) else None,
              "S1_shareInsideColdDTaRange": float(sc["dTa"].between(np.percentile(c_dta, 1), np.percentile(c_dta, 99)).mean()) if len(sc) else None,
              "S1_shareInsideColdAmbientRange": float(sc["ambient"].between(np.percentile(c_amb, 1), np.percentile(c_amb, 99)).mean()) if len(sc) else None}
    return {"outcome": prim, "counts": counts, "sensitivities": sens}


def score_tables(frz, dev_all, new_all, freeze_local):
    """Pure scoring from the frozen development table and the later drives."""
    g = new_all[(new_all["date"] >= WINDOW[0]) & (new_all["date"] <= WINDOW[1])]
    g = g[pd.to_datetime(g["date"] + " " + g["time_start"]) > freeze_local].reset_index(drop=True)
    res = {"milestone": "M949", "status": "formal scoring", "window": list(WINDOW), "freezeTimeLocal": str(freeze_local), "nIngested": int(len(g)),
           "exclusions": {str(k): int(v) for k, v in g.loc[~g["eligible"].astype(bool), "reason"].value_counts().items()}, "endpoints": {}}
    for y in ENDPOINTS:
        res["endpoints"][y] = score_endpoint(dev_all, g, y, frz["terms"][y])
    return res


# ---------------------------------------------------------------- freeze / score

def freeze():
    df = extract(list(master_table()["file"]))
    if (df["reason"] == "raw_missing").any():
        raise SystemExit(f"M949: {int((df['reason'] == 'raw_missing').sum())} drives have no raw file; nothing is frozen")
    dev = variant(df, "steady")
    warm, cold = in_window(dev, WARM), in_window(dev, COLD)
    sup = support_limits(warm, cold)
    terms, best, tables, folds = {}, {}, {}, None
    for y in ENDPOINTS:
        terms[y], best[y], tables[y], folds = choose_terms(dev, y)
    csv = os.path.join(OUT, "M949_dev_drives.csv")
    df.to_csv(csv, index=False, encoding="utf-8", lineterminator="\n", float_format="%.12g")
    coef = {}
    for y in ENDPOINTS:
        coef[y] = {}
        for name, ref in (("warm", warm), ("cold", cold)):
            X, cols = design(ref, terms[y])
            yy, w = ref[y].to_numpy(float), M.day_weights(ref["date"])
            bb = M.boot_beta(X, yy, w, ref["date"].to_numpy())
            coef[y][name] = {"columns": cols, "coefficients": [float(v) for v in M.wls(X, yy, w)], "bootSE": [float(v) for v in bb.std(axis=0, ddof=1)]}
    frz = {"milestone": "M949", "spec": "analyses/M949_spec.md", "specSha256": M.sha_file(os.path.join(OUT, "M949_spec.md")),
           "scriptSha256": M.sha_file(os.path.abspath(__file__)), "masterMd5": M.md5_file(os.path.join(REPO, "drive_master.csv")),
           "modules": {f: M.sha_file(os.path.join(REPO, f)) for f in MODULES}, "sampleBoundsTableSha256": M.SB.table_sha256(),
           "packages": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__},
           "constants": {"warm": WARM, "cold": COLD, "window": WINDOW, "steadyA": STEADY_A, "vminAwayS": VMIN_AWAY_S, "minSteady": MIN_STEADY, "hiA": HI_A,
                         "minHi": MIN_HI, "chargeA": CHG_A, "minCharge": MIN_CHG, "soak": [SOAK_GAP_H, SOAK_S, SOAK_STEADY, SOAK_HI], "quantiles": QUANT,
                         "floor": [FLOOR_DRIVES, FLOOR_DAYS], "seed": SEED, "nBoot": NBOOT},
           "devDrivesCsv": "analyses/M949_dev_drives.csv", "devDrivesCsvSha256": M.sha_file(csv),
           "nDevDrives": int(len(dev)), "nDevDays": int(dev["date"].nunique()), "nWarm": int(len(warm)), "nCold": int(len(cold)),
           "exclusions": {str(k): int(v) for k, v in df.loc[~df["eligible"], "reason"].value_counts().items()},
           "terms": terms, "coefficients": coef, "support": sup, "folds": folds}
    M.write_json(os.path.join(OUT, "M949_freeze.json"), frz)

    result = {"milestone": "M949", "label": "development set, post hoc, descriptive; not for display", "masterMd5": frz["masterMd5"],
              "scriptSha256": frz["scriptSha256"], "nDrives": frz["nDevDrives"], "nDays": frz["nDevDays"], "nWarm": frz["nWarm"], "nCold": frz["nCold"],
              "supportCells": sup["cells"], "endpoints": {}}
    sc = dev[supported(dev, sup, use_dta=False)].reset_index(drop=True)
    cell = (np.floor(sc["T"] / 5.0) * 5).astype(int)
    pick = np.random.default_rng(SEED).permutation(np.array(sorted(sc["date"].unique())))[:40]
    part = sc[sc["date"].isin(pick)].reset_index(drop=True)
    for y in ENDPOINTS:
        r = reversal(warm, cold, sc, y, terms[y])
        f = reversal(warm, cold, part, y, terms[y])
        s1 = reversal(warm[warm["dTa"].notna()], cold[cold["dTa"].notna()], sc[sc["dTa"].notna()], y, terms[y] + ["dTa"])
        half = lambda d: float((np.percentile(d, QUANT[1]) - np.percentile(d, QUANT[0])) / 2)
        result["endpoints"][y] = {"terms": terms[y], "bestCvTerms": best[y], "cvTable": tables[y], "median": float(dev[y].median()),
                                  "G": r["G"], "G_ci": interval(r["Gd"]), "S1_G": s1["G"], "S1_G_ci": interval(s1["Gd"]),
                                  "supportedDrives": int(len(sc)), "perCell": {int(c): int((cell == c).sum()) for c in sorted(set(cell))},
                                  "forecast": {"basis": "40 development days as a stand-in scoring set; no decision weight",
                                               "halfWidthA": half(f["Hd"] + f["Gd"] / 4), "halfWidthB": half(f["Hd"] - f["Gd"] / 4), "quarterG": r["G"] / 4}}
    M.write_json(os.path.join(OUT, "M949_dev_result.json"), result)
    print(json.dumps({"nDrives": frz["nDevDrives"], "terms": terms, "cells": sup["cells"], "exclusions": frz["exclusions"]}))


def freeze_commit():
    out = M.git("log", "origin/main", "--first-parent", "-m", "--diff-filter=A", "--format=%H %cI", "--", "analyses/M949_freeze.json").decode()
    lines = [x.split() for x in out.split("\n") if x.count(" ") == 1]
    if not lines:
        raise SystemExit("M949: the freeze is not on origin/main; nothing can be scored")
    return lines[-1][0], lines[-1][1]


def read_dev(frz):
    csv = os.path.join(REPO, frz["devDrivesCsv"])
    if M.sha_file(csv) != frz["devDrivesCsvSha256"]:
        raise SystemExit("M949: the frozen development table has changed")
    return finish(pd.read_csv(csv, encoding="utf-8", dtype={"date": str, "time_start": str, "file": str}))


def score(final):
    target = os.path.join(OUT, "M949_score.json")
    if os.path.exists(target):
        raise SystemExit("M949: the formal scoring has been run; it is scored once")
    with open(os.path.join(OUT, "M949_freeze.json"), encoding="utf-8") as f:
        frz = json.load(f)
    commit, when = freeze_commit()
    if M.sha_file(os.path.abspath(__file__)) != frz["scriptSha256"]:
        raise SystemExit(f"M949: this script differs from the frozen one; run the version of commit {commit}")
    if M.sha_file(os.path.join(REPO, "tools", "m948_r_map.py")) != frz["modules"]["tools/m948_r_map.py"]:
        raise SystemExit(f"M949: tools/m948_r_map.py differs from the frozen one; run the version of commit {commit}")
    m = master_table()
    if not (final or max(m["date"]) >= WINDOW[1]):
        raise SystemExit("M949: the data do not reach the end of the window; there is no interim spread figure (--final only at the project's last ingestion)")
    dev_all = read_dev(frz)
    changed = [f for f in M.READER_MODULES if M.sha_file(os.path.join(REPO, f)) != frz["modules"][f]]
    if changed:
        M.use_frozen_modules(commit, {f: frz["modules"][f] for f in M.READER_MODULES})
    new = extract([f for f in m["file"] if f not in set(dev_all["file"])])
    if (new["reason"] == "raw_missing").any():
        raise SystemExit("M949: later drives have no raw file; nothing is scored")
    res = score_tables(frz, dev_all, new, M.local_naive(when))
    res.update(freezeCommit=commit, modulesChanged=changed, masterMd5=M.md5_file(os.path.join(REPO, "drive_master.csv")),
               manualCheck="spec s7: confirm that the logger's cell-voltage and current PID definitions and polling profile are unchanged")
    M.write_json(target, res)
    print(json.dumps({"endpoints": {y: v["outcome"]["outcome"] for y, v in res["endpoints"].items()}}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["freeze", "score"])
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "score":
        return score(a.final)
    if M.subprocess.run(["git", "cat-file", "-e", "origin/main:analyses/M949_freeze.json"], cwd=REPO, capture_output=True).returncode == 0:
        raise SystemExit("M949: already frozen on main; a refit is a new version")
    freeze()


if __name__ == "__main__":
    main()
