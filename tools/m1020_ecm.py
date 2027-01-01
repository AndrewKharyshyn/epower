#!/usr/bin/env python3
"""M1020 (spec analyses/M1020_spec.md Rev 1): registered secondary circuit-model resistance estimator.

  python tools/m1020_ecm.py freeze            # development set: M1020_dev_drives.csv, M1020_freeze.json, M1020_dev_result.json
  python tools/m1020_ecm.py score [--final]   # later drives, once, data to 2027-05-11: analyses/M1020_score.json

A model-derived estimator, never measured resistance. No payload key, no dashboard change.
"""
import argparse, datetime as dt, hashlib, itertools, json, os, subprocess, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import m948_r_map as M                           # noqa: E402  (readers, quarantine, map and bootstrap of M948)

REPO, OUT = M.REPO, M.OUT
TAU, TAU2 = 10.0, 80.0
GAP_S, SETTLE_S, LP_STEP_CAP_S = 5.0, 30.0, 60.0
MIN_SAMPLES, MIN_SPAN_S, MIN_HALF = 300, 480.0, 150
BASE_TERMS = ("dt",)                              # always in the map, beside 1/T and month
OPTIONAL = ("iT2", "soc", "lnrms")
CADENCE_SPLIT_S = 1.1
MODULES = M.READER_MODULES + ("tools/m948_r_map.py",)


def segments(t):
    """Index of the first sample of each unbroken stretch of the current channel."""
    return np.r_[0, np.where(np.diff(t) > GAP_S)[0] + 1]


def charge_ah(t, i):
    d = np.diff(t)
    step = np.where(d > GAP_S, 0.0, d * (i[1:] + i[:-1]) / 2.0)
    return np.r_[0.0, np.cumsum(step)] / 3600.0


def lowpass(t, x, tau):
    y = np.empty_like(x)
    y[0] = x[0]
    d = np.diff(t)
    g = np.exp(-np.minimum(d, LP_STEP_CAP_S) / tau)
    for k in range(1, len(x)):
        y[k] = x[k] if d[k - 1] > GAP_S else g[k - 1] * y[k - 1] + (1 - g[k - 1]) * x[k]
    return y


def solve(cols, v, rows=None):
    """Least squares with one trimming pass; None if the design is rank deficient."""
    X = np.column_stack(cols)
    if rows is not None:
        X, v = X[rows], v[rows]
    if len(v) <= X.shape[1] or np.linalg.matrix_rank(X) < X.shape[1]:
        return None
    b = np.linalg.lstsq(X, v, rcond=None)[0]
    e = v - X @ b
    keep = np.abs(e) < 4 * 1.4826 * np.median(np.abs(e)) + 1e-9
    if keep.sum() <= X.shape[1] or np.linalg.matrix_rank(X[keep]) < X.shape[1]:
        return None
    return np.linalg.lstsq(X[keep], v[keep], rcond=None)[0]


def fit_channels(ch):
    """Per-drive R0 (mOhm, column 'R') and covariates from quarantined channels, or {'reason': ...}."""
    need = ("I", "V", "soc", "T1", "T2", "T3", "T4")
    if any(c not in ch or len(ch[c][0]) < 2 for c in need):
        return {"reason": "missing_channel", "n_samples": 0}
    ti, cur = ch["I"]
    u = np.r_[True, np.diff(ti) > 0]
    ti, cur = ti[u], cur[u]
    if len(ti) < 2:
        return {"reason": "missing_channel", "n_samples": 0}
    tv, volt = ch["V"]
    i_v, width = M.interp_current(tv, (ti, cur))
    soc = M.nearest(tv, ch["soc"], M.SOC_MAX_AWAY_S)
    temp = np.mean([M.nearest(tv, ch[f"T{k}"], M.T_MAX_AWAY_S) for k in (1, 2, 3, 4)], axis=0)
    starts = ti[segments(ti)]
    last_reset = starts[np.clip(np.searchsorted(starts, tv, side="right") - 1, 0, None)]
    use = np.isfinite(i_v) & np.isfinite(soc) & np.isfinite(temp) & (tv - last_reset >= SETTLE_S)
    n = int(use.sum())
    if n < MIN_SAMPLES or tv[use][-1] - tv[use][0] < MIN_SPAN_S:
        return {"reason": "short", "n_samples": n}
    t, v = tv[use], volt[use]
    q = np.interp(t, ti, charge_ah(ti, cur))
    hours = (t - t.mean()) / 3600.0
    i = i_v[use]
    lp1 = np.interp(t, ti, lowpass(ti, cur, TAU))
    lp2 = np.interp(t, ti, lowpass(ti, cur, TAU2))
    base = [np.ones(n), q - q.mean(), hours, i]
    b = solve(base + [lp1], v)
    if b is None:
        return {"reason": "rank_deficient", "n_samples": n}
    out = {"n_samples": n, "R": float(b[3] * 1000), "R1": float(b[4] * 1000), "R0plusR1": float((b[3] + b[4]) * 1000),
           "T": float(temp[use].mean()), "soc": float(soc[use].mean()), "lnrms": float(np.log(np.sqrt(np.mean(i ** 2)))),
           "dt": float(np.median(np.diff(t))), "bracket": float(np.median(width[use]))}
    b2 = solve(base + [lp1, lp2], v)
    bs = solve(base, v)
    out["R_2rc"] = float(b2[3] * 1000) if b2 is not None else np.nan
    out["R_static"] = float(bs[3] * 1000) if bs is not None else np.nan
    half = ((t - t[0]) // 300).astype(int) % 2 == 0
    for name, rows in (("a", half), ("b", ~half)):
        h = solve(base + [lp1], v, rows) if rows.sum() >= MIN_HALF else None
        out[f"R0_{name}"] = float(h[3] * 1000) if h is not None else np.nan
        out[f"R1_{name}"] = float(h[4] * 1000) if h is not None else np.nan
    out["reason"] = "" if M.R_LIM[0] < out["R"] < M.R_LIM[1] else "R_out_of_range"
    return out


def extract(files):
    m = M.master_table().set_index("file")
    rows = []
    for f in files:
        r = m.loc[f]
        row = {"file": f, "date": r["date"], "time_start": r["time_start"]}
        p = M.resolve_raw_any(f)
        if p is None:
            row.update(reason="raw_missing", raw_sha256="")
        else:
            with open(p, "rb") as fh:
                data = fh.read()
            row["raw_sha256"] = hashlib.sha256(data).hexdigest()
            row.update(fit_channels(M.read_channels(data)))
        if str(r["ens_outlier_v2"]).strip() != "False" and row["reason"] != "raw_missing":
            row["reason"] = "ens_outlier_or_flag_missing"
        row["eligible"] = row["reason"] == ""
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        df = pd.DataFrame(columns=["file", "date", "time_start", "reason", "eligible"])
    for c in ("R", "R1", "R0plusR1", "R_2rc", "R_static", "R0_a", "R0_b", "R1_a", "R1_b", "T", "soc", "lnrms", "dt", "bracket", "n_samples"):
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    df["month"] = (pd.to_datetime(df["date"]) - pd.Timestamp(M.START)).dt.days / M.DPM
    return df


def choose_terms(dev):
    folds = M.fold_assignment(dev["date"])
    subsets = [c for n in range(len(OPTIONAL) + 1) for c in itertools.combinations(OPTIONAL, n)]
    cv = {s: M.cv_rmse(dev, BASE_TERMS + s, folds) for s in subsets}
    best = min(subsets, key=lambda s: cv[s].mean())
    within = []
    for s in subsets:
        d = cv[s] - cv[best]
        if d.mean() <= d.std(ddof=1) / np.sqrt(len(d)) + 1e-12:
            within.append(s)
    chosen = min(within, key=lambda s: (len(s), cv[s].mean()))
    table = [{"terms": list(BASE_TERMS + s), "cvRmseMohm": float(cv[s].mean()), "within1se": s in within} for s in subsets]
    return list(BASE_TERMS + chosen), table, folds


def repeatability(dev, a, b):
    d = dev[[a, b]].dropna()
    if len(d) < 3:
        return {"nDrives": int(len(d))}
    rel = (d[a] - d[b]).abs() / ((d[a].abs() + d[b].abs()) / 2)
    return {"nDrives": int(len(d)), "correlation": float(np.corrcoef(d[a], d[b])[0, 1]), "medianRelDiffPct": float(100 * rel.median())}


def freeze():
    with open(os.path.join(OUT, "M948_dev_drives.csv"), encoding="utf-8") as fh:
        m948 = pd.read_csv(fh, dtype={"file": str, "date": str})
    df = extract(list(m948["file"]))
    if (df["reason"] == "raw_missing").any():
        raise SystemExit("M1020: development drives have no raw file; nothing is frozen")
    dev = df[df["eligible"]].reset_index(drop=True)
    terms, table, folds = choose_terms(dev)
    X, names = M.design(dev, terms)
    y, w = np.log(dev["R"].to_numpy(float)), M.day_weights(dev["date"])
    beta = M.wls(X, y, w)
    bb = M.boot_beta(X, y, w, dev["date"].to_numpy())
    m0 = float(np.average(dev["month"], weights=w))
    csv = os.path.join(OUT, "M1020_dev_drives.csv")
    df.to_csv(csv, index=False, encoding="utf-8", lineterminator="\n", float_format="%.12g")
    frz = {
        "milestone": "M1020", "spec": "analyses/M1020_spec.md", "specSha256": M.sha_file(os.path.join(OUT, "M1020_spec.md")),
        "scriptSha256": M.sha_file(os.path.abspath(__file__)), "masterMd5": M.md5_file(os.path.join(REPO, "drive_master.csv")),
        "modules": {f: M.sha_file(os.path.join(REPO, f)) for f in MODULES}, "sampleBoundsTableSha256": M.SB.table_sha256(),
        "packages": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__},
        "constants": {"tauS": TAU, "tau2S": TAU2, "gapS": GAP_S, "settleS": SETTLE_S, "iMaxAwayS": M.I_MAX_AWAY_S,
                      "minSamples": MIN_SAMPLES, "minSpanS": MIN_SPAN_S, "rLimitsMohm": M.R_LIM, "seed": M.SEED, "nBoot": M.NBOOT},
        "devDrivesCsv": "analyses/M1020_dev_drives.csv", "devDrivesCsvSha256": M.sha_file(csv),
        "nSourceList": int(len(df)), "nDevDrives": int(len(dev)), "nDevDays": int(dev["date"].nunique()),
        "devDateRange": [dev["date"].min(), dev["date"].max()],
        "exclusions": {k: int(v) for k, v in df.loc[~df["eligible"], "reason"].value_counts().items()},
        "terms": terms, "designColumns": names, "coefficients": [float(x) for x in beta],
        "coefficientBootSE": [float(x) for x in bb.std(axis=0, ddof=1)],
        "heldMonth": m0, "heldDate": str(M.START + dt.timedelta(days=round(m0 * M.DPM))),
        "support": M.support_limits(dev), "folds": folds,
    }
    M.write_json(os.path.join(OUT, "M1020_freeze.json"), frz)

    common = dev.merge(m948[m948["eligible"].astype(bool)][["file", "R"]].rename(columns={"R": "Rpair"}), on="file")
    cold = dev[dev["T"] <= dev["T"].median()]
    days = np.random.default_rng(M.SEED).permutation(np.array(sorted(cold["date"].unique())))[:40]
    fc = M.score_D(dev, cold[cold["date"].isin(days)].reset_index(drop=True), terms, m0)
    apart = (dt.date(2027, 3, 1) - M.START).days / M.DPM - m0
    M.write_json(os.path.join(OUT, "M1020_dev_result.json"), {
        "milestone": "M1020", "label": "development set, descriptive; not for display; model-derived, never measured resistance",
        "masterMd5": frz["masterMd5"], "scriptSha256": frz["scriptSha256"], "nDrives": frz["nDevDrives"], "nDays": frz["nDevDays"],
        "medianR0mohm": float(dev["R"].median()), "medianR1mohm": float(dev["R1"].median()), "terms": terms, "cvTable": table,
        "splitHalf": {"R0": repeatability(dev, "R0_a", "R0_b"), "R1": repeatability(dev, "R1_a", "R1_b"),
                      "R0plusR1": repeatability(dev.assign(s_a=dev.R0_a + dev.R1_a, s_b=dev.R0_b + dev.R1_b), "s_a", "s_b")},
        "m948CommonDrives": {"nDrives": int(len(common)), "nDays": int(common["date"].nunique()),
                             "medianRpairMohm": float(common["Rpair"].median()),
                             "corrLnR": float(np.corrcoef(np.log(common["R"]), np.log(common["Rpair"]))[0, 1])},
        "forecast": {"basis": "40 development days at or below the median pack temperature as a stand-in scoring set; no decision weight",
                     "halfWidth90Pct": float((M.pct(np.percentile(fc["draws"], 95)) - M.pct(np.percentile(fc["draws"], 5))) / 2),
                     "marginPct": M.MARGIN_PCT_PER_MONTH * apart},
    })
    print(json.dumps({"nDrives": frz["nDevDrives"], "nDays": frz["nDevDays"], "terms": terms, "exclusions": frz["exclusions"]}))


def run_one(dev, sc, terms, month, **kw):
    if len(sc) < 2 or sc["date"].nunique() < 2 or len(dev) < 30:
        return {"outcome": "not supported", "nDrives": int(len(sc))}
    return M.outcome(M.score_D(dev, sc, terms, month, **kw), M.apart_months(dev, sc))


def as_quantity(df, column):
    """The frame with another resistance column as the response, limited to the physical range."""
    out = df.copy()
    out["R"] = out[column]
    return out[(out["R"] > M.R_LIM[0]) & (out["R"] < M.R_LIM[1])].reset_index(drop=True)


def score_tables(frz, dev_all, new_all, freeze_local):
    dev = dev_all[dev_all["eligible"].astype(bool)].reset_index(drop=True)
    terms, m0, sup = frz["terms"], frz["heldMonth"], frz["support"]
    X, _ = M.design(dev, terms)
    beta = M.wls(X, np.log(dev["R"].to_numpy(float)), M.day_weights(dev["date"]))
    if not np.allclose(beta, frz["coefficients"], rtol=1e-6, atol=1e-8):
        raise SystemExit("M1020: the frozen coefficients do not reproduce from the frozen development table")
    start = pd.to_datetime(new_all["date"] + " " + new_all["time_start"])
    groups = {"primary": new_all[start > freeze_local], "secondary": new_all[start <= freeze_local]}
    result = {"milestone": "M1020", "status": "formal scoring", "control": "secondary, not alpha-controlled", "freezeTimeLocal": str(freeze_local), "sets": {}}
    for label, g in groups.items():
        g = g[g["date"] <= str(M.CUTOFF)]
        el = g[g["eligible"].astype(bool)].reset_index(drop=True)
        ok = el[M.supported(el, sup)].reset_index(drop=True) if len(el) else el
        entry = {"nIngested": int(len(g)), "nEligible": int(len(el)), "nSupported": int(len(ok)),
                 "exclusions": {str(k): int(v) for k, v in g.loc[~g["eligible"].astype(bool), "reason"].value_counts().items()}}
        result["sets"][label] = entry
        if len(ok) < 2 or ok["date"].nunique() < 2:
            entry["outcome"] = {"outcome": "not attainable", "nDrives": int(len(ok))}
            continue
        prim = run_one(dev, ok, terms, m0)
        sens = {"S1_noMonth": run_one(dev, ok, terms, m0, with_month=False),
                "S5_weekClusters": run_one(dev, ok, terms, m0, cluster="week")}
        for name, fast in (("S2_fast", True), ("S2_slow", False)):
            dv = dev[(dev["dt"] < CADENCE_SPLIT_S) == fast].reset_index(drop=True)
            sv = el[(el["dt"] < CADENCE_SPLIT_S) == fast].reset_index(drop=True)
            if len(dv) >= 30 and len(sv):
                sv = sv[M.supported(sv, M.support_limits(dv))].reset_index(drop=True)
                sens[name] = run_one(dv, sv, terms, M.held_month(dv))
            else:
                sens[name] = {"outcome": "not supported"}
        for name, column in (("S3_twoRC", "R_2rc"), ("S4_static", "R_static")):
            dv, sv = as_quantity(dev, column), as_quantity(ok, column)
            sens[name] = run_one(dv, sv, terms, M.held_month(dv))
        checks = [sens["S1_noMonth"], sens["S3_twoRC"]] + [sens[k] for k in ("S2_fast", "S2_slow") if sens[k]["outcome"] != "not supported"]
        if prim["outcome"] != "not attainable" and any(c["outcome"] != prim["outcome"] for c in checks):
            prim["qualification"] = "depends on the model form"
        if "not supported" not in (sens["S2_fast"]["outcome"], sens["S2_slow"]["outcome"]) and sens["S2_fast"]["outcome"] != sens["S2_slow"]["outcome"]:
            prim["cadenceNote"] = "fast and slow logger cadences give different outcomes"
        entry.update(outcome=prim, sensitivities=sens)
    return result


def freeze_commit():
    out = M.git("log", "origin/main", "--first-parent", "-m", "--diff-filter=A", "--format=%H %cI", "--", "analyses/M1020_freeze.json").decode()
    lines = [x.split() for x in out.split("\n") if x.count(" ") == 1]
    if not lines:
        raise SystemExit("M1020: the freeze is not on origin/main; nothing can be scored")
    return lines[-1][0], lines[-1][1]


def score(final):
    target = os.path.join(OUT, "M1020_score.json")
    if os.path.exists(target):
        raise SystemExit("M1020: the scoring has been run; it is scored once")
    with open(os.path.join(OUT, "M1020_freeze.json"), encoding="utf-8") as fh:
        frz = json.load(fh)
    # no interim value of D (spec s1): refuse before reading any later drive
    last = max(M.master_table()["date"])
    if not (final or last >= str(M.CUTOFF)):
        raise SystemExit(f"M1020: data end {last}; scored once at {M.CUTOFF} (or --final at the last ingestion of the project)")
    commit, when = freeze_commit()
    if M.sha_file(os.path.abspath(__file__)) != frz["scriptSha256"] or any(
            M.sha_file(os.path.join(REPO, f)) != h for f, h in frz["modules"].items()):
        raise SystemExit(f"M1020: the script or a reader module differs from the frozen one; run the versions of commit {commit}")
    csv = os.path.join(REPO, frz["devDrivesCsv"])
    if M.sha_file(csv) != frz["devDrivesCsvSha256"]:
        raise SystemExit("M1020: the frozen development table has changed")
    dev_all = pd.read_csv(csv, encoding="utf-8", dtype={"date": str, "time_start": str, "file": str})
    new = extract([f for f in M.master_table()["file"] if f not in set(dev_all["file"])])
    if len(new) and (new["reason"] == "raw_missing").any():
        raise SystemExit("M1020: later drives have no raw file; nothing is scored")
    res = score_tables(frz, dev_all, new, M.local_naive(when))
    res.update(freezeCommit=commit, masterMd5=M.md5_file(os.path.join(REPO, "drive_master.csv")),
               manualCheck="spec s5: confirm that the logger's current and voltage definitions and polling profile are unchanged")
    M.write_json(target, res)
    print(json.dumps({k: v.get("outcome") for k, v in res["sets"].items()}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["freeze", "score"])
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "freeze":
        if subprocess.run(["git", "cat-file", "-e", "origin/main:analyses/M1020_freeze.json"], cwd=REPO, capture_output=True).returncode == 0:
            raise SystemExit("M1020: already frozen on main; a refit is a new version")
        freeze()
    else:
        score(a.final)


if __name__ == "__main__":
    main()
