"""ST stream: independent re-implementation of headline inferential results on the isolated copy (read-only inputs).
Usage: python st_empirical.py   -> writes st_empirical_results.json next to this file."""
import hashlib, json, os, platform, sys
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import st_common as C

W = C.WORK
P = lambda n: os.path.join(W, n)
B, SEED = 4000, 42
out = {"_meta": {"script": "st_empirical.py", "B": B, "seed": SEED, "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
                 "inputs": {}}}
for f in ("drive_master.csv", "seasonal_drive_master.csv", "powerfade_density.csv", "fuel_recon_master.csv", "summary_arrays.json"):
    out["_meta"]["inputs"][f] = hashlib.md5(open(P(f), "rb").read()).hexdigest()

S = json.load(open(P("summary_arrays.json"), encoding="utf-8"))
dm = pd.read_csv(P("drive_master.csv"), low_memory=False)
reg = pd.read_csv(P("seasonal_drive_master.csv"), low_memory=False)[["file", "thermal_regime", "ambient_time_mean_c", "local_iso"]]
d = dm.merge(reg, on="file", how="left")
bad = C.flag(d["ens_invalid"]) | C.flag(d["ens_outlier_v2"])
out["_meta"]["nMaster"] = int(len(dm))
out["_meta"]["nCleanCanonical"] = int((~bad).sum())
out["_meta"]["ensInvalidEqualsOutlierV2"] = bool((C.flag(d["ens_invalid"]) == C.flag(d["ens_outlier_v2"])).all())
d = d[~bad].copy()
d["day"] = d["date"].astype(str)
d["classKey"] = d["drive_type"].astype(str).str.strip().str.lower().replace({"city": "urban"})


def ratio_block(g, num, den, scale=100.0):
    n, k, cl = g[num].to_numpy(float), g[den].to_numpy(float), g["day"].to_numpy()
    ci_day, _ = C.boot_ratio(n, k, cl, B, SEED, scale)
    ci_drv, _ = C.boot_ratio(n, k, g["file"].to_numpy(), B, SEED, scale)
    ci_wk, _ = C.boot_ratio(n, k, C.iso_week(g["day"]), B, SEED, scale)
    lin = C.lin_ratio(n, k, cl, scale)
    hac7 = C.hac_ratio(n, k, g["day"], 7, scale)
    hac14 = C.hac_ratio(n, k, g["day"], 14, scale)
    r = lambda a: [round(a[0], 3), round(a[1], 3)]
    return {"estimate": round(scale * C.ratio(n, k), 3), "nDrives": int(len(g)), "nDays": int(g["day"].nunique()), "nWeeks": int(len(set(C.iso_week(g["day"])))),
            "ci95": {"dayClusterPercentile": r(ci_day), "driveLevelPercentile": r(ci_drv), "isoWeekBlockPercentile": r(ci_wk),
                     "dayLinearisedT": r(lin["ci95"]), "hacBartlettL7": r(hac7["ci95"]), "hacBartlettL14": r(hac14["ci95"])},
            "widthRatioToDay": {k: round((v[1] - v[0]) / (ci_day[1] - ci_day[0]), 3) for k, v in
                                (("drive", ci_drv), ("week", ci_wk), ("lin", lin["ci95"]), ("hac7", hac7["ci95"]), ("hac14", hac14["ci95"]))}}


# ============================================================== H1 corpus energy intensity (all clean, gross throughput per 100 km)
e = d[d.gross_throughput_kwh.notna() & d.distance_km.gt(0)]
out["H1_corpusEnergyIntensity"] = ratio_block(e, "gross_throughput_kwh", "distance_km")

# ============================================================== H2 urban Warm vs Shoulder (comparisonCube.urbanContrast, M491)
u = d[d.classKey.eq("urban") & d.thermal_regime.isin(["warm", "shoulder"]) & d.gross_throughput_kwh.notna() & d.distance_km.gt(0)].copy()
pub = {b["band"]: b for b in S["comparisonCube"]["urbanContrast"]["bands"]}


def contrast(g, label):
    w, s = g[g.thermal_regime.eq("warm")], g[g.thermal_regime.eq("shoulder")]
    res = {"band": label, "warm": ratio_block(w, "gross_throughput_kwh", "distance_km"), "shoulder": ratio_block(s, "gross_throughput_kwh", "distance_km")}
    dw = w.groupby("day")[["gross_throughput_kwh", "distance_km"]].sum()
    ds = s.groupby("day")[["gross_throughput_kwh", "distance_km"]].sum()
    U = dw.index.union(ds.index)
    a, b = dw.reindex(U).fillna(0), ds.reindex(U).fillna(0)
    na, ka, nb, kb = (x.to_numpy(float) for x in (a.gross_throughput_kwh, a.distance_km, b.gross_throughput_kwh, b.distance_km))
    Ra, Rb = na.sum() / ka.sum(), nb.sum() / kb.sum()
    rng = np.random.default_rng(SEED)
    G = len(U)
    idx = rng.integers(0, G, (B, G))
    jd = 100 * (nb[idx].sum(1) / kb[idx].sum(1) - na[idx].sum(1) / ka[idx].sum(1))
    # independent
    ia = np.where(ka > 0)[0]; ib = np.where(kb > 0)[0]
    r2 = np.random.default_rng(SEED + 1)
    xa = r2.integers(0, len(ia), (B, len(ia))); xb = r2.integers(0, len(ib), (B, len(ib)))
    idf = 100 * (nb[ib][xb].sum(1) / kb[ib][xb].sum(1) - na[ia][xa].sum(1) / ka[ia][xa].sum(1))
    # drive-level independent
    r3 = np.random.default_rng(SEED + 2)
    wn, wk = w.gross_throughput_kwh.to_numpy(float), w.distance_km.to_numpy(float)
    sn, sk = s.gross_throughput_kwh.to_numpy(float), s.distance_km.to_numpy(float)
    xa = r3.integers(0, len(wn), (B, len(wn))); xb = r3.integers(0, len(sn), (B, len(sn)))
    ddf = 100 * (sn[xb].sum(1) / sk[xb].sum(1) - wn[xa].sum(1) / wk[xa].sum(1))
    # linearised with shared-day covariance vs without
    za = (na - Ra * ka) / ka.sum(); zb = (nb - Rb * kb) / kb.sum()
    var_joint = G / (G - 1) * np.sum((zb - za) ** 2)
    Ga, Gb = len(ia), len(ib)
    var_ind = Ga / (Ga - 1) * np.sum(za[ia] ** 2) + Gb / (Gb - 1) * np.sum(zb[ib] ** 2)
    shared = (ka > 0) & (kb > 0)
    cov_term = -2 * np.sum(za[shared] * zb[shared])
    tj = stats.t.ppf(0.975, G - 1)
    est = 100 * (Rb - Ra)
    # HAC (Bartlett L=7) on the calendar axis for the difference
    dz = pd.Series(zb - za, index=pd.to_datetime(U))
    ax = pd.date_range(dz.index.min(), dz.index.max(), freq="D")
    zz = dz.reindex(ax).fillna(0).to_numpy()
    vh = np.sum(zz ** 2) + sum(2 * (1 - l / 8) * np.sum(zz[l:] * zz[:-l]) for l in range(1, 8))
    # date-matched (shared dates only) contrast
    sh = np.where(shared)[0]
    r4 = np.random.default_rng(SEED + 3)
    xs = r4.integers(0, len(sh), (B, len(sh)))
    md = 100 * (nb[sh][xs].sum(1) / kb[sh][xs].sum(1) - na[sh][xs].sum(1) / ka[sh][xs].sum(1))
    q = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    res["difference"] = {"estimate": round(est, 3), "direction": "Shoulder minus Warm", "nUnionDays": int(G), "nSharedDays": int(shared.sum()),
                         "ci95": {"jointDayPercentile": q(jd), "independentDayPercentile": q(idf), "driveLevelIndependentPercentile": q(ddf),
                                  "linearisedJointT": [round(est - tj * 100 * np.sqrt(var_joint), 3), round(est + tj * 100 * np.sqrt(var_joint), 3)],
                                  "linearisedIndependentNormal": [round(est - 1.96 * 100 * np.sqrt(var_ind), 3), round(est + 1.96 * 100 * np.sqrt(var_ind), 3)],
                                  "hacBartlettL7": [round(est - 1.96 * 100 * np.sqrt(vh), 3), round(est + 1.96 * 100 * np.sqrt(vh), 3)]},
                         "sharedCovarianceTermShareOfIndependentVar": round(float(cov_term / var_ind), 4),
                         "dateMatched": {"estimate": round(100 * (nb[sh].sum() / kb[sh].sum() - na[sh].sum() / ka[sh].sum()), 3), "ci95": q(md),
                                         "nDays": int(len(sh)), "nWarmDrives": int(w.day.isin(U[sh]).sum()), "nShoulderDrives": int(s.day.isin(U[sh]).sum())}}
    p = pub.get(label)
    if p and p.get("difference"):
        res["published"] = {"warm": p["warm"]["estimate"], "warmCi": p["warm"]["ci95"], "shoulder": p["shoulder"]["estimate"], "shoulderCi": p["shoulder"]["ci95"],
                            "diff": p["difference"]["estimate"], "diffCiJoint": p["difference"]["ci95"], "diffCiIndependent": p["difference"]["ci95IndependentCohorts"],
                            "B": p["difference"]["B"], "seed": p["difference"]["seed"]}
    return res


bands = [("all urban trips", u)] + [(lab, u[(u.distance_km >= lo) & (u.distance_km < hi)]) for lo, hi, lab in ((0, 3, "< 3 km"), (3, 10, "3–10 km"), (10, 1e9, "≥ 10 km"))]
out["H2_urbanWarmVsShoulder"] = [contrast(g, lab) for lab, g in bands]

# covariate balance / common support, warm vs shoulder urban
ts = pd.to_datetime(u["local_iso"].astype(str).str[:19], errors="coerce")
u["hour"] = ts.dt.hour + ts.dt.minute / 60
u["doy"] = pd.to_datetime(u["date"]).dt.dayofyear
bal = {}
for c in ("distance_km", "speed_mean_moving", "stationary_pct", "duration_s", "soc_start", "engine_on_pct", "hour", "doy", "ambient_time_mean_c", "T_pack_mean_avg"):
    a, b = u.loc[u.thermal_regime.eq("warm"), c].astype(float).dropna(), u.loc[u.thermal_regime.eq("shoulder"), c].astype(float).dropna()
    sp = np.sqrt((a.var() + b.var()) / 2)
    bal[c] = {"warmMedian": round(float(a.median()), 2), "shoulderMedian": round(float(b.median()), 2), "smd": round(float((b.mean() - a.mean()) / sp), 3) if sp > 0 else None,
              "overlap_shoulderShareInsideWarmP5P95": round(float(((b >= a.quantile(.05)) & (b <= a.quantile(.95))).mean()), 3)}
out["H2_balance"] = bal

# ============================================================== H3 powerFade S1 (cadence-adjusted vreg proxy slope) + TOST
pf = pd.read_csv(P("powerfade_density.csv"))
cc = d.dropna(subset=["vreg_R_pack_mohm", "T_pack_mean_avg", "vreg_I_p95_A", "date"]).merge(pf[["file", "eff_dt_s", "coverage_frac"]], on="file", how="inner")
cc = cc[np.isfinite(cc.eff_dt_s) & np.isfinite(cc.coverage_frac)]
dt = pd.to_datetime(cc["date"])
tmo = ((dt - dt.min()).dt.days / 30.44).to_numpy()


def trend_block(X, y, dates, files, delta, label, published):
    b, e = C.ols(X, y)
    days = pd.to_datetime(pd.Series(dates)).dt.date.astype(str).to_numpy()
    se_cr, G = C.cr_se(X, e, days)
    se_hc = C.hc1_se(X, e)
    se_wk, Gw = C.cr_se(X, e, C.iso_week(days))
    se_dk3 = C.dk_se(X, e, days, 3)
    se_dk7 = C.dk_se(X, e, days, 7)
    se_dk14 = C.dk_se(X, e, days, 14)
    ci_pb, draws = C.pairs_boot(X, y, days, B, SEED)
    ci_wcb = C.wild_cluster_boot(X, y, days, 999, SEED)
    tG = stats.t.ppf(0.975, G - 1)
    tW = stats.t.ppf(0.975, Gw - 1)
    r = lambda v: round(float(v), 4)
    ses = {"CR1_day_t(G-1)": (se_cr, G - 1), "HC1_drive_normal": (se_hc, None), "CR1_isoWeek_t(W-1)": (se_wk, Gw - 1),
           "DriscollKraay_L3_normal": (se_dk3, None), "DriscollKraay_L7_normal": (se_dk7, None), "DriscollKraay_L14_normal": (se_dk14, None),
           "dayPairsBootstrap_impliedSE": ((ci_pb[1] - ci_pb[0]) / (2 * 1.96), None)}
    res = {"label": label, "n": int(len(y)), "nDays": int(G), "nWeeks": int(Gw), "slope": r(b[1]),
           "ci95": {"CR1_day_t(G-1)": [r(b[1] - tG * se_cr), r(b[1] + tG * se_cr)], "HC1_drive_normal": [r(b[1] - 1.96 * se_hc), r(b[1] + 1.96 * se_hc)],
                    "CR1_isoWeek_t(W-1)": [r(b[1] - tW * se_wk), r(b[1] + tW * se_wk)],
                    "DriscollKraay_L7_normal": [r(b[1] - 1.96 * se_dk7), r(b[1] + 1.96 * se_dk7)],
                    "DriscollKraay_L14_normal": [r(b[1] - 1.96 * se_dk14), r(b[1] + 1.96 * se_dk14)],
                    "dayPairsBootstrapPercentile": [r(ci_pb[0]), r(ci_pb[1])], "wildClusterRademacher_t_B999": [r(ci_wcb[0]), r(ci_wcb[1])]},
           "se": {k: r(v[0]) for k, v in ses.items()}, "bootFractionPositive": r((draws > 0).mean()),
           "tost": {k: {kk: (r(vv) if isinstance(vv, float) else (vv if not isinstance(vv, list) else [r(x) for x in vv])) for kk, vv in C.tost(b[1], v[0], delta, v[1]).items()}
                    for k, v in ses.items()},
           "delta": delta, "mde80_CR1": r((stats.t.ppf(0.975, G - 1) + stats.t.ppf(0.8, G - 1)) * se_cr), "ciHalfWidth_CR1": r(tG * se_cr),
           "published": published}
    return res


Xp = np.column_stack([np.ones(len(cc)), tmo, cc.T_pack_mean_avg, cc.vreg_I_p95_A, cc.eff_dt_s, cc.coverage_frac])
out["H3_powerFadeS1"] = trend_block(Xp, cc.vreg_R_pack_mohm.to_numpy(float), cc.date, cc.file, 0.5439, "powerFade S1: vreg ~ months + T + I + de + dc",
                                    {"slope": S["powerFade"]["slopeMohmPerMoTctrl"], "ci95DayBoot": S["powerFade"]["ci95MohmPerMo"], "nClean": S["powerFade"]["nClean"],
                                     "mdeField": S["powerFade"]["mdeMohmPerMo"], "s1": S["powerFadeEquivalence"]["s1"]})

# ============================================================== H4 cell-spread trend (degradationTrends.cellSpread) + TOST
cs = d.dropna(subset=["cell_spread_loaded_p95_mv", "T_pack_mean_avg", "peak_I_discharge", "date"]).copy()
dtc = pd.to_datetime(cs["date"])
mo = ((dtc - dtc.min()).dt.total_seconds() / (30.4375 * 86400)).to_numpy()
Xc = np.column_stack([np.ones(len(cs)), mo, cs.T_pack_mean_avg, cs.peak_I_discharge])
dc = S["degradationTrends"]["cellSpread"]
out["H4_cellSpread"] = trend_block(Xc, cs.cell_spread_loaded_p95_mv.to_numpy(float), cs.date, cs.file, dc["releasedEquivalence"]["delta"],
                                   "cellSpread: loaded p95 spread ~ months + T + Ipeak",
                                   {"slope": dc["clusterRobustOLS"]["slope"], "ci95": dc["clusterRobustOLS"]["ci95"], "tost": dc["releasedEquivalence"]})
# SESOI derivation basis check: bound derived from cell_spread_mean_mv median; outcome is loaded p95
out["H4_sesoiBasis"] = {"boundFormula": "(50 - median(cell_spread_mean_mv, <=2026-08-11)) / 168", "baselineMedianMeanSpreadMv": 11.05,
                        "currentMedianOutcomeLoadedP95Mv": round(float(cs.cell_spread_loaded_p95_mv.median()), 2),
                        "currentMedianMeanSpreadMv": round(float(d.cell_spread_mean_mv.median()), 2),
                        "boundIfDerivedFromOutcomeMedian": round(float((50 - cs[pd.to_datetime(cs.date) <= "2026-08-11"].cell_spread_loaded_p95_mv.median()) / 168), 4)}

# ============================================================== H5 GTR f_gen (fuel-PID subset)
fr = pd.read_csv(P("fuel_recon_master.csv")).merge(d[["file", "day"]], on="file", how="inner")
fr = fr[fr.distance_km > 0]
G_ = fr.gen_to_traction_kWh_100 * fr.distance_km / 100
T_ = fr.traction_gross_kWh_100 * fr.distance_km / 100
h5 = ratio_block(fr.assign(G=G_, T=T_), "G", "T", scale=1.0)
h5["published"] = {"corpusFGen": S["generatorTractionRecon"]["corpus"]["fGen"], "closureFGen": S["generatorTractionRecon"]["gtrClosure"]["fGen"]}
out["H5_fGen"] = h5

# ============================================================== H6 stationary vs high-speed start probability (per-second Wilson)
sh = S["socHysteresis"]
cells = {(c["socBin"], c["speedBand"]): c for c in sh["startProbBySocSpeed"]}
con = sh["stationaryVsHighwayContrast"][0]
st, hw = cells[(con["socBin"], "stationary")], cells[(con["socBin"], "high")]


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [c - h, c + h]


lr = np.log(hw["k"] / hw["n"]) - np.log(st["k"] / st["n"])
se = np.sqrt(1 / hw["k"] - 1 / hw["n"] + 1 / st["k"] - 1 / st["n"])
out["H6_startContrast"] = {"socBin": con["socBin"], "stationary": st, "high": hw, "publishedRatio": con["ratio"],
                           "wilsonStationary": [round(x, 6) for x in wilson(st["k"], st["n"])], "wilsonHigh": [round(x, 5) for x in wilson(hw["k"], hw["n"])],
                           "ratioKatzLogCI_iidSeconds": [round(float(np.exp(lr - 1.96 * se)), 1), round(float(np.exp(lr + 1.96 * se)), 1)],
                           "note": "intervals treat each at-risk second as an independent Bernoulli trial; per-drive/per-day counts are not in the payload, so a clustered interval cannot be formed from the payload alone"}

json.dump(out, open(os.path.join(HERE, "st_empirical_results.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: (v if k != "H2_urbanWarmVsShoulder" else [x["difference"] for x in v]) for k, v in out.items() if k not in ("_meta",)}, ensure_ascii=False)[:9000])
