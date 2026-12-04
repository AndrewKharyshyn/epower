# Sensitivity of the six cadence-covariate specifications to the 2026-11-21..30 cold days (auditor's code).
import os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import audit_powerfade as ap
OUT = os.path.dirname(__file__)
m = ap.load("sidecar")
allc = ["vreg_R_pack_mohm"] + ap.BASE + ["eff_dt_s", "coverage_frac", "nI_per_s", "fast"]
D = m[(m.ens_outlier_v2 == False)].dropna(subset=allc).copy()
D["day"] = pd.to_datetime(D["date"])
D["new"] = D["row"] >= 717
res = {}

def fitci(d, extra, tform="lin", month=ap.MONTH, origin=None, seed=42):
    d = d.copy()
    o = d["day"].min() if origin is None else origin
    d["months"] = (d["day"] - o).dt.days / month
    cols = ["months"] + ap.BASE + extra
    X = [np.ones(len(d))] + [d[c].to_numpy(float) for c in cols]
    T = d["T_pack_mean_avg"].to_numpy(float)
    if tform == "quad":
        X.append((T - T.mean()) ** 2)
    elif tform == "pw":
        k1, k2 = np.quantile(T, [1 / 3, 2 / 3]); X += [np.maximum(T - k1, 0), np.maximum(T - k2, 0)]
    elif tform == "inv":   # Arrhenius-like 1/T replaces linear T
        X[2 + 0] = X[2 + 0]  # placeholder, replaced below
    X = np.column_stack(X)
    if tform == "inv":
        j = 1 + cols.index("T_pack_mean_avg"); X[:, j] = 1000.0 / (d["T_pack_mean_avg"].to_numpy(float) + 273.15)
    y = d["vreg_R_pack_mohm"].to_numpy(float)
    codes = pd.factorize(d["day"])[0]
    if codes.max() + 1 < 8: return None
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    bs, bad = ap.boot(X, y, codes, seed)
    q = np.nanpercentile(bs, [2.5, 97.5])
    return dict(slope=round(float(beta[1]), 3), ci95=[round(float(q[0]), 3), round(float(q[1]), 3)], n=int(len(d)), nDays=int(codes.max() + 1),
                bT=round(float(beta[1 + cols.index("T_pack_mean_avg")]), 3), badDraws=int(bad))

SP = ap.SPECS
newdays = sorted(D[D.new]["day"].unique())
# 1. leave-last-N-days (calendar days, N counts distinct days with eligible drives from the end)
alldays = sorted(D["day"].unique())
res["leaveLastNDays"] = {}
for N in [0, 1, 2, 3, 4, 5, 7, 9, 10, 12, 15, 20]:
    keep = D[D["day"] <= alldays[len(alldays) - 1 - N]] if N else D
    res["leaveLastNDays"][N] = dict(lastDay=str(keep["day"].max().date()), **{sid: fitci(keep, ex) for sid, ex in SP.items()})
# 2. leave-one-new-day-out
res["leaveOneNewDayOut"] = {}
for dday in newdays:
    keep = D[D["day"] != dday]
    res["leaveOneNewDayOut"][str(pd.Timestamp(dday).date())] = dict(nNew=int(((D["day"] == dday)).sum()), E0=fitci(keep, SP["E0"]), A0=fitci(keep, SP["A0"]), A5=fitci(keep, SP["A5"]))
# 3. drop-new-cold-days (== 717 corpus) and drop cold-pack drives overall
res["dropNew"] = {sid: fitci(D[~D.new], ex) for sid, ex in SP.items()}
for thr in [12, 15, 18, 20]:
    keep = D[D["T_pack_mean_avg"] >= thr]
    res[f"allDrivesTpack>={thr}"] = {sid: fitci(keep, ex) for sid, ex in SP.items()}
# 4. temperature form on 796 and 717
res["tempForm796"] = {tf: {sid: fitci(D, SP[sid], tform=tf) for sid in ["E0", "A0", "A5"]} for tf in ["lin", "quad", "pw", "inv"]}
res["tempForm717"] = {tf: {sid: fitci(D[~D.new], SP[sid], tform=tf) for sid in ["E0", "A0", "A5"]} for tf in ["lin", "quad", "pw", "inv"]}
# 5. support / leverage diagnostics
old, new = D[~D.new], D[D.new]
diag = {}
diag["T_old_range"] = [float(old.T_pack_mean_avg.min()), float(old.T_pack_mean_avg.max())]
diag["T_new_range"] = [float(new.T_pack_mean_avg.min()), float(new.T_pack_mean_avg.max())]
diag["nOldBelow20C"] = int((old.T_pack_mean_avg < 20).sum()); diag["nOldBelow15C"] = int((old.T_pack_mean_avg < 15).sum()); diag["nOldBelow12C"] = int((old.T_pack_mean_avg < 12).sum())
diag["nNewBelow15C"] = int((new.T_pack_mean_avg < 15).sum())
diag["nNewOutsideOldTRange"] = int(((new.T_pack_mean_avg < old.T_pack_mean_avg.min()) | (new.T_pack_mean_avg > old.T_pack_mean_avg.max())).sum())
diag["old_drives_T<20_R_median"] = float(old[old.T_pack_mean_avg < 20].vreg_R_pack_mohm.median()) if (old.T_pack_mean_avg < 20).any() else None
diag["old_drives_T<20_days"] = int(old[old.T_pack_mean_avg < 20]["day"].nunique())
diag["old_dates_T<20"] = sorted({str(x.date()) for x in old[old.T_pack_mean_avg < 20]["day"]})[:30]
# leverage in E0 design 796
d = D.copy(); d["months"] = (d["day"] - d["day"].min()).dt.days / ap.MONTH
cols = ["months"] + ap.BASE + SP["E0"]
X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in cols])
H = X @ np.linalg.inv(X.T @ X) @ X.T; h = np.diag(H)
diag["hat_mean"] = float(h.mean()); diag["hat_new_mean"] = float(h[d.new.to_numpy()].mean()); diag["hat_old_mean"] = float(h[~d.new.to_numpy()].mean())
diag["hat_new_max"] = float(h[d.new.to_numpy()].max()); diag["hat_old_max"] = float(h[~d.new.to_numpy()].max()); diag["hat_share_new"] = float(h[d.new.to_numpy()].sum() / h.sum())
diag["hat_rule_2p/n"] = float(2 * X.shape[1] / len(d))
diag["nNewHatAbove2p/n"] = int((h[d.new.to_numpy()] > 2 * X.shape[1] / len(d)).sum())
diag["months_range_old"] = [float(d[~d.new].months.min()), float(d[~d.new].months.max())]
diag["months_range_new"] = [float(d[d.new].months.min()), float(d[d.new].months.max())]
diag["corr_months_T_old"] = float(np.corrcoef(d[~d.new].months, d[~d.new].T_pack_mean_avg)[0, 1]); diag["corr_months_T_796"] = float(np.corrcoef(d.months, d.T_pack_mean_avg)[0, 1])
# dfbeta of months slope by day (E0, 796): delete-one-day influence
y = d["vreg_R_pack_mohm"].to_numpy(float); full = np.linalg.lstsq(X, y, rcond=None)[0][1]
dd = {}
for day, g in d.groupby("day"):
    mk = (d["day"] != day).to_numpy()
    dd[str(day.date())] = float(full - np.linalg.lstsq(X[mk], y[mk], rcond=None)[0][1])
top = sorted(dd.items(), key=lambda kv: -abs(kv[1]))[:12]
diag["topDayInfluence_slopeMinusLeaveDayOut"] = top
diag["sumInfluenceNewDays"] = float(sum(v for k, v in dd.items() if pd.Timestamp(k) in set(newdays)))
res["diagnostics"] = diag
# 6. residual of new drives under old (717) fit, with linear / quadratic / piecewise T (extrapolation check)
resid = {}
for tf in ["lin", "quad", "pw", "inv"]:
    o = D[~D.new].copy(); n = D[D.new].copy()
    for dfx in (o, n): dfx["months"] = (dfx["day"] - D["day"].min()).dt.days / ap.MONTH
    def mk(dfx, ref):
        cols = ["months"] + ap.BASE + SP["E0"]; X = [np.ones(len(dfx))] + [dfx[c].to_numpy(float) for c in cols]
        T = dfx["T_pack_mean_avg"].to_numpy(float)
        if tf == "quad": X.append((T - ref["T"].mean()) ** 2)
        if tf == "pw": X += [np.maximum(T - ref["k"][0], 0), np.maximum(T - ref["k"][1], 0)]
        X = np.column_stack(X)
        if tf == "inv": X[:, 2] = 1000.0 / (T + 273.15)
        return X
    ref = dict(T=o.T_pack_mean_avg.to_numpy(float), k=np.quantile(o.T_pack_mean_avg, [1 / 3, 2 / 3]))
    Xo, Xn = mk(o, ref), mk(n, ref)
    b = np.linalg.lstsq(Xo, o.vreg_R_pack_mohm.to_numpy(float), rcond=None)[0]
    r = n.vreg_R_pack_mohm.to_numpy(float) - Xn @ b
    resid[tf] = dict(meanResidNewMohm=round(float(r.mean()), 2), medianResid=round(float(np.median(r)), 2), sdOldResid=round(float(np.std(o.vreg_R_pack_mohm.to_numpy(float) - Xo @ b, ddof=Xo.shape[1])), 2),
                     fracPositive=round(float((r > 0).mean()), 2))
res["newDrivesResidualUnder717Fit"] = resid
json.dump(res, open(os.path.join(OUT, "sensitivity.json"), "w", encoding="utf-8"), indent=1, default=str)
def s(x): return None if x is None else f'{x["slope"]} [{x["ci95"][0]},{x["ci95"][1]}] n{x["n"]}/{x["nDays"]}d bT{x["bT"]}'
print("LEAVE LAST N DAYS")
for N, r in res["leaveLastNDays"].items():
    print(N, r["lastDay"], "E0", s(r["E0"]), "| A0", s(r["A0"]), "| A5", s(r["A5"]))
print("ALL SIX at N:")
for N, r in res["leaveLastNDays"].items():
    print(N, {k: (v["ci95"][0] > 0) for k, v in r.items() if k != "lastDay"})
print("DROPNEW", {k: s(v) for k, v in res["dropNew"].items()})
for thr in [12, 15, 18, 20]: print("T>=", thr, {k: s(v) for k, v in res[f"allDrivesTpack>={thr}"].items()})
print("TEMPFORM 796");
for tf, r in res["tempForm796"].items(): print(tf, {k: s(v) for k, v in r.items()})
print("TEMPFORM 717")
for tf, r in res["tempForm717"].items(): print(tf, {k: s(v) for k, v in r.items()})
print("LOO new day"); 
for k, r in res["leaveOneNewDayOut"].items(): print(k, r["nNew"], "E0", s(r["E0"]), "A5", s(r["A5"]))
print(json.dumps(diag, indent=1, default=str)); print(resid)
