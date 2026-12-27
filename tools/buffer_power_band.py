#!/usr/bin/env python3
"""M925 (spec analyses/M925_spec.md Rev 2): buffer power and energy in the 80-120 km/h band and strict records, shown BESIDE the existing M597 (highwayShare) and M792 (highwayStates) views.
Master columns, the Records leaves and the existing blocks are not touched.

Frame (the M597 / M792 frame, unit-tested): the current samples (|I| < 900 A) are the base; voltage, rpm, speed and the fuel rate are the NEAREST sample within 1.5 s / 3 s / 3 s / 3 s with the source timestamps kept;
a current sample without a voltage is dropped (its elapsed time moves into the next step); Id = -I (discharge positive); the step dt belongs to the sample at the END of the interval and is clipped to [0, 5] s;
power P = V x Id / 1000 kW sits at the same end sample ("battery power computed from logged V and I", sign-aware: discharge energy E+ and charge energy E- are never netted).
Classes: speed zone (the seven M792 zones, half-open; the merged band is the inclusive [80, 120] km/h of M597); RPM state rotating (> 400, tools/engine_on_rule.py) / stopped / unknown; current state for
tau in {0, 5, 10} A (DISCHARGE Id > tau, CHARGE Id < -tau); fuel state per sample: positive / zero / instrumented-not-aligned / uninstrumented, constant-flow drives (M908) their own class.
Episodes use the strict interval rule (consecutive qualifying samples whose interval is at most G = 2.5 s; duration = the sum of those intervals); the capped per-sample version is the pipeline's and a sensitivity.
Strict record: speed >= 130 km/h, engine turning (the shared engine rule), Id > 0 at BOTH ends of every interval, speed and rpm samples within 2 s of the current sample, no interval above G (primary 2.5, sensitivities 1.6 and 5);
a drive whose median native current interval exceeds G is NOT ELIGIBLE (never 0). Day-clustered intervals only (owner rule), records are sampled extrema (no interval).
Modes: --check (writes analyses/M925_result.json) | --splice. Usage: python tools/buffer_power_band.py --check|--splice [--sample N]"""
import hashlib, inspect, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for _p in (ROOT, os.path.join(ROOT, "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

EDGES = [20.0, 40.0, 60.0, 80.0, 100.0, 120.0]
ZONES = ["0-20", "20-40", "40-60", "60-80", "80-100", "100-120", "120+"]
REGIONS = ZONES + ["80-120"]                 # index 7 = the merged band (inclusive, M597)
TAUS = (0.0, 5.0, 10.0)
RPM_THR = 400.0
DT_CAP_S = 5.0
G_PRIMARY, G_SENS = 2.5, (1.6, 5.0)
AGE_MAX_S = 2.0
FUEL_CLASSES = ["positive", "zero", "notAligned", "uninstrumented", "constantFlow"]
RSTATES = ["rotating", "stopped", "unknown"]
FLOOR_S, DISP_DRIVES, DISP_DAYS = 120.0, 10, 5
SEED, DRAWS, MIN_DAYS = 42, 4000, 5
OUT = os.path.join(ROOT, "analyses", "M925_result.json")
CACHE = os.path.join(ROOT, "probe_cache")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "bufferPowerBand"


# ---------------------------------------------------------------- frame
def _near(base, other, name, tol):
    o = other.rename(columns={"v": name}).assign(**{"ts_" + name: other["t"]})
    return pd.merge_asof(base, o, on="t", direction="nearest", tolerance=pd.Timedelta(tol))


def frame_from_series(I, V, spd, eng, fuel_series, fuel_instrumented, constant_flow=False):
    """I, V, spd, eng: (t, v) frames as D._series returns them; fuel_series: (t, v) or None; returns the arrays dict or None."""
    if I is None or V is None or len(I) <= 2:
        return None
    e = _near(I.rename(columns={"v": "I"}), V, "V", "1500ms")
    n_all = len(e)
    e = e.dropna(subset=["V"]).reset_index(drop=True)
    n_dropped = n_all - len(e)
    if len(e) < 2:
        return None
    e = _near(e, eng, "rpm", "3s") if eng is not None else e.assign(rpm=np.nan, ts_rpm=pd.NaT)
    e = _near(e, spd, "speed", "3s") if spd is not None else e.assign(speed=np.nan, ts_speed=pd.NaT)
    e = _near(e, fuel_series, "fuel", "3s") if fuel_series is not None else e.assign(fuel=np.nan, ts_fuel=pd.NaT)
    tns = e["t"].to_numpy("datetime64[ns]").astype("int64")
    raw = np.concatenate([[0.0], np.diff(tns) / 1e9])
    age = lambda c: np.abs((e["t"] - e["ts_" + c]).dt.total_seconds().to_numpy(float))
    if constant_flow:
        fc = np.full(len(e), 4, dtype=np.int8)
    elif not fuel_instrumented:
        fc = np.full(len(e), 3, dtype=np.int8)
    else:
        f = e["fuel"].to_numpy(float)
        fc = np.where(np.isnan(f), 2, np.where(f > 0, 0, 1)).astype(np.int8)
    return {"tns": tns, "dt": (np.clip(raw, 0.0, DT_CAP_S) / 3600.0) * 3600.0, "raw": raw, "Id": -e["I"].to_numpy(float), "V": e["V"].to_numpy(float), "speed": e["speed"].to_numpy(float),
            "rpm": e["rpm"].to_numpy(float), "ageSpeed": age("speed"), "ageRpm": age("rpm"), "fuelClass": fc, "nDroppedNoV": int(n_dropped), "fuelMax": (float(np.nanmax(fuel_series["v"].to_numpy(float))) if fuel_series is not None and len(fuel_series) else None)}


def zone_index(speed):
    """0..6 half-open zones (M792); -1 when the speed is missing."""
    z = np.digitize(speed, EDGES)
    z[np.isnan(speed)] = -1
    return z


def rpm_state(rpm):
    return np.where(np.isnan(rpm), 2, np.where(rpm > RPM_THR, 0, 1)).astype(np.int8)


# ---------------------------------------------------------------- per-drive statistics
def _shift(a, k):
    if k == 0:
        return a
    out = np.full(len(a), np.nan)
    if k > 0:
        out[k:] = a[:-k]
    else:
        out[:k] = a[-k:]
    return out


def band_stats(F, shift=0, hist=True):
    Id, V = _shift(F["Id"], shift), _shift(F["V"], shift)
    P = V * Id / 1000.0
    dt = F["dt"]
    z = zone_index(F["speed"])
    rs = rpm_state(F["rpm"])
    merged = (F["speed"] >= 80.0) & (F["speed"] <= 120.0)
    out = {}
    for r in range(8):
        m = merged if r == 7 else (z == r)
        d = {"B": float(dt[m].sum()), "rs": {s: float(dt[m & (rs == i)].sum()) for i, s in enumerate(RSTATES)}, "tau": {}}
        for tau in TAUS:
            dis, chg = np.nan_to_num(Id, nan=0.0) > tau, np.nan_to_num(Id, nan=0.0) < -tau
            ok = ~np.isnan(P)
            t = {}
            for i, s in enumerate(RSTATES):
                ms = m & (rs == i)
                t[s] = {"secDis": float(dt[ms & dis & ok].sum()), "ePlus": float((P * dt)[ms & dis & ok].sum() / 3600.0), "secChg": float(dt[ms & chg & ok].sum()), "eMinus": float(-(P * dt)[ms & chg & ok].sum() / 3600.0)}
            rot = m & (rs == 0) & dis & ok
            if hist and rot.any():
                b = np.rint(P[rot] * 10).astype(int)
                u, inv = np.unique(b, return_inverse=True)
                w = np.bincount(inv, weights=dt[rot])
                t["powerHist"] = {str(int(k)): float(v) for k, v in zip(u, w) if v > 0}
            if tau in (0.0, 5.0):
                t["fuel"] = {c: {"sec": float(dt[rot & (F["fuelClass"] == j)].sum()), "ePlus": float((P * dt)[rot & (F["fuelClass"] == j)].sum() / 3600.0)} for j, c in enumerate(FUEL_CLASSES)}
            d["tau"][str(int(tau))] = t
        out[REGIONS[r]] = d
    return out


def episodes(F, tau, G=G_PRIMARY, strict=True, shift=0):
    """merged band, rotating, Id > tau: strict = consecutive qualifying samples whose interval <= G (duration = sum of intervals); capped = the pipeline's per-sample dt sum over a run of consecutive qualifying samples.
    Returns [(duration_s, energy_kWh)] of episodes with a positive duration."""
    Id, V = _shift(F["Id"], shift), _shift(F["V"], shift)
    q = (F["speed"] >= 80.0) & (F["speed"] <= 120.0) & (F["rpm"] > RPM_THR) & (np.nan_to_num(Id, nan=0.0) > tau) & ~np.isnan(V)
    P = V * Id / 1000.0
    t = F["tns"] / 1e9
    out, dur, en, prev = [], 0.0, 0.0, False
    for i in range(len(q)):
        if q[i]:
            if strict:
                if prev and (t[i] - t[i - 1]) <= G:
                    dur += t[i] - t[i - 1]; en += P[i] * (t[i] - t[i - 1]) / 3600.0
                else:
                    if dur > 0:
                        out.append((dur, en))
                    dur, en = 0.0, 0.0
            else:
                if not prev:
                    if dur > 0:
                        out.append((dur, en))
                    dur, en = 0.0, 0.0
                dur += F["dt"][i]; en += P[i] * F["dt"][i] / 3600.0
            prev = True
        else:
            if dur > 0:
                out.append((dur, en))
            dur, en, prev = 0.0, 0.0, False
    if dur > 0:
        out.append((dur, en))
    return out


def strict_run(F, G):
    """longest strict 130+ run: duration (s) and the clock ns of its last sample; None when no interval qualifies. Eligibility is decided by the caller from the median native interval."""
    q = (F["speed"] >= 130.0) & (F["rpm"] > RPM_THR) & (np.nan_to_num(F["Id"], nan=0.0) > 0) & (F["ageSpeed"] <= AGE_MAX_S) & (F["ageRpm"] <= AGE_MAX_S)
    t = F["tns"] / 1e9
    best, bt, cur = 0.0, None, 0.0
    for i in range(1, len(q)):
        if q[i] and q[i - 1] and (t[i] - t[i - 1]) <= G:
            cur += t[i] - t[i - 1]
            if cur > best:
                best, bt = cur, int(F["tns"][i])
        else:
            cur = 0.0
    return best, bt


def capped_run(F):
    """the pipeline's longest run: per-sample capped dt summed over consecutive samples with speed >= 130, rpm > 400 (NaN -> 0) and Id > 0 (reproduces highspeed_discharge_longest_run_s_130p). M980: a time step longer than DT_CAP_S ends the run; the sample after it starts a new run at 0 s."""
    q = (F["speed"] >= 130.0) & (np.nan_to_num(F["rpm"], nan=0.0) > RPM_THR) & (np.nan_to_num(F["Id"], nan=0.0) > 0)
    best = cur = 0.0
    for i in range(len(q)):
        if q[i] and F["raw"][i] <= DT_CAP_S:
            cur += F["dt"][i]
            best = max(best, cur)
        else:
            cur = 0.0
    return best


def drive_stats(F):
    """sufficient statistics of one drive (JSON-serialisable)."""
    if F is None:
        return None
    dt = F["dt"]
    merged = (F["speed"] >= 80.0) & (F["speed"] <= 120.0)
    eng = np.nan_to_num(F["rpm"], nan=0.0) > RPM_THR
    med = float(np.median(F["raw"][1:])) if len(F["raw"]) > 1 else None
    out = {"nSamples": int(len(dt)), "B": float(dt[merged].sum()), "D": float(dt[merged & eng & (np.nan_to_num(F["Id"], nan=0.0) > 0)].sum()),
           "medianIntervalS": med, "nDroppedNoV": F["nDroppedNoV"], "fuelMax": F.get("fuelMax"),
           "unclassified": {"loggedS": float(dt.sum()), "speedMissingS": float(dt[np.isnan(F["speed"])].sum()), "rpmMissingS": float(dt[np.isnan(F["rpm"])].sum()), "excessOverCapS": float(np.maximum(F["raw"] - DT_CAP_S, 0).sum())},
           "stats": {str(k): band_stats(F, shift=k, hist=(k == 0)) if k == 0 else {"80-120": band_stats(F, shift=k, hist=False)["80-120"]} for k in (-1, 0, 1)},
           "episodes": {"strict0": episodes(F, 0.0), "strict5": episodes(F, 5.0), "capped0": episodes(F, 0.0, strict=False)},
           "capped130": capped_run(F), "strict130": {str(G): strict_run(F, G) for G in (G_PRIMARY,) + G_SENS}}
    return out


def _src_hash():
    return hashlib.sha256("".join(inspect.getsource(f) for f in (frame_from_series, zone_index, rpm_state, _shift, band_stats, episodes, strict_run, capped_run, drive_stats)).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- corpus loop
def _fuel_names():
    m = json.load(open(os.path.join(ROOT, "analyses", "M908_fuel_channel_map.json"), encoding="utf-8"))
    const = {"".join(ch for ch in r["file"] if ch.isdigit()): bool(r.get("constant")) for r in m["perDrive"]}
    return [m["columns"]["primary"], m["columns"]["alias"]], const


def extract_from_bytes(csv_bytes, fuel_cols, constant):
    import compute_drive_summary_v6 as D
    df, t = D._prep_bytes(csv_bytes)
    I = D._series(df, t, "I")
    if I is not None:
        I = I[I["v"].abs() < 900]
    V = D._series(df, t, "V", lo=200, hi=450)
    spd = D._series(df, t, "speed", lo=0, hi=260)
    if spd is None or len(spd) < 20:
        alt = D._series(df, t, "speed_obd", lo=0, hi=260)
        if alt is not None:
            spd = alt
    eng = D._series(df, t, "eng_rpm", lo=0)
    fuel, instr = None, False
    for c in fuel_cols:
        if c in df.columns:
            instr = True
            s = D._series(df, t, c, lo=0)
            if s is not None and len(s):
                fuel = s
                break
    return frame_from_series(I, V, spd, eng, fuel, instr, constant)


def load_records(only=None):
    from ah_throughput import raw_loader
    import compute_summary_arrays as C
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    cr = pd.read_csv(os.path.join(ROOT, "cadence_regime.csv"))[["file", "regime"]]
    cad = dict(zip(cr.file, cr.regime))
    bad = C._canonical_bad(dm)
    os.makedirs(CACHE, exist_ok=True)
    loader = raw_loader()
    fuel_cols, const = _fuel_names()
    sh = _src_hash()
    rawdir = next((d for d in (os.environ.get("XT_RAW_DIR"), os.path.join(ROOT, "raw")) if d and os.path.isdir(d)), None)
    rawmap = {"".join(ch for ch in f if ch.isdigit()): os.path.join(rawdir, f) for f in os.listdir(rawdir) if f.lower().endswith(".csv")} if rawdir else {}
    recs, stats = [], {"cacheHits": 0, "extracted": 0, "noFrame": 0, "noRawFile": 0}
    for i, r in dm.iterrows():
        fn = r["file"]
        if only and fn not in only:
            continue
        key = "".join(ch for ch in str(fn) if ch.isdigit())
        p = rawmap.get(key)
        if p is None:
            stats["noRawFile"] += 1
        digest = hashlib.sha256(open(p, "rb").read()).hexdigest() if p and os.path.exists(p) else None
        cp = os.path.join(CACHE, f"m925_{digest}_{sh}.json") if digest else None
        if cp and os.path.exists(cp):
            rec = json.load(open(cp, encoding="utf-8")); stats["cacheHits"] += 1
        else:
            b = loader(fn)
            rec = drive_stats(extract_from_bytes(b, fuel_cols, const.get(key, False))) if b is not None else None
            if rec is None:
                stats["noFrame"] += 1; rec = {"none": True}
            elif cp:
                json.dump(rec, open(cp, "w", encoding="utf-8"))
            stats["extracted"] += 1
        rec = dict(rec, file=fn, day=C._day_key(fn), canonClean=bool(not bad.iloc[i]), cadence=cad.get(fn) if isinstance(cad.get(fn), str) else "unknown", rawSha256=digest,
                   mB=None if pd.isna(r.get("band_80_120_s")) else float(r["band_80_120_s"]), mD=None if pd.isna(r.get("deficit_80_120_s")) else float(r["deficit_80_120_s"]),
                   mValid=bool(r.get("deficit_80_120_valid")), mRun130=None if pd.isna(r.get("highspeed_discharge_longest_run_s_130p")) else float(r["highspeed_discharge_longest_run_s_130p"]),
                   mCum130=None if pd.isna(r.get("highspeed_discharge_s_130p")) else float(r["highspeed_discharge_s_130p"]))
        recs.append(rec)
    return recs, stats


# ---------------------------------------------------------------- aggregation
def _days(recs):
    return sorted({r["day"] for r in recs})


def boot_ratio(recs, num, den):
    """pooled ratio of sums with a day-clustered percentile bootstrap (seed 42, 4000 draws); interval only with >= 5 days."""
    nd, dd = {}, {}
    for r in recs:
        nd[r["day"]] = nd.get(r["day"], 0.0) + num(r)
        dd[r["day"]] = dd.get(r["day"], 0.0) + den(r)
    ud = sorted(dd)
    n = np.array([nd[d] for d in ud]); m = np.array([dd[d] for d in ud])
    est = float(n.sum() / m.sum()) if m.sum() > 0 else None
    out = {"est": est, "nDrives": len(recs), "nDays": len(ud), "ci95": None}
    if est is None or len(ud) < MIN_DAYS:
        return out
    idx = np.random.default_rng(SEED).integers(0, len(ud), size=(DRAWS, len(ud)))
    db = m[idx].sum(1); ok = db > 0
    lo, hi = np.quantile(n[idx].sum(1)[ok] / db[ok], [0.025, 0.975])
    out["ci95"] = [float(lo), float(hi)]
    return out


def boot_mean(recs, val):
    """mean of per-drive values with a day-clustered bootstrap."""
    byday = {}
    for r in recs:
        v = val(r)
        if v is not None:
            byday.setdefault(r["day"], []).append(v)
    ud = sorted(byday)
    allv = [x for d in ud for x in byday[d]]
    out = {"est": float(np.mean(allv)) if allv else None, "nDrives": len(allv), "nDays": len(ud), "ci95": None}
    if not allv or len(ud) < MIN_DAYS:
        return out
    arrs = [np.array(byday[d]) for d in ud]
    rng = np.random.default_rng(SEED)
    bs = [np.concatenate([arrs[j] for j in rng.integers(0, len(ud), len(ud))]).mean() for _ in range(DRAWS)]
    lo, hi = np.quantile(bs, [0.025, 0.975])
    out["ci95"] = [float(lo), float(hi)]
    return out


def boot_list_stat(items_by_day, stat):
    ud = sorted(items_by_day)
    allv = np.array([x for d in ud for x in items_by_day[d]], float)
    out = {"est": float(stat(allv)) if len(allv) else None, "n": int(len(allv)), "nDays": len(ud), "ci95": None}
    if not len(allv) or len(ud) < MIN_DAYS:
        return out
    arrs = [np.array(items_by_day[d], float) for d in ud]
    rng = np.random.default_rng(SEED)
    bs = [stat(np.concatenate([arrs[j] for j in rng.integers(0, len(ud), len(ud))])) for _ in range(DRAWS)]
    lo, hi = np.quantile(bs, [0.025, 0.975])
    out["ci95"] = [float(lo), float(hi)]
    return out


def power_quantiles(recs, region, tau, qs=(0.5, 0.9)):
    """pooled dt-weighted quantiles of P (rotating, DISCHARGE at tau) from summed 0.1 kW day histograms, with day-clustered intervals."""
    import cell_spread_support as CS
    dh = {}
    for r in recs:
        h = (((r["stats"]["0"].get(region) or {}).get("tau") or {}).get(str(int(tau))) or {}).get("powerHist")
        if not h:
            continue
        for k, v in h.items():
            dh.setdefault(r["day"], {})[int(k)] = dh.setdefault(r["day"], {}).get(int(k), 0.0) + v
    if not dh:
        return None
    lo_k = min(k for d in dh.values() for k in d) - 1
    hi_k = max(k for d in dh.values() for k in d) + 2
    H = {d: np.bincount(np.array(list(v)) - lo_k, weights=np.array(list(v.values())), minlength=hi_k - lo_k + 1) for d, v in dh.items()}
    # weighted histogram quantile (linear interpolation between order statistics is not defined for weights: use the weighted CDF at bin value)
    def wq(h, q):
        cs = np.cumsum(h); tot = cs[-1]
        return float((np.searchsorted(cs, q * tot) + lo_k) / 10.0) if tot > 0 else None
    tot = sum(H.values())
    out = {"nDays": len(H), "seconds": float(tot.sum())}
    ud = sorted(H); rng = np.random.default_rng(SEED)
    for q in qs:
        est = wq(tot, q)
        res = {"est": est, "ci95": None}
        if len(ud) >= MIN_DAYS:
            bs = [wq(sum(H[ud[j]] for j in rng.integers(0, len(ud), len(ud))), q) for _ in range(DRAWS)]
            lo, hi = np.quantile(bs, [0.025, 0.975]); res["ci95"] = [float(lo), float(hi)]
        out["p%d" % int(q * 100)] = res
    return out


def region_block(recs, region, floor=True):
    """recs: drives with a frame; eligibility per region: merged band = the master validity gate, zone = at least 120 s in the zone."""
    el = [r for r in recs if (r["mValid"] if region == "80-120" else r["stats"]["0"][region]["B"] >= FLOOR_S)]
    out = {"nDrives": len(el), "nDays": len(_days(el)), "seconds": float(sum(r["stats"]["0"][region]["B"] for r in el))}
    if region != "80-120" and (len(el) < DISP_DRIVES or len(_days(el)) < DISP_DAYS):
        out["belowDisplayFloor"] = True
    g = lambda r, *k: _get(r["stats"]["0"][region], *k)
    out["rpmSeconds"] = {s: float(sum(g(r, "rs", s) for r in el)) for s in RSTATES}
    out["tau"] = {}
    for tau in TAUS:
        k = str(int(tau))
        joint = lambda r: g(r, "tau", k, "rotating", "secDis")
        B = lambda r: r["stats"]["0"][region]["B"]
        Er = lambda r: g(r, "rs", "rotating")
        ep = {s: float(sum(g(r, "tau", k, s, "ePlus") for r in el)) for s in RSTATES}
        out["tau"][k] = {"joint": {"pooled": boot_ratio(el, joint, B), "perDriveMean": boot_mean(el, lambda r: 100.0 * joint(r) / B(r) if B(r) > 0 else None)},
                         "conditional": {"pooled": boot_ratio([r for r in el if Er(r) > 0], joint, Er)},
                         "ePlusKwh": ep, "ePlusRotatingShareOfDischarge": (ep["rotating"] / sum(ep.values())) if sum(ep.values()) > 0 else None,
                         "eMinusKwh": {s: float(sum(g(r, "tau", k, s, "eMinus") for r in el)) for s in RSTATES},
                         "power": power_quantiles(el, region, tau)}
        if tau in (0.0, 5.0):
            out["tau"][k]["fuel"] = {c: {"seconds": float(sum(g(r, "tau", k, "fuel", c, "sec") for r in el)), "ePlusKwh": float(sum(g(r, "tau", k, "fuel", c, "ePlus") for r in el))} for c in FUEL_CLASSES}
    return out


def _get(d, *k):
    for x in k:
        d = d[x]
    return d


def build(recs, A):
    ok = [r for r in recs if not r.get("none")]
    res = {"populations": {"drives": len(recs), "withFrame": len(ok), "eligibleBand": sum(1 for r in ok if r["mValid"])},
           "noFrameDrives": [{"file": r["file"], "day": r["day"], "cadence": r["cadence"], "reason": "no usable current + voltage frame (fewer than three current samples with a voltage, or no current series)"} for r in recs if r.get("none")]}
    fm = sorted(((r["fuelMax"], r["file"]) for r in ok if r.get("fuelMax") is not None), reverse=True)
    res["fuelChannel"] = {"maxLph": fm[0][0] if fm else None, "maxDrive": fm[0][1] if fm else None, "nDrivesWithFuelSeries": len(fm), "note": "app-calculated fuel rate, read as logged; not range-gated beyond >= 0 (M919 / roadmap 5c)"}
    # reproduction layers
    cmp1 = [r for r in ok if r["mB"] is not None and r["mD"] is not None]
    bad1 = [r for r in cmp1 if round(r["B"], 1) != r["mB"] or round(r["D"], 1) != r["mD"]]
    cmp3 = [r for r in ok if r["mRun130"] is not None]
    bad3 = [r for r in cmp3 if abs(round(r["capped130"], 1) - r["mRun130"]) > 0.05 + 1e-9]
    el = [r for r in ok if r["mValid"]]
    j0 = boot_ratio(el, lambda r: r["stats"]["0"]["80-120"]["tau"]["0"]["rotating"]["secDis"], lambda r: r["stats"]["0"]["80-120"]["B"])
    jm = boot_mean(el, lambda r: 100.0 * r["stats"]["0"]["80-120"]["tau"]["0"]["rotating"]["secDis"] / r["stats"]["0"]["80-120"]["B"] if r["stats"]["0"]["80-120"]["B"] > 0 else None)
    hs = A["highwayShare"]["primary"]["joint"]
    j5 = boot_ratio(el, lambda r: r["stats"]["0"]["80-120"]["tau"]["5"]["rotating"]["secDis"], lambda r: r["stats"]["0"]["80-120"]["B"])
    d5 = A["highwayStates"]["mergedBand80to120"]["dead5A"]["S1"]["pooled"]["est"]
    res["reproduction"] = {"R1_master": {"nCompared": len(cmp1), "nMismatch": len(bad1), "mismatchShare": round(len(bad1) / len(cmp1), 5) if cmp1 else None, "stopForDirector": bool(cmp1 and len(bad1) / len(cmp1) > 0.01),
                                         "examples": [{"file": r["file"], "B": round(r["B"], 1), "mB": r["mB"], "D": round(r["D"], 1), "mD": r["mD"]} for r in bad1[:15]]},
                           "R2_shares": {"pooledJointPct": round(100 * j0["est"], 2), "payloadPooled": hs["pooled"]["est"], "perDriveMeanPct": round(jm["est"], 2), "payloadPerDriveMean": hs["perDriveMean"]["est"],
                                         "pooledDead5APct": round(100 * j5["est"], 2), "payloadDead5APooled": d5,
                                         "ok": bool(abs(100 * j0["est"] - hs["pooled"]["est"]) <= 0.01 and abs(jm["est"] - hs["perDriveMean"]["est"]) <= 0.01 and abs(100 * j5["est"] - d5) <= 0.01)},
                           "R3_capped130": {"nCompared": len(cmp3), "nMismatch": len(bad3), "examples": [{"file": r["file"], "mine": round(r["capped130"], 1), "master": r["mRun130"]} for r in bad3[:15]]}}
    res["reproduction"]["R2_shares"]["stopForDirector"] = not res["reproduction"]["R2_shares"]["ok"]
    # regions
    res["regions"] = {name: region_block(ok, name) for name in REGIONS}
    # cadence strata (merged band, no contrast)
    res["byCadence"] = {}
    for c in sorted({r["cadence"] for r in el}):
        sub = [r for r in el if r["cadence"] == c]
        B = lambda r: r["stats"]["0"]["80-120"]["B"]
        res["byCadence"][c] = {"nDrives": len(sub), "nDays": len(_days(sub)),
                               **{"joint_tau%d" % int(t): boot_ratio(sub, (lambda tt: lambda r: r["stats"]["0"]["80-120"]["tau"][str(int(tt))]["rotating"]["secDis"])(t), B) for t in TAUS},
                               "ePlusRotatingKwh_tau0": float(sum(r["stats"]["0"]["80-120"]["tau"]["0"]["rotating"]["ePlus"] for r in sub)), "power_tau0": power_quantiles(sub, "80-120", 0.0, (0.5, 0.9))}
    # alignment perturbation (merged band): change of the headline quantities
    sh = {}
    for k in ("-1", "0", "1"):
        sh[k] = {"joint_tau0_pooled": boot_ratio(el, (lambda kk: lambda r: r["stats"][kk]["80-120"]["tau"]["0"]["rotating"]["secDis"])(k), (lambda kk: lambda r: r["stats"][kk]["80-120"]["B"])(k))["est"],
                 "joint_tau5_pooled": boot_ratio(el, (lambda kk: lambda r: r["stats"][kk]["80-120"]["tau"]["5"]["rotating"]["secDis"])(k), (lambda kk: lambda r: r["stats"][kk]["80-120"]["B"])(k))["est"],
                 "ePlusRotatingKwh_tau0": float(sum(r["stats"][k]["80-120"]["tau"]["0"]["rotating"]["ePlus"] for r in el))}
    res["alignmentShift"] = {"byShift": sh, "changeVsZero": {k: {m: (sh[k][m] - sh["0"][m]) for m in sh["0"]} for k in ("-1", "1")}}
    # episodes (merged band, rotating)
    res["episodes"] = {}
    for name in ("strict0", "strict5", "capped0"):
        dur, en = {}, {}
        for r in el:
            for d, e_ in r["episodes"][name]:
                dur.setdefault(r["day"], []).append(d); en.setdefault(r["day"], []).append(e_)
        res["episodes"][name] = {"durationS": {"median": boot_list_stat(dur, np.median), "p90": boot_list_stat(dur, lambda a: np.quantile(a, 0.9))}, "energyKwh": {"median": boot_list_stat(en, np.median)}}
    # unclassified accounting
    L = sum(r["unclassified"]["loggedS"] for r in ok)
    res["unclassified"] = {"loggedSeconds": float(L), **{k: {"seconds": float(sum(r["unclassified"][k] for r in ok)), "share": float(sum(r["unclassified"][k] for r in ok) / L)} for k in ("speedMissingS", "rpmMissingS", "excessOverCapS")},
                           "droppedCurrentSamplesNoVoltage": int(sum(r["nDroppedNoV"] for r in ok)), "rpmUnknownInBandSeconds": res["regions"]["80-120"]["rpmSeconds"]["unknown"]}
    # strict record
    res["strictRecord"] = {}
    legacy_pool = [r for r in ok if r["canonClean"]]
    for G in (G_PRIMARY,) + G_SENS:
        key = str(G)
        out = {}
        for label, pool in (("canonicalCleanLegacyPopulation", legacy_pool), ("everyDrive", ok)):
            elig = [r for r in pool if r["medianIntervalS"] is not None and r["medianIntervalS"] <= G]
            cand = sorted(((r["strict130"][key][0], r["file"], r) for r in elig if r["strict130"][key][0] > 0), key=lambda x: (-x[0], x[1]))
            rec = None
            if cand:
                v, f, w = cand[0]; ru = next((x for x in cand[1:] if x[2]["day"] != w["day"]), None)
                rec = {"winnerValidity": "canonical_clean" if w["canonClean"] else "not_canonical_clean", "value": round(v, 3), "drive": f, "day": w["day"], "clock": str(pd.Timestamp(w["strict130"][key][1]).strftime("%H:%M:%S.%f"))[:-3], "cappedSameDriveS": w["capped130"], "cadence": w["cadence"],
                       "canonicalClean": w["canonClean"], "runnerUpOtherDay": None if ru is None else {"value": round(ru[0], 3), "drive": ru[1], "marginS": round(v - ru[0], 3)}, "nCandidates": len(cand)}
            out[label] = {"record": rec, "nEligible": len(elig), "nNotEligible": len(pool) - len(elig), "eligibleByCadence": {c: sum(1 for r in elig if r["cadence"] == c) for c in sorted({r["cadence"] for r in pool})}}
        res["strictRecord"][key] = out
    res["strictRecordByCadence"] = {}
    for c in sorted({r["cadence"] for r in legacy_pool}):
        pool = [r for r in legacy_pool if r["cadence"] == c]
        key = str(G_PRIMARY)
        elig = [r for r in pool if r["medianIntervalS"] is not None and r["medianIntervalS"] <= G_PRIMARY]
        cand = sorted(((r["strict130"][key][0], r["file"], r) for r in elig if r["strict130"][key][0] > 0), key=lambda x: (-x[0], x[1]))
        res["strictRecordByCadence"][c] = {"nDrives": len(pool), "nEligible": len(elig), "nCandidates": len(cand),
                                           "record": None if not cand else {"value": round(cand[0][0], 3), "drive": cand[0][1], "day": cand[0][2]["day"], "cappedSameDriveS": cand[0][2]["capped130"]}}
    res["episodesByCadence"] = {}
    for c in sorted({r["cadence"] for r in el}):
        dur = {}
        for r in el:
            if r["cadence"] == c:
                for d, _e in r["episodes"]["strict0"]:
                    dur.setdefault(r["day"], []).append(d)
        res["episodesByCadence"][c] = {"durationS": {"median": boot_list_stat(dur, np.median), "p90": boot_list_stat(dur, lambda a: np.quantile(a, 0.9))}}
    cap = sorted(((r["mRun130"], r["file"]) for r in legacy_pool if r["mRun130"] and r["mRun130"] > 0), key=lambda x: (-x[0], x[1]))
    cum = sorted(((r["mCum130"], r["file"]) for r in legacy_pool if r["mCum130"] and r["mCum130"] > 0), key=lambda x: (-x[0], x[1]))
    res["legacyRows"] = {"contiguousRun130": {"value": cap[0][0], "drive": cap[0][1]} if cap else None, "cumulative130": {"value": cum[0][0], "drive": cum[0][1]} if cum else None}
    res["strictNotAboveCapped"] = all(r["strict130"][str(G_PRIMARY)][0] <= r["capped130"] + 1e-9 for r in ok)
    return res


def block_from(res):
    return {"_provenance": "GENERATED by tools/buffer_power_band.py (M925, spec analyses/M925_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "battery power computed from logged V and I (discharge positive, sign-aware), logged speed and rpm, app-calculated fuel rate; the M597 / M792 frame; raw/ = sha256-verified originals (M366); beside highwayShare and highwayStates, master columns unchanged",
            "inputs": {"driveMasterMd5": res["masterMd5"], "rawListSha256": res["rawListSha256"]},
            "rule": {"zones": ZONES, "mergedBand": "inclusive 80-120 km/h (M597)", "taus": [int(x) for x in TAUS], "rotatingRpmAbove": int(RPM_THR), "stepCapS": DT_CAP_S, "episodeGapS": G_PRIMARY,
                     "strictRecord": {"speedAtLeastKmh": 130, "rpmAbove": int(RPM_THR), "dischargeAtBothEnds": True, "ageMaxS": AGE_MAX_S, "gapS": [G_PRIMARY] + list(G_SENS)}, "floors": {"seconds": FLOOR_S, "drives": DISP_DRIVES, "days": DISP_DAYS},
                     "seed": SEED, "draws": DRAWS, "clusteringUnit": "calendar day"},
            "populations": res["populations"], "reproduction": res["reproduction"], "regions": res["regions"], "byCadence": res["byCadence"], "alignmentShift": res["alignmentShift"], "episodes": res["episodes"],
            "unclassified": res["unclassified"], "strictRecord": res["strictRecord"], "strictRecordByCadence": res["strictRecordByCadence"], "episodesByCadence": res["episodesByCadence"], "fuelChannel": res["fuelChannel"], "noFrameDrives": res["noFrameDrives"], "legacyRows": res["legacyRows"], "strictNotAboveCapped": res["strictNotAboveCapped"],
            "limits": ["logged-signal control observables, estimated: an RPM and battery-current coincidence does not reveal the generator command and does not establish saturation; the 54.4 % transient classification stays a rule-based partition",
                       "battery power is computed from the logged pack voltage and current, sign-aware (discharge and charge energy are never netted); the current sample is aligned to the nearest voltage within 1.5 s",
                       "the fuel state uses the app-calculated fuel rate (a zero may follow the rpm logic); it is a sensitivity detail, not a primary split",
                       "a strict record needs a median native current interval of at most the gap rule: slow-polled drives may be not eligible (counted, never zero)",
                       "records are sampled extrema: counts, a runner-up and a margin, no interval; cadence strata are reported separately and no contrast is drawn (the B6 cadence-invariance check failed)",
                       "the alignment shift sign: +1 pairs each speed and rpm sample with the current and voltage of the PREVIOUS sample, -1 with the next sample; the 95 % intervals cover day sampling only and do not include the alignment uncertainty",
                       "channel values pass the frame's own gates (current below 900 A, voltage 200-450 V, speed 0-260 km/h); they do not go through the M919 data_health log (roadmap 5c)"],
            "extractorSourceHash": res["extractorSourceHash"]}


def splice(res):
    import copy, datetime
    block = json.loads(json.dumps(block_from(res), default=float))
    A2 = json.load(open(ARR, encoding="utf-8"))
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    A2[KEY] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M925: computed by tools/buffer_power_band.py from the raw frames; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(block["inputs"]))
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"][KEY] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print(json.dumps({KEY: "written"}))


def main():
    only = None
    if "--sample" in sys.argv:
        n = int(sys.argv[sys.argv.index("--sample") + 1])
        dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file"])
        only = set(dm["file"].iloc[:: max(1, len(dm) // n)])
    recs, stats = load_records(only)
    A = json.load(open(ARR, encoding="utf-8"))
    res = build(recs, A)
    res.update(milestone="M925", spec="analyses/M925_spec.md Rev 2", stats=stats, extractorSourceHash=_src_hash(), seed=SEED, draws=DRAWS, pandasVersion=pd.__version__,
               masterMd5=hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               rawListSha256=hashlib.sha256(json.dumps(sorted((r["file"], r["rawSha256"]) for r in recs)).encode()).hexdigest(),
               toolSha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest())
    path = OUT if not only else OUT.replace(".json", "_sample.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, default=float)
    R = res["reproduction"]
    stop = R["R1_master"]["stopForDirector"] or (R["R2_shares"]["stopForDirector"] and not only)
    print(json.dumps({"ok": not stop, "out": os.path.relpath(path, ROOT), "stats": stats, "populations": res["populations"], "R1": {k: R["R1_master"][k] for k in ("nCompared", "nMismatch", "mismatchShare")},
                      "R2": R["R2_shares"], "R3": {k: R["R3_capped130"][k] for k in ("nCompared", "nMismatch")}, "strictNotAboveCapped": res["strictNotAboveCapped"]}, default=float))
    if stop:
        print(json.dumps({"STOP": "reproduction layer failed (provenance sensitivity until shown otherwise)"})); sys.exit(2)
    if "--splice" in sys.argv and not only:
        splice(res)


if __name__ == "__main__":
    main()
