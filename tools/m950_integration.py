#!/usr/bin/env python3
"""M950 (spec analyses/M950_spec.md Rev 1): which throughput integration rule. Synthetic known answer (T1), thinning (T2), current noise (T3), corpus (T4).

  python tools/m950_integration.py          # writes analyses/M950_result.json, M950_drives.csv, M950_dependents.json

R0 = released rule (linear power, zero-crossing split). C1 = trapezoid of each direction separately. H = left hold. D = C1 with a current deadband.
Nothing in drive_master.csv, the payload or the dashboard is changed.
"""
import io, json, os, re, subprocess, sys
import numpy as np
import pandas as pd
from scipy.signal import lfilter
from scipy.special import erfc

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
import m948_r_map as M                                  # noqa: E402  (raw path, ambient, hashes)
import integration_scenarios as IS                      # noqa: E402  (the production I/V loader, alignment and R0)

OUT = os.path.join(REPO, "analyses")
SEED, NBOOT, CAP_S = 42, 4000, 5.0
RULES = ("R0", "C1", "H")
DEADBANDS = (0.5, 1.0, 2.0)
FAST_DT = 1.1
THIN = (2, 3)
RPM_OFF, NOISE_PAIR_S = 400.0, 2.0
SPEED_COLS = ("[VCM] Vehicle Speed (km/h)", "Швидкість автомобіля (km/h)")
RPM_COL = "Оберти двигуна (rpm)"
GRID, MINUTES = 0.01, 30
REP_BLOCK, REP_MAX, SE_TARGET = 200, 2000, 0.05
SIGNALS = ("ou1", "ou3", "ou10", "step2", "step8", "ramp5", "ramp15", "band")
GATING_STRICT = ("ou1", "ou3", "ou10", "step2", "step8")
INTERVALS = (0.8, 1.1, 1.5)
VARIANTS = ("clean", "noisy", "filter0.5", "average0.5", "average1", "correlatedInterval")
GATING_VARIANTS = ("clean", "noisy")


# ---------------------------------------------------------------- rules

def rules(P, d):
    """(discharge, charge) in power x duration units for each rule. P: samples; d: duration of each interval (len(P)-1)."""
    p0, p1 = P[:-1], P[1:]
    pos = (np.maximum(p0, 0), np.maximum(p1, 0))
    neg = (np.maximum(-p0, 0), np.maximum(-p1, 0))
    c1 = (float(d @ (pos[0] + pos[1]) / 2), float(d @ (neg[0] + neg[1]) / 2))
    den = np.abs(p0) + np.abs(p1)
    den = np.where(den > 0, 2 * den, 1.0)
    cross = p0 * p1 < 0
    r0d = np.where(cross, d * (pos[0] ** 2 + pos[1] ** 2) / den, d * (pos[0] + pos[1]) / 2)
    r0c = np.where(cross, d * (neg[0] ** 2 + neg[1] ** 2) / den, d * (neg[0] + neg[1]) / 2)
    return {"R0": (float(r0d.sum()), float(r0c.sum())), "C1": c1, "H": (float(d @ pos[0]), float(d @ neg[0]))}


def gross(P, d):
    return {k: v[0] + v[1] for k, v in rules(P, d).items()}


def rectification(current, sigma):
    """E|x+e| - |x| for e ~ N(0, sigma), x = max(|observed| - 2 sigma, 0)."""
    x = np.maximum(np.abs(current) - 2 * sigma, 0.0)
    return sigma * np.sqrt(2 / np.pi) * np.exp(-x ** 2 / (2 * sigma ** 2)) - x * erfc(x / (sigma * np.sqrt(2)))


def excess_kwh(current, vw, sigma):
    """rectification excess in kWh: current (A) times vw (volt x hours / 1000)."""
    return float(rectification(current, sigma) @ vw)


def day_ratio(num, den, days, draws=NBOOT, seed=SEED):
    """Day-clustered percentile bootstrap of sum(num)/sum(den); with den None, of sum(num)."""
    df = pd.DataFrame({"n": np.asarray(num, float), "d": 1.0 if den is None else np.asarray(den, float), "day": np.asarray(days)}).groupby("day").sum()
    n, d = df["n"].to_numpy(), df["d"].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(n), size=(draws, len(n)))
    if den is None:
        est, boot = n.sum(), n[idx].sum(1)
    else:
        est, boot = n.sum() / d.sum(), n[idx].sum(1) / d[idx].sum(1)
    return {"estimate": float(est), "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]}


# ---------------------------------------------------------------- corpus

def standstill(path):
    """times (datetime64) and flag: engine off and speed 0, per rpm and speed sample pair."""
    head = pd.read_csv(path, nrows=0, encoding="utf-8-sig").columns
    spd = next((c for c in SPEED_COLS if c in head), None)
    if spd is None or RPM_COL not in head:
        return None
    from drive_raw_cache import fast_time
    raw = pd.read_csv(path, usecols=["time", spd, RPM_COL], encoding="utf-8-sig", low_memory=False)
    t = fast_time(raw["time"], mixed=True)
    out = []
    for col in (RPM_COL, spd):
        v = pd.to_numeric(raw[col], errors="coerce")
        m = v.notna()
        out.append(pd.DataFrame({"t": t[m].values, col: v[m].values}).sort_values("t"))
    return out[0], out[1], spd


def standstill_diffs(path, I):
    """successive current differences over consecutive samples <= 2 s apart, both with engine off and speed 0."""
    st = standstill(path)
    if st is None or len(st[0]) < 2 or len(st[1]) < 2:
        return np.array([])
    rpm, speed, spd = st
    tol = pd.Timedelta(seconds=NOISE_PAIR_S)
    e = pd.merge_asof(I, rpm, on="t", direction="nearest", tolerance=tol)
    e = pd.merge_asof(e, speed, on="t", direction="nearest", tolerance=tol)
    still = ((e[RPM_COL] <= RPM_OFF) & (e[spd] == 0)).to_numpy()
    gap = e["t"].diff().dt.total_seconds().to_numpy()[1:]
    ok = still[1:] & still[:-1] & (gap <= NOISE_PAIR_S) & (gap > 0)
    return np.diff(e["v"].to_numpy())[ok]


def aligned_series(path):
    I, V = IS.load_iv(path)
    if I is None or V is None or len(I) < 3:
        return None
    e = IS._aligned(I, V, IS.BASE_TOL_MS)
    if len(e) < 2:
        return None
    t = e["t"]
    cur = -e["v"].to_numpy()
    volt = e["V"].to_numpy()
    gap = t.diff().dt.total_seconds().to_numpy()[1:]
    d = np.clip(np.nan_to_num(gap, nan=0.0), 0, CAP_S)
    return {"I": I, "V": V, "cur": cur, "volt": volt, "P": cur * volt / 1000.0, "d": d, "gap": gap}


def drive_row(s):
    """all per-drive sums; energies in kWh."""
    P, d = s["P"], s["d"] / 3600.0
    out = {}
    for name, (dis, chg) in rules(P, d).items():
        out[f"{name}_dis"], out[f"{name}_chg"] = dis, chg
    for th in DEADBANDS:
        r = rules(np.where(np.abs(s["cur"]) < th, 0.0, P), d)["C1"]
        out[f"D{th}_dis"], out[f"D{th}_chg"] = r
    out["nIntervals"] = int((d > 0).sum())
    out["nSignChange"] = int(((P[:-1] * P[1:] < 0) & (d > 0)).sum())
    out["medianDt"], out["medianV"] = float(np.median(s["gap"])), float(np.median(s["volt"]))
    w = np.r_[d / 2, 0] + np.r_[0, d / 2]
    out["sumW"], out["sumWP"], out["sumWP2"] = float(w.sum()), float(w @ P), float(w @ P ** 2)
    return out, w


def thinned(P, d):
    """per k: rule sums on thinned samples and on the full series over the same spans, all phases."""
    c = np.r_[0.0, np.cumsum(d)]
    out = {}
    for k in THIN:
        thin, full = dict.fromkeys(RULES, 0.0), dict.fromkeys(RULES, 0.0)
        for phase in range(k):
            idx = np.arange(phase, len(P), k)
            if len(idx) < 2:
                continue
            a = gross(P[idx], np.diff(c[idx]))
            b = gross(P[idx[0]:idx[-1] + 1], d[idx[0]:idx[-1]])
            for r in RULES:
                thin[r] += a[r]
                full[r] += b[r]
        for r in RULES:
            out[f"k{k}_{r}_thin"], out[f"k{k}_{r}_full"] = thin[r], full[r]
    return out


def master_table():
    cols = ["file", "date", "gross_discharge_kwh", "gross_charge_kwh", "gross_throughput_kwh", "gtc", "fce"]
    return pd.read_csv(os.path.join(REPO, "drive_master.csv"), usecols=cols, encoding="utf-8")


def corpus():
    m = master_table()
    m = m[np.isfinite(m["gross_discharge_kwh"])].reset_index(drop=True)
    amb = M.ambient_means()
    rows, diffs, keep = [], [], []
    for r in m.itertuples():
        p = M.resolve_raw_any(r.file)
        if p is None:
            raise SystemExit(f"M950: no raw file for {r.file}")
        s = aligned_series(p)
        row = {"file": r.file, "date": r.date, "ambient": amb.get(r.file, np.nan), "masterDis": r.gross_discharge_kwh, "masterChg": r.gross_charge_kwh,
               "masterGtc": r.gtc, "masterFce": r.fce}
        if s is None:
            row.update({f"{n}_{x}": 0.0 for n in RULES + tuple(f"D{t}" for t in DEADBANDS) for x in ("dis", "chg")})
            row.update(nIntervals=0, nSignChange=0, medianDt=np.nan, medianV=np.nan, sumW=0.0, sumWP=0.0, sumWP2=0.0)
        else:
            out, w = drive_row(s)
            row.update(out)
            if out["medianDt"] <= FAST_DT:
                row.update(thinned(s["P"], s["d"] / 3600.0))
            diffs.append(standstill_diffs(p, s["I"]))
            keep.append((len(rows), s["cur"], s["volt"] * w / 1000.0))      # w in hours
        rows.append(row)
    return pd.DataFrame(rows), np.concatenate(diffs), keep


def noise_alternatives(diffs):
    """other sigma estimators on the same standstill differences (post hoc: the registered gate uses the median)."""
    a = np.abs(diffs)
    return {"trimmed99": float(np.sqrt(np.mean(a[a <= np.percentile(a, 99)] ** 2) / 2)), "rms": float(np.sqrt(np.mean(a ** 2) / 2))}


def noise(diffs):
    a = np.round(np.abs(diffs), 6)
    nz = a[a > 0]
    vals, n = np.unique(nz, return_counts=True)
    q = float(vals[n >= 0.01 * len(nz)].min())
    mad = float(1.4826 * np.median(a) / np.sqrt(2))
    return {"q_A": q, "sigmaFromDifferences_A": mad, "sigma_A": max(mad, q / np.sqrt(12)), "nDifferences": int(len(a)), "shareZeroDifferences": float((a == 0).mean())}


# ---------------------------------------------------------------- T1

def signal(kind, rng, n):
    if kind.startswith("ou"):
        a = np.exp(-GRID / float(kind[2:]))
        x = lfilter([np.sqrt(1 - a * a)], [1, -a], rng.standard_normal(n), zi=[a * rng.standard_normal()])[0]
    elif kind.startswith("step"):
        hold = float(kind[4:])
        edges = np.cumsum(rng.exponential(hold, int(n * GRID / hold * 3) + 20))
        x = rng.standard_normal(len(edges) + 1)[np.searchsorted(edges, np.arange(n) * GRID)]
    elif kind.startswith("ramp"):
        step = float(kind[4:])
        knots = np.arange(0, n * GRID + 2 * step, step) - rng.uniform(0, step)
        x = np.interp(np.arange(n) * GRID, knots, rng.standard_normal(len(knots)))
    else:                                            # band-limited: periods 4 to 60 s
        f = np.fft.rfftfreq(n, GRID)
        z = np.fft.rfft(rng.standard_normal(n))
        z[(f < 1 / 60) | (f > 1 / 4)] = 0
        x = np.fft.irfft(z, n)
    return (x - x.mean()) / x.std()


def one_rep(kind, interval, mu, sd, q_kw, sig_kw, rng):
    n = int(MINUTES * 60 / GRID)
    true = mu + sd * signal(kind, rng, n)
    cum = np.r_[0.0, np.cumsum(np.abs(true)) * GRID]
    steps = interval * (1 + rng.uniform(-0.2, 0.2, int(n * GRID / interval * 1.6) + 10))
    t = np.cumsum(steps) - rng.uniform(0, interval)
    t = t[(t >= 1.0) & (t < n * GRID - GRID)]
    idx = np.round(t / GRID).astype(int)
    a = np.exp(-GRID / 0.5)
    filt = lfilter([1 - a], [1, -a], true, zi=[a * true[0]])[0]
    cs = np.r_[0.0, np.cumsum(true)]
    avg = lambda i, sec: (cs[i + 1] - cs[i + 1 - int(sec / GRID)]) / int(sec / GRID)
    noisy = np.round((true[idx] + sig_kw * rng.standard_normal(len(idx))) / q_kw) * q_kw
    absmean, absd = np.abs(true).mean(), np.abs(true).std()
    ic, j, u = [], int(rng.uniform(0, interval) / GRID) + 100, rng.uniform(-0.2, 0.2, len(steps))
    k = 0
    while j < n:
        ic.append(j)
        j += int(round(interval * (1 + u[k % len(u)] + 0.3 * min(max((abs(true[j]) - absmean) / absd, -1), 1)) / GRID))
        k += 1
    ic = np.array(ic)
    sets = {"clean": (idx, true[idx]), "noisy": (idx, noisy), "filter0.5": (idx, filt[idx]), "average0.5": (idx, avg(idx, 0.5)),
            "average1": (idx, avg(idx, 1.0)), "correlatedInterval": (ic, true[ic])}
    out = {}
    for name, (i, P) in sets.items():
        d = np.diff(i) * GRID
        truth = cum[i[-1]] - cum[i[0]]
        g = gross(P, d)
        out[name] = ([100 * (g[r] / truth - 1) for r in RULES], float((P[:-1] * P[1:] < 0).mean()))
    return out


def synthetic(stats, q_kw, sig_kw, block=REP_BLOCK, rep_max=REP_MAX, signals=SIGNALS, intervals=INTERVALS):
    cells = []
    for si, kind in enumerate(signals):
        for ii, interval in enumerate(intervals):
            mu, sd = stats["fast" if interval <= FAST_DT else "slow"]
            rng = np.random.default_rng([SEED, si, ii])
            err, share = {v: [] for v in VARIANTS}, {v: [] for v in VARIANTS}
            while True:
                for _ in range(block):
                    for v, (e, s) in one_rep(kind, interval, mu, sd, q_kw, sig_kw, rng).items():
                        err[v].append(e)
                        share[v].append(s)
                n = len(err["clean"])
                worst = max(float(np.std(np.array(err[v])[:, :2], axis=0, ddof=1).max()) / np.sqrt(n) for v in VARIANTS)
                if worst <= SE_TARGET or n >= rep_max:
                    break
            for v in VARIANTS:
                e = np.array(err[v])
                bias = e.mean(0)
                paired = np.sign(bias[0]) * e[:, 0] - np.sign(bias[1]) * e[:, 1]
                cells.append({"signal": kind, "interval_s": interval, "variant": v, "reps": n, "signChangeShare": float(np.mean(share[v])),
                              "bias_pct": dict(zip(RULES, map(float, bias))), "mcse_pct": dict(zip(RULES, map(float, e.std(0, ddof=1) / np.sqrt(n)))),
                              "rmse_pct": dict(zip(RULES, map(float, np.sqrt((e ** 2).mean(0))))),
                              "absBiasR0minusC1": float(paired.mean()), "absBiasR0minusC1_se": float(paired.std(ddof=1) / np.sqrt(n))})
    return cells


def t1_gate(cells):
    fail = []
    for c in cells:
        if c["variant"] not in GATING_VARIANTS:
            continue
        ok = abs(c["bias_pct"]["C1"]) <= abs(c["bias_pct"]["R0"]) + 0.1
        if c["signal"] in GATING_STRICT:
            ok = ok and c["absBiasR0minusC1"] > 2 * c["absBiasR0minusC1_se"]
        if not ok:
            fail.append({k: c[k] for k in ("signal", "interval_s", "variant")} | {"R0": c["bias_pct"]["R0"], "C1": c["bias_pct"]["C1"]})
    return {"pass": not fail, "failedCells": fail}


# ---------------------------------------------------------------- dependents

COLUMNS = ("gross_discharge_kwh", "gross_charge_kwh", "gross_throughput_kwh", "net_draw_kwh", "gtc", "fce", "efc", "charge_fraction",
           "regen_share_of_charge", "charge_eng_on_kwh", "charge_eng_off_kwh", "charge_eng_only_kwh", "charge_dual_kwh", "charge_pure_regen_kwh",
           "charge_lowtq_engoff_kwh", "rf_efc", "rf_efc_f05")


def dependents():
    files = subprocess.run(["git", "ls-files", "*.py"], cwd=REPO, capture_output=True, encoding="utf-8").stdout.split()
    files = [f for f in files if not f.startswith(("analyses/", "tests/", "runs/", "audit/", "docs/")) and not f.startswith("test_")]
    pat = re.compile(r"['\"](" + "|".join(COLUMNS) + r")['\"]")
    uses, split = {}, []
    for f in files:
        with open(os.path.join(REPO, f), encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        found = sorted(set(pat.findall(text)))
        if found:
            uses[f] = found
        if re.search(r"p0 ?\*\* ?2|_p0\*\*2|zero.crossing.aware", text):
            split.append(f)
    with open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8") as fh:
        A = json.load(fh)
    want = re.compile(r"throughput|gtc|fce|efc|grossdis|grossch|chargefrac|regenshare", re.I)

    def hit(o):
        if isinstance(o, dict):
            return any(want.search(k) or hit(v) for k, v in o.items())
        if isinstance(o, list):
            return any(hit(v) for v in o[:3])
        return False
    keys = sorted(k for k, v in A.items() if not k.startswith("_") and (want.search(k) or hit(v)))
    return {"milestone": "M950", "masterColumns": list(COLUMNS), "scriptsReadingThem": uses, "scriptsWithTheR0Split": split,
            "payloadTopLevelKeysByName": keys,
            "thresholdAndModelUses": [
                "compute_drive_summary_v6.py ens_outlier rule R1: distance > 5 km and gross_throughput_kwh < 0.3 (a switch keeps ens_outlier_v2 fixed)",
                "compute_drive_summary_v6.py LOF features thr_per100km (gross_throughput_kwh) and efc_per100km (gtc)"], "note": "found by name matching; a later switch confirms each one"}


# ---------------------------------------------------------------- run

def run():
    df, diffs, keep = corpus()
    days = df["date"].to_numpy()
    thr = {n: df[f"{n}_dis"] + df[f"{n}_chg"] for n in RULES + tuple(f"D{t}" for t in DEADBANDS)}

    dev = np.maximum(np.abs(df["R0_dis"] - df["masterDis"]), np.abs(df["R0_chg"] - df["masterChg"]))
    net_dev = float(np.abs((df["C1_dis"] - df["C1_chg"]) - (df["R0_dis"] - df["R0_chg"])).max())
    repro = {"maxAbsDevKwh": float(dev.max()), "pass": bool(dev.max() <= IS.BASE_MATCH_GATE_KWH), "maxNetDifferenceC1R0Kwh": net_dev,
             "netUnchanged": net_dev <= 1e-6}
    if not repro["pass"]:
        raise SystemExit(f"M950: R0 does not reproduce the master ({repro}); stop")

    totals = {n: {"throughputKwh": day_ratio(t, None, days), "dischargeKwh": float(df[f"{n}_dis"].sum()), "chargeKwh": float(df[f"{n}_chg"].sum()),
                  "ratioToR0": day_ratio(t, thr["R0"], days)} for n, t in thr.items()}
    ratio = totals["C1"]["ratioToR0"]["estimate"]
    month = df["date"].str[:7]
    amb = df["ambient"]
    from seasonal_core import classify_thermal_regime
    cls = amb.map(lambda a: classify_thermal_regime(a) if np.isfinite(a) else "unknown").astype(str)
    strata = {}
    for name, lab in (("cadence", np.where(df["medianDt"] <= FAST_DT, "fast", "slow")), ("month", month.to_numpy()), ("thermal", cls.to_numpy())):
        strata[name] = {}
        for g in sorted(set(lab)):
            m = lab == g
            strata[name][g] = dict(day_ratio(thr["C1"][m], thr["R0"][m], days[m]), nDrives=int(m.sum()), nDays=int(len(set(days[m]))),
                                   signChangeShare=float(df["nSignChange"][m].sum() / df["nIntervals"][m].sum()))
    t4 = {"nDrives": int(len(df)), "nDays": int(len(set(days))), "totals": totals, "signChangeShare": float(df["nSignChange"].sum() / df["nIntervals"].sum()),
          "gtcMasterBasis": {"R0": float(df["masterGtc"].sum()), "C1": float(df["masterGtc"].sum() * ratio)},
          "fceMasterBasis": {"R0": float(df["masterFce"].sum()), "C1": float(df["masterFce"].sum() * ratio)}, "C1overR0": strata}

    fast = df[df["medianDt"] <= FAST_DT]
    t2 = {"nDrives": int(len(fast)), "nDays": int(fast["date"].nunique()),
          "ratioToFullRate": {f"k{k}": {r: day_ratio(fast[f"k{k}_{r}_thin"].fillna(0), fast[f"k{k}_{r}_full"].fillna(0), fast["date"]) for r in RULES} for k in THIN}}
    t2["pass"] = all(abs(t2["ratioToFullRate"][f"k{k}"]["C1"]["estimate"] - 1) <= 0.005 for k in THIN)

    nz = noise(diffs)
    excess = {}
    for mult in (1, 2):
        s = nz["sigma_A"] * mult
        kwh = float(sum(excess_kwh(cur, vw, s) for _, cur, vw in keep))
        excess[f"sigmaX{mult}"] = {"kWh": kwh, "pctOfC1": 100 * kwh / float(thr["C1"].sum())}
    diff = float((thr["C1"] - thr["R0"]).sum())
    sensitivity = {}
    for name, s in noise_alternatives(diffs).items():
        kwh = float(sum(excess_kwh(cur, vw, 2 * s) for _, cur, vw in keep))
        sensitivity[name] = {"sigma_A": s, "boundAt2SigmaKWh": kwh, "pctOfC1": 100 * kwh / float(thr["C1"].sum()), "shareOfC1MinusR0": kwh / diff,
                             "wouldPass": 100 * kwh / float(thr["C1"].sum()) <= 1.0 and kwh < diff / 2}
    t3 = dict(nz, rectification=excess, c1MinusR0Kwh=diff, sensitivityPostHoc=sensitivity,
              **{"pass": excess["sigmaX2"]["pctOfC1"] <= 1.0 and excess["sigmaX2"]["kWh"] < diff / 2})

    stats = {}
    for name, m in (("fast", df["medianDt"] <= FAST_DT), ("slow", df["medianDt"] > FAST_DT)):
        g = df[m]
        mu = g["sumWP"].sum() / g["sumW"].sum()
        stats[name] = (float(mu), float(np.sqrt(g["sumWP2"].sum() / g["sumW"].sum() - mu ** 2)))
    vmed = float(np.median(df["medianV"].dropna()))
    cells = synthetic(stats, nz["q_A"] * vmed / 1000.0, nz["sigma_A"] * vmed / 1000.0)
    t1 = dict(t1_gate(cells), corpusPowerMeanSd_kW=stats, packVoltageV=vmed,
              corpusSignChangeShare={n: strata["cadence"][n]["signChangeShare"] for n in strata["cadence"]}, cells=cells)

    gates = {"T1": t1["pass"], "T2codeCheck": t2["pass"], "T3noise": t3["pass"], "T4reproductionAndNet": repro["pass"] and repro["netUnchanged"]}
    res = {"milestone": "M950", "spec": "analyses/M950_spec.md", "specSha256": M.sha_file(os.path.join(OUT, "M950_spec.md")),
           "scriptSha256": M.sha_file(os.path.abspath(__file__)), "masterMd5": M.md5_file(os.path.join(REPO, "drive_master.csv")),
           "gates": gates, "recommendation": "C1 as headline" if all(gates.values()) else "keep R0 and show C1 beside it",
           "wording": "rule-dependent under the instantaneous-sampling assumption", "reproduction": repro, "T1": t1, "T2": t2, "T3": t3, "T4": t4}
    cols = ["file", "date", "medianDt", "nIntervals", "nSignChange"] + [f"{n}_{x}" for n in thr for x in ("dis", "chg")]
    df[cols].to_csv(os.path.join(OUT, "M950_drives.csv"), index=False, encoding="utf-8", lineterminator="\n", float_format="%.10g")
    M.write_json(os.path.join(OUT, "M950_result.json"), res)
    M.write_json(os.path.join(OUT, "M950_dependents.json"), dependents())
    print(json.dumps({"gates": gates, "recommendation": res["recommendation"], "C1overR0": totals["C1"]["ratioToR0"], "noise": {k: t3[k] for k in ("q_A", "sigma_A", "rectification")}}))


if __name__ == "__main__":
    run()
