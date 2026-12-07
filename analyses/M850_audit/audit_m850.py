import os, re, sys, json
import numpy as np, pandas as pd
ROOT = os.getcwd()
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("PYTHONUTF8", "1"); os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import project_paths as PP
from clock_unwrap import unwrap_clock
import engine_on_rule as EO
import m646_cohort_contrast as M6
import importlib.util
spec = importlib.util.spec_from_file_location("csa", os.path.join(ROOT, "compute_summary_arrays.py"))
src = open(os.path.join(ROOT, "compute_summary_arrays.py"), encoding="utf-8").read()
i0 = src.index("def _sen_slope"); i1 = src.index("def _standby_ci_mod")
ns = {"np": np}; exec(src[i0:i1], ns); sen = ns["_sen_slope"]

RPMCOL = '\u041e\u0431\u0435\u0440\u0442\u0438 \u0434\u0432\u0438\u0433\u0443\u043d\u0430 (rpm)'
L_PRIM = 2.0; RISE = 0.5; NB = 4000
tc = M6.load()[["file", "canon", "thermal_regime_raw"]]
dm = pd.read_csv("drive_master.csv", encoding="utf-8", low_memory=False).merge(tc, on="file", how="left")
dm["t0"] = pd.to_datetime(dm["date"].astype(str).str[:10] + " " + dm["time_start"])
dm["t1"] = pd.to_datetime(dm["date"].astype(str).str[:10] + " " + dm["time_end"])
dm.loc[dm.t1 < dm.t0, "t1"] += pd.Timedelta(days=1)
dm = dm.sort_values("t0").reset_index(drop=True)
rawmap = {re.sub(r"\D", "", f): f for f in os.listdir(os.environ["XT_RAW_DIR"]) if f.endswith(".csv")}

def windows(fname):
    p = os.path.join(os.environ["XT_RAW_DIR"], rawmap[re.sub(r"\D", "", fname)])
    df = pd.read_csv(p, usecols=lambda c: c in ("time", RPMCOL), low_memory=False, encoding="utf-8")
    t = unwrap_clock(pd.to_datetime(df["time"], format="mixed", errors="coerce"))
    r = pd.to_numeric(df[RPMCOL], errors="coerce") if RPMCOL in df else pd.Series(np.nan, index=df.index)
    ok = t.notna()
    t, r = t[ok], r[ok]
    out = []
    for m in (t >= t.max() - pd.Timedelta(seconds=10), t <= t.min() + pd.Timedelta(seconds=10)):
        rr = r[m].dropna().values
        out.append((len(rr), bool(EO.engine_on(rr).any()) if len(rr) else False))
    return out  # [tail, head] -> (n_rpm, any_on)

W = {f: windows(f) for f in dm.file}
dm["tail_n"] = [W[f][0][0] for f in dm.file]; dm["tail_on"] = [W[f][0][1] for f in dm.file]
dm["head_n"] = [W[f][1][0] for f in dm.file]; dm["head_on"] = [W[f][1][1] for f in dm.file]
n = len(dm)
dm["bad"] = (~dm["canon"].astype(bool)) | dm.soc_start.isna() | dm.soc_end.isna() | dm.t0.isna()
dm["arr_day"] = dm.t0.dt.strftime("%Y-%m-%d")

def classify(variant="on_first"):
    rows = []
    for k in range(n - 1):
        a, b = dm.iloc[k], dm.iloc[k + 1]
        gap = (b.t0 - a.t1).total_seconds() / 3600
        odo = b.odo_start - a.odo_end
        if a.bad or b.bad: o = "excluded"
        elif not gap > 0: o = "nonpos_gap"
        elif not (abs(odo) <= 0.2): o = "odo"
        else:
            on = a.tail_on or b.head_on; unk = (a.tail_n == 0) or (b.head_n == 0)
            if variant == "on_first": o = "engine_on" if on else ("unknown" if unk else "eligible")
            else: o = "unknown" if unk else ("engine_on" if on else "eligible")
        rows.append(dict(k=k, gap=gap, o=o, step=b.soc_start - a.soc_end, day=b.arr_day, dep=a.t1.strftime("%Y-%m-%d")))
    return pd.DataFrame(rows)
P = classify()
P2 = classify("unk_first")
print(P.o.value_counts().to_dict(), P2.o.value_counts().to_dict())

E = P[P.o == "eligible"].copy()
E["y"] = -E.step
def fit(mask):
    s = E[mask]; x = s.gap.values; y = s.y.values
    sl = sen(x, y); return float(np.median(y - sl * x)), sl
J = {}
for d in E.day.unique(): J[d] = fit(E.day.values != d)
jall, sall = fit(np.ones(len(E), bool))
print("all-eligible fit", jall, sall, "n", len(E))
E["jump"] = [J[d][0] for d in E.day]; E["slope"] = [J[d][1] for d in E.day]
E["expect"] = -(E.jump + E.slope * E.gap)
E["resid"] = E.step - E.expect
def outcome(step, resid, L=L_PRIM):
    return np.where(step > RISE, "broken_rise", np.where(resid < -L, "broken_drop", "linked"))
E["res"] = outcome(E.step.values, E.resid.values)
cnt = E.res.value_counts().to_dict(); print(cnt)
for L in (1.0, 3.0): print(L, pd.Series(outcome(E.step.values, E.resid.values, L)).value_counts().to_dict())

# chains
P["res"] = "x"; P.loc[E.index, "res"] = E.res
linked = set(P.index[P.res == "linked"])
chains = []; cur = None
for k in range(n - 1):
    if k in linked:
        if cur is None: cur = [k, k + 1]
        else: cur.append(k + 1)
    else:
        if cur: chains.append(cur)
        cur = None
if cur: chains.append(cur)
eps = []
for c in chains:
    s = dm.iloc[c]
    eps.append(dict(start=s.file.iloc[0], n=len(c), swing=float(s.soc_max.max() - s.soc_min.min()), dur_h=(s.t1.iloc[-1] - s.t0.iloc[0]).total_seconds() / 3600,
                    ndays=int(s.arr_day.nunique())))
ev = pd.DataFrame(eps)
print(len(ev), ev.swing.mean()); 
top_n = ev.sort_values(["n", "dur_h"], ascending=False).head(3)
top_d = ev.sort_values("dur_h", ascending=False).head(3)
top_s = ev.sort_values("swing", ascending=False).head(3)
print(top_n); print(top_d); print(top_s)

# null, <=0.5h
rng = np.random.default_rng(20261207)
dm["head_ok"] = (dm.head_n > 0) & (~dm.head_on)
cand_ok = (~dm.bad) & dm.head_ok
cls = dm.thermal_regime_raw.values
def cand_pass(pi, L=L_PRIM):
    r = E.loc[pi]; k = int(r.k)
    a = dm.iloc[k]; b = dm.iloc[k + 1]
    m = cand_ok.values & (np.abs((dm.t0 - b.t0).dt.total_seconds().values) <= 30 * 86400) & (dm.arr_day.values != b.arr_day) & (cls == cls[k + 1])
    m[k] = False
    idx = np.where(m)[0]
    if len(idx) < 20: return None
    step = dm.soc_start.values[idx] - a.soc_end
    res = step - r.expect
    return ~((step > RISE) | (res < -L))
def stratum(gap):
    return "<=0.5h" if gap <= 0.5 else "0.5-12h" if gap <= 12 else "12-24h" if gap <= 24 else "1-3d" if gap <= 72 else ">3d"
E["stratum"] = E.gap.map(stratum)
def run(L, label, stratum_sel):
    sel = E[E.stratum == stratum_sel]
    cps = {}; skipped = 0
    for pi in sel.index:
        cp = cand_pass(pi, L)
        if cp is None: skipped += 1
        else: cps[pi] = cp
    keep = [pi for pi in sel.index if pi in cps]
    obs = np.array([float(outcome(np.array([E.step[pi]]), np.array([E.resid[pi]]), L)[0] == "linked") for pi in keep])
    nullp = np.array([cps[pi].mean() for pi in keep])
    days = np.array([E.day[pi] for pi in keep]); ud = np.unique(days)
    grp = {d: np.where(days == d)[0] for d in ud}
    brng = np.random.default_rng(42); diffs = []; 
    for _ in range(NB):
        dd = brng.choice(ud, size=len(ud), replace=True)
        ii = np.concatenate([grp[d] for d in dd])
        o = obs[ii].mean()
        nl = np.mean([cps[keep[j]][brng.integers(len(cps[keep[j]]))] for j in ii])
        diffs.append(o - nl)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    single = np.mean([cps[pi][rng.integers(len(cps[pi]))] for pi in keep])
    return dict(L=L, stratum=stratum_sel, n_pairs=len(keep), n_days=len(ud), skipped=skipped, obs_share=float(obs.mean()), null_expected=float(nullp.mean()), null_single_draw=float(single), diff_ci95=[float(lo), float(hi)], informative=bool(lo > 0))
nulls = [run(L, "", "<=0.5h") for L in (2.0, 1.0, 3.0)]
for r in nulls: print(r)
res = dict(n_drives=n, n_pairs=len(P), outcome_counts=P.o.value_counts().to_dict(), outcome_counts_unknown_first=P2.o.value_counts().to_dict(),
           eligible_L2=cnt, eligible_L1=pd.Series(outcome(E.step.values, E.resid.values, 1.0)).value_counts().to_dict(), eligible_L3=pd.Series(outcome(E.step.values, E.resid.values, 3.0)).value_counts().to_dict(),
           fit_all=[jall, sall], n_eligible=len(E), n_days_eligible=int(E.day.nunique()), n_episodes=len(ev), mean_swing=float(ev.swing.mean()),
           top3_by_drives=top_n.to_dict("records"), top3_by_duration=top_d.to_dict("records"), top3_by_swing=top_s.to_dict("records"),
           null_shortgap=nulls, strata_counts=E.stratum.value_counts().to_dict(),
           ambiguity="(1) engine-on vs unknown precedence: any rpm>400 in either window counts as engine_on first (alt order reported); (2) 'longest' episode = most drives, ties by wall duration (also listed by duration and by swing); (3) null candidates: canon, SoC present, known engine-off head (rpm sample, none >400), +-30 d of true successor, other arrival day, same class as true successor, excluding the predecessor drive itself, expectation = pair's own leave-day-out fit; (4) rpm window by logged timestamps (rows with rpm sample), not a resampled 1 s grid; (5) gap from master date+time_start/end with midnight roll.")
json.dump(res, open("analyses/M850_audit/audit_result.json", "w", encoding="utf-8"), indent=1, default=str)
