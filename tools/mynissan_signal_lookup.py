#!/usr/bin/env python3
"""M927 (spec analyses/M927_spec.md Rev 2): cloud signal-specific lookup offsets (speed, pedal, coolant, position; odometer is a label only) as a labelled AUXILIARY sensitivity.
Convention: offset +d compares the cloud value at time t with the OBD value at t + d. Candidate offsets are integer seconds -10..+40. An observation enters only if the OBD value can be interpolated at EVERY
candidate offset inside a bracket of at most 3 s (the common-observation rule), so no offset wins by dropping awkward observations. The offset is selected on EARLY drives and applied unchanged to the frozen LATE set
(file-name start key >= 20261201195500); it is a later-file check on files the M916 audit had already looked at, never an independent validation. Nothing is applied to a stored value; every signal keeps its native clock.
Modes: --run [--store DIR] [--raw DIR] [--out-dir DIR]  (needs the cloud store; exits 0 'skipped' when it is absent)
       --check   (re-runs when the store is present and compares with the registered result; otherwise reports 'not checkable' and checks the registered result's own integrity)
       --splice  (reads the REGISTERED analyses/M927_signal_lookup.json, no store needed, and writes the additive payload block cloudSignalLookup)"""
import argparse, hashlib, json, math, os, re, sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT)
REG = os.path.join(ROOT, "analyses", "M927_signal_lookup.json")
ARR = os.path.join(ROOT, "summary_arrays.json")
CACHE = os.path.join(ROOT, "probe_cache")
KEY = "cloudSignalLookup"
OFFS = np.arange(-10, 41)                      # candidate offsets, integer seconds
I0 = int(np.where(OFFS == 0)[0][0])
MAX_BRACKET_S = 3.0
MIN_OBS, MIN_SD = 8, 3.0
CLOUD_MIN_KMH = 10.0
TIE_TOL = 1e-9
LATE_KEY_FROM = "20261201195500"               # LATE = drives whose start key (digits YYYYMMDDHHMMSS) is at or after this
LATE_LIST_SHA16 = "0b8e40197f5d4f5f"           # first 16 hex of sha256(json.dumps(sorted(LATE files))) frozen in the spec
BOX = (44.0, 52.5, 22.0, 40.5)                 # provisional study box, as in tools/mynissan_coverage.py
SEED, DRAWS = 42, 4000
MIN_REL_REDUCTION = 0.25
MONTH_TOL_S, MONTH_MIN_DAYS, MONTH_MIN_DRIVES = 5, 3, 5
LATE_MIN_DRIVES, LATE_MIN_DAYS, LATE_FULL_DAYS = 5, 5, 10
SIGNALS = ("speed", "pedal", "coolant", "position")
UNITS = {"speed": "km/h", "pedal": "points", "coolant": "C", "position": "m"}
MIN_SD_BY = {"speed": 3.0, "pedal": 3.0, "coolant": 3.0, "position": None}
SP_NAMES = ("90", "110", "125", "130")


# ---------------------------------------------------------------- kernels (pure; toy-testable)
def pick_offset(score, offs=OFFS):
    """argmin with the M930a tie rule: scores within TIE_TOL of the minimum tie, the smaller |offset| wins, then the lower offset."""
    s = np.asarray(score, float)
    ok = np.isfinite(s)
    if not ok.any():
        return None
    m = s[ok].min()
    cand = [int(o) for o, v, k in zip(offs, s, ok) if k and v <= m + TIE_TOL]
    return min(cand, key=lambda o: (abs(o), o))


def interp_valid(ot, ov, q, max_gap=MAX_BRACKET_S):
    """linear interpolation at q, valid only inside a bracket of observations at most max_gap seconds apart."""
    ot = np.asarray(ot, float); ov = np.asarray(ov, float); q = np.asarray(q, float)
    if len(ot) < 2:
        return np.full(len(q), np.nan)
    i = np.searchsorted(ot, q)
    ok = (i > 0) & (i < len(ot))
    ii = np.clip(i, 1, len(ot) - 1)
    t0, t1 = ot[ii - 1], ot[ii]
    ok &= (t1 - t0) <= max_gap
    w = np.where(t1 > t0, (q - t0) / np.where(t1 > t0, t1 - t0, 1), 0)
    res = ov[ii - 1] + w * (ov[ii] - ov[ii - 1])
    return np.where(ok, res, np.nan)


def signed_diff_matrix(cT, cV, ot, ov, offs=OFFS):
    """(n, len(offs)) matrix of cloud minus OBD at t + offset, plus the mask of observations valid at EVERY offset (the common-observation rule)."""
    cT = np.asarray(cT, float); cV = np.asarray(cV, float)
    D = np.full((len(cT), len(offs)), np.nan)
    for j, o in enumerate(offs):
        D[:, j] = cV - interp_valid(ot, ov, cT + o)
    return D, np.isfinite(D).all(axis=1)


def haversine_m(la1, lo1, la2, lo2):
    p = math.pi / 180.0
    a = np.sin((np.asarray(la2) - la1) * p / 2) ** 2 + np.cos(la1 * p) * np.cos(np.asarray(la2) * p) * np.sin((np.asarray(lo2) - lo1) * p / 2) ** 2
    return 2 * 6371008.8 * np.arcsin(np.sqrt(a))


def pooled_median_by_offset(mats):
    """pooled (observation-weighted) median absolute difference at every offset over a list of (n, k) signed matrices."""
    if not mats:
        return np.full(len(OFFS), np.nan)
    M = np.abs(np.concatenate(mats, axis=0))
    return np.median(M, axis=0)


def resolution_of(values):
    """smallest positive step between distinct values (rounded to 6 decimals against float noise)."""
    u = np.unique(np.round(np.asarray(values, float), 6))
    d = np.diff(u)
    d = d[d > 0]
    return float(d.min()) if len(d) else float("nan")


def day_groups(drives, sig):
    out = {}
    for d in drives:
        out.setdefault(d["date"], []).append(d["sig"][sig]["D"])
    return {k: np.concatenate(v, axis=0) for k, v in out.items()}


def boot_argmin(groups, seed=SEED, draws=DRAWS):
    """day-clustered percentile bootstrap of the pooled-median argmin (calendar days resampled)."""
    days = sorted(groups); n = len(days)
    if n < 2:
        return None
    rng = np.random.default_rng(seed)
    arrs = [np.abs(groups[d]) for d in days]
    out = []
    for _ in range(draws):
        pick = rng.integers(0, n, n)
        med = np.median(np.concatenate([arrs[i] for i in pick], axis=0), axis=0)
        out.append(pick_offset(med))
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def boot_paired_diff(groups, j0, jd, seed=SEED, draws=DRAWS):
    """day-clustered percentile bootstrap of (pooled median abs difference at offset j0) minus (at offset jd)."""
    days = sorted(groups); n = len(days)
    arrs = [np.abs(groups[d][:, [j0, jd]]) for d in days]
    allm = np.median(np.concatenate(arrs, axis=0), axis=0)
    est = float(allm[0] - allm[1])
    if n < 2:
        return est, None
    rng = np.random.default_rng(seed)
    out = np.empty(draws)
    for b in range(draws):
        pick = rng.integers(0, n, n)
        m = np.median(np.concatenate([arrs[i] for i in pick], axis=0), axis=0)
        out[b] = m[0] - m[1]
    return est, [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def verdict_for(sig, ident, d_sel, late, month_ok, e4, late_min_ok):
    """decision words of spec section 3 + Rev 2 items 4, 7, 8; never 'validated' with fewer than LATE_FULL_DAYS LATE days."""
    if sig == "position" and late["nPairs"] == 0:
        return "no independent later-batch validation (no qualifying later-file pairs)"
    if not ident["identifiable"]:
        return "not identifiable at this cadence"
    if not late_min_ok:
        return "not validated (later-file sample below the support floor)"
    a = late["diffCi95"] is not None and late["diffCi95"][0] > 0 and late["errAt0"] > late["errAtD"]
    b = late["errAt0"] > 0 and (late["errAt0"] - late["errAtD"]) / late["errAt0"] >= MIN_REL_REDUCTION
    if not (a and b and month_ok and e4["agrees"]):
        return "not validated"
    return "passes the later-file check (auxiliary lookup offset)" if late["nDays"] >= LATE_FULL_DAYS else "exploratory (later-file check below %d days)" % LATE_FULL_DAYS


def analyse_signal(sig, drives, resolution_pair=None):
    """drives: list of dicts {file, date, month, group, sig: {name: {V, D}}}; returns the per-signal block (pure)."""
    minsd = MIN_SD_BY[sig]
    use = []
    for d in drives:
        r = d["sig"].get(sig)
        if not r or len(r["V"]) < MIN_OBS:
            continue
        if minsd is not None and float(np.std(r["V"])) < minsd:
            continue
        use.append(d)
    early = [d for d in use if d["group"] == "EARLY"]; late = [d for d in use if d["group"] == "LATE"]
    out = {"unit": UNITS[sig], "nEarlyDrives": len(early), "nEarlyDays": len({d["date"] for d in early}), "nEarlyObs": int(sum(len(d["sig"][sig]["V"]) for d in early)),
           "nLateDrives": len(late), "nLateDays": len({d["date"] for d in late}), "nLateObs": int(sum(len(d["sig"][sig]["V"]) for d in late))}
    if len(early) < 2:
        out.update(selectedOffsetS=None, identifiability={"identifiable": False, "reason": "fewer than two EARLY drives with qualifying observations under the common-observation rule"}, verdict="not identifiable at this cadence")
        return out
    scE = pooled_median_by_offset([d["sig"][sig]["D"] for d in early])
    d_sel = pick_offset(scE)
    rng_ = float(np.nanmax(scE) - np.nanmin(scE))
    res_c = resolution_of(np.concatenate([d["sig"][sig]["V"] for d in early])) if resolution_pair is None else resolution_pair[0]
    res_o = float("nan") if resolution_pair is None else resolution_pair[1]
    res_w = float(np.nanmax([res_c, res_o])) if np.isfinite(res_c) or np.isfinite(res_o) else float("nan")
    interior = d_sel is not None and OFFS[0] < d_sel < OFFS[-1]
    ci = boot_argmin(day_groups(early, sig))
    ident = {"scoreRange": round(rng_, 5), "workingResolution": None if not np.isfinite(res_w) else round(res_w, 6), "resolutionCloud": None if not np.isfinite(res_c) else round(res_c, 6),
             "resolutionObd": None if not np.isfinite(res_o) else round(res_o, 6), "argminInterior": bool(interior), "argminCi95": ci,
             "identifiable": bool(np.isfinite(res_w) and rng_ >= 2 * res_w and interior and ci is not None and OFFS[0] <= ci[0] and ci[1] <= OFFS[-1])}
    out["selectedOffsetS"] = d_sel
    out["earlyScoreAtOffsets"] = {str(int(o)): round(float(scE[j]), 4) for j, o in enumerate(OFFS) if int(o) in (-10, 0, 10, 16, 17, 20, 30, 40)}
    out["identifiability"] = ident
    # E2: later-file check on LATE with the offset frozen
    jd = int(np.where(OFFS == d_sel)[0][0])
    if late:
        est, ci_d = boot_paired_diff(day_groups(late, sig), I0, jd)
        scL = pooled_median_by_offset([d["sig"][sig]["D"] for d in late])
        lt = {"nDrives": len(late), "nDays": out["nLateDays"], "nObs": out["nLateObs"], "nPairs": out["nLateObs"], "errAt0": round(float(scL[I0]), 4), "errAtD": round(float(scL[jd]), 4),
              "diff": round(est, 4), "diffCi95": None if ci_d is None else [round(ci_d[0], 4), round(ci_d[1], 4)],
              "relReduction": None if scL[I0] <= 0 else round(float((scL[I0] - scL[jd]) / scL[I0]), 4)}
        # E3: fixed-observation table (not re-optimised on LATE)
        out["fixedObservationTable"] = {"offsets": [0, 10, 16, 17, 20, 30], "early": [round(float(scE[int(np.where(OFFS == o)[0][0])]), 4) for o in (0, 10, 16, 17, 20, 30)],
                                        "late": [round(float(scL[int(np.where(OFFS == o)[0][0])]), 4) for o in (0, 10, 16, 17, 20, 30)], "note": "same observations at every offset, not re-optimised on the later files"}
        # drive-equal-weight sensitivity (median over drives of the per-drive median abs difference)
        def per_drive(grp, o):
            return float(np.median([np.median(np.abs(d["sig"][sig]["D"][:, o])) for d in grp]))
        lt["driveEqualWeight"] = {"errAt0": round(per_drive(late, I0), 4), "errAtD": round(per_drive(late, jd), 4)}
    else:
        lt = {"nDrives": 0, "nDays": 0, "nObs": 0, "nPairs": 0, "errAt0": None, "errAtD": None, "diff": None, "diffCi95": None, "relReduction": None}
    out["late"] = lt
    # E4: odd / even calendar-day split inside EARLY
    e4 = {"directions": {}, "agrees": True}
    for par in (1, 0):
        tr = [d for d in early if int(d["date"][8:]) % 2 == par]; te = [d for d in early if int(d["date"][8:]) % 2 != par]
        if len(tr) < 2 or len(te) < 2:
            continue
        g = pick_offset(pooled_median_by_offset([d["sig"][sig]["D"] for d in tr]))
        scT = pooled_median_by_offset([d["sig"][sig]["D"] for d in te]); jg = int(np.where(OFFS == g)[0][0])
        gain = bool(scT[jg] < scT[I0])
        e4["directions"]["train_odd_days" if par else "train_even_days"] = {"offsetS": g, "errAt0": round(float(scT[I0]), 4), "errAtOffset": round(float(scT[jg]), 4), "gain": gain}
        e4["agrees"] = bool(e4["agrees"] and gain)
    out["e4OddEven"] = e4
    # E5: month-wise optima on EARLY (months with support)
    months = {}
    for m in sorted({d["month"] for d in early}):
        sub = [d for d in early if d["month"] == m]
        if len({d["date"] for d in sub}) >= MONTH_MIN_DAYS and len(sub) >= MONTH_MIN_DRIVES:
            months[m] = {"optimumS": pick_offset(pooled_median_by_offset([d["sig"][sig]["D"] for d in sub])), "nDrives": len(sub), "nDays": len({d["date"] for d in sub})}
    month_ok = bool(all(abs(v["optimumS"] - d_sel) <= MONTH_TOL_S for v in months.values())) if months else False
    out["monthWise"] = {"supportedMonths": months, "allWithin5s": month_ok}
    late_min_ok = lt["nDrives"] >= LATE_MIN_DRIVES and lt["nDays"] >= LATE_MIN_DAYS
    out["verdict"] = verdict_for(sig, ident, d_sel, lt, month_ok, e4, late_min_ok)
    return out


def speed_clustering(counts_all, matched):
    return {"cloudReadings": counts_all, "matchedAtOrAbove130": matched}


# ---------------------------------------------------------------- store / raw readers (need the real store; not used by the synthetic tests)
def store_present(store):
    return bool(store) and os.path.exists(os.path.join(store, "manifest.json"))


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def src_hash():
    import inspect
    fs = (pick_offset, interp_valid, signed_diff_matrix, haversine_m, resolution_of, drive_position_screens, extract_drive)
    return hashlib.sha256("".join(inspect.getsource(f) for f in fs).encode()).hexdigest()[:16]


def drive_position_screens(ot, ov_speed, la, lo, ocT_unused=None):
    """whole-drive OBD GPS path length against the integrated OBD speed (ratio within 0.8-1.25) - returns (ok, ratio, integrated_m, gps_m)."""
    la = np.asarray(la, float); lo = np.asarray(lo, float)
    m = np.isfinite(la) & np.isfinite(lo)
    if m.sum() < 3 or len(ot) < 3:
        return False, float("nan"), 0.0, 0.0
    seg = haversine_m(la[m][:-1], lo[m][:-1], la[m][1:], lo[m][1:])
    gps = float(np.nansum(seg))
    dt = np.diff(np.asarray(ot, float))
    integ = float(np.nansum(np.asarray(ov_speed, float)[:-1] / 3.6 * np.clip(dt, 0, MAX_BRACKET_S)))
    ratio = gps / integ if integ > 0 else float("nan")
    return bool(np.isfinite(ratio) and 0.8 <= ratio <= 1.25), ratio, integ, gps


def extract_drive(d, raw_path, streams, store_digest):
    """per-drive common-observation matrices for the four signals (reads the OBD CSV once); returns a dict of arrays."""
    import pandas as pd
    import mynissan_clock_offset as co
    import mynissan_coverage as mc
    SPEED, PEDAL = co.SPEED, co.PEDAL
    LAT, LON = "Latitude", "Longtitude"
    df = pd.read_csv(raw_path, dtype=str, usecols=lambda c: c in ("time", SPEED, PEDAL, LAT, LON) or ("охолодної рідини" in c and "HV" not in c))
    hms = df["time"].str.extract(r"(\d+):(\d+):(\d+(?:\.\d+)?)").astype(float)
    sod = (hms[0] * 3600 + hms[1] * 60 + hms[2]).to_numpy()
    sod = sod + 86400.0 * np.cumsum(np.r_[0, (np.diff(sod) < -43200).astype(int)])
    from datetime import datetime
    t = datetime.strptime(d["date"], "%Y-%m-%d").replace(tzinfo=mc.KYIV).timestamp() + sod
    cool = [c for c in df.columns if "охолодної рідини" in c and "HV" not in c]
    ser = {}
    for name, col in (("speed", SPEED), ("pedal", PEDAL), ("coolant", cool[0] if cool else None), ("lat", LAT), ("lon", LON)):
        if col and col in df.columns:
            v = pd.to_numeric(df[col], errors="coerce").to_numpy(); ok = ~np.isnan(v)
            ser[name] = (t[ok], v[ok])
    out = {"sig": {}, "obdResolution": {}, "diag": {}}
    out["diag"]["obdPositionChannel"] = {"has": int("lat" in ser and "lon" in ser)}

    def dg(name, n_cand, tt):
        out["diag"][name] = {"cand": int(n_cand), "obdDt": float(np.median(np.diff(tt))) if len(tt) > 2 else None}
    t0, t1 = d["t0"], d["t1"]
    cT, cS, cP = streams["speedT"], streams["speedV"], streams["pedalV"]
    w = (cT >= t0) & (cT <= t1)
    # speed
    if "speed" in ser:
        sel = w & (cS >= CLOUD_MIN_KMH)
        dg("speed", sel.sum(), ser["speed"][0])
        D, ok = signed_diff_matrix(cT[sel], cS[sel], *ser["speed"])
        out["sig"]["speed"] = {"V": cS[sel][ok], "D": D[ok]}
        out["obdResolution"]["speed"] = resolution_of(ser["speed"][1])
    # pedal (cloud pedal rows with the cloud speed of the same row at least 10 km/h)
    if "pedal" in ser:
        sel = w & np.isfinite(cP) & (cS >= CLOUD_MIN_KMH)
        dg("pedal", sel.sum(), ser["pedal"][0])
        D, ok = signed_diff_matrix(cT[sel], cP[sel], *ser["pedal"])
        out["sig"]["pedal"] = {"V": cP[sel][ok], "D": D[ok]}
        out["obdResolution"]["pedal"] = resolution_of(ser["pedal"][1])
    # coolant (every cloud sample inside the drive window)
    if "coolant" in ser:
        vT, vV = streams["coolT"], streams["coolV"]
        sel = (vT >= t0) & (vT <= t1) & np.isfinite(vV)
        dg("coolant", sel.sum(), ser["coolant"][0])
        D, ok = signed_diff_matrix(vT[sel], vV[sel], *ser["coolant"])
        out["sig"]["coolant"] = {"V": vV[sel][ok], "D": D[ok]}
        out["obdResolution"]["coolant"] = resolution_of(ser["coolant"][1])
    # position (screens: whole-drive and local path length within 80-125 % of the integrated OBD speed, local travel >= 200 m, cloud fix inside the study box, nonzero, cloud speed >= 10 km/h)
    if "lat" in ser and "lon" in ser and "speed" in ser:
        gT, gLa, gLo = streams["geoT"], streams["geoLa"], streams["geoLo"]
        sel = (gT >= t0) & (gT <= t1) & np.isfinite(gLa) & np.isfinite(gLo) & ((gLa != 0) | (gLo != 0)) & (gLa >= BOX[0]) & (gLa <= BOX[1]) & (gLo >= BOX[2]) & (gLo <= BOX[3])
        if sel.any():
            sp_near = np.interp(gT[sel], cT, cS) if len(cT) else np.zeros(sel.sum())
            sel2 = np.zeros(len(gT), bool); sel2[np.where(sel)[0]] = sp_near >= CLOUD_MIN_KMH
            dg("position", sel2.sum(), ser["lat"][0])
            lat_t, lat_v = ser["lat"]; lon_t, lon_v = ser["lon"]
            common = np.intersect1d(np.round(lat_t, 3), np.round(lon_t, 3))
            if len(common) >= 3 and sel2.any():
                la_i = np.interp(common, np.round(lat_t, 3), lat_v); lo_i = np.interp(common, np.round(lon_t, 3), lon_v)
                ok_drive, ratio, integ, gps = drive_position_screens(common, np.interp(common, ser["speed"][0], ser["speed"][1]), la_i, lo_i)
                if ok_drive:
                    T = gT[sel2]; VLa = gLa[sel2]; VLo = gLo[sel2]
                    D = np.full((len(T), len(OFFS)), np.nan)
                    for j, o in enumerate(OFFS):
                        la_q = interp_valid(common, la_i, T + o); lo_q = interp_valid(common, lo_i, T + o)
                        D[:, j] = haversine_m(VLa, VLo, la_q, lo_q)
                    ok = np.isfinite(D).all(axis=1)
                    # local screen at the midpoint of the candidate range: a 60 s OBD window centred at T + 15 s
                    keep = np.zeros(len(T), bool)
                    for k in np.where(ok)[0]:
                        lw = (common >= T[k] + 15 - 30) & (common <= T[k] + 15 + 30)
                        if lw.sum() < 3:
                            continue
                        lg = float(np.nansum(haversine_m(la_i[lw][:-1], lo_i[lw][:-1], la_i[lw][1:], lo_i[lw][1:])))
                        ls = float(np.nansum(np.interp(common[lw][:-1], ser["speed"][0], ser["speed"][1]) / 3.6 * np.clip(np.diff(common[lw]), 0, MAX_BRACKET_S)))
                        keep[k] = ls >= 200.0 and 0.8 <= lg / ls <= 1.25
                    if keep.any():
                        out["sig"]["position"] = {"V": np.zeros(int(keep.sum())), "D": D[keep]}
                        out["obdResolution"]["position"] = float(resolution_of(lat_v) * 111195.0)
    return out


# ---------------------------------------------------------------- store loading, caching, driver
def load_streams(store):
    import mynissan_import as mi
    import mynissan_coverage as mc
    trip = mi.load_stream(store, "Trip_Information"); veh = mi.load_stream(store, "Vehicle_Information"); geo = mi.load_stream(store, "Geolocation")
    nz = lambda v: float("nan") if v is None else float(v)
    sp = [(t, nz(mc.speed_kmh(x["SpeedDisplayedValueinkmh"]))) for t, x in trip]
    pe = [nz(mc.fnum(x["AcceleratorPedalOpeningRatio"])) if x["AcceleratorPedalOpeningRatio"] != "" else float("nan") for t, x in trip]
    cl = [(t, nz(mc.fnum(x["EngineCoolantTemp"])) if x["EngineCoolantTemp"] != "" else float("nan")) for t, x in veh]
    ge = [(t, nz(mc.fnum(x["LocationLatitude"])) if x["LocationLatitude"] != "" else float("nan"), nz(mc.fnum(x["LocationLongitude"])) if x["LocationLongitude"] != "" else float("nan")) for t, x in geo]
    A = lambda rows, i: np.array([r[i] for r in rows], float)
    return {"speedT": A(sp, 0), "speedV": A(sp, 1), "pedalV": np.array(pe, float), "coolT": A(cl, 0), "coolV": A(cl, 1), "geoT": A(ge, 0), "geoLa": A(ge, 1), "geoLo": A(ge, 2),
            "rows": {"Trip_Information": len(trip), "Vehicle_Information": len(veh), "Geolocation": len(geo)}}


def drive_group(file):
    k = re.sub(r"\D", "", file)
    return "LATE" if k >= LATE_KEY_FROM else "EARLY"


def cache_path(raw_sha, store_digest):
    return os.path.join(CACHE, "m927_%s_%s_%s.npz" % (raw_sha[:32], store_digest[:16], src_hash()))


def save_rec(p, rec):
    arrs = {}
    for sg, r in rec["sig"].items():
        arrs[sg + "__V"] = r["V"]; arrs[sg + "__D"] = r["D"].astype(np.float32)
    arrs["__res"] = np.frombuffer(json.dumps({"res": rec["obdResolution"], "diag": rec.get("diag", {})}).encode(), dtype=np.uint8)
    np.savez_compressed(p, **arrs)


def load_rec(p):
    z = np.load(p)
    sig = {}
    for k in z.files:
        if k.endswith("__V"):
            sg = k[:-3]; sig[sg] = {"V": z[k], "D": z[sg + "__D"].astype(float)}
    meta = json.loads(bytes(z["__res"]).decode())
    return {"sig": sig, "obdResolution": meta["res"], "diag": meta["diag"]}


def run(store, raw_dir, out_dir, master_path=None):
    import mynissan_coverage as mc
    import mynissan_import as mi
    import mynissan_clock_offset as co
    import io, contextlib, tempfile
    master_path = master_path or os.path.join(ROOT, "drive_master.csv")
    man = json.load(open(os.path.join(store, "manifest.json"), encoding="utf-8"))
    streams = load_streams(store)
    master = mc.load_master(master_path)
    os.makedirs(CACHE, exist_ok=True)
    raw = {re.sub(r"\D", "", f): f for f in os.listdir(raw_dir) if f.lower().endswith(".csv") and not f.startswith("e4ORCE")}
    digest = man["store_digest"]
    drives, stats = [], {"cacheHits": 0, "extracted": 0, "noRawFile": 0}
    for d in master:
        rf = raw.get(re.sub(r"\D", "", d["file"]))
        if not rf:
            stats["noRawFile"] += 1; continue
        p = os.path.join(raw_dir, rf)
        cp = cache_path(sha256_file(p), digest)
        if os.path.exists(cp):
            rec = load_rec(cp); stats["cacheHits"] += 1
        else:
            rec = extract_drive(d, p, streams, digest); save_rec(cp, rec); stats["extracted"] += 1
        drives.append({"file": d["file"], "date": d["date"], "month": d["date"][:7], "group": drive_group(d["file"]), "sig": rec["sig"], "obdRes": rec["obdResolution"], "diag": rec.get("diag", {})})
    late_files = sorted(x["file"] for x in drives if x["group"] == "LATE")
    late_sha = hashlib.sha256(json.dumps(late_files).encode()).hexdigest()
    sigs = {}
    for sg in SIGNALS:
        early_v = [x["sig"][sg]["V"] for x in drives if x["group"] == "EARLY" and sg in x["sig"] and sg != "position"]
        res_c = resolution_of(np.concatenate(early_v)) if early_v else float("nan")
        if sg == "position":
            gla = streams["geoLa"]; res_c = resolution_of(gla[np.isfinite(gla)]) * 111195.0
        ro = [x["obdRes"].get(sg) for x in drives if x["obdRes"].get(sg) is not None and np.isfinite(x["obdRes"].get(sg))]
        res_o = float(min(ro)) if ro else float("nan")
        sigs[sg] = analyse_signal(sg, drives, (res_c, res_o))
        dd = [x["diag"][sg] for x in drives if sg in x.get("diag", {})]
        if sg == "position":
            sigs[sg]["obdPositionChannelDrives"] = {"early": int(sum(1 for x in drives if x["group"] == "EARLY" and x.get("diag", {}).get("obdPositionChannel", {}).get("has"))),
                                                    "late": int(sum(1 for x in drives if x["group"] == "LATE" and x.get("diag", {}).get("obdPositionChannel", {}).get("has"))), "lateTotal": int(sum(1 for x in drives if x["group"] == "LATE"))}
        dts = [v["obdDt"] for v in dd if v.get("obdDt") is not None]
        sigs[sg]["diagnostics"] = {"drivesWithBothChannels": len(dd), "cloudCandidateObservations": int(sum(v["cand"] for v in dd)), "obdMedianSampleIntervalS": None if not dts else round(float(np.median(dts)), 3), "obdIntervalStatistic": "median over drives of the per-drive median interval between OBD samples",
                                   "qualifyingObservationsAllOffsets": int(sum(len(x["sig"][sg]["V"]) for x in drives if sg in x["sig"])), "bracketRuleS": MAX_BRACKET_S}
        if sg != "position":
            sigs[sg]["diagnostics"]["cloudRowsPopulatedShare"] = {"speed": round(float(np.isfinite(streams["speedV"]).mean()), 4), "pedal": round(float(np.isfinite(streams["pedalV"]).mean()), 4), "coolant": round(float(np.isfinite(streams["coolV"]).mean()), 4)}[sg]
    d_speed = sigs["speed"].get("selectedOffsetS")
    # E7: speed clustering and high-speed comparison
    sv = streams["speedV"][np.isfinite(streams["speedV"])]
    counts = {n: int((sv == float(n)).sum()) for n in SP_NAMES}
    counts.update({"above130": int((sv > 130).sum()), "max": float(sv.max()) if len(sv) else None, "nReadings": int(len(sv))})
    matched = {}
    for lab, off in (("offset0", 0), ("offsetSelected", d_speed)):
        if off is None:
            continue
        j = int(np.where(OFFS == off)[0][0]); ob, di = [], []
        for x in drives:
            r = x["sig"].get("speed")
            if r is None:
                continue
            o = r["V"] - r["D"][:, j]; m = o >= 130.0
            ob.append(o[m]); di.append(r["V"][m])
        ob = np.concatenate(ob) if ob else np.array([]); di = np.concatenate(di) if di else np.array([])
        matched[lab] = {"offsetS": off, "n": int(len(ob)), "medianObdKmh": None if not len(ob) else round(float(np.median(ob)), 2), "medianDisplayedKmh": None if not len(di) else round(float(np.median(di)), 2)}
    # reproduction layers
    reg = json.load(open(ARR, encoding="utf-8")).get("cloudCrossChecks", {}).get("x4Timestamps", {})
    tmp = tempfile.mkdtemp(prefix="m927_r1_")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        co.main(["--store", store, "--raw", raw_dir, "--out-dir", tmp, "--master", master_path])
    m730 = json.load(open(os.path.join(tmp, "M730_clock_offset.json"), encoding="utf-8"))
    r1 = {"payload": {k: reg.get(k) for k in ("pooledS", "nDrives", "nDays", "medianPerDriveBestS")},
          "rerun": {"pooledS": m730["pooled_best_offset_s"], "nDrives": m730["n_drives"], "nDays": m730["n_days"], "medianPerDriveBestS": m730["per_drive_best"]["median"]}}
    r1["equal"] = bool(all(r1["payload"][k] == r1["rerun"][k] for k in r1["payload"]))
    r1["status"] = "reproduced" if r1["equal"] else "basis unknown: the registered payload basis carries no store digest, so a basis change cannot be excluded (reported, not a stop)"
    import csv
    m730_files = {row["file"] for row in csv.DictReader(open(os.path.join(tmp, "M730_clock_offset_drives.csv"), encoding="utf-8"))}
    sp_files = {x["file"] for x in drives if "speed" in x["sig"] and len(x["sig"]["speed"]["V"]) >= MIN_OBS and np.std(x["sig"]["speed"]["V"]) >= MIN_SD}
    r3 = {"speedDrivesHere": len(sp_files), "m730Drives": len(m730_files), "violations": sorted(sp_files - m730_files)[:50], "nViolations": len(sp_files - m730_files)}
    r2 = {"rowsLoaded": streams["rows"], "rowsManifest": {k: man["streams"][k]["rows"] for k in streams["rows"]}, "equal": all(streams["rows"][k] == man["streams"][k]["rows"] for k in streams["rows"])}
    late_ok = (late_sha[:16] == LATE_LIST_SHA16)
    res = {"milestone": "M927", "spec": "analyses/M927_spec.md Rev 2", "role": "auxiliary", "masterMd5": hashlib.md5(open(master_path, "rb").read()).hexdigest(), "masterRows": len(master),
           "storeDigest": digest, "storeRole": man.get("role"), "storePrimarySource": man.get("primarySource"), "storeArchiveOfRecord": man.get("archiveOfRecord"), "nStoreSources": len(man.get("sources", {})),
           "exportSpan": [min(v["tmin"] for v in man["streams"].values()), max(v["tmax"] for v in man["streams"].values())],
           "candidateOffsetsS": [int(OFFS[0]), int(OFFS[-1])], "late": {"startKeyFrom": LATE_KEY_FROM, "nDrives": len(late_files), "nDays": len({x["date"] for x in drives if x["group"] == "LATE"}), "listSha256": late_sha, "listSha16": late_sha[:16], "frozenListMatches": bool(late_ok)},
           "signals": sigs, "odometer": {"layer": "native, endpoint-interpolated", "note": "label only: no offset and no error quantity is computed; the native cloud clock is kept"},
           "speedClustering": speed_clustering(counts, matched), "R1": r1, "R2": r2, "R3": r3, "stats": stats, "extractorSourceHash": src_hash(),
           "toolSha256": sha256_file(os.path.abspath(__file__)), "seed": SEED, "draws": DRAWS}
    stop = (not late_ok) or ((not r1["equal"]) and False) or (not r2["equal"])
    res["stopForDirector"] = bool(stop)
    os.makedirs(out_dir, exist_ok=True)
    json.dump(res, open(os.path.join(out_dir, "M927_signal_lookup.json"), "w", encoding="utf-8"), indent=1, default=float)
    return res


def block_from(res, payload):
    C = payload.get("cloudCrossChecks", {})
    notes = {}
    for k, n in (("X1", "x1LoggedDistance"), ("X2", "x2BetweenDriveLogging"), ("X3", "x3Ambient"), ("X4", "x4Timestamps")):
        v = C.get(n) or {}
        notes[k] = {"basisLabel": v.get("basisLabel") or C.get("basis"), "nDrives": v.get("nDrives"), "nDays": v.get("nDays") if v.get("nDays") is not None else v.get("days")}
    keep = json.loads(json.dumps({k: res[k] for k in ("candidateOffsetsS", "late", "signals", "odometer", "speedClustering", "R1", "R2", "R3")}))
    if keep["speedClustering"]["cloudReadings"].get("max") is not None:
        keep["speedClustering"]["cloudReadings"]["max"] = round(float(keep["speedClustering"]["cloudReadings"]["max"]), 1)       # the stream is single precision: 131.19999 is 131.2
    return {"_provenance": "GENERATED by tools/mynissan_signal_lookup.py --splice from the registered analyses/M927_signal_lookup.json (M927, spec analyses/M927_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "auxiliary cloud-to-OBD lookup offsets per signal on the 878-drive corpus (the MyNISSAN export of the stated span); the OBD signals stay primary; native clocks preserved; labelled sensitivity, not a correction",
            "inputs": {"driveMasterMd5": res["masterMd5"], "registeredResultSha256": res["_registeredSha256"], "storeDigest": res["storeDigest"]},
            "provenance": {"storeDigest": res["storeDigest"], "storeRole": res["storeRole"], "primarySource": res["storePrimarySource"], "archiveOfRecord": res["storeArchiveOfRecord"], "nSources": res["nStoreSources"],
                           "exportSpan": res["exportSpan"], "supportRule": "at least 8 qualifying observations per drive; offsets -10 to +40 s; LATE = the 82 drives from 2026-12-01 19:55:00 (frozen list)", "notes": notes},
            "rule": {"convention": "offset +d compares the cloud value at time t with the OBD value at t + d", "commonObservationRule": "the OBD value must be interpolable at every candidate offset inside a bracket of at most 3 s",
                     "verdictWords": ["passes the later-file check (auxiliary lookup offset)", "exploratory", "not validated", "not identifiable at this cadence", "no independent later-batch validation"],
                     "seed": SEED, "draws": DRAWS, "clusteringUnit": "calendar day"},
            **keep,
            "limits": ["an estimated lookup offset, not a clock fault: it includes measurement, signal processing and timestamp effects; it is never applied to a stored value and each signal keeps its native clock; one offset must never be applied to every signal",
                       "the later-file check uses files the M916 audit had already looked at: it is not a prospective or independent validation",
                       "the cloud export has a 30 s cadence and cannot validate one- or two-second switching dynamics; peak speed, high-speed time and short transients stay on the OBD",
                       "the displayed speed clusters at 90, 110, 125 and 130 km/h; the OBD speed stays the reference at high speed",
                       "the position offset has no independent later-batch validation: the later OBD files carry no GPS pairs; the position test is a selected consistency test on screened fixes",
                       "the odometer endpoints keep the native cloud clock (no offset is estimated); drives with fewer than 8 qualifying observations (about 4 minutes at the 30 s cadence) are excluded for that signal, which is not a trip filter",
                       "not an article figure; auxiliary only"],
            "extractorSourceHash": res["extractorSourceHash"]}


def splice(res, payload_path=ARR):
    import copy, datetime
    A2 = json.load(open(payload_path, encoding="utf-8"))
    block = json.loads(json.dumps(block_from(res, A2), default=float))
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    # M983: while the registered result is the same, the block keeps the corpus size it was computed on (restamp_ingest needs it to label the carry). The block itself may differ: its X3 note label follows cloudCrossChecks.
    old_basis = (A2["_artifactStamps"].get(KEY) or {}).get("basisNDrives") if (A2.get(KEY) or {}).get("inputs") == block["inputs"] else None
    old_md5 = ((A2["_artifactStamps"].get(KEY) or {}).get("inputBasis") or {}).get("masterMd5") if isinstance(old_basis, int) else None      # the carried block's own basis master, never the live one
    A2[KEY] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.pop("basisNDrives", None)
    if isinstance(old_basis, int):
        st["basisNDrives"] = old_basis
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M927: registered-result block (analyses/M927_signal_lookup.json, cloud store outside the repo); carried at its own basis; not M299-reproducible.",
              upstreamHashes={"registeredResultSha256": block["inputs"]["registeredResultSha256"], "storeDigest": block["inputs"]["storeDigest"]})
    st.pop("carriedForward", None)
    if old_md5:
        st["upstreamHashes"]["driveMasterMd5"] = old_md5
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"][KEY] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    with open(payload_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print(json.dumps({KEY: "written"}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true"); ap.add_argument("--check", action="store_true"); ap.add_argument("--splice", action="store_true")
    ap.add_argument("--store", default=os.environ.get("XT_CLOUD_STORE") or os.path.join(ROOT, "cloud_store")); ap.add_argument("--raw", default=os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"))
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "analyses")); ap.add_argument("--master", default=os.path.join(ROOT, "drive_master.csv")); ap.add_argument("--registered", default=REG)
    a = ap.parse_args(argv)
    if a.run:
        if not store_present(a.store):
            print("mynissan_signal_lookup: no cloud store, skipped (optional)"); return 0
        res = run(a.store, a.raw, a.out_dir, a.master)
        print(json.dumps({"out": os.path.join(a.out_dir, "M927_signal_lookup.json"), "stats": res["stats"], "late": res["late"], "R1": res["R1"], "R2": res["R2"], "R3": {k: res["R3"][k] for k in ("speedDrivesHere", "m730Drives", "nViolations")},
                          "verdicts": {k: v["verdict"] for k, v in res["signals"].items()}, "stopForDirector": res["stopForDirector"]}, default=float))
        return 2 if res["stopForDirector"] else 0
    if a.check:
        reg = json.load(open(a.registered, encoding="utf-8")) if os.path.exists(a.registered) else None
        if reg is None:
            print("mynissan_signal_lookup: no registered result: not checkable"); return 0
        ok = reg["late"]["listSha16"] == LATE_LIST_SHA16 and reg["late"]["frozenListMatches"]
        if not store_present(a.store):
            print("mynissan_signal_lookup: not checkable (store absent); registered result integrity: %s" % ("ok" if ok else "FROZEN LIST MISMATCH")); return 0 if ok else 1
        import tempfile
        res = run(a.store, a.raw, tempfile.mkdtemp(prefix="m927_chk_"), a.master)
        same = json.dumps({k: res["signals"][k] for k in SIGNALS}, sort_keys=True, default=float) == json.dumps({k: reg["signals"][k] for k in SIGNALS}, sort_keys=True, default=float)
        print(json.dumps({"rerunEqualsRegistered": bool(same), "frozenList": bool(ok)})); return 0 if (same and ok) else 1
    if a.splice:
        if not os.path.exists(a.registered):
            print("mynissan_signal_lookup: no registered result, nothing to splice"); return 0
        res = json.load(open(a.registered, encoding="utf-8")); res["_registeredSha256"] = sha256_file(a.registered)
        if not res["late"]["frozenListMatches"] or res.get("stopForDirector"):
            print("registered result is flagged (frozen list or stop): not spliced"); return 3
        splice(res); return 0
    ap.print_help(); return 0


if __name__ == "__main__":
    sys.exit(main())
