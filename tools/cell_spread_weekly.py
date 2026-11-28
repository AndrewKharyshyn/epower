#!/usr/bin/env python3
"""M798 (analyses/M798_spec.md Rev 2): weekly medians of the adjusted loaded p95 cell-spread series (master column cell_spread_loaded_p95_adj_mv, the M15 adjustment to 25 C and the median peak discharge
current) with two fits to the PER-DRIVE series (L: y ~ months; S: y ~ months + step at 2026-10-01, the post hoc date, fixed), as a tracked frame sidecar cell_spread_weekly_frame.csv and the additive payload
block S.cellSpreadWeekly. Primary interval = TWO-STAGE day-clustered percentile bootstrap (each draw refits the first stage by OLS, recomputes I_ref and the adjusted values, then fits L and S; 4000 draws, seed 42);
sensitivities: week-block two-stage bootstrap, first stage refitted on pre-step drives only. Control G2: the conditional day bootstrap of L reproduces S.cellHealthTrend (olsSlopeMvPerMo and ci95).
STOP (exit 2) on an identity miss. Usage: python tools/cell_spread_weekly.py [--rebuild] [--check] [--dry-run]   (--check imports no heavy module: numpy and pandas only)"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd

ARR = os.path.join(ROOT, "summary_arrays.json")
SIDECAR = os.path.join(ROOT, "cell_spread_weekly_frame.csv")
STEP_DATE = "2026-10-01"
T_REF, MONTH_D = 25.0, 30.4375
NB, SEED = 4000, 42
THIN_DRIVES, THIN_DAYS, SUPPORT_ONLY_BELOW, CHART_FLOOR_WEEKS = 10, 5, 3, 10
SPEC_REV = "analyses/M798_spec.md Rev 2"
COLS = ["date", "T", "I", "y", "adj"]


# ---------------------------------------------------------------- pure kernels (unit-tested)
def ols_slope(x, y):
    A = np.vstack([x, np.ones_like(x)]).T
    return float(np.linalg.lstsq(A, y, rcond=None)[0][0])


def fit_L(months, adj):
    return ols_slope(months, adj)


def fit_S(months, step, adj):
    """y ~ months + step (+ intercept); returns (months slope, step term)."""
    A = np.column_stack([months, step, np.ones_like(months)])
    b = np.linalg.lstsq(A, adj, rcond=None)[0]
    return float(b[0]), float(b[1])


def first_stage(T, I, y, fit_mask=None):
    """OLS spread ~ b0 + bT*T + bI*I on the rows of fit_mask (all rows if None); returns the adjusted value of EVERY row: prediction at (T_REF, I_ref) + the row's residual, I_ref = median I of the fit rows (the M15 rule)."""
    m = np.ones(len(y), bool) if fit_mask is None else fit_mask
    X = np.column_stack([np.ones(len(y)), T, I])
    beta = np.linalg.lstsq(X[m], y[m], rcond=None)[0]
    Iref = float(np.median(I[m]))
    return beta[0] + beta[1] * T_REF + beta[2] * Iref + (y - X @ beta), beta, Iref


def groups(labels):
    u, inv = np.unique(np.asarray(labels), return_inverse=True)
    return [np.where(inv == k)[0] for k in range(len(u))]


def boot_idx(groups_, rng):
    pick = rng.choice(len(groups_), size=len(groups_), replace=True)
    return np.concatenate([groups_[k] for k in pick])


def iso_week_labels(dates):
    iso = pd.to_datetime(pd.Series(dates)).dt.isocalendar()
    return (iso["year"].astype(int) * 100 + iso["week"].astype(int)).values


def week_table(df):
    """ISO-week medians of the adjusted series with drives and days per week; thin = fewer than THIN_DRIVES drives or THIN_DAYS days; support-only = fewer than SUPPORT_ONLY_BELOW drives."""
    d = pd.to_datetime(df["date"])
    wk = iso_week_labels(df["date"])
    rows = []
    for w in sorted(set(wk)):
        sel = wk == w
        n, days = int(sel.sum()), int(d[sel].dt.date.nunique())
        start = (d[sel].min() - pd.Timedelta(days=int(d[sel].min().weekday()))).date().isoformat()
        sup = n < SUPPORT_ONLY_BELOW
        rows.append({"weekStart": start, "n": n, "days": days, "median": None if sup else round(float(df.loc[sel, "adj"].median()), 2), "thin": bool(n < THIN_DRIVES or days < THIN_DAYS), "supportOnly": bool(sup)})
    return rows


def boot_fits(df, step_flag, months, labels, nb=NB, seed=SEED, pre_only=False):
    """two-stage bootstrap of the L slope, the S months slope and the S step term, resampling whole clusters (days or ISO weeks)."""
    T, I, y = df["T"].values, df["I"].values, df["y"].values
    g = groups(labels)
    rng = np.random.default_rng(seed)
    out = {"L": [], "Sm": [], "Ss": []}
    for _ in range(nb):
        idx = boot_idx(g, rng)
        fm = (step_flag[idx] == 0) if pre_only else None
        if pre_only and fm.sum() < 20:
            continue
        adj, _, _ = first_stage(T[idx], I[idx], y[idx], fm)
        out["L"].append(fit_L(months[idx], adj))
        s, st = fit_S(months[idx], step_flag[idx], adj)
        out["Sm"].append(s); out["Ss"].append(st)
    return {k: [round(float(np.percentile(v, 2.5)), 2), round(float(np.percentile(v, 97.5)), 2)] for k, v in out.items()}, len(out["L"])


def cond_day_ci(months, adj, days, nb=NB, seed=SEED):
    """the cellHealthTrend protocol (G2): the stored adjusted series held fixed, whole days drawn with rng.choice over the unique days."""
    uniq = np.unique(days)
    rng = np.random.default_rng(seed)
    sl = []
    for _ in range(nb):
        samp = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([np.where(days == dd)[0] for dd in samp])
        sl.append(ols_slope(months[idx], adj[idx]))
    return [round(float(np.percentile(sl, 2.5)), 2), round(float(np.percentile(sl, 97.5)), 2)]


# ---------------------------------------------------------------- sidecar
def _as_bool(s):
    return s.map(lambda x: x is True or str(x).strip().lower() == "true").astype(bool)


def build_frame():
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    d = dm[~_as_bool(dm["ens_outlier_v2"])].copy()
    d = d.dropna(subset=["cell_spread_loaded_p95_adj_mv", "date"])
    f = pd.DataFrame({"date": pd.to_datetime(d["date"]).dt.date.astype(str), "T": d["T_pack_mean_avg"].values, "I": d["peak_I_discharge"].values,
                      "y": d["cell_spread_loaded_p95_mv"].values, "adj": d["cell_spread_loaded_p95_adj_mv"].values})
    return f.sort_values("date", kind="stable").reset_index(drop=True)


def load_sidecar():
    return pd.read_csv(SIDECAR, keep_default_na=False, na_values=[""])


def write_sidecar(df):
    df.to_csv(SIDECAR, index=False, lineterminator="\n", encoding="utf-8", float_format="%.10g")


# ---------------------------------------------------------------- block
def make_block(f, A, nb=NB):
    miss = []
    d = pd.to_datetime(f["date"])
    months = ((d - d.min()).dt.total_seconds() / (MONTH_D * 86400)).values
    step = (d >= pd.Timestamp(STEP_DATE)).astype(float).values
    adj = f["adj"].values
    days = d.dt.date.values
    dlab, wlab = d.dt.date.astype(str).values, iso_week_labels(f["date"])
    cht = A["cellHealthTrend"]
    L_pt = round(fit_L(months, adj), 2)
    cond = cond_day_ci(months, adj, days, nb)
    if len(f) != cht["n"]:
        miss.append(("frameN", len(f), cht["n"]))
    if abs(L_pt - cht["olsSlopeMvPerMo"]) > 0.005 or any(abs(a - b) > 0.005 for a, b in zip(cond, cht["ci95"])):
        miss.append(("G2", L_pt, cond, cht["olsSlopeMvPerMo"], cht["ci95"]))
    S_pt, S_step = fit_S(months, step, adj)
    # unrounded intercepts for the drawn lines
    A_L = np.vstack([months, np.ones_like(months)]).T; bL = np.linalg.lstsq(A_L, adj, rcond=None)[0]
    A_S = np.column_stack([months, step, np.ones_like(months)]); bS = np.linalg.lstsq(A_S, adj, rcond=None)[0]
    ci_day, ok_day = boot_fits(f, step, months, dlab, nb)
    ci_wk, ok_wk = boot_fits(f, step, months, wlab, nb)
    pre = (step == 0)
    adj_pre, beta_pre, Iref_pre = first_stage(f["T"].values, f["I"].values, f["y"].values, pre)
    Lp, (Sp, Sp_step) = fit_L(months, adj_pre), fit_S(months, step, adj_pre)
    ci_pre, ok_pre = boot_fits(f, step, months, dlab, nb, pre_only=True)
    tpre = f.loc[pre, "T"]
    outside = int(((f["T"] < tpre.min()) | (f["T"] > tpre.max())).sum())
    wk = week_table(f)
    firstD, lastD = d.min(), d.max()

    def line(model, k):
        t0 = firstD
        m_at = lambda ds: (pd.Timestamp(ds) - t0).total_seconds() / (MONTH_D * 86400)
        if model == "L":
            return [{"date": str(firstD.date()), "y": round(float(bL[0] * 0 + bL[1] + bL[0] * m_at(firstD)), 2)}, {"date": str(lastD.date()), "y": round(float(bL[1] + bL[0] * m_at(lastD)), 2)}]
        pre_end = pd.Timestamp(STEP_DATE)
        return {"pre": [{"date": str(firstD.date()), "y": round(float(bS[2] + bS[0] * m_at(firstD)), 2)}, {"date": STEP_DATE, "y": round(float(bS[2] + bS[0] * m_at(pre_end)), 2)}],
                "post": [{"date": STEP_DATE, "y": round(float(bS[2] + bS[1] + bS[0] * m_at(pre_end)), 2)}, {"date": str(lastD.date()), "y": round(float(bS[2] + bS[1] + bS[0] * m_at(lastD)), 2)}]}
    nonthin = sum(1 for w in wk if not w["thin"])
    block = {"_provenance": "GENERATED by tools/cell_spread_weekly.py (M798). Do not hand-edit.", "schemaVersion": 1, "specRev": SPEC_REV,
             "definition": "weekly median (ISO week of the drive date) of the adjusted loaded p95 cell-voltage spread, mV: the master column cell_spread_loaded_p95_adj_mv = the M15 OLS adjustment of the loaded p95 spread for pack temperature and peak discharge current, evaluated at 25 C and the median peak discharge current, plus the drive's residual; the adjustment coefficients were fitted once on the whole master period that is then trended. Spread from logged cell voltages (min and max cell are timestamped separately).",
             "reference": {"tRefC": T_REF, "iRefNote": "median peak discharge current of the master (M15)"},
             "frame": {"n": int(len(f)), "days": int(len(set(days))), "weeks": len(wk), "firstDate": str(firstD.date()), "lastDate": str(lastD.date()), "exclusion": "ens_outlier_v2 (NaN-safe), adjusted value present"},
             "weeks": wk, "chartFloor": {"nonThinWeeks": nonthin, "required": CHART_FLOOR_WEEKS, "drawChart": bool(nonthin >= CHART_FLOOR_WEEKS)},
             "thresholds": {"thinDrives": THIN_DRIVES, "thinDays": THIN_DAYS, "supportOnlyBelowDrives": SUPPORT_ONLY_BELOW},
             "stepDate": STEP_DATE, "stepDateNote": "chosen after viewing the data, fixed, never re-picked (M573)",
             "fits": {"L": {"slopeMvPerMonth": L_pt, "ci95TwoStageDay": ci_day["L"], "ci95TwoStageWeekBlock": ci_wk["L"], "formula": "adjusted y ~ months"},
                      "S": {"slopeMvPerMonth": round(S_pt, 2), "ci95TwoStageDay": ci_day["Sm"], "ci95TwoStageWeekBlock": ci_wk["Sm"], "stepMv": round(S_step, 2), "stepCi95TwoStageDay": ci_day["Ss"], "stepCi95TwoStageWeekBlock": ci_wk["Ss"], "formula": "adjusted y ~ months + step (1 from the step date)"},
                      "lines": {"L": line("L", 0), "S": line("S", 0)}, "monthsDefinition": "days from the first drive of the frame / 30.4375",
                      "bootstrap": {"method": "two-stage: each draw resamples whole clusters, refits the first-stage OLS (T, peak current), recomputes I_ref and the adjusted values, then fits L and S", "draws": nb, "seed": SEED, "drawsKeptDay": ok_day, "drawsKeptWeek": ok_wk, "nDays": int(len(set(days))), "nWeeks": int(len(set(wlab)))}},
             "preStepFirstStage": {"label": "sensitivity: first stage fitted on drives dated before the step date only", "nPreStep": int(pre.sum()), "L": {"slopeMvPerMonth": round(Lp, 2), "ci95TwoStageDay": ci_pre["L"]}, "S": {"slopeMvPerMonth": round(Sp, 2), "ci95TwoStageDay": ci_pre["Sm"], "stepMv": round(Sp_step, 2), "stepCi95TwoStageDay": ci_pre["Ss"]},
                                   "nOutsidePreStepTRange": outside, "preStepTRangeC": [round(float(tpre.min()), 1), round(float(tpre.max()), 1)], "drawsKept": ok_pre},
             "control": {"cellHealthTrendOlsSlope": cht["olsSlopeMvPerMo"], "cellHealthTrendCi95": cht["ci95"], "reproducedSlope": L_pt, "reproducedConditionalCi95": cond, "toleranceMv": 0.005},
             "authoritative": {"object": "degradationTrends.cellSpread", "note": "L and S here are fits to the adjusted series (a two-stage estimand: the first stage has no time term, so the adjustment can absorb part of the variation that moves with time, for example season); they are not the covariate models M0 to M5 of cellSpreadStep and are not the authoritative cell-spread trend"},
             "reconciliation": {"identityMisses": len(miss), "identityOk": not miss},
             "provenance": {"driveMasterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest() if os.path.exists("drive_master.csv") else None,
                            "sidecar": {"file": "cell_spread_weekly_frame.csv", "sha256": hashlib.sha256(open(SIDECAR, "rb").read()).hexdigest(), "rows": int(len(f))}},
             "limits": ["a fit to a model-adjusted series; the adjustment and the fit share the same period", "the step date was chosen after viewing the data; the fitted step is conditional on that date and not adjusted for selection", "weekly medians are descriptive; the fits use the per-drive series",
                        "no test between L and S is shown; a slope or step interval that includes zero says only that the interval includes zero", "not a battery-life or health statement"]}
    return json.loads(json.dumps(block, default=float)), miss


def splice(block):
    A2 = json.load(open(ARR, encoding="utf-8"))
    skip = ("cellSpreadWeekly", "_artifactStamps")
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in skip}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != "cellSpreadWeekly"}
    A2["cellSpreadWeekly"] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=block["provenance"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M798: computed by tools/cell_spread_weekly.py from the master adjusted cell-spread column; additive, no published value recomputed; not M299-reproducible.", upstreamHashes={"driveMasterMd5": block["provenance"]["driveMasterMd5"]})
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"]["cellSpreadWeekly"] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in skip}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != "cellSpreadWeekly"}
    with open(ARR, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(A2, fh, ensure_ascii=False, indent=1)


def main():
    A = json.load(open(ARR, encoding="utf-8"))
    if "--check" in sys.argv:
        f = load_sidecar()
        block, miss = make_block(f, A)
        pub = A.get("cellSpreadWeekly")
        strip = lambda b: json.dumps({k: v for k, v in b.items() if k != "provenance"}, sort_keys=True)
        same = pub is not None and strip(pub) == strip(block)
        print(json.dumps({"check": "cellSpreadWeekly", "identityOk": not miss, "misses": miss[:3], "matchesPayload": same, "rows": int(len(f))}, default=float))
        sys.exit(0 if (not miss and same) else 2)
    if "--rebuild" in sys.argv or not os.path.exists(SIDECAR):
        write_sidecar(build_frame())
    f = load_sidecar()
    block, miss = make_block(f, A)
    print(json.dumps({"rows": int(len(f)), "identityOk": not miss, "misses": miss[:3], "L": block["fits"]["L"], "S": block["fits"]["S"], "pre": block["preStepFirstStage"], "weeks": len(block["weeks"]), "chart": block["chartFloor"]}, default=float))
    if miss:
        print("STOP: the frame does not reproduce S.cellHealthTrend"); sys.exit(2)
    if "--dry-run" not in sys.argv:
        splice(block); print(json.dumps({"cellSpreadWeekly": "written"}))


if __name__ == "__main__":
    main()
