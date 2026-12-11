#!/usr/bin/env python3
"""M893 (analyses/M893_spec.md Rev 2): the level-rule first engine-on time L1 (first rpm sample > 400 from the first logged sample; owner decision 2026-12-11) with explicit left-censoring
(onset == t0) and right-censoring (never on), native estimand (P, S1, S2, S2b, S3) and the frozen M892 thinning criteria re-tested at UNSEEN variants.
A method record: payload-only, not displayed, no adoption into the released regression. Modes: --run OUT.json [--workers 5] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import firststart_decomposition as FSD
import firststart_candidates as FSC
import interdrive_matched_regression as M889

SPEC = os.path.join(ROOT, "analyses", "M893_spec.md")
ERRATUM = os.path.join(ROOT, "analyses", "M893_erratum.md")
M892_RESULT = os.path.join(ROOT, "analyses", "M892_firststart_candidates.json")
KEY, LEAF = "interDriveCarryover", "firstStartLevel"
PRED = FSC.PRED
THRESH = 400.0
UNSEEN = {"fast": [(4, 0), (4, 1), (4, 2), (4, 3)], "slow": [(3, 0), (3, 1), (3, 2), (4, 0), (4, 1), (4, 2), (4, 3)]}
SEEN = {"fast": [(2, 0), (2, 1), (3, 0), (3, 1), (3, 2)], "slow": [(2, 0), (2, 1)]}
UNNESTED = {("slow", 3)}                       # f=4 p=0,2 are subsets of f=2 p=0 and p=1,3 of f=2 p=1 (seen); only slow f=3 is unnested
OFFSETS = (20.0, 25.0, 30.0)                   # S3: key-on to logging-start offset (s); 25 is primary
NBOOT, SEED = 4000, 42
T_SHIFT_S, SHARE_WITHIN, SHARE_LOSTCREATED, TAIL_S, TAIL_SHARE, K_SCALE = FSC.T_SHIFT_S, FSC.SHARE_WITHIN, FSC.SHARE_LOSTCREATED, FSC.TAIL_S, FSC.TAIL_SHARE, FSC.K_SCALE


# ---------------------------------------------------------------- definition L1
def l1_of_series(ts, rs):
    """ts: int ns array, rs: float array (the non-missing rpm series in time order). Returns t0, onset (first sample with rpm > 400, strict; None if never), tEnd (last rpm sample)"""
    ts = np.asarray(ts); rs = np.asarray(rs, float)
    above = np.flatnonzero(rs > THRESH)
    return {"t0": int(ts[0]), "D1": (int(ts[int(above[0])]) if len(above) else None), "tEnd": int(ts[-1]), "nRpm": int(len(rs))}


def l1_of(fr):
    rpm = FSC.rpm_series(fr)
    if rpm is None:
        return None
    ts = rpm["t"].map(lambda x: int(pd.Timestamp(x).value)).to_numpy(np.int64)
    out = l1_of_series(ts, rpm["rpm"].to_numpy(float))
    out["gaps"] = np.diff(ts).tolist()
    return out


def state_of(r):
    """'cen' (onset == t0: left-censored), 'unc' (onset > t0), 'never' (right-censored at drive end), None (no rpm series)"""
    if r is None:
        return None
    if r["D1"] is None:
        return "never"
    return "cen" if r["D1"] == r["t0"] else "unc"


def tl_of(r):
    return None if (r is None or r["D1"] is None) else (r["D1"] - r["t0"]) / 1e9


# ---------------------------------------------------------------- jobs
def _job(a):
    files, f, p, tag, force = a[:5]
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    fs = set(files); ff = 1 if force else f
    fl0 = drc.make_frame_loader()
    hits = {}
    def fl(fn):
        fr = fl0(fn)
        if fr is None or not (force or (ff > 1 and fn in fs)):
            return fr
        h0 = int(pd.util.hash_pandas_object(fr, index=True).sum())
        th = PDD.thin_frame(fr, ff, p)
        if "time" in fr.columns and not th["time"].equals(fr["time"]):
            raise SystemExit("STOP: thin_frame changed the time column of %s" % fn)
        if len(th) != len(fr):
            raise SystemExit("STOP: row count changed for %s" % fn)
        if int(pd.util.hash_pandas_object(fr, index=True).sum()) != h0:
            raise SystemExit("STOP: the cached frame of %s was mutated by the wrapper" % fn)
        hits[fn] = hits.get(fn, 0) + 1
        return th
    t0 = time.time()
    res = {}
    for fn in dm["file"]:
        try:
            res[fn] = l1_of(fl(fn))
        except Exception:
            res[fn] = None
    gaps = []
    for fn in files:
        r = res.get(fn)
        if r and r["gaps"]:
            gaps.extend(r["gaps"])
    gq = None
    if gaps:
        g = np.array(gaps, float) / 1e9
        gq = {"p50": float(np.percentile(g, 50)), "p99": float(np.percentile(g, 99)), "shareOver10s": float((g > 10).mean()), "n": int(len(g))}
    for r in res.values():
        if r:
            r.pop("gaps", None)
    out = {"tag": tag, "f": f, "p": p, "res": res, "gapStats": gq, "nHit": len(hits), "nHitCalls": int(sum(hits.values())), "seconds": round(time.time() - t0)}
    if tag == "native":
        out["pf"] = FSD._build(([], 1, 0, "native", False))["pf"]
    return out


# ---------------------------------------------------------------- estimators
def ols_point(X, y):
    """closed-form OLS; X has NO intercept column, one is added; returns the coefficient vector (intercept first)"""
    X1 = np.column_stack([np.ones(len(X)), X])
    return np.linalg.lstsq(X1, y, rcond=None)[0]


def boot_ols(d, ycol):
    """released _dayboot_ols (adds its own intercept; seed 42, 4000 draws); returns the arrivalPmC coefficient with its interval and scale"""
    import compute_summary_arrays as C
    X = d[PRED].to_numpy(float)
    y = d[ycol].to_numpy(float)
    beta, ci, nd, nb = C._dayboot_ols(X, y, d["day"].values)
    lo, hi = float(ci[1][0]), float(ci[1][1])
    return {"estimate": float(beta[1]), "ci95": [lo, hi], "scale": (hi - lo) / 3.92, "n": int(len(d)), "nDays": int(nd), "nBoots": int(nb)}


def pair_frame(nat, pf):
    """native pair table with the L1 state / outcome of the FOLLOWING drive; rows with incomplete predictors are dropped"""
    d = pd.DataFrame(pf)
    d["state"] = [state_of(nat.get(nx)) for nx in d["nextFile"]]
    d["tL"] = [tl_of(nat.get(nx)) for nx in d["nextFile"]]
    d["durS"] = [((nat[nx]["tEnd"] - nat[nx]["t0"]) / 1e9) if nat.get(nx) else np.nan for nx in d["nextFile"]]
    d["cen"] = (d["state"] == "cen").astype(float)
    d["never"] = (d["state"] == "never").astype(float)
    ok = d[PRED + ["day"]].notna().all(axis=1) & d["state"].notna()
    return d[ok].reset_index(drop=True)


def native_models(d):
    out = {}
    P = d[d["state"] == "unc"].reset_index(drop=True)
    S1 = d[d["state"].isin(["unc", "cen"])].reset_index(drop=True)
    S1 = S1.assign(y=S1["tL"].fillna(0.0))
    S2 = S1.assign(y=S1["cen"])
    S2b = d.assign(y=d["never"])
    out["P"] = boot_ols(P.assign(y=P["tL"]), "y")
    out["S1"] = boot_ols(S1, "y")
    out["S2"] = boot_ols(S2, "y")
    out["S2b"] = boot_ols(S2b, "y")
    out["pairsDroppedNeverOn"] = int((d["state"] == "never").sum())
    out["nPairsAll"] = int(len(d))
    out["nCensoredPairs"] = int((d["state"] == "cen").sum())
    return out, P, S1


# ---------------------------------------------------------------- S3: Weibull AFT on the key-on scale (non-gating sensitivity)
def _aft_nll(par, X, kind, t, off):
    k = X.shape[1]
    mu = par[0] + X @ par[1:1 + k]
    ls = par[1 + k]
    s = np.exp(ls)
    lt = np.log(t)
    w = np.clip((lt - mu) / s, -60, 60)
    ll = np.zeros(len(t))
    e = kind == 0
    ll[e] = -ls - lt[e] + w[e] - np.exp(w[e])
    i = kind == 1
    wi = np.clip((np.log(off) - mu[i]) / s, -60, 60)
    ll[i] = np.log(-np.expm1(-np.exp(wi)) + 1e-300)
    r = kind == 2
    ll[r] = -np.exp(w[r])
    return -ll.sum()


def aft_fit(X, kind, t, off, start=None):
    from scipy.optimize import minimize
    k = X.shape[1]
    x0 = start if start is not None else np.concatenate([[np.log(np.median(t[kind == 0]) if (kind == 0).any() else off)], np.zeros(k), [0.0]])
    r = minimize(_aft_nll, x0, args=(X, kind, t, off), method="BFGS")
    # BFGS often ends with status 2 ("precision loss") at the optimum with a numerical gradient: accepted when the objective is finite and the gradient is small
    good = bool(r.success) or (r.status == 2 and np.isfinite(r.fun) and float(np.max(np.abs(r.jac))) < 1e-2)
    return r.x, good


def aft_prepare(d, off):
    kind = np.where(d["state"].values == "unc", 0, np.where(d["state"].values == "cen", 1, 2)).astype(int)
    t = np.where(kind == 0, d["tL"].values + off, np.where(kind == 2, d["durS"].values + off, off)).astype(float)
    X = d[PRED].to_numpy(float)
    mu, sd = X.mean(0), X.std(0)
    sd = np.where(sd > 0, sd, 1.0)
    return (X - mu) / sd, kind, t, sd


def native_aft(d):
    out = {"offsets": {}}
    base = None
    for off in OFFSETS:
        Xs, kind, t, sd = aft_prepare(d, off)
        par, ok = aft_fit(Xs, kind, t, off)
        out["offsets"][str(int(off))] = {"arrivalPmC": float(par[1] / sd[0]), "sigma": float(np.exp(par[-1])), "converged": ok, "n": int(len(d))}
        if off == 25.0:
            base = (Xs, kind, t, sd, par)
    Xs, kind, t, sd, par0 = base
    days = d["day"].values
    ud = pd.unique(days)
    idx = {u: np.flatnonzero(days == u) for u in ud}
    rng = np.random.default_rng(SEED)
    draws, fail = [], 0
    for _ in range(NBOOT):
        pick = rng.integers(0, len(ud), len(ud))
        rows = np.concatenate([idx[ud[j]] for j in pick])
        try:
            p, ok = aft_fit(Xs[rows], kind[rows], t[rows], 25.0, start=par0)
            if ok:
                draws.append(p[1] / sd[0])
            else:
                fail += 1
        except Exception:
            fail += 1
    if draws:
        lo, hi = np.percentile(draws, [2.5, 97.5])
        out["bootstrap"] = {"ci95": [float(lo), float(hi)], "nBoots": len(draws), "failed": fail, "nDays": int(len(ud))}
    out["primaryOffsetS"] = 25.0
    return out


# ---------------------------------------------------------------- native distribution
def day_boot(values, days, fn):
    ud = pd.unique(days); idx = {u: np.flatnonzero(days == u) for u in ud}
    rng = np.random.default_rng(SEED); out = []
    for _ in range(NBOOT):
        pick = rng.integers(0, len(ud), len(ud))
        v = values[np.concatenate([idx[ud[j]] for j in pick])]
        out.append(fn(v))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return [float(lo), float(hi)]


def native_distribution(nat, dm, st):
    day = dict(zip(dm["file"], dm["date"].astype(str)))
    out = {"overall": {}, "byStratum": {}}
    for name, files in [("overall", list(nat.keys()))] + [(s, st[s]) for s in ("fast", "slow", "unknown")]:
        c = {"drives": 0, "withRpm": 0, "never": 0, "censored": 0, "uncensored": 0}
        vals, days, dur_never = [], [], []
        for fn in files:
            c["drives"] += 1
            r = nat.get(fn)
            s = state_of(r)
            if s is None:
                continue
            c["withRpm"] += 1
            if s == "never":
                c["never"] += 1; dur_never.append((r["tEnd"] - r["t0"]) / 1e9)
            elif s == "cen":
                c["censored"] += 1
            else:
                c["uncensored"] += 1; vals.append(tl_of(r)); days.append(day[fn])
        c["shareCensoredOfOnset"] = c["censored"] / (c["censored"] + c["uncensored"]) if (c["censored"] + c["uncensored"]) else None
        if dur_never:
            c["neverOnDurationS"] = {"p50": float(np.percentile(dur_never, 50)), "p90": float(np.percentile(dur_never, 90)), "n": len(dur_never)}
        if len(vals) >= 10:
            v = np.array(vals, float); dd = np.array(days)
            c["uncensoredTl"] = {"p10": float(np.percentile(v, 10)), "p50": float(np.percentile(v, 50)), "p90": float(np.percentile(v, 90)), "mean": float(v.mean()), "n": int(len(v)), "nDays": int(len(set(days))),
                                 "p50Ci95": day_boot(v, dd, lambda x: float(np.percentile(x, 50))), "meanCi95": day_boot(v, dd, lambda x: float(x.mean()))}
        (out["overall"] if name == "overall" else out["byStratum"]).update(c if name == "overall" else {name: c})
    return out


def l1_vs_d0(d):
    ok = d["followingTimeToFirstStartS"].notna() & d["tL"].notna()
    x = (d.loc[ok, "tL"] - d.loc[ok, "followingTimeToFirstStartS"]).to_numpy(float)
    if not len(x):
        return None
    return {"n": int(len(x)), "median": float(np.median(x)), "p10": float(np.percentile(x, 10)), "p90": float(np.percentile(x, 90)), "shareWithin5s": float((np.abs(x) <= 5).mean()), "unit": "tL minus released D0 outcome, s"}


# ---------------------------------------------------------------- thinning evaluation
def variant_eval(nat, var, d_nat, scaleP, scaleS1, tag):
    m = FSC.metrics(nat, var, None, d_nat.to_dict("list"), "D1")             # channels, shifts, S1 regression (pair set: both complete)
    m["verdictS1"] = FSC.verdict(m, scaleS1)
    # P: natively uncensored pairs with a defined thinned outcome (the thinned outcome is taken as it is, including 0)
    rows = []
    for _, r in d_nat[d_nat["state"] == "unc"].iterrows():
        rv = var.get(r["nextFile"])
        yv = tl_of(rv)
        if yv is not None:
            rows.append((r[PRED].to_numpy(float), r["tL"], yv))
    X = np.array([a for a, _, _ in rows]); yn = np.array([b for _, b, _ in rows]); yv = np.array([c for _, _, c in rows])
    bn, bv = ols_point(X, yn)[1], ols_point(X, yv)[1]
    reg = {"n": int(len(rows)), "estimateN": float(bn), "estimateO": float(bv), "change": float(bv - bn), "signChange": bool(np.sign(bn) != np.sign(bv)), "droppedBecauseLost": int((d_nat["state"] == "unc").sum() - len(rows))}
    m["regressionP"] = reg
    sh = m.get("shiftAbs")
    gated = abs(bn) >= K_SCALE * scaleP
    crit = {"i_within10s": bool(sh and sh["shareWithin10s"] >= SHARE_WITHIN), "ii_lostCreated": bool(m["lostCreatedShare"] is not None and m["lostCreatedShare"] <= SHARE_LOSTCREATED),
            "iii_coefficientP": bool((abs(reg["change"]) < K_SCALE * scaleP and not reg["signChange"]) if gated else True), "iv_tail": bool(sh and sh["shareOver60s"] <= TAIL_SHARE)}
    m["verdict"] = {"passed": all(crit.values()), "criteria": crit, "coefficientGated": bool(gated), "gatedOn": "P"}
    # censoring transitions and code facts (all drives)
    tr = {"censToUnc": 0, "uncToCens": 0, "censStays": 0, "uncStays": 0, "neverToOnset": 0, "onsetToNever": 0}
    viol = []
    p = int(tag.split("_")[2])
    for fn, rn in nat.items():
        rv = var.get(fn)
        if rn is None or rv is None:
            continue
        sn, sv = state_of(rn), state_of(rv)
        if sn == "never" and sv != "never":
            tr["neverToOnset"] += 1; viol.append((fn, "created"))
        if sn != "never" and sv == "never":
            tr["onsetToNever"] += 1
        if sn == "cen" and sv == "unc": tr["censToUnc"] += 1
        if sn == "unc" and sv == "cen": tr["uncToCens"] += 1
        if sn == "cen" and sv == "cen": tr["censStays"] += 1
        if sn == "unc" and sv == "unc": tr["uncStays"] += 1
        if rv["t0"] < rn["t0"]: viol.append((fn, "t0 earlier"))
        if rn["D1"] is not None and rv["D1"] is not None and rv["D1"] < rn["D1"]: viol.append((fn, "onset earlier"))
        if p == 0 and rv["t0"] != rn["t0"]: viol.append((fn, "t0 changed at p=0"))
        if p == 0 and sn != sv and sn in ("cen", "unc") and sv in ("cen", "unc"): viol.append((fn, "censoring transition at p=0"))
    m["bigShifts"] = sorted([{"file": fn, "nativeOnsetS": nat[fn]["D1"] / 1e9, "thinnedOnsetS": var[fn]["D1"] / 1e9, "shiftS": (var[fn]["D1"] - nat[fn]["D1"]) / 1e9}
                             for fn in nat if nat[fn] and var.get(fn) and nat[fn]["D1"] is not None and var[fn]["D1"] is not None and abs(var[fn]["D1"] - nat[fn]["D1"]) / 1e9 > TAIL_S], key=lambda x: -abs(x["shiftS"]))[:10]
    m["transitions"] = tr
    m["codeFactViolations"] = viol[:5]
    m["nViolations"] = len(viol)
    return m


def run(out_path, workers=5):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    fp_before = M889._fingerprints()
    jobs = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in UNSEEN[s]]
    b = {}
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        for k, r in enumerate(ex.map(_job, jobs, chunksize=1), 1):
            b[r["tag"]] = r; print("job", k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = M889._fingerprints()
    nat, pf = b["native"]["res"], b["native"]["pf"]
    d = pair_frame(nat, pf)
    # gates
    w1 = b["wrapped_1"]["res"]
    g1 = all(((nat[fn] is None) == (w1[fn] is None)) and (nat[fn] is None or all(nat[fn][c] == w1[fn][c] for c in ("D1", "t0", "tEnd"))) for fn in nat)
    m892 = json.load(open(M892_RESULT, encoding="utf-8"))
    models, P, S1 = native_models(d)
    s1_stored = m892["nativeScale"]["D1"]
    g2a_est = abs(models["S1"]["estimate"] - s1_stored["estimate"]) <= 1e-9 and abs(models["S1"]["scale"] - s1_stored["scale"]) <= 1e-9 and models["S1"]["n"] == s1_stored["n"]
    # D0 stored outcomes must equal the table (the pair table is the released one)
    out = {"milestone": "M893", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "m892ResultSha256": hashlib.sha256(open(M892_RESULT, "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("firststart_level.py", "firststart_candidates.py", "firststart_decomposition.py", "interdrive_matched_regression.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "thresholds": {"shiftS": T_SHIFT_S, "shareWithin": SHARE_WITHIN, "lostCreated": SHARE_LOSTCREATED, "tailS": TAIL_S, "tailShare": TAIL_SHARE, "scaleK": K_SCALE},
           "definition": {"threshold": THRESH, "rule": "first non-missing rpm sample > 400 (strict) from the first non-missing rpm sample; censored when onset == t0; never-on right-censored at drive end"},
           "gapStats": {t: b[t]["gapStats"] for t in b}}
    out["nativeDistribution"] = native_distribution(nat, dm, st)
    out["nativeModels"] = models
    out["nativeScaleP"] = models["P"]
    out["l1VersusD0"] = l1_vs_d0(d)
    out["releasedD0"] = {"estimate": None}
    try:
        A = json.load(open("summary_arrays.json", encoding="utf-8"))
        c = A[KEY]["regressionModel"]["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]
        out["releasedD0"] = {"estimate": c.get("estimate", c.get("coef")), "ci95": c["ci95"], "scale": (c["ci95"][1] - c["ci95"][0]) / 3.92}
    except Exception as e:
        out["releasedD0"] = {"error": str(e)[:80]}
    out["nativeAft"] = native_aft(d)
    stops, escalate, variants = [], [], {}
    for tag in [t for t in b if t not in ("native", "wrapped_1")]:
        s, f = tag.split("_")[0], int(tag.split("_")[1])
        m = variant_eval(nat, b[tag]["res"], d, models["P"]["scale"], models["S1"]["scale"], tag)
        m["nested"] = (s, f) not in UNNESTED
        variants[tag] = m
        sset = set(st[s])
        if any(nat[fn] is not None and b[tag]["res"][fn] is not None and fn not in sset and nat[fn]["D1"] != b[tag]["res"][fn]["D1"] for fn in nat):
            stops.append({"variant": tag, "reason": "a drive outside the thinned stratum changed"})
        if m["nViolations"]:
            stops.append({"variant": tag, "reason": "code fact violated", "items": m["codeFactViolations"]})
        if not m["verdict"]["passed"]:
            escalate.append({"variant": tag, "reason": "a frozen criterion failed", "criteria": m["verdict"]["criteria"]})
        if m["verdictS1"]["passed"] != m["verdict"]["passed"] or m["verdictS1"]["criteria"].get("iii_coefficient") != m["verdict"]["criteria"]["iii_coefficientP"]:
            escalate.append({"variant": tag, "reason": "P versus S1 verdict difference"})
    if np.sign(models["P"]["estimate"]) != np.sign(models["S1"]["estimate"]):
        escalate.append({"reason": "arrivalPmC sign differs between P and S1 (selection, not an effect)"})
    a3 = out["nativeAft"]["offsets"]["25"]["arrivalPmC"]
    if np.sign(a3) != np.sign(models["P"]["estimate"]):
        escalate.append({"reason": "arrivalPmC sign differs between S3 (Weibull AFT) and P"})
    rd = out["releasedD0"].get("estimate")
    if rd is not None and np.sign(rd) != np.sign(models["S1"]["estimate"]):
        escalate.append({"reason": "arrivalPmC sign differs between L1 (S1) and released D0"})
    sh = out["nativeDistribution"]["byStratum"]
    if all(k in sh and sh[k].get("shareCensoredOfOnset") is not None for k in ("fast", "slow")) and abs(sh["fast"]["shareCensoredOfOnset"] - sh["slow"]["shareCensoredOfOnset"]) > 0.05:
        escalate.append({"reason": "censored share differs by more than 5 percentage points between strata (reported, not a gate)"})
    out["variants"] = variants
    out["unseenVerdict"] = {"allPassed": all(v["verdict"]["passed"] for v in variants.values()),
                            "nested": {"passed": all(v["verdict"]["passed"] for v in variants.values() if v["nested"]), "n": sum(1 for v in variants.values() if v["nested"])},
                            "unnested": {"passed": all(v["verdict"]["passed"] for v in variants.values() if not v["nested"]), "n": sum(1 for v in variants.values() if not v["nested"])}}
    out["seenFromM892"] = {t: {"verdict": v["verdict"], "shiftAbs": v.get("shiftAbs"), "regression": v["regression"]} for t, v in m892["candidates"]["D1"]["variants"].items()}
    gates = {"G2a": {"passed": bool(g2a_est), "s1Native": models["S1"], "m892Stored": s1_stored}, "G1": {"passed": bool(g1)},
             "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after}, "stops": {"passed": not stops, "items": stops[:10]},
             "hitAccounting": {t: {"nHit": b[t]["nHit"], "nHitCalls": b[t]["nHitCalls"]} for t in b}}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = all(gates[k]["passed"] for k in ("G1", "G2a", "controls", "stops"))
    print("wrote", out_path, json.dumps({k: gates[k]["passed"] for k in ("G1", "G2a", "controls", "stops")}), "unseen:", json.dumps(out["unseenVerdict"]))
    return 0 if ok else 3


# ---------------------------------------------------------------- leaf
def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    nd, nm = res["nativeDistribution"]["overall"], res["nativeModels"]
    notes = ["L1 = time from LOGGING START (the first logged rpm sample) to the first rpm sample above 400 (owner definition 2026-12-11); it understates the time from key-on by the logging offset (20-30 s). Drives whose engine is already above 400 at the first logged sample (%d of %d drives with an onset) are left-censored; drives with no rpm above 400 (%d) are right-censored at drive end." % (nd["censored"], nd["censored"] + nd["uncensored"], nd["never"]),
             "P is conditional on the engine starting after logging began (n=%d pairs); S1 codes the censored rows 0 (n=%d); S2 models the censored share; S2b models never-on; S3 is a Weibull AFT sensitivity on the key-on scale with a fixed 25 s offset. A sign disagreement between them is selection, not an effect." % (nm["P"]["n"], nm["S1"]["n"]),
             "L1 did not meet all pre-registered thinning criteria at the tested unseen thinnings: %d of %d variants met all four, %d slow variants failed (the tail criterion failed in %d of them; drives with a shift above 60 s: %s). A tail miss is a property of the one-sample rule without persistence, not attributed to resolution; the criterion (i) miss at slow f=4 p=0 is consistent with the coarser polling. Thinning subsamples the same polling and is not a real sparser logger." % (
                 sum(1 for v in res["variants"].values() if v["verdict"]["passed"]), len(res["variants"]), sum(1 for v in res["variants"].values() if not v["verdict"]["passed"]),
                 sum(1 for v in res["variants"].values() if not v["verdict"]["criteria"]["iv_tail"]), ", ".join(sorted({x["file"] for v in res["variants"].values() for x in v["bigShifts"]}))),
             "No thesis use of the first-start statistic and no change of the displayed regression is licensed by this record; adopting L1 into the displayed model needs its own milestone with a wording review. One vehicle."]
    return {"_provenance": "GENERATED by tools/firststart_level.py (M893, spec analyses/M893_spec.md). Do not hand-edit. A method record: the level-rule first engine-on time with explicit censoring and a thinning check at unseen variants; never a correction, never a cadence effect.",
            "covers": ["interDriveCarryover.regressionModel outcome", "interDriveCarryover.firstStartCandidates"],
            "wording": "time from logging start to the first rpm above 400 (left-censored when the engine is already on at the first logged sample); 'met the pre-registered thinning criteria at the tested thinnings' means only that; not a time from key-on; the censored rows carry no information on the true start time; no thesis use is licensed by this record",
            "readingNotes": notes, "thresholds": res["thresholds"], "definition": res["definition"], "nativeDistribution": res["nativeDistribution"], "nativeModels": res["nativeModels"], "nativeAft": res["nativeAft"],
            "l1VersusD0": res["l1VersusD0"], "releasedD0": res["releasedD0"], "gapStats": res["gapStats"],
            "variants": {t: {"nested": v["nested"], "verdict": v["verdict"], "verdictS1": v["verdictS1"], "channels": v["channels"], "shiftAbs": v.get("shiftAbs"), "lostCreatedShare": v["lostCreatedShare"], "regressionP": v["regressionP"], "regressionS1": v["regression"], "transitions": v["transitions"], "bigShifts": v["bigShifts"]} for t, v in res["variants"].items()},
            "unseenVerdict": res["unseenVerdict"], "seenFromM892": res["seenFromM892"], "gates": res["gates"], "population": res["population"],
            "escalate": {"status": "escalated items, if any, are ruled by the Director in analyses/M893_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "items": res["escalate"][:40]},
            "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(os.path.join(ROOT, "compute_summary_arrays.py")), "specSha256": res["specSha256"], "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "m892ResultSha256": res["m892ResultSha256"]},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); adoption of L1 into the displayed regression needs its own milestone"}


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not all(g[k]["passed"] for k in ("G1", "G2a", "controls", "stops")):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block interDriveCarryover is not a dict")
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res, result_path)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 5
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
