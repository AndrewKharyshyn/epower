#!/usr/bin/env python3
"""M926 (spec analyses/M926_spec.md Rev 2): fuel-trip eligibility and distance at full resolution, beside the legacy FUEL-11 primary set (never replacing it).
Per drive from raw/: the trip-meter and total-odometer channels pass a sample-level quarantine (range rule, then an isolated-spike rule on implied speed);
D_fr = sum of increments of the RUNNING MAXIMUM of the quarantined trip meter, a fall larger than max(5 x channel resolution, 0.05 km) starts a new segment (distReset), a smaller fall is held;
odometer fallback when no trip-meter channel; D_odo = max - min of the quarantined odometer. Fuel volume V_cnt = counter(last valid) - counter(first valid) as in tools/fuel_analytics.py (M337).
Arms (same code path): L legacy (master distance_km >= 2, denominator master km, legacy fuel-counter reset flag only), S (selection by D_fr), N (denominator D_fr), P (both); S, N, P also exclude distReset.
Intervals: calendar day, day-clustered percentile bootstrap, seed 42, 4000 draws; paired arms share one count vector over the union of days. The master is never edited; D_fr is stored per drive in the result and probe cache.
Modes: --check (writes analyses/M926_result.json) | --splice [--sample N]"""
import hashlib, json, os, re, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "analyses", "M926_result.json")
CACHE = os.path.join(ROOT, "probe_cache")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "fuelTripEligibility"
SEED, DRAWS = 42, 4000
TRIP_COL = "\u041f\u0440\u043e\u0439\u0434\u0435\u043d\u0438\u0439 \u0448\u043b\u044f\u0445 (km)"
ODO_COL = "\u041f\u0440\u043e\u0439\u0434\u0435\u043d\u0438\u0439 \u0448\u043b\u044f\u0445(\u0437\u0430\u0433\u0430\u043b\u044c\u043d\u0438\u0439) (km)"
RANGE = {"trip": (0.0, 2000.0), "odo": (0.0, 1.0e6)}
SPIKE_KMH = 250.0
RESET_MIN_KM = 0.05
RESET_RES_MULT = 5.0
THRESH_KM = 2.0
MARGIN = 0.01                        # L/100 km, pre-declared review margin (spec section 10 item 8)
MIN_DAYS_CI, MIN_DAYS_LOW = 7, 5
PROBE_FILES = ["20260611_215131", "20260830_192834", "2026-09-24_20-27-48", "2026-11-08_11-49-25", "2026-12-02_14-41-47"]
RESET_CASE = "20260906_122920"


# ---------------------------------------------------------------- kernels (toy-testable)
def quarantine(v, t, lo, hi, spike_kmh=SPIKE_KMH):
    """Sample-level quarantine of a distance channel. Returns (keep mask, counts). Range rule first (value outside [lo, hi] or non-finite),
    then the isolated-spike rule: sample i is a spike when the steps prev->i and i->next BOTH imply more than spike_kmh and prev->next implies at most spike_kmh
    (a permanent fall or rise is never a spike: it is a reset or movement). Only the isolated single-sample case is handled; nothing is dropped from a drive."""
    v = np.asarray(v, float); t = np.asarray(t, float)
    n = len(v)
    keep = np.isfinite(v) & (v >= lo) & (v <= hi)
    n_range = int((~keep).sum())
    idx = np.where(keep)[0]
    n_spike = 0
    if len(idx) >= 3:
        vv, tt = v[idx], t[idx]
        with np.errstate(divide="ignore", invalid="ignore"):
            def sp(a, b):
                dt = tt[b] - tt[a]
                return np.where(dt > 0, np.abs(vv[b] - vv[a]) / (dt / 3600.0), np.where(vv[b] == vv[a], 0.0, np.inf))
            i = np.arange(1, len(idx) - 1)
            s1, s2, s3 = sp(i - 1, i), sp(i, i + 1), sp(i - 1, i + 1)
            isp = (s1 > spike_kmh) & (s2 > spike_kmh) & (s3 <= spike_kmh)
        for j in i[isp]:
            keep[idx[j]] = False; n_spike += 1
    return keep, {"range": n_range, "spike": n_spike, "samples": int(n)}


def resolution(v):
    """smallest positive step between distinct values of the valid samples (km)."""
    u = np.unique(np.asarray(v, float))
    d = np.diff(u)
    d = d[d > 0]
    return float(d.min()) if len(d) else float("nan")


def dist_kernel(v, res=None):
    """D_fr: sum of increments of the running maximum inside each segment. Returns dict(D, segments, held, res, reset)."""
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return {"D": float("nan"), "segments": 0, "held": 0, "res": float("nan"), "reset": False}
    r = resolution(v) if res is None else res
    thr = max(RESET_RES_MULT * r, RESET_MIN_KM) if np.isfinite(r) else RESET_MIN_KM
    rm, tot, seg, held = v[0], 0.0, 1, 0
    for x in v[1:]:
        if x < rm - thr:
            seg += 1; rm = x
        elif x > rm:
            tot += x - rm; rm = x
        elif x < rm:
            held += 1
    return {"D": float(tot), "segments": int(seg), "held": int(held), "res": r, "reset": seg > 1}


def res_class(res):
    if not np.isfinite(res):
        return "unknown"
    return "0.1" if res >= 0.05 else ("0.01" if res >= 0.005 else "finer")


# ---------------------------------------------------------------- per-drive extraction
def _src_hash():
    import inspect
    parts = [inspect.getsource(f) for f in (quarantine, resolution, dist_kernel, res_class, extract, _tsec)]
    return hashlib.sha256("".join(parts).encode()).hexdigest()[:16]


def _tsec(tcol):
    from drive_raw_cache import fast_time
    s = fast_time(tcol)
    return (s - s.dropna().iloc[0]).dt.total_seconds().to_numpy()


def extract(csv_bytes):
    import io
    import recon_engine as RE
    CNT, RATE = RE.CH["used"], RE.CH["flow"]
    want = {"time", CNT, RATE, RE.FLOW_ALIAS, TRIP_COL, ODO_COL}
    df = pd.read_csv(io.BytesIO(csv_bytes), usecols=lambda c: c in want, low_memory=False)
    if RATE not in df.columns and RE.FLOW_ALIAS in df.columns:
        df[RATE] = df[RE.FLOW_ALIAS]
    t = _tsec(df["time"])
    out = {"colCounter": CNT in df.columns, "colTrip": TRIP_COL in df.columns, "colOdo": ODO_COL in df.columns}
    ch = {}
    for nm, col in (("trip", TRIP_COL), ("odo", ODO_COL)):
        if col not in df.columns:
            ch[nm] = None; continue
        v = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
        ok = np.isfinite(v) & np.isfinite(t)
        v, tt = v[ok], t[ok]
        keep, cnt = quarantine(v, tt, *RANGE[nm])
        vk, tk = v[keep], tt[keep]
        k = dist_kernel(vk) if len(vk) >= 2 else {"D": float("nan"), "segments": 0, "held": 0, "res": float("nan"), "reset": False}
        ch[nm] = {"D": k["D"], "segments": k["segments"], "held": k["held"], "res": k["res"], "reset": k["reset"],
                  "Dlf": float(vk[-1] - vk[0]) if len(vk) >= 2 else float("nan"),
                  "first": float(vk[0]) if len(vk) else float("nan"), "last": float(vk[-1]) if len(vk) else float("nan"),
                  "Dmaxmin": float(vk.max() - vk.min()) if len(vk) >= 2 else float("nan"),
                  "n": int(len(vk)), "quarantine": cnt, "_v": vk, "_t": tk}
    c = pd.to_numeric(df[CNT], errors="coerce") if CNT in df.columns else pd.Series(dtype=float)
    r = pd.to_numeric(df[RATE], errors="coerce") if RATE in df.columns else pd.Series(dtype=float)
    cu = bool(len(c) and c.notna().sum() >= 2 and c.max() > c.min())
    ru = bool(len(r) and (r.dropna() > 0).any())
    out["counterUsable"], out["rateUsable"] = cu, ru
    cv = c.dropna()
    if len(cv) > 1:
        dcv = cv.diff().dropna(); pos = dcv[dcv > 0]
        out["minDecrease"] = float(dcv.min()); out["minPosIncrement"] = float(pos.min()) if len(pos) else float("nan")
    else:
        out["minDecrease"] = 0.0; out["minPosIncrement"] = float("nan")
    t0 = t1 = float("nan")
    if cu:
        i0, i1 = c.first_valid_index(), c.last_valid_index()
        out["Vcnt"] = float(c.loc[i1] - c.loc[i0]); t0, t1 = float(t[i0]), float(t[i1])
    # rate integrals on the rate's own valid sample times, window = counter window when usable, else the rate's own span
    for cap in (2.0, 5.0, 10.0):
        out[f"Vint{int(cap)}"] = float("nan")
    if ru:
        m = r.notna().to_numpy() & np.isfinite(t)
        tt, rr = t[m], r.to_numpy(float)[m]
        if len(tt) >= 2:
            dts = np.concatenate([[0.0], np.diff(tt)])
            a, b = (t0, t1) if cu else (tt[0], tt[-1])
            win = (tt >= a) & (tt <= b)
            for cap in (2.0, 5.0, 10.0):
                out[f"Vint{int(cap)}"] = float((rr / 3600.0 * np.minimum(dts, cap))[win].sum())
            out["gap"] = bool((dts[win] > 5.0).any())
    # distance on the counter's valid window (sensitivity)
    out["DwinTrip"] = float("nan")
    tr = ch.get("trip")
    if cu and tr and tr["n"] >= 2:
        w = (tr["_t"] >= t0) & (tr["_t"] <= t1)
        if w.sum() >= 2:
            out["DwinTrip"] = dist_kernel(tr["_v"][w])["D"]
    for nm in ("trip", "odo"):
        if ch[nm]:
            ch[nm].pop("_v"); ch[nm].pop("_t")
    out["trip"], out["odo"] = ch["trip"], ch["odo"]
    return out


def derive_fr(rec):
    """D_fr source: trip meter when it has a usable range, else the odometer (labelled fallback)."""
    tr, od = rec.get("trip"), rec.get("odo")
    if tr and np.isfinite(tr["D"]) and tr["n"] >= 2 and (tr["Dmaxmin"] > 0 or tr["D"] > 0):
        return "tripMeter", tr
    if od and np.isfinite(od["D"]) and od["n"] >= 2:
        return "odometerFallback", od
    return None, None


# ---------------------------------------------------------------- aggregation
def ratio_boot(A, scale=100.0, seed=SEED, nb=DRAWS):
    """A: (days, 2) numerator/denominator sums per day; day-clustered percentile bootstrap, same construction as tools/fuel_analytics.ratio_ci."""
    n = len(A)
    est = float(A[:, 0].sum() / A[:, 1].sum() * scale) if n and A[:, 1].sum() else None
    if n < 2 or est is None:
        return est, None, None
    rng = np.random.default_rng(seed)
    cnt = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(nb)])
    S = cnt @ A
    with np.errstate(divide="ignore", invalid="ignore"):
        r = S[:, 0] / S[:, 1] * scale
    return est, [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))], r


def support(nd):
    return "ci" if nd >= MIN_DAYS_CI else ("low-cluster CI" if nd >= MIN_DAYS_LOW else "points only")


def arm_stats(df, num, den):
    """pooled ratio with its OWN interval (not paired), counts."""
    if not len(df):
        return {"nTrips": 0, "nDays": 0, "est": None, "ci95": None, "support": "points only"}
    day = df.groupby("day")[[num, den]].sum()
    est, ci, _ = ratio_boot(day.values)
    nd = int(len(day))
    return {"nTrips": int(len(df)), "nDays": nd, "est": None if est is None else round(est, 5), "support": support(nd),
            "ci95": [round(ci[0], 5), round(ci[1], 5)] if ci and nd >= MIN_DAYS_LOW else None}


def paired(arms, pairs):
    """arms: {name: (df, num, den)}; one count vector over the UNION of days; an absent day contributes 0 to that arm.
    pairs: [(label, [(name, coef), ...])] linear combinations of the arm ratios."""
    days = sorted(set().union(*[set(d["day"]) for d, _, _ in arms.values()]))
    pos = {d: i for i, d in enumerate(days)}
    n = len(days)
    M = {}
    for k, (d, num, den) in arms.items():
        A = np.zeros((n, 2))
        g = d.groupby("day")[[num, den]].sum()
        for dy, row in g.iterrows():
            A[pos[dy]] = row.values
        M[k] = A
    rng = np.random.default_rng(SEED)
    cnt = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(DRAWS)])
    R = {}
    for k, A in M.items():
        S = cnt @ A
        with np.errstate(divide="ignore", invalid="ignore"):
            R[k] = S[:, 0] / S[:, 1] * 100.0
    out = {}
    for label, terms in pairs:
        est = sum(c * (M[k][:, 0].sum() / M[k][:, 1].sum() * 100.0) for k, c in terms)
        r = sum(c * R[k] for k, c in terms)
        out[label] = {"est": round(float(est), 5), "ci95": [round(float(np.nanpercentile(r, 2.5)), 5), round(float(np.nanpercentile(r, 97.5)), 5)], "nDaysUnion": int(n)}
    return out


def build(recs, dm, payload):
    import compute_summary_arrays as C
    cr = pd.read_csv(os.path.join(ROOT, "cadence_regime.csv"))[["file", "regime"]]
    cad = dict(zip(cr.file, cr.regime))
    dmi = dm.set_index("file")
    rows, nodist, no_raw = [], [], []
    # legacy reset threshold from the resolution of the fuel counter over the legacy-eligible drives (as tools/fuel_analytics.py)
    legacy_pool = []
    for r in recs:
        if r.get("none") or not r.get("colCounter"):
            continue
        if not (r["counterUsable"] and r["rateUsable"]):
            continue
        m = dmi.loc[r["file"]]
        if str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            continue
        legacy_pool.append(r)
    res_cnt = float(np.nanmin([r["minPosIncrement"] for r in legacy_pool]))
    reset_thr = max(0.01, 2 * res_cnt)
    for r in legacy_pool:
        m = dmi.loc[r["file"]]
        src, ch = derive_fr(r)
        tr, od = r.get("trip"), r.get("odo")
        key = "".join(c for c in r["file"] if c.isdigit())
        rows.append({"id": key, "file": r["file"], "day": f"{key[:4]}-{key[4:6]}-{key[6:8]}", "km": float(m["distance_km"]), "Vcnt": r["Vcnt"],
                     "legacyReset": bool(r["minDecrease"] < -reset_thr), "distReset": bool(ch["reset"]) if ch else False,
                     "Dfr": ch["D"] if ch else np.nan, "src": src, "Dlf": (tr["Dlf"] if tr else np.nan), "Dwin": r.get("DwinTrip", np.nan),
                     "resTrip": tr["res"] if tr else np.nan, "resOdo": od["res"] if od else np.nan,
                     "cls": res_class(ch["res"]) if ch else "unknown", "Vint2": r["Vint2"], "Vint5": r["Vint5"], "Vint10": r["Vint10"],
                     "regime": cad.get(r["file"], "unknown"), "gap": bool(r.get("gap", False))})
    d = pd.DataFrame(rows)
    # flat-counter drives: counter column present, not usable, rate usable (sensitivity only)
    flat = []
    for r in recs:
        if r.get("none") or not r.get("colCounter") or r["counterUsable"] or not r["rateUsable"]:
            continue
        m = dmi.loc[r["file"]]
        if str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            continue
        src, ch = derive_fr(r)
        key = "".join(c for c in r["file"] if c.isdigit())
        flat.append({"id": key, "file": r["file"], "day": f"{key[:4]}-{key[4:6]}-{key[6:8]}", "km": float(m["distance_km"]), "Vint5": r["Vint5"],
                     "Dfr": ch["D"] if ch else np.nan, "distReset": bool(ch["reset"]) if ch else False, "legacyReset": False})
    f = pd.DataFrame(flat)
    ok = d[~d.legacyReset].copy()                                              # legacy 'ok' table (reset excluded)
    clean = ok[~ok.distReset & np.isfinite(ok.Dfr)].copy()
    L = ok[ok.km >= THRESH_KM]
    S = clean[clean.Dfr >= THRESH_KM]; Nn = clean[clean.km >= THRESH_KM]; P = clean[clean.Dfr >= THRESH_KM]
    arms_df = {"L": (L, "Vcnt", "km"), "S": (S, "Vcnt", "km"), "N": (Nn, "Vcnt", "Dfr"), "P": (P, "Vcnt", "Dfr")}
    arms = {k: arm_stats(v[0], v[1], v[2]) for k, v in arms_df.items()}
    pr = paired(arms_df, [("P-L", [("P", 1), ("L", -1)]), ("S-L", [("S", 1), ("L", -1)]), ("N-L", [("N", 1), ("L", -1)]),
                          ("interaction P-S-N+L", [("P", 1), ("S", -1), ("N", -1), ("L", 1)])])
    # reproduction layer R
    e1 = payload["fuelAnalytics"]["headline2km"]["e1"]; rec_n = payload["fuelAnalytics"]["reconciliation"]["fuel11PrimaryTrips"]
    Ls = arms["L"]
    R1 = {"payloadTrips": rec_n, "toolTrips": Ls["nTrips"], "payloadDays": e1["nDays"], "toolDays": Ls["nDays"], "payloadEst": e1["est"], "toolEst": Ls["est"],
          "payloadCi95": e1["ci95"], "toolCi95": Ls["ci95"], "exact": bool(rec_n == Ls["nTrips"] and e1["nDays"] == Ls["nDays"] and e1["est"] == Ls["est"] and e1["ci95"] == Ls["ci95"])}
    # R2: master distance equals the odometer max-min rounded to 0.1 km (odo_endpoint drives); all drives with an odometer channel
    r2 = []
    for r in recs:
        if r.get("none") or not r.get("odo") or r["odo"]["n"] < 2:
            continue
        m = dmi.loc[r["file"]]
        if str(m.get("distance_source")) != "odo_endpoint":
            continue
        r2.append((r["file"], float(m["distance_km"]), round(r["odo"]["Dmaxmin"], 1)))
    r2b, r2b_miss = [], []
    for r in recs:
        if r.get("none") or not r.get("odo") or r["odo"]["n"] < 2:
            continue
        m = dmi.loc[r["file"]]
        if str(m.get("distance_source")) != "odo_endpoint":
            continue
        calc = round(r["odo"]["last"], 1) - round(r["odo"]["first"], 1)
        okb = abs(float(m["distance_km"]) - calc) <= 0.05 + 1e-9
        r2b.append(okb)
        if not okb:
            r2b_miss.append({"file": r["file"], "master": float(m["distance_km"]), "roundedEndpointDifference": round(calc, 3), "odoFirst": round(r["odo"]["first"], 3), "odoLast": round(r["odo"]["last"], 3),
                             "endpointTie": bool(any(abs((round(abs(x) * 100) % 10) - 5) < 1e-9 for x in (r["odo"]["first"], r["odo"]["last"])))})
    mis = [x for x in r2 if abs(x[1] - x[2]) > 0.05 + 1e-9]
    R2 = {"nCompared": len(r2), "nMismatch": len(mis), "mismatchShare": round(len(mis) / max(1, len(r2)), 5), "mismatches": [{"file": a, "master": b, "odoMaxMin": c} for a, b, c in mis[:40]],
          "stopForDirector": bool(len(mis) / max(1, len(r2)) > 0.01),
          "R2b_roundedEndpoints": {"definition": "master distance_km vs round(odometer last, 1) - round(odometer first, 1) of the quarantined odometer", "nCompared": len(r2b), "nMatch": int(sum(r2b)), "matchShare": round(sum(r2b) / max(1, len(r2b)), 5), "misses": r2b_miss, "nMissesWithEndpointAtX5Tie": int(sum(m["endpointTie"] for m in r2b_miss)),
                            "status": "post-hoc diagnostic (Director M926): R2 as pre-registered is recorded as FAILED; its reference was mis-specified because the master distance is round(odometer end, 1) minus round(odometer start, 1)"}}
    # R3: resolution of the five probe files
    pf = []
    for r in recs:
        if r.get("none"):
            continue
        k = "".join(c for c in r["file"] if c.isdigit())
        for pn in PROBE_FILES:
            if "".join(c for c in pn if c.isdigit()) == k:
                pf.append({"id": pn, "tripRes": None if not r.get("trip") else round(r["trip"]["res"], 5), "class": res_class(r["trip"]["res"]) if r.get("trip") else None})
    R3 = {"files": pf, "nFound": len(pf)}
    # distance inventory over ALL drives with a frame
    inv = []
    for r in recs:
        if r.get("none"):
            continue
        m = dmi.loc[r["file"]]
        src, ch = derive_fr(r)
        inv.append({"file": r["file"], "km": float(m["distance_km"]), "Dfr": ch["D"] if ch else np.nan, "src": src, "cls": res_class(ch["res"]) if ch else "unknown",
                    "Dodo": r["odo"]["Dmaxmin"] if r.get("odo") else np.nan, "resTrip": r["trip"]["res"] if r.get("trip") else np.nan,
                    "resOdo": r["odo"]["res"] if r.get("odo") else np.nan, "distReset": bool(ch["reset"]) if ch else False,
                    "odoReset": bool(r["odo"]["reset"]) if r.get("odo") else False, "tripReset": bool(r["trip"]["reset"]) if r.get("trip") else False,
                    "quarantine": {nm: r[nm]["quarantine"] for nm in ("trip", "odo") if r.get(nm)},
                    "day": f"{''.join(c for c in r['file'] if c.isdigit())[:4]}-{''.join(c for c in r['file'] if c.isdigit())[4:6]}-{''.join(c for c in r['file'] if c.isdigit())[6:8]}"})
    I = pd.DataFrame(inv)
    both = I[np.isfinite(I.Dfr)]
    diff = (both.Dfr - both.km).abs()
    side = both[(both.Dfr >= THRESH_KM) != (both.km >= THRESH_KM)]
    cross = both[np.isfinite(both.Dodo)].copy()
    cross["tol"] = cross.resTrip.fillna(0) + cross.resOdo.fillna(0) + 0.01
    cross["beyond"] = (cross.Dfr - cross.Dodo).abs() > cross.tol
    cl = {}
    for c, g in cross.groupby("cls"):
        dd = g.assign(day=g.day)
        A = dd.groupby("day")[["Dfr", "Dodo"]].sum().values
        est, ci, _ = ratio_boot(A, scale=1.0)
        cl[c] = {"nDrives": int(len(g)), "medianSignedDfrMinusDodoKm": round(float((g.Dfr - g.Dodo).median()), 5), "ratioSumDfrOverSumDodo": None if est is None else round(est, 5),
                 "ratioCi95": None if not ci or g.day.nunique() < MIN_DAYS_LOW else [round(ci[0], 5), round(ci[1], 5)], "nDays": int(g.day.nunique()),
                 "nBeyondTolerance": int(g.beyond.sum())}
    inventory = {"nDrivesWithFrame": int(len(I)), "nWithFullResDistance": int(len(both)), "nNoDistanceChannel": int(len(I) - len(both)),
                 "bySource": {k: int(v) for k, v in both.src.value_counts().items()}, "byResolutionClass": {k: int(v) for k, v in both.cls.value_counts().items()},
                 "notFullResolution": int((both.cls == "0.1").sum()),
                 "absDiffDfrMasterKm": {"median": round(float(diff.median()), 5), "p95": round(float(diff.quantile(0.95)), 5), "max": round(float(diff.max()), 5)},
                 "sideChangeAt2km": {"n": int(len(side)), "toAbove": int(((side.Dfr >= THRESH_KM) & (side.km < THRESH_KM)).sum()), "toBelow": int(((side.Dfr < THRESH_KM) & (side.km >= THRESH_KM)).sum()),
                                     "list": [{"file": a, "master": round(b, 3), "full": round(c, 4)} for a, b, c in zip(side.file, side.km, side.Dfr)]},
                 "distReset": {"n": int(both.distReset.sum()), "files": list(both[both.distReset].file), "tripMeterReset": int(both.tripReset.sum()), "odometerOnlyReset": int((both.odoReset & ~both.tripReset).sum())},
                 "tripVsOdometerByClass": cl, "nBeyondResolutionTolerance": int(cross.beyond.sum()), "shareBeyondResolutionTolerance": round(float(cross.beyond.mean()), 5) if len(cross) else None,
                 "beyondToleranceFiles": list(cross[cross.beyond].file[:40]),
                 "quarantineTotals": {nm: {k: int(sum(x["quarantine"].get(nm, {}).get(k, 0) for x in inv)) for k in ("range", "spike")} for nm in ("trip", "odo")}}
    # sensitivities (labelled; never primary)
    sens = {}
    sens["D_lf"] = {"selectionAndDenominator": arm_stats(clean[np.isfinite(clean.Dlf) & (clean.Dlf >= THRESH_KM)].assign(Dfr2=lambda x: x.Dlf), "Vcnt", "Dfr2")}
    sens["thresholdOnDfr"] = {str(th): arm_stats(clean[clean.Dfr >= th], "Vcnt", "Dfr") for th in (1.95, 2.05)}
    sens["rateIntegralOnP"] = {f"cap{c}s": arm_stats(P[np.isfinite(P[f"Vint{c}"])], f"Vint{c}", "Dfr") for c in (2, 5, 10)}
    sens["resolutionClassAlone"] = {c: arm_stats(P[P.cls == c], "Vcnt", "Dfr") for c in sorted(P.cls.unique())}
    sens["dropNotFullResolution"] = arm_stats(P[P.cls != "0.1"], "Vcnt", "Dfr")
    sens["labels"] = "resolutionClassAlone, dropNotFullResolution and byCadence are composition-driven descriptive strata (season, route, cadence and period move with the logger export resolution): no contrast is drawn (B6 stays failed)"
    sens["byCadence"] = {c: {"L": arm_stats(L[L.regime == c], "Vcnt", "km"), "P": arm_stats(P[P.regime == c], "Vcnt", "Dfr")} for c in sorted(set(P.regime) | set(L.regime))}
    sens["distanceOnCounterWindow"] = arm_stats(clean[np.isfinite(clean.Dwin) & (clean.Dwin >= THRESH_KM)].assign(Dw=lambda x: x.Dwin), "Vcnt", "Dw")
    fl = f[~f.distReset & np.isfinite(f.Dfr) & (f.Dfr >= THRESH_KM)] if len(f) else f
    Pf = P.assign(Vflat=P.Vcnt)
    comb = pd.concat([Pf[["day", "Vflat", "Dfr"]], fl.rename(columns={"Vint5": "Vflat"})[["day", "Vflat", "Dfr"]]]) if len(fl) else Pf[["day", "Vflat", "Dfr"]]
    sens["flatCounterIncluded"] = {"nFlatAdded": int(len(fl)), "files": list(fl.file) if len(fl) else [], "result": arm_stats(comb, "Vflat", "Dfr"),
                                   "definition": "counter column present but flat or with fewer than two values, rate positive, canonical-clean, no distance reset, D_fr >= 2 km; the two flat-counter cases named by the external audit use another definition and are not reconciled here", "note": "flat-counter trips use the app-calculated rate integral (5 s cap) while the other trips use the counter delta: a mixed-volume sensitivity, never primary (FUEL-12: the dt cap changes the integral)"}
    # side-change trips among fuel trips and their rate effect
    sc = d[(~d.legacyReset) & np.isfinite(d.Dfr) & ((d.Dfr >= THRESH_KM) != (d.km >= THRESH_KM))]
    regress = None
    rc = [r for r in recs if not r.get("none") and "".join(c for c in r["file"] if c.isdigit()) == "".join(c for c in RESET_CASE if c.isdigit())]
    if rc:
        r = rc[0]; src, ch = derive_fr(r)
        legacy_flag = bool(r["minDecrease"] < -reset_thr) if r.get("colCounter") else None
        regress = {"file": RESET_CASE, "distResetOnSourceChannel": bool(ch["reset"]) if ch else None, "legacyFuelCounterReset": legacy_flag, "tripMeterReset": bool(r["trip"]["reset"]) if r.get("trip") else None,
                   "odometerReset": bool(r["odo"]["reset"]) if r.get("odo") else None, "DfrKm": round(ch["D"], 4) if ch else None, "source": src,
                   "belowThresholdInAllArms": bool(ch and ch["D"] < THRESH_KM)}
    pa, la = arms["P"], arms["L"]
    verdict = {"reviewMarginLper100": MARGIN, "PminusL": pr["P-L"],
               "practicalDifference": bool(abs(pr["P-L"]["est"]) >= MARGIN),
               "wording": "no practical difference at this margin" if abs(pr["P-L"]["est"]) < MARGIN else "a basis difference (selection and distance definition), not a correction of the legacy figure"}
    return {"arms": arms, "paired": pr, "R1": R1, "R2": R2, "R3": R3, "inventory": inventory, "sensitivities": sens, "regressionCase": regress, "verdict": verdict, "distResetScope": "distReset is judged on the channel that supplies D_fr (the trip meter, odometer only as the labelled fallback); a fall in the other channel is reported separately (odometerOnlyReset) and does not exclude a trip (clarification of spec Rev 2 item 4)",
            "sideChangeAsymmetry": "the master rounds to the nearest 0.1 km and the cut is inclusive (>= 2): a trip with a full-resolution distance of 1.95 to 1.999 km is stored as 2.0 and passes, while no trip stored below 2 can have a full-resolution distance of 2 km or more, so every side change goes from above to below",
            "legacyResetThresholdL": reset_thr, "counterResolutionL": res_cnt, "nFuelDrivesLegacyPool": int(len(d)),
            "nTripsChangingSideAmongFuelTrips": int(len(sc)), "nDistResetAmongFuelTrips": int(d.distReset.sum()), "nLegacyResetAmongFuelTrips": int(d.legacyReset.sum()),
            "resetOverlap": int((d.distReset & d.legacyReset).sum()),
            "perDrive": [{"id": a, "day": b, "km": round(c, 3), "Dfr": None if not np.isfinite(e) else round(e, 4), "src": s, "class": k, "distReset": bool(dr)}
                         for a, b, c, e, s, k, dr in zip(d.id, d.day, d.km, d.Dfr, d.src, d.cls, d.distReset)]}


# ---------------------------------------------------------------- driver
def load_records(only=None):
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    os.makedirs(CACHE, exist_ok=True)
    sh = _src_hash()
    rawdir = next((d for d in (os.environ.get("XT_RAW_DIR"), os.path.join(ROOT, "raw")) if d and os.path.isdir(d)), None)
    rawmap = {"".join(ch for ch in f if ch.isdigit()): os.path.join(rawdir, f) for f in os.listdir(rawdir) if f.lower().endswith(".csv")} if rawdir else {}
    recs, stats = [], {"cacheHits": 0, "extracted": 0, "noRawFile": 0}
    for _, r in dm.iterrows():
        fn = r["file"]
        if only and fn not in only:
            continue
        p = rawmap.get("".join(ch for ch in str(fn) if ch.isdigit()))
        if p is None:
            stats["noRawFile"] += 1; recs.append({"file": fn, "none": True}); continue
        b = open(p, "rb").read()
        digest = hashlib.sha256(b).hexdigest()
        cp = os.path.join(CACHE, f"m926_{digest}_{sh}.json")
        if os.path.exists(cp):
            rec = json.load(open(cp, encoding="utf-8")); stats["cacheHits"] += 1
        else:
            rec = extract(b); stats["extracted"] += 1
            json.dump(rec, open(cp, "w", encoding="utf-8"), default=float)
        rec["file"], rec["rawSha256"] = fn, digest
        recs.append(rec)
    return recs, stats


def block_from(res):
    keep = {k: res[k] for k in ("arms", "paired", "R1", "R2", "R3", "inventory", "sensitivities", "regressionCase", "verdict", "nTripsChangingSideAmongFuelTrips",
                                "nDistResetAmongFuelTrips", "nLegacyResetAmongFuelTrips", "resetOverlap", "distResetScope", "sideChangeAsymmetry")}
    return {"_provenance": "GENERATED by tools/fuel_trip_fullres.py (M926, spec analyses/M926_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "from raw/ = sha256-verified originals (M366): the logged / app-calculated fuel counter and the logged trip-meter and odometer channels; full-resolution distance basis; beside fuelAnalytics, master columns unchanged",
            "inputs": {"driveMasterMd5": res["masterMd5"], "rawListSha256": res["rawListSha256"]},
            "rule": {"thresholdKm": THRESH_KM, "arms": {"L": "legacy: master distance_km >= 2, denominator master km, fuel-counter reset flag only", "S": "selection by D_fr >= 2, denominator master km",
                                                         "N": "selection by master km >= 2, denominator D_fr", "P": "selection and denominator D_fr (primary)"},
                     "distance": "sum of increments of the running maximum of the quarantined trip meter (odometer fallback labelled); fall larger than max(5 x resolution, 0.05 km) starts a segment",
                     "quarantine": {"range": RANGE, "spikeKmh": SPIKE_KMH, "rule": "isolated single-sample spike on implied speed; samples set to missing, no drive dropped"},
                     "reviewMarginLper100": MARGIN, "seed": SEED, "draws": DRAWS, "clusteringUnit": "calendar day"},
            **keep,
            "limits": ["the fuel counter and rate are logged / app-calculated; they are not an external fuel calibration", "the distance channels are logged / app-calculated; their origin is not established from the file",
                       "a difference between P and L mixes a change of selection with a change of distance definition (a distance-channel basis difference); it is not a correction of the legacy figure",
                       "trips on the 0.1 km odometer resolution are labelled not full-resolution", "not cleared for the article"],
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
              computationStatusNote="M926: computed by tools/fuel_trip_fullres.py from the raw distance and fuel channels; additive, no published value recomputed; not M299-reproducible.",
              upstreamHashes=dict(block["inputs"]))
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
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    if "--sample" in sys.argv:
        n = int(sys.argv[sys.argv.index("--sample") + 1])
        only = set(dm["file"].iloc[:: max(1, len(dm) // n)])
    recs, stats = load_records(only)
    payload = json.load(open(ARR, encoding="utf-8"))
    res = build(recs, dm, payload)
    res.update(milestone="M926", spec="analyses/M926_spec.md Rev 2", stats=stats, extractorSourceHash=_src_hash(), seed=SEED, draws=DRAWS, pandasVersion=pd.__version__,
               masterMd5=hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               rawListSha256=hashlib.sha256(json.dumps(sorted((r["file"], r.get("rawSha256", "")) for r in recs)).encode()).hexdigest(),
               toolSha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest())
    path = OUT if not only else OUT.replace(".json", "_sample.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, default=float)
    stop = (not res["R1"]["exact"] and not only)      # R2 is reported with its stop flag and routed to the Director (spec 5); the run continues so the diagnostic R2b is visible
    print(json.dumps({"ok": not stop, "out": os.path.relpath(path, ROOT), "stats": stats, "arms": res["arms"], "paired": res["paired"], "R1": res["R1"],
                      "R2": {k: res["R2"][k] for k in ("nCompared", "nMismatch", "mismatchShare", "R2b_roundedEndpoints")}, "R3": res["R3"],
                      "sideChange": res["inventory"]["sideChangeAt2km"]["n"], "regression": res["regressionCase"]}, default=float))
    if stop:
        print(json.dumps({"STOP": "reproduction layer failed (R1 must be exact, R2 within 1 %); return to the Director"})); sys.exit(2)
    if "--splice" in sys.argv and not only:
        splice(res)


if __name__ == "__main__":
    main()
