import sys, os, re, json, glob, hashlib, numpy as np, pandas as pd
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import compute_summary_arrays as C
from drive_raw_cache import make_frame_loader, fast_time
fl = make_frame_loader()
d = pd.read_csv("drive_master.csv", encoding="utf-8")
cl = d[(d.ens_outlier_v2.astype(str) != "True") & (d.distance_km > 0)]
sm = pd.read_csv("seasonal_drive_master.csv", encoding="utf-8"); cls = dict(zip(sm.file, sm.thermal_regime))
cad = pd.read_csv("cadence_regime.csv", encoding="utf-8"); cadm = {r.file: (r.regime if isinstance(r.regime, str) else "unknown") for r in cad.itertuples()}
# raw sha
rawidx = {re.sub(r"\D", "", n)[-14:]: os.path.join("raw", n) for n in os.listdir("raw")}
revc = {}
for p in glob.glob("reverse_mask_cache/*.json"):
    b = os.path.basename(p); revc.setdefault(b.split("_v")[0], []).append(p)
THR = float(os.environ.get("THR", "400"))

def prep(fn):
    df = fl(fn)
    df, _ = C._apply_speed_priority(df)
    df = df.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in df.columns})
    df = df.assign(_t=fast_time(df["time"], mixed=True)).dropna(subset=["_t"]).reset_index(drop=True)
    return df

def run_bins(v, t, i0, binw=250.0, minrun=3.0):
    """first native index j>=i0 whose run in one 250 bin lasts >= minrun s (t_last_in_run - t_j)"""
    n = len(v); b = np.floor(v / binw)
    j = i0
    while j < n:
        k = j
        while k + 1 < n and b[k + 1] == b[j]: k += 1
        if t[k] - t[j] >= minrun: return j
        j = k + 1
    return None

rows = []
for fn in cl.file:
    df = prep(fn)
    t0 = df["_t"].min()
    tt = (df["_t"] - t0).dt.total_seconds().values
    rpm_raw = pd.to_numeric(df["eng_rpm"], errors="coerce") if "eng_rpm" in df else pd.Series(np.nan, index=df.index)
    # grid
    def grid(col, rawff, lo=None, hi=None):
        s = pd.to_numeric(df[col], errors="coerce") if col in df else pd.Series(np.nan, index=df.index)
        if rawff: s = s.ffill(limit=15)
        if lo is not None: s = s.where(s >= lo)
        if hi is not None: s = s.where(s <= hi)
        g = pd.Series(s.values, index=pd.DatetimeIndex(df["_t"].values))
        return g
    G = pd.DataFrame({"rpm": grid("eng_rpm", True, 0), "cool": grid("T_coolant", True, -40, 150), "speed": grid("speed", False, 0), "soc": grid("soc", False)})
    r = G.resample("1s").mean().ffill(limit=15)
    gt0 = (r.index[0] - t0).total_seconds()  # grid second 0 offset (s from file first row)
    rpm = r["rpm"].values
    on = np.nan_to_num(rpm) > THR
    e = np.diff(np.concatenate([[0], on.astype(int), [0]]))
    s_ = np.where(e == 1)[0]; ln = np.where(e == -1)[0] - s_
    ons = s_[ln >= 2]
    if len(ons) == 0: continue
    nat = rpm_raw.notna().values
    ni = np.where(nat)[0]; nt = tt[ni]; nv = rpm_raw.values[ni]
    # native intervals
    dts = np.diff(nt)
    load = pd.to_numeric(df["eng_load_calc"], errors="coerce").values if "eng_load_calc" in df else np.full(len(df), np.nan)
    boost = pd.to_numeric(df["boost"], errors="coerce").values if "boost" in df else np.full(len(df), np.nan)
    sp = r["speed"].values
    a = np.full(len(sp), np.nan); a[1:-1] = (sp[2:] - sp[:-2]) / 2 / 3.6
    sha = hashlib.sha256(open(rawidx[re.sub(r"\D", "", fn)[-14:]], "rb").read()).hexdigest()
    eps = []
    if sha in revc:
        for p in sorted(revc[sha]):
            rec = json.load(open(p, encoding="utf-8"))
            eps.append([(x["tStart"], x["tStart"] + x["duration"]) for x in (rec.get("episodes") or [])])
    rev_union = eps[-1] if eps else []
    revsame = all(x == eps[0] for x in eps) if eps else True
    for k in ons:
        tg = gt0 + k   # seconds from file start at grid second k
        # native onset: first native sample >THR at t>=tg
        cand = np.where((nt >= tg - 1e-9) & (nv > THR))[0]
        rec = dict(file=fn, date=str(df["_t"].iloc[0].date()), k=int(k), tg=tg, abs_t=(df["_t"].iloc[0] + pd.Timedelta(seconds=float(tg - 0))).value / 1e9 if False else (t0 + pd.Timedelta(seconds=float(tg))).value / 1e9,
                   cad=cadm.get(fn, "unknown"), cls=cls.get(fn, "warm"), revsame=revsame)
        if len(cand) == 0:
            rec.update(no_native=True); rows.append(rec); continue
        j = cand[0]; ton = nt[j]
        rec.update(no_native=False, t_on=ton, rpm_on=nv[j])
        rec["pre_ok"] = bool(j > 0 and ton - nt[j - 1] <= 2.0)
        if rec["pre_ok"]: rec.update(t_pre=nt[j - 1], rpm_pre=nv[j - 1])
        pj = np.where((nt >= ton + 3) & (nt <= ton + 4))[0]
        rec["post_ok"] = len(pj) > 0
        if len(pj): rec.update(t_post=nt[pj[0]], rpm_post=nv[pj[0]])
        if rec["pre_ok"] and rec["post_ok"]:
            rec["R1"] = (rec["rpm_post"] - rec["rpm_pre"]) / (rec["t_post"] - rec["t_pre"])
            pl = run_bins(nv, nt, j)
            rec["plat_j"] = -1 if pl is None else int(pl - (j - 1) - 1)  # samples strictly between pre and plateau
            rec["resolved"] = (pl is not None) and (pl - (j - 1) - 1 >= 1)
            rec["plat_bin"] = np.nan if pl is None else float(np.floor(nv[pl] / 250))
        # R2
        m = (nt >= ton) & (nt <= ton + 5)
        idx = np.where(m)[0]
        if len(idx) >= 2:
            st = np.diff(nv[idx]) / np.diff(nt[idx]); rec["R2"] = float(np.nanmax(st))
        # intervals around onset
        w = (nt >= ton - 5) & (nt <= ton + 5)
        rec["dt_win_n"] = int(w.sum()); 
        if w.sum() >= 2: rec["dt_win_med"] = float(np.median(np.diff(nt[w])))
        # drive-level
        rec["dt_drive_med"] = float(np.median(dts)) if len(dts) else np.nan
        # motored: load in first 3 s
        lm = (tt >= ton) & (tt <= ton + 3) & np.isfinite(load)
        rec["load_n"] = int(lm.sum()); rec["load_max"] = float(load[lm].max()) if lm.any() else np.nan; rec["load_mean"] = float(load[lm].mean()) if lm.any() else np.nan; rec["load_first"] = float(load[lm][0]) if lm.any() else np.nan
        # boost coverage 5 s after
        bm = (tt >= ton) & (tt <= ton + 5); rec["boost_cov"] = float(np.isfinite(boost[bm]).mean()) if bm.any() else 0.0
        rec["speed"] = sp[k] if k < len(sp) else np.nan; rec["soc"] = r["soc"].values[k]; rec["cool"] = r["cool"].values[k]
        for nm, hw in (("a3", 3), ("a2", 2), ("a5", 5)):
            lo, hi = max(0, k - hw), min(len(a), k + hw + 1)
            rec[nm] = float(np.nanmax(a[lo:hi])) if np.isfinite(a[lo:hi]).any() else np.nan
        lo, hi = max(0, k - 3), k + 1
        rec["apre3"] = float(np.nanmax(a[lo:hi])) if np.isfinite(a[lo:hi]).any() else np.nan
        inrev = any(x0 <= tg <= x1 for (x0, x1) in rev_union); rec["inrev"] = bool(inrev)
        rec["inrev_ton"] = any(x0 <= ton <= x1 for (x0, x1) in rev_union)
        rec["has_rev_cache"] = sha in revc
        rows.append(rec)
E=pd.DataFrame(rows)
E.to_csv("analyses/M862_audit/events_audit.csv", index=False, encoding="utf-8")
print(len(E), E.no_native.sum() if "no_native" in E else None)
