#!/usr/bin/env python3
"""M948 (spec analyses/M948_spec.md Rev 2): frozen resistance-proxy map, scored only on drives after the freeze.

  python tools/m948_r_map.py freeze                 # development set: writes M948_dev_drives.csv, M948_freeze.json, M948_dev_result.json
  python tools/m948_r_map.py score [--final]                        # later drives: writes analyses/M948_score.json

A roughly 1 s resistance PROXY, never measured resistance. No payload key, no dashboard change.
"""
import argparse, datetime as dt, hashlib, io, itertools, json, os, subprocess, sys, types
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
os.environ.setdefault("XT_RAW_DIR", os.path.join(REPO, "raw"))
import sample_bounds as SB                       # noqa: E402
import soc_spike as SS                           # noqa: E402
from clock_unwrap import unwrap_clock            # noqa: E402
from project_paths import resolve_raw_any        # noqa: E402

SEED, NBOOT, K = 42, 4000, 10
START = dt.date(2026, 5, 11)
DPM = 30.44
CUTOFF = dt.date(2027, 5, 11)
MARGIN_PCT_PER_MONTH = 100 * 0.5439 / 121.825
I_MAX_AWAY_S, SOC_MAX_AWAY_S, T_MAX_AWAY_S = 2.0, 5.0, 60.0
PAIR_DT = (0.3, 2.0)
MIN_DI, MAX_DSOC, MIN_PAIRS, R_LIM = 5.0, 1.0, 30, (20.0, 600.0)
OPTIONAL = ("iT2", "soc", "lnrms", "dt")
SUPPORT_VARS = ("dt", "soc", "lnrms", "bracket")
FLOOR_DRIVES, FLOOR_DAYS = 30, 20
SPL_KNOTS = (10.0, 20.0, 30.0)
COLS = {"[BMS] HV Battery Current (A)": "I", "[BMS] HV Battery voltage (V)": "V", "[BMS] HV State of charge (%)": "soc"}
COLS.update({f"[BMS] HV Battery Temperature Sensor {i} (℃)": f"T{i}" for i in (1, 2, 3, 4)})
READER_MODULES = ("sample_bounds.py", "soc_spike.py", "clock_unwrap.py", "project_paths.py")
OUT = os.path.join(REPO, "analyses")


def sha_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def md5_file(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


# ---------------------------------------------------------------- per drive

def read_channels(data):
    """channel -> (t seconds, values) after the shared sample-level quarantine."""
    head = data[:4096].decode("utf-8-sig", "replace").split("\n", 1)[0]
    sep = ";" if head.count(";") > head.count(",") else ","
    df = pd.read_csv(io.BytesIO(data), sep=sep, encoding="utf-8-sig", low_memory=False,
                     usecols=lambda c: c.strip() == "time" or c.strip() in COLS)
    df.columns = [COLS.get(c.strip(), c.strip()) for c in df.columns]
    tt = unwrap_clock(pd.to_datetime(df["time"], format="mixed", errors="coerce"))
    t = (tt - tt.dropna().iloc[0]).dt.total_seconds().to_numpy()
    out = {}
    for c in COLS.values():
        if c not in df.columns:
            continue
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        m = np.isfinite(v) & np.isfinite(t)
        tc, vc = t[m], v[m]
        order = np.argsort(tc, kind="stable")
        tc, vc = tc[order], vc[order]
        if c == "soc":
            keep = SS.soc_quarantine_reasons(vc, tc) == 0
        else:
            keep = ~SB.quarantine_mask(c, vc)
        out[c] = (tc[keep], vc[keep])
    return out


def nearest(t_at, ch, max_away):
    t, v = ch
    if len(t) == 0:
        return np.full(len(t_at), np.nan)
    j = np.clip(np.searchsorted(t, t_at), 1, max(len(t) - 1, 1))
    j = np.minimum(j, len(t) - 1)
    i = np.maximum(j - 1, 0)
    k = np.where(np.abs(t[i] - t_at) <= np.abs(t[j] - t_at), i, j)
    out = v[k].astype(float)
    out[np.abs(t[k] - t_at) > max_away] = np.nan
    return out


def interp_current(t_v, ch):
    """Current at each voltage time stamp from the two bracketing current samples; NaN if either is over I_MAX_AWAY_S away."""
    t, v = ch
    val, width = np.full(len(t_v), np.nan), np.full(len(t_v), np.nan)
    if len(t) < 2:
        return val, width
    j = np.searchsorted(t, t_v, side="left")
    ok = (j < len(t))
    exact = ok & (t[np.minimum(j, len(t) - 1)] == t_v)
    val[exact], width[exact] = v[j[exact]], 0.0
    br = ok & ~exact & (j > 0)
    a, b = j[br] - 1, j[br]
    near = (t_v[br] - t[a] <= I_MAX_AWAY_S) & (t[b] - t_v[br] <= I_MAX_AWAY_S)
    idx = np.where(br)[0][near]
    a, b = a[near], b[near]
    val[idx] = v[a] + (v[b] - v[a]) * (t_v[idx] - t[a]) / (t[b] - t[a])
    width[idx] = t[b] - t[a]
    return val, width


def drive_features(data):
    """Per-drive R (mOhm) and covariates, or {'reason': ...}."""
    ch = read_channels(data)
    if any(c not in ch or len(ch[c][0]) < 2 for c in ("I", "V", "soc", "T1", "T2", "T3", "T4")):
        return {"reason": "missing_channel", "n_pairs": 0}
    t, V = ch["V"]
    I, width = interp_current(t, ch["I"])
    soc = nearest(t, ch["soc"], SOC_MAX_AWAY_S)
    T = np.mean([nearest(t, ch[f"T{i}"], T_MAX_AWAY_S) for i in (1, 2, 3, 4)], axis=0)
    d_t, d_i, d_v, d_s = np.diff(t), np.diff(I), np.diff(V), np.diff(soc)
    with np.errstate(invalid="ignore"):
        use = (d_t > PAIR_DT[0]) & (d_t < PAIR_DT[1]) & (np.abs(d_s) <= MAX_DSOC) & (np.abs(d_i) > MIN_DI) & np.isfinite(d_v) & np.isfinite(T[1:])
    if use.sum() < MIN_PAIRS:
        return {"reason": "few_pairs", "n_pairs": int(use.sum())}
    X = np.c_[d_i[use], np.ones(use.sum())]
    y = d_v[use]
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    mad = np.median(np.abs(e - np.median(e)))
    keep = np.abs(e) < 3 * 1.4826 * mad + 1e-9
    if keep.sum() < MIN_PAIRS:
        return {"reason": "few_pairs", "n_pairs": int(keep.sum())}
    b = np.linalg.lstsq(X[keep], y[keep], rcond=None)[0]
    R = float(b[0] * 1000.0)                      # logged pack current is negative on discharge, so V rises with I
    k = np.where(use)[0][keep] + 1
    return {"reason": "" if R_LIM[0] < R < R_LIM[1] else "R_out_of_range", "n_pairs": int(keep.sum()), "R": R,
            "T": float(T[k].mean()), "soc": float(soc[k].mean()), "lnrms": float(np.log(np.sqrt(np.mean(d_i[k - 1] ** 2)))),
            "dt": float(np.median(d_t[k - 1])), "bracket": float(np.median(width[k]))}


def master_table():
    cols = ["file", "date", "time_start", "ens_outlier_v2", "vreg_R_pack_mohm", "T_pack_mean_avg"]
    return pd.read_csv(os.path.join(REPO, "drive_master.csv"), usecols=cols, dtype=str, encoding="utf-8")


def ambient_means():
    with open(os.path.join(REPO, "ambient_samples.json"), encoding="utf-8") as f:
        A = json.load(f)
    out = {}
    for k, v in A.items():
        s = [x["temperatureC"] for x in (v or {}).get("samples", []) if x.get("temperatureC") is not None] if isinstance(v, dict) else []
        if s:
            out[k] = float(np.mean(s))
    return out


def extract(files):
    m = master_table().set_index("file")
    amb = ambient_means()
    rows = []
    for f in files:
        r = m.loc[f]
        row = {"file": f, "date": r["date"], "time_start": r["time_start"], "vreg": r["vreg_R_pack_mohm"],
               "vreg_T": r["T_pack_mean_avg"], "ambient": amb.get(f, np.nan)}
        flag = str(r["ens_outlier_v2"]).strip()
        p = resolve_raw_any(f)
        if p is None:
            row.update(reason="raw_missing", raw_sha256="")
        else:
            with open(p, "rb") as fh:
                data = fh.read()
            row["raw_sha256"] = hashlib.sha256(data).hexdigest()
            row.update(drive_features(data))
        row["ens_ok"] = flag == "False"
        if flag != "False":
            row["reason"] = "ens_outlier_or_flag_missing"
        row["eligible"] = row["reason"] == ""
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame(columns=["file", "date", "time_start", "reason", "eligible", "ens_ok"])
    for c in ("R", "T", "soc", "lnrms", "dt", "bracket", "ambient", "vreg", "vreg_T", "n_pairs"):
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    df["month"] = (pd.to_datetime(df["date"]) - pd.Timestamp(START)).dt.days / DPM
    return df


# ---------------------------------------------------------------- map

def spline_basis(T, lo, hi):
    """Natural cubic spline (linear beyond lo and hi), interior knots SPL_KNOTS: columns beyond the linear term."""
    knots = np.array([lo, *SPL_KNOTS, hi], float)
    last = knots[-1]
    def d(k):
        return (np.clip(T - k, 0, None) ** 3 - np.clip(T - last, 0, None) ** 3) / (last - k)
    return np.column_stack([(d(k) - d(knots[-2])) / 100.0 for k in knots[:-2]])


def design(df, terms, temp="invT", with_month=True, month=None, spl=None):
    n = len(df)
    T = df["T"].to_numpy(float)
    iT = 1000.0 / (T + 273.15) - 1000.0 / 298.15
    cols, names = [np.ones(n)], ["const"]
    if temp == "invT":
        cols.append(iT)
        names.append("iT")
    elif temp == "linT":
        cols.append((T - 25.0) / 10.0)
        names.append("T")
    else:
        cols.append((T - 25.0) / 10.0)
        names.append("T")
        for j, c in enumerate(spline_basis(T, *spl).T):
            cols.append(c)
            names.append(f"spl{j}")
    if with_month:
        cols.append(df["month"].to_numpy(float) if month is None else np.full(n, float(month)))
        names.append("month")
    for t in terms:
        if t == "iT2" and temp != "invT":
            continue
        cols.append(iT ** 2 if t == "iT2" else df[t].to_numpy(float))
        names.append(t)
    return np.column_stack(cols), names


def day_weights(days):
    s = pd.Series(np.asarray(days))
    return (1.0 / s.map(s.value_counts())).to_numpy(float)


def wls(X, y, w):
    s = np.sqrt(w)
    return np.linalg.lstsq(X * s[:, None], y * s, rcond=None)[0]


def fold_assignment(days):
    u = np.array(sorted(set(days)))
    perm = np.random.default_rng(SEED).permutation(len(u))
    return {d: int(i % K) for d, i in zip(u[perm], range(len(u)))}


def cv_rmse(df, terms, folds):
    y, R = np.log(df["R"].to_numpy(float)), df["R"].to_numpy(float)
    fold = df["date"].map(folds).to_numpy()
    out = []
    for f in sorted(set(fold)):
        tr, te = fold != f, fold == f
        Xtr, _ = design(df[tr], terms)
        Xte, _ = design(df[te], terms)
        wtr, wte = day_weights(df["date"][tr]), day_weights(df["date"][te])
        b = wls(Xtr, y[tr], wtr)
        smear = np.average(np.exp(y[tr] - Xtr @ b), weights=wtr)
        err = R[te] - np.exp(Xte @ b) * smear
        out.append(float(np.sqrt(np.average(err ** 2, weights=wte))))
    return np.array(out)


def choose_terms(df):
    folds = fold_assignment(df["date"])
    subsets = [c for n in range(len(OPTIONAL) + 1) for c in itertools.combinations(OPTIONAL, n)]
    cv = {s: cv_rmse(df, s, folds) for s in subsets}
    best = min(subsets, key=lambda s: cv[s].mean())
    within = []
    for s in subsets:
        d = cv[s] - cv[best]
        if d.mean() <= d.std(ddof=1) / np.sqrt(len(d)) + 1e-12:
            within.append(s)
    chosen = min(within, key=lambda s: (len(s), cv[s].mean()))
    table = [{"terms": list(s), "cvRmseMohm": float(cv[s].mean()), "within1se": s in within} for s in subsets]
    return list(chosen), list(best), table, folds


# ---------------------------------------------------------------- bootstrap

def day_stats(X, y, w, groups):
    u, inv = np.unique(np.asarray(groups), return_inverse=True)
    p = X.shape[1]
    A, b = np.zeros((len(u), p, p)), np.zeros((len(u), p))
    np.add.at(A, inv, w[:, None, None] * X[:, :, None] * X[:, None, :])
    np.add.at(b, inv, (w * y)[:, None] * X)
    return A, b


def boot_beta(X, y, w, groups, nboot=NBOOT, rng=None):
    rng = rng or np.random.default_rng(SEED)
    A, b = day_stats(X, y, w, groups)
    n = len(A)
    C = rng.multinomial(n, np.full(n, 1.0 / n), size=nboot).astype(float)
    AA = np.einsum("bd,dij->bij", C, A)
    bb = C @ b
    try:
        return np.linalg.solve(AA, bb[:, :, None])[:, :, 0]
    except np.linalg.LinAlgError:
        return np.array([np.linalg.lstsq(AA[i], bb[i], rcond=None)[0] for i in range(nboot)])


def iso_week(dates):
    c = pd.to_datetime(pd.Series(np.asarray(dates))).dt.isocalendar()
    return (c["year"].astype(int) * 100 + c["week"].astype(int)).to_numpy()


def score_D(dev, sc, terms, m0, temp="invT", with_month=True, spl=None, cluster="day"):
    """D (log scale): mean over scoring days of the day-mean of ln R observed minus predicted, with a two-sample cluster bootstrap."""
    Xd, names = design(dev, terms, temp, with_month, spl=spl)
    Xs, _ = design(sc, terms, temp, with_month, month=m0, spl=spl)
    yd, ys = np.log(dev["R"].to_numpy(float)), np.log(sc["R"].to_numpy(float))
    wd = day_weights(dev["date"])
    beta = wls(Xd, yd, wd)
    days = sc["date"].to_numpy()
    res = pd.DataFrame(Xs).assign(_y=ys, _d=days).groupby("_d").mean()
    xbar, ybar = res.drop(columns="_y").to_numpy(float), res["_y"].to_numpy(float)
    D = float(np.mean(ybar - xbar @ beta))
    gd = dev["date"].to_numpy() if cluster == "day" else iso_week(dev["date"])
    gs = res.index.to_numpy() if cluster == "day" else iso_week(res.index.to_numpy())
    rng = np.random.default_rng(SEED)
    bb = boot_beta(Xd, yd, wd, gd, rng=rng)
    u, inv = np.unique(gs, return_inverse=True)
    ysum, xsum, cnt = np.zeros(len(u)), np.zeros((len(u), xbar.shape[1])), np.zeros(len(u))
    np.add.at(ysum, inv, ybar)
    np.add.at(xsum, inv, xbar)
    np.add.at(cnt, inv, 1.0)
    C = rng.multinomial(len(u), np.full(len(u), 1.0 / len(u)), size=len(bb)).astype(float)
    draws = (C @ ysum - np.einsum("bj,bj->b", C @ xsum, bb)) / (C @ cnt)
    return {"D": D, "draws": draws, "nDrives": int(len(sc)), "nDays": int(len(res)), "terms": names}


def pct(x):
    return 100.0 * (np.exp(x) - 1.0)


def outcome(res, months_apart, floor=True):
    out = {"nDrives": res["nDrives"], "nDays": res["nDays"]}
    if floor and (res["nDrives"] < FLOOR_DRIVES or res["nDays"] < FLOOR_DAYS):
        out["outcome"] = "not attainable"
        return out
    lo95, lo90, hi90, hi95 = (pct(np.percentile(res["draws"], q)) for q in (2.5, 5, 95, 97.5))
    M = MARGIN_PCT_PER_MONTH * months_apart
    inside = bool(lo90 > -M and hi90 < M)
    name = "higher than the frozen map" if lo95 > 0 else "lower than the frozen map" if hi95 < 0 else "within the margin" if inside else "not resolved"
    out.update(Dpct=pct(res["D"]), ci95pct=[lo95, hi95], ci90pct=[lo90, hi90], marginPct=M, monthsApart=months_apart, ci90InsideMargin=inside, outcome=name)
    return out


# ---------------------------------------------------------------- freeze

def support_limits(dev):
    cell = (np.floor(dev["T"] / 5.0) * 5).astype(int)
    g = dev.groupby(cell).agg(n=("file", "size"), days=("date", "nunique"))
    return {"cells": [int(c) for c in g.index[(g.n >= 10) & (g.days >= 5)]],
            "ranges": {v: [float(np.percentile(dev[v], 1)), float(np.percentile(dev[v], 99))] for v in SUPPORT_VARS}}


def supported(df, sup):
    cell = (np.floor(df["T"] / 5.0) * 5)
    ok = cell.isin(sup["cells"])
    for v, (lo, hi) in sup["ranges"].items():
        ok &= df[v].between(lo, hi)
    return ok


def vreg_frame(df):
    out = df[df["ens_ok"] & df["vreg"].notna() & df["vreg_T"].notna()].copy()
    out["R"], out["T"] = out["vreg"], out["vreg_T"]
    return out


def month_coefficient(d, terms, temp="invT", spl=None):
    X, names = design(d, terms, temp, spl=spl)
    y, w = np.log(d["R"].to_numpy(float)), day_weights(d["date"])
    j = names.index("month")
    b = wls(X, y, w)
    bb = boot_beta(X, y, w, d["date"].to_numpy())[:, j]
    return {"pctPerMonth": pct(b[j]), "ci95pctPerMonth": [pct(np.percentile(bb, 2.5)), pct(np.percentile(bb, 97.5))],
            "nDrives": int(len(d)), "nDays": int(d["date"].nunique())}


def vif(d, terms, name):
    X, names = design(d, terms)
    s = np.sqrt(day_weights(d["date"]))
    Xw = X * s[:, None]
    j = names.index(name)
    others = np.delete(Xw, j, axis=1)
    resid = Xw[:, j] - others @ np.linalg.lstsq(others, Xw[:, j], rcond=None)[0]
    mean = np.average(X[:, j], weights=s ** 2)
    total = float(np.sum((s * (X[:, j] - mean)) ** 2))
    return total / float(resid @ resid)


def freeze():
    m = master_table()
    df = extract(list(m["file"]))
    if (df["reason"] == "raw_missing").any():
        raise SystemExit(f"M948: {int((df['reason'] == 'raw_missing').sum())} drives have no raw file; nothing is frozen")
    dev = df[df["eligible"]].reset_index(drop=True)
    terms, best, table, folds = choose_terms(dev)
    X, names = design(dev, terms)
    y, w = np.log(dev["R"].to_numpy(float)), day_weights(dev["date"])
    beta = wls(X, y, w)
    bb = boot_beta(X, y, w, dev["date"].to_numpy())
    m0 = float(np.average(dev["month"], weights=w))
    spl = [float(dev["T"].min()), float(dev["T"].max())]

    csv = os.path.join(OUT, "M948_dev_drives.csv")
    df.to_csv(csv, index=False, encoding="utf-8", lineterminator="\n", float_format="%.12g")
    frz = {
        "milestone": "M948", "spec": "analyses/M948_spec.md", "specSha256": sha_file(os.path.join(OUT, "M948_spec.md")),
        "scriptSha256": sha_file(os.path.abspath(__file__)), "masterMd5": md5_file(os.path.join(REPO, "drive_master.csv")),
        "modules": {f: sha_file(os.path.join(REPO, f)) for f in READER_MODULES}, "sampleBoundsTableSha256": SB.table_sha256(),
        "packages": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__},
        "constants": {"iMaxAwayS": I_MAX_AWAY_S, "socMaxAwayS": SOC_MAX_AWAY_S, "tMaxAwayS": T_MAX_AWAY_S, "pairDtS": PAIR_DT,
                      "minAbsDiA": MIN_DI, "maxAbsDsocPt": MAX_DSOC, "minPairs": MIN_PAIRS, "rLimitsMohm": R_LIM, "seed": SEED, "nBoot": NBOOT},
        "devDrivesCsv": "analyses/M948_dev_drives.csv", "devDrivesCsvSha256": sha_file(csv),
        "nDevDrives": int(len(dev)), "nDevDays": int(dev["date"].nunique()), "devDateRange": [dev["date"].min(), dev["date"].max()],
        "exclusions": {k: int(v) for k, v in df.loc[~df["eligible"], "reason"].value_counts().items()},
        "terms": terms, "designColumns": names, "coefficients": [float(x) for x in beta],
        "coefficientBootSE": [float(x) for x in bb.std(axis=0, ddof=1)],
        "smearing": float(np.average(np.exp(y - X @ beta), weights=w)),
        "heldMonth": m0, "heldDate": str(START + dt.timedelta(days=round(m0 * DPM))),
        "splineBoundaryC": spl, "support": support_limits(dev), "folds": folds,
    }
    write_json(os.path.join(OUT, "M948_freeze.json"), frz)

    curve = {"primary": month_coefficient(dev, terms),
             "S2_packMinusAmbient": month_coefficient(with_dta(dev), terms + ["dTa"]),
             "S3_linearT": month_coefficient(dev, terms, "linT"),
             "S4_spline": month_coefficient(dev, terms, "spline", spl)}
    w_date = float(np.average((dev["month"]), weights=w))
    cold = dev[dev["T"] <= dev["T"].median()]
    days = np.random.default_rng(SEED).permutation(np.array(sorted(cold["date"].unique())))[:40]
    fc = score_D(dev, cold[cold["date"].isin(days)].reset_index(drop=True), terms, m0)
    apart = (dt.date(2027, 3, 1) - START).days / DPM - w_date
    write_json(os.path.join(OUT, "M948_dev_result.json"), {
        "milestone": "M948", "label": "development set, post hoc, descriptive; not for display; resistance proxy, never measured resistance",
        "masterMd5": frz["masterMd5"], "scriptSha256": frz["scriptSha256"],
        "nDrives": frz["nDevDrives"], "nDays": frz["nDevDays"], "medianRmohm": float(dev["R"].median()),
        "terms": terms, "bestCvTerms": best, "cvTable": table, "monthCoefficient": curve,
        "corrMonthT": float(np.corrcoef(dev["month"], dev["T"])[0, 1]),
        "vifMonth": vif(dev, terms, "month"), "vifInvT": vif(dev, terms, "iT"),
        "forecast": {"basis": "40 development days at or below the median pack temperature as a stand-in scoring set; no decision weight",
                     "halfWidth90Pct": float((pct(np.percentile(fc["draws"], 95)) - pct(np.percentile(fc["draws"], 5))) / 2),
                     "marginPct": MARGIN_PCT_PER_MONTH * apart},
    })
    print(json.dumps({"nDrives": frz["nDevDrives"], "nDays": frz["nDevDays"], "terms": terms, "exclusions": frz["exclusions"]}))


def with_dta(df):
    out = df[df["ambient"].notna()].copy()
    out["dTa"] = out["T"] - out["ambient"]
    return out.reset_index(drop=True)


# ---------------------------------------------------------------- score

def git(*args):
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, check=True).stdout


def freeze_commit():
    """(sha, committer time) of the first-parent commit on origin/main that added the freeze (the merge commit)."""
    out = git("log", "origin/main", "--first-parent", "-m", "--diff-filter=A", "--format=%H %cI", "--", "analyses/M948_freeze.json").decode()
    lines = [x.split() for x in out.split("\n") if x.count(" ") == 1]
    if not lines:
        raise SystemExit("M948: the freeze is not on origin/main; nothing can be scored")
    return lines[-1][0], lines[-1][1]


def use_frozen_modules(commit, hashes):
    """Replace every changed reader module by its frozen source from the freeze commit (spec s3: scoring uses the frozen code and bounds)."""
    changed = [f for f, h in hashes.items() if sha_file(os.path.join(REPO, f)) != h]
    for f in changed:
        src = git("show", f"{commit}:{f}")
        if hashlib.sha256(src).hexdigest() != hashes[f]:
            raise SystemExit(f"M948: the frozen source of {f} cannot be recovered")
        mod = types.ModuleType("m948_frozen_" + f[:-3])
        mod.__file__ = os.path.join(REPO, f)
        exec(compile(src.decode("utf-8"), f, "exec"), mod.__dict__)
        if f == "sample_bounds.py":
            globals()["SB"] = mod
        elif f == "soc_spike.py":
            globals()["SS"] = mod
        elif f == "clock_unwrap.py":
            globals()["unwrap_clock"] = mod.unwrap_clock
        else:
            globals()["resolve_raw_any"] = mod.resolve_raw_any
    return changed


def local_naive(iso):
    t = pd.Timestamp(iso)
    return t.tz_convert("Europe/Kyiv").tz_localize(None) if t.tzinfo else t


def apart_months(dev, sc):
    """Months between the day-weighted mean dates of a development set and a scoring set."""
    return float(np.average(sc["month"], weights=day_weights(sc["date"])) - np.average(dev["month"], weights=day_weights(dev["date"])))


def held_month(d):
    return float(np.average(d["month"], weights=day_weights(d["date"])))


def score_tables(frz, dev_all, new_all, freeze_local, final):
    """Pure scoring from the frozen development table and the later drives. An interim run returns D only (spec s4: no verdict)."""
    dev = dev_all[dev_all["eligible"]].reset_index(drop=True)
    terms, m0, spl, sup = frz["terms"], frz["heldMonth"], frz["splineBoundaryC"], frz["support"]
    X, _ = design(dev, terms)
    beta = wls(X, np.log(dev["R"].to_numpy(float)), day_weights(dev["date"]))
    if not np.allclose(beta, frz["coefficients"], rtol=1e-6, atol=1e-8):
        raise SystemExit("M948: the frozen coefficients do not reproduce from the frozen development table")
    start = pd.to_datetime(new_all["date"] + " " + new_all["time_start"])
    groups = {"primary": new_all[start > freeze_local], "secondary": new_all[start <= freeze_local]}
    last = max(new_all["date"]) if len(new_all) else ""
    formal = final or (last >= str(CUTOFF))
    result = {"milestone": "M948", "freezeTimeLocal": str(freeze_local), "status": "formal scoring" if formal else "interim, no verdict", "sets": {}}
    need = [t for t in terms if t != "iT2"]

    def run(d_dev, sc, t, month, floor=True, **kw):
        if len(sc) < 2 or sc["date"].nunique() < 2:
            return {"outcome": "not supported", "nDrives": int(len(sc))}
        return outcome(score_D(d_dev, sc, t, month, **kw), apart_months(d_dev, sc), floor)

    for label, g in groups.items():
        g = g[g["date"] <= str(CUTOFF)]
        el = g[g["eligible"].astype(bool)].reset_index(drop=True)
        ok = el[supported(el, sup)].reset_index(drop=True) if len(el) else el
        entry = {"nIngested": int(len(g)), "nEligible": int(len(el)), "nSupported": int(len(ok)),
                 "exclusions": {str(k): int(v) for k, v in g.loc[~g["eligible"].astype(bool), "reason"].value_counts().items()},
                 "excludedShare": float(1 - len(ok) / len(el)) if len(el) else None}
        result["sets"][label] = entry
        if len(ok) < 2 or ok["date"].nunique() < 2:
            entry["outcome"] = {"outcome": "not attainable", "nDrives": int(len(ok))}
            continue
        prim = run(dev, ok, terms, m0)
        sens = {"S1_noMonth": run(dev, ok, terms, m0, with_month=False),
                "S3_linearT": run(dev, ok, terms, m0, temp="linT"),
                "S4_spline": run(dev, ok, terms, m0, temp="spline", spl=spl),
                "S7_allTerms": run(dev, ok, list(OPTIONAL), m0),
                "S8_weekClusters": run(dev, ok, terms, m0, cluster="week")}
        s2 = with_dta(ok)
        sens["S2_packMinusAmbient"] = run(with_dta(dev), s2, terms + ["dTa"], m0) if len(s2) else {"outcome": "not supported"}
        for name, fast in (("S5_fast", True), ("S5_slow", False)):
            dv = dev[(dev["dt"] < 1.1) == fast].reset_index(drop=True)
            sv = el[(el["dt"] < 1.1) == fast].reset_index(drop=True)
            if len(dv) >= 30 and len(sv):
                sv = sv[supported(sv, support_limits(dv))].reset_index(drop=True)
                sens[name] = run(dv, sv, terms, held_month(dv))
            else:
                sens[name] = {"outcome": "not supported"}
        vd, vs = vreg_frame(dev_all), vreg_frame(g)
        vd = vd.dropna(subset=need).reset_index(drop=True)
        vs = vs.dropna(subset=need)
        vs = vs[supported(vs, sup)].reset_index(drop=True) if len(vs) else vs
        sens["S6_vreg"] = run(vd, vs, terms, held_month(vd))
        if any(sens[k].get("outcome") != prim["outcome"] for k in ("S1_noMonth", "S7_allTerms")):
            prim["qualification"] = "depends on the model form"
        cells = (np.floor(ok["T"] / 5.0) * 5).astype(int)
        Xs, _ = design(ok, terms, month=m0)
        resid = np.log(ok["R"].to_numpy(float)) - Xs @ beta
        by_cell = {}
        for c in sorted(set(cells)):
            sel = (cells == c).to_numpy()
            by_cell[int(c)] = {"n": int(sel.sum()), "meanResidualPct": pct(np.average(resid[sel], weights=day_weights(ok["date"][sel])))}
        entry.update(outcome=prim, sensitivities=sens, byCell=by_cell)
        if not formal:
            keep = ("nDrives", "nDays", "Dpct")
            entry["outcome"] = {k: v for k, v in prim.items() if k in keep}
            entry["sensitivities"] = {n: {k: v for k, v in o.items() if k in keep} for n, o in sens.items()}
    return result


def score(final):
    target = os.path.join(OUT, "M948_score.json")
    if os.path.exists(target):
        with open(target, encoding="utf-8") as f:
            if json.load(f).get("status") == "formal scoring":
                raise SystemExit("M948: the formal scoring has been run; it is scored once")
    with open(os.path.join(OUT, "M948_freeze.json"), encoding="utf-8") as f:
        frz = json.load(f)
    commit, when = freeze_commit()
    if sha_file(os.path.abspath(__file__)) != frz["scriptSha256"]:
        raise SystemExit(f"M948: this script differs from the frozen one; run the version of commit {commit}")
    csv = os.path.join(REPO, frz["devDrivesCsv"])
    if sha_file(csv) != frz["devDrivesCsvSha256"]:
        raise SystemExit("M948: the frozen development table has changed")
    dev_all = pd.read_csv(csv, encoding="utf-8", dtype={"date": str, "time_start": str, "file": str}, keep_default_na=True)
    recomputed = None
    changed = [f for f, h in frz["modules"].items() if sha_file(os.path.join(REPO, f)) != h]
    if changed:                                   # report what the CURRENT modules would give on the development drives, then score with the frozen ones
        now = extract(list(dev_all["file"]))
        a, b = dev_all.set_index("file"), now.set_index("file")
        rel = ((b["R"] - a["R"]).abs() / a["R"])
        recomputed = {"modulesChanged": changed, "nDrivesRdiffersOver0p5pct": int((rel > 0.005).sum()),
                      "eligibilityChanged": int((a["eligible"] != b["eligible"]).sum()), "note": "scored with the frozen modules"}
        use_frozen_modules(commit, frz["modules"])
    m = master_table()
    new = extract([f for f in m["file"] if f not in set(dev_all["file"])])
    missing = int((new["reason"] == "raw_missing").sum()) if len(new) else 0
    if missing:
        raise SystemExit(f"M948: {missing} later drives have no raw file; nothing is scored")
    res = score_tables(frz, dev_all, new, local_naive(when), final)
    res.update(freezeCommit=commit, moduleRecheck=recomputed, masterMd5=md5_file(os.path.join(REPO, "drive_master.csv")),
               manualCheck="spec s8: confirm that the logger's current and voltage PID definitions and polling profile are unchanged")
    write_json(target, res)
    print(json.dumps({"status": res["status"], "sets": {k: v.get("outcome") for k, v in res["sets"].items()}}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["freeze", "score"])
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "freeze":
        if os.path.exists(os.path.join(OUT, "M948_freeze.json")) and subprocess.run(
                ["git", "cat-file", "-e", "origin/main:analyses/M948_freeze.json"], cwd=REPO, capture_output=True).returncode == 0:
            raise SystemExit("M948: already frozen on main; a refit is a new version")
        freeze()
    else:
        score(a.final)


if __name__ == "__main__":
    main()
