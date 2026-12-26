#!/usr/bin/env python3
"""M931 (spec analyses/M931_spec.md Rev 2): short fuel-logged trips (no floor, 0.5 km and up) on the M926 full-resolution distance, and the trips the counter-based rate leaves out.
Classes of the canonical-clean drives with a fuel counter column (by counter and rate column): U usable (counter moves, rate positive somewhere), C counter moves and the rate is never positive,
Z flat counter and the rate column has numeric samples all <= 0 (Z0 when the rpm channel corroborates an engine that is not turning, Z? otherwise), Q flat counter and the rate is positive somewhere, X unobserved.
A flat counter means a volume below one counter step, never a proven zero. Sets and brackets are labelled; the counter-based U set is the primary and is compared with the legacy 0.5 km arm (must reproduce fuel01).
Per-drive records come from the M926 probe cache (tools/fuel_trip_fullres.py) plus a small separate extraction (counter / rate / rpm counts, start temperature) cached under m931_.
Intervals: calendar day, day-clustered percentile bootstrap, seed 42, 4000 draws; paired arms share one count vector over the union of days. The master is never edited.
Modes: --check (writes analyses/M931_result.json) | --splice [--sample N]"""
import hashlib, io, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuel_trip_fullres as FT
from capacity_ref import CAP_KWH_LEGACY

OUT = os.path.join(ROOT, "analyses", "M931_result.json")
CACHE = os.path.join(ROOT, "probe_cache")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "fuelShortTrips"
BANDS = [("below0.5", 0.0, 0.5), ("0.5-1", 0.5, 1.0), ("1-2", 1.0, 2.0), ("2-5", 2.0, 5.0), ("5+", 5.0, float("inf"))]
CLASSES = ["U", "C", "Z0", "Zunk", "Q", "X"]
MIN_RPM_SAMPLES = 20
CAPE_KWH = CAP_KWH_LEGACY                # verified:false (the project's assumed constant), used only when the master has no soc_delta_kwh
THRESH_SENS = (0.45, 0.55, 0.95, 1.05)
DAY = "day"


# ---------------------------------------------------------------- kernels (toy-testable)
def classify(n_counter, cmax, cmin, n_rate, rmax):
    """class of one drive from the counter and rate column facts. n_rate = numeric rate samples (0 when the column is absent), rmax = their maximum."""
    if n_counter < 2:
        return "X"
    if cmax > cmin:                                   # the counter moves
        return "U" if (n_rate > 0 and rmax > 0) else "C"
    if n_rate == 0:                                   # flat counter, no usable rate column
        return "X"
    return "Q" if rmax > 0 else "Z"


def z_state(n_rpm, n_on):
    """Z split by the rpm evidence: 'Z0' = rpm logged (at least MIN_RPM_SAMPLES samples) and never above the engine rule; 'Zq' = the engine turned (reclassified to Q); 'Zunk' = no rpm evidence."""
    if n_rpm < MIN_RPM_SAMPLES:
        return "Zunk"
    return "Zq" if n_on > 0 else "Z0"


def band_of(d):
    for name, lo, hi in BANDS:
        if lo <= d < hi:
            return name
    return None


def volume_bounds(cls, v_counter, vint10, step):
    """(point or None, lower, upper) in litres. U and C: the counter delta. Z0: point 0 (labelled), upper one step. Zunk and Zq-free flat: [0, step]. Q: [0, max(step, rate-integral bound at 10 s)]."""
    if cls in ("U", "C"):
        return v_counter, v_counter, v_counter
    if cls == "Z0":
        return 0.0, 0.0, step
    if cls == "Zunk":
        return None, 0.0, step
    if cls == "Q":
        vi = 0.0 if (vint10 is None or not np.isfinite(vint10)) else float(vint10)
        return None, 0.0, max(step, vi)
    return None, None, None


# ---------------------------------------------------------------- per-drive extraction (counts only; cached)
def _src_hash():
    import inspect
    return hashlib.sha256("".join(inspect.getsource(f) for f in (classify, z_state, extract_m931)).encode()).hexdigest()[:16]


def extract_m931(csv_bytes):
    import recon_engine as RE
    from engine_on_rule import engine_on
    CNT, RATE, RPM = RE.CH["used"], RE.CH["flow"], RE.CH["rpm"]
    want = {"time", CNT, RATE, RE.FLOW_ALIAS, RPM, RE.CH["coolant"], RE.CH["oil"]}
    df = pd.read_csv(io.BytesIO(csv_bytes), usecols=lambda c: c in want, low_memory=False)
    rate_col = RATE if RATE in df.columns else (RE.FLOW_ALIAS if RE.FLOW_ALIAS in df.columns else None)
    out = {"nCounter": 0, "counterMax": None, "counterMin": None, "rateColumn": rate_col is not None, "nRate": 0, "rateMax": None, "nRatePos": 0, "nRpm": 0, "nOn": 0, "rpmMax": None,
           "medianRateDtS": None, "startCoolant": None, "startOil": None}
    if CNT in df.columns:
        c = pd.to_numeric(df[CNT], errors="coerce").dropna()
        out["nCounter"] = int(len(c))
        if len(c):
            out["counterMax"], out["counterMin"] = float(c.max()), float(c.min())
    if rate_col:
        r = pd.to_numeric(df[rate_col], errors="coerce")
        rv = r.dropna()
        out["nRate"] = int(len(rv))
        if len(rv):
            out["rateMax"] = float(rv.max()); out["nRatePos"] = int((rv > 0).sum())
            t = FT._tsec(df["time"])
            tt = t[r.notna().to_numpy() & np.isfinite(t)]
            if len(tt) > 2:
                out["medianRateDtS"] = float(np.median(np.diff(tt)))
    if RPM in df.columns:
        p = pd.to_numeric(df[RPM], errors="coerce").dropna()
        out["nRpm"] = int(len(p))
        if len(p):
            out["rpmMax"] = float(p.max()); out["nOn"] = int(engine_on(p.to_numpy(float)).sum())
    for nm, col in (("startCoolant", RE.CH["coolant"]), ("startOil", RE.CH["oil"])):
        if col in df.columns:
            s = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(s):
                out[nm] = float(s.iloc[0])
    return out


def load_extra(recs, only=None):
    os.makedirs(CACHE, exist_ok=True)
    sh = _src_hash()
    rawdir = next((d for d in (os.environ.get("XT_RAW_DIR"), os.path.join(ROOT, "raw")) if d and os.path.isdir(d)), None)
    rawmap = {"".join(ch for ch in f if ch.isdigit()): os.path.join(rawdir, f) for f in os.listdir(rawdir) if f.lower().endswith(".csv")} if rawdir else {}
    stats = {"cacheHits": 0, "extracted": 0}
    for r in recs:
        if r.get("none"):
            continue
        cp = os.path.join(CACHE, f"m931_{r['rawSha256']}_{sh}.json")
        if os.path.exists(cp):
            r["m931"] = json.load(open(cp, encoding="utf-8")); stats["cacheHits"] += 1
        else:
            p = rawmap.get("".join(ch for ch in r["file"] if ch.isdigit()))
            r["m931"] = extract_m931(open(p, "rb").read()); stats["extracted"] += 1
            json.dump(r["m931"], open(cp, "w", encoding="utf-8"))
    return stats


# ---------------------------------------------------------------- aggregation
def rate(df, mask, vcol, dcol="Dfr"):
    d = df[mask]
    return FT.arm_stats(d, vcol, dcol) if len(d) else {"nTrips": 0, "nDays": 0, "est": None, "ci95": None, "support": "points only"}


def temp_band(x):
    return "unknown" if x is None or not np.isfinite(x) else ("<40C" if x < 40 else ("40-60C" if x < 60 else ">=60C"))


def build(recs, dm, payload):
    dmi = dm.set_index("file")
    cr = pd.read_csv(os.path.join(ROOT, "cadence_regime.csv"))[["file", "regime"]]
    cad = dict(zip(cr.file, cr.regime))
    # ---- legacy (M337) population facts over ALL master drives with a raw file, before any canonical-clean filter (R3 basis)
    n_raw = n_nocol = n_flat_unusable = 0
    for r in recs:
        if r.get("none"):
            continue
        n_raw += 1
        if not r.get("colCounter"):
            n_nocol += 1
        elif not (r["counterUsable"] and r["rateUsable"]):
            n_flat_unusable += 1
    # legacy flag thresholds exactly as tools/fuel_trip_fullres.py (usable, clean, km > 0 pool)
    pool = []
    for r in recs:
        if r.get("none") or not r.get("colCounter") or not (r["counterUsable"] and r["rateUsable"]):
            continue
        m = dmi.loc[r["file"]]
        if str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            continue
        pool.append(r)
    res_cnt = float(np.nanmin([r["minPosIncrement"] for r in pool]))
    reset_thr = max(0.01, 2 * res_cnt)
    steps = np.array([r["minPosIncrement"] for r in pool if np.isfinite(r["minPosIncrement"])])
    step_min, step_med, step_p95 = float(steps.min()), float(np.median(steps)), float(np.percentile(steps, 95))
    # ---- the classified population F
    rows, excl = [], {"notCanonicalCleanOrNoDistance": 0, "legacyCounterReset": 0, "distReset": 0, "noFullResDistance": 0}
    for r in recs:
        if r.get("none") or not r.get("colCounter"):
            continue
        x = r["m931"]
        c0 = classify(x["nCounter"], x["counterMax"] if x["counterMax"] is not None else 0.0, x["counterMin"] if x["counterMin"] is not None else 0.0, x["nRate"], x["rateMax"] if x["rateMax"] is not None else 0.0)
        if c0 == "Z":
            zs = z_state(x["nRpm"], x["nOn"]); c1 = "Q" if zs == "Zq" else zs
        else:
            zs, c1 = None, c0
        m = dmi.loc[r["file"]]
        if str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            excl["notCanonicalCleanOrNoDistance"] += 1; continue
        if r["minDecrease"] < -reset_thr:
            excl["legacyCounterReset"] += 1; continue
        src, ch = FT.derive_fr(r)
        if ch is None or not np.isfinite(ch["D"]):
            excl["noFullResDistance"] += 1; continue
        if ch["reset"]:
            excl["distReset"] += 1; continue
        key = "".join(c for c in r["file"] if c.isdigit())
        v_cnt = r.get("Vcnt") if c1 in ("U", "C") else None
        point, lo, up = volume_bounds(c1, v_cnt, r.get("Vint10"), step_min)
        _, _, up95 = volume_bounds(c1, v_cnt, r.get("Vint10"), step_p95)
        sd = float(m["soc_delta_kwh"]) if "soc_delta_kwh" in m.index and pd.notna(m["soc_delta_kwh"]) else (float(m["soc_start"] - m["soc_end"]) / 100.0 * CAPE_KWH if pd.notna(m.get("soc_start")) and pd.notna(m.get("soc_end")) else np.nan)
        sc = x["startCoolant"] if x["startCoolant"] is not None else (x["startOil"] if x["startOil"] is not None else np.nan)
        rows.append({"id": key, "file": r["file"], "day": f"{key[:4]}-{key[4:6]}-{key[6:8]}", "km": float(m["distance_km"]), "Dfr": ch["D"], "cls": c1, "zFromRpm": zs, "src": src, "resCls": FT.res_class(ch["res"]),
                     "V": v_cnt if v_cnt is not None else np.nan, "vPoint": point if point is not None else np.nan, "vLow": lo, "vUp": up, "vUp95": up95,
                     "Vint2": r.get("Vint2", np.nan), "Vint5": r.get("Vint5", np.nan), "Vint10": r.get("Vint10", np.nan), "socKwh": sd,
                     "regime": (cad.get(r["file"]) if isinstance(cad.get(r["file"]), str) else "unknown"), "month": key[:6], "tband": temp_band(sc)})
    d = pd.DataFrame(rows)
    F = d[d.cls != "X"].copy()                                 # X has no volume at all: counted, never in a rate
    mU, mC, mZ0, mZu, mQ = (F.cls == "U"), (F.cls == "C"), (F.cls == "Z0"), (F.cls == "Zunk"), (F.cls == "Q")
    F["vU"] = F.V; F["vUZ0"] = np.where(mU, F.V, np.where(mZ0, 0.0, np.nan))
    F["vUC"] = np.where(mU | mC, F.V, np.nan)
    F["vLowAll"] = F.vLow; F["vHighAll"] = F.vUp; F["vHigh95"] = F.vUp95
    # ---- arms at 0.5 km (legacy L05, selection S05, denominator N05, both P05) on the U set, same definitions as M926
    U = F[mU]
    L05 = U[U.km >= 0.5]; S05 = U[U.Dfr >= 0.5]; N05 = U[U.km >= 0.5]; P05 = U[U.Dfr >= 0.5]
    arms_df = {"L": (L05, "V", "km"), "S": (S05, "V", "km"), "N": (N05, "V", "Dfr"), "P": (P05, "V", "Dfr")}
    arms = {k: FT.arm_stats(v[0], v[1], v[2]) for k, v in arms_df.items()}
    UZ0 = F[mU | mZ0]; UZ0 = UZ0[UZ0.Dfr >= 0.5]
    pr = FT.paired({**arms_df, "UZ0": (UZ0, "vUZ0", "Dfr")}, [("P-L", [("P", 1), ("L", -1)]), ("S-L", [("S", 1), ("L", -1)]), ("N-L", [("N", 1), ("L", -1)]),
                                                             ("interaction P-S-N+L", [("P", 1), ("S", -1), ("N", -1), ("L", 1)]), ("U+Z0 minus U (D_fr >= 0.5)", [("UZ0", 1), ("P", -1)])])
    # ---- reproduction layer R
    fa = payload["fuelAnalytics"]
    pa, pb = fa["fuel01"]["pooledAll"], next(b for b in fa["fuel01"]["bands"] if b["band"] == "0.5-2")
    L_all = arms["L"]; L_band = FT.arm_stats(U[(U.km >= 0.5) & (U.km < 2.0)], "V", "km")
    R1 = {"pooledAll": {"payload": {"nTrips": pa["nTrips"], "nDays": pa["nDays"], "est": pa["est"], "ci95": pa["ci95"]}, "tool": L_all}, "band0.5-2": {"payload": {"nTrips": pb["pooledL100"]["nTrips"], "nDays": pb["pooledL100"]["nDays"], "est": pb["pooledL100"]["est"], "ci95": pb["pooledL100"]["ci95"]}, "tool": L_band}}
    R1["exact"] = bool(all(R1[k]["payload"]["nTrips"] == R1[k]["tool"]["nTrips"] and R1[k]["payload"]["nDays"] == R1[k]["tool"]["nDays"] and R1[k]["payload"]["est"] == R1[k]["tool"]["est"] and R1[k]["payload"]["ci95"] == R1[k]["tool"]["ci95"] for k in ("pooledAll", "band0.5-2")))
    ft = payload["fuelTripEligibility"]["arms"]
    mine = {"L": FT.arm_stats(U[U.km >= 2.0], "V", "km"), "P": FT.arm_stats(U[U.Dfr >= 2.0], "V", "Dfr")}
    R2 = {k: {"payload": {q: ft[k][q] for q in ("nTrips", "nDays", "est", "ci95")}, "tool": {q: mine[k][q] for q in ("nTrips", "nDays", "est", "ci95")}} for k in ("L", "P")}
    R2["exact"] = bool(all(R2[k]["payload"] == R2[k]["tool"] for k in ("L", "P")))
    tally = F.cls.value_counts().to_dict(); tally["X"] = int((d.cls == "X").sum())
    fl_un = sum(1 for r in recs if not r.get("none") and r.get("colCounter") and classify(r["m931"]["nCounter"], r["m931"]["counterMax"] or 0.0, r["m931"]["counterMin"] or 0.0, r["m931"]["nRate"], r["m931"]["rateMax"] or 0.0) != "U")
    R3 = {"drivesWithRawFile": n_raw, "noCounterColumn": n_nocol, "flatOrUnusableLegacyBasis": n_flat_unusable, "classedNotUOnTheSameBasis": int(fl_un),
          "legacyCountsReproduced": bool(fl_un == n_flat_unusable), "exclusionsFromF": excl, "classTallyF": {k: int(v) for k, v in tally.items()}, "nF": int(len(d))}
    R3["legacyCountsPayload"] = {"noCounterColumn": fa["reconciliation"]["withoutFuelData"]["noCounterColumn"], "counterFlatOrRateUnusable": fa["reconciliation"]["withoutFuelData"]["counterFlatOrRateUnusable"]}
    R3["matchesPayload"] = bool(R3["legacyCountsPayload"]["noCounterColumn"] == n_nocol and R3["legacyCountsPayload"]["counterFlatOrRateUnusable"] == n_flat_unusable)
    # ---- rows: bands x sets, and the no-floor row
    def row(mask):
        sub = F[mask]
        return {"nTripsAllClasses": int(len(sub)), "nTripsShown": int((sub.cls.isin(["U", "C", "Z0"])).sum()), "nTripsFuelNotObserved": int((sub.cls == "Q").sum()), "km": round(float(sub.Dfr.sum()), 2),
                "U": rate(F, mask & mU, "vU"), "UplusC": rate(F, mask & (mU | mC), "vUC"), "UplusZ0": rate(F, mask & (mU | mZ0), "vUZ0"),
                "bracketLow": rate(F, mask & (mU | mC | mZ0 | mZu | mQ), "vLowAll"), "bracketHigh": rate(F, mask & (mU | mC | mZ0 | mZu | mQ), "vHighAll"), "bracketHighP95Step": rate(F, mask & (mU | mC | mZ0 | mZu | mQ), "vHigh95"),
                "classCounts": {c: int((sub.cls == c).sum()) for c in CLASSES if c != "X"},
                "socKwhSum": round(float(sub.socKwh.sum(skipna=True)), 3), "socKwhSumShown": round(float(sub[sub.cls.isin(["U", "C", "Z0"])].socKwh.sum(skipna=True)), 3), "socKwhByClass": {c: round(float(sub[sub.cls == c].socKwh.sum(skipna=True)), 3) for c in CLASSES if c != "X"}}
    rows_out = {}
    for name, lo, hi in BANDS:
        rows_out[name] = row((F.Dfr >= lo) & (F.Dfr < hi))
    rows_out["0.5+"] = row(F.Dfr >= 0.5)
    rows_out["noFloor"] = row(F.Dfr > 0)
    # ---- per-class below 0.5 km and shares
    below = {c: {"nTrips": int(((F.cls == c) & (F.Dfr < 0.5)).sum()), "km": round(float(F[(F.cls == c) & (F.Dfr < 0.5)].Dfr.sum()), 3),
                 "litresCounter": round(float(F[(F.cls == c) & (F.Dfr < 0.5)].V.sum(skipna=True)), 4)} for c in CLASSES if c != "X"}
    tot_km = float(F.Dfr.sum())
    shares = {"nTripsF": int(len(F)), "kmF": round(tot_km, 1), "tripShareUnder2km": round(float((F.Dfr < 2).mean()), 4), "tripShareUnder1km": round(float((F.Dfr < 1).mean()), 4),
              "kmShareUnder2km": round(float(F[F.Dfr < 2].Dfr.sum() / tot_km), 4), "kmShareUnder1km": round(float(F[F.Dfr < 1].Dfr.sum() / tot_km), 4)}
    for c in ("Z0", "Zunk", "Q"):
        shares[f"classShare_{c}_ofTripsUnder2km"] = round(float(((F.cls == c) & (F.Dfr < 2)).sum() / max(1, (F.Dfr < 2).sum())), 4)
    # ---- class counts by cadence and month; rpm/Q diagnostics
    by_cad = {k: {c: int(((F.regime == k) & (F.cls == c)).sum()) for c in CLASSES if c != "X"} for k in sorted(F.regime.unique())}
    by_month = {k: {c: int(((F.month == k) & (F.cls == c)).sum()) for c in CLASSES if c != "X"} for k in sorted(F.month.unique())}
    q = F[mQ]
    qdiag = {"nQ": int(len(q)), "nFromReclassifiedZ": int((q.zFromRpm == "Zq").sum()), "integralAboveMinStep": {"cap2": int((q.Vint2 > step_min).sum()), "cap5": int((q.Vint5 > step_min).sum()), "cap10": int((q.Vint10 > step_min).sum())},
             "integralAboveP95Step": {"cap2": int((q.Vint2 > step_p95).sum()), "cap5": int((q.Vint5 > step_p95).sum()), "cap10": int((q.Vint10 > step_p95).sum())},
             "litresRateIntegralBound": {f"cap{c}": round(float(q[f"Vint{c}"].sum(skipna=True)), 4) for c in (2, 5, 10)}}
    # ---- sensitivities (labelled)
    sens = {}
    Ub = F[mU]
    sens["floorOnDfr"] = {str(th): FT.arm_stats(Ub[Ub.Dfr >= th], "V", "Dfr") for th in THRESH_SENS}
    sens["rateIntegralVolumeForU_cap5"] = FT.arm_stats(Ub[(Ub.Dfr >= 0.5) & np.isfinite(Ub.Vint5)], "Vint5", "Dfr")
    sens["dropResolution0.1Class"] = FT.arm_stats(Ub[(Ub.Dfr >= 0.5) & (Ub.resCls != "0.1")], "V", "Dfr")
    halfv = (Ub[Ub.Dfr >= 0.5]).assign(Vp=lambda x: x.V + 0.5 * step_p95, Vm=lambda x: (x.V - 0.5 * step_p95))
    sens["plusMinusHalfP95Step"] = {"plus": FT.arm_stats(halfv, "Vp", "Dfr"), "minus": FT.arm_stats(halfv, "Vm", "Dfr")}
    short = Ub[(Ub.Dfr >= 0.5) & (Ub.Dfr < 2.0)]
    sens["byCadence_0.5-2_U"] = {k: FT.arm_stats(short[short.regime == k], "V", "Dfr") for k in sorted(short.regime.unique())}
    sens["byStartTemperature_0.5-2_U"] = {k: FT.arm_stats(short[short.tband == k], "V", "Dfr") for k in ("<40C", "40-60C", ">=60C")}
    sens["edgeFlags_0.1km_class_near_0.5_and_1km"] = {"near0.5": int(((F.resCls == "0.1") & (F.Dfr >= 0.45) & (F.Dfr <= 0.55)).sum()), "near1": int(((F.resCls == "0.1") & (F.Dfr >= 0.95) & (F.Dfr <= 1.05)).sum())}
    side = {}
    for th in (0.5, 1.0, 2.0):
        s = F[(F.Dfr >= th) != (F.km >= th)]
        side[str(th)] = {"n": int(len(s)), "toAbove": int(((s.Dfr >= th) & (s.km < th)).sum()), "toBelow": int(((s.Dfr < th) & (s.km >= th)).sum())}
    wid = {b: (None if rows_out[b]["bracketHigh"]["est"] is None or rows_out[b]["UplusZ0"]["est"] is None else round(rows_out[b]["bracketHigh"]["est"] - rows_out[b]["UplusZ0"]["est"], 4)) for b in rows_out}
    pz = pr["U+Z0 minus U (D_fr >= 0.5)"]
    mov = {b: (None if rows_out[b]["U"]["est"] is None or rows_out[b]["UplusZ0"]["est"] is None else round(rows_out[b]["UplusZ0"]["est"] - rows_out[b]["U"]["est"], 4)) for b in rows_out}
    pooled_ok = bool(abs(pz["est"]) < 0.1 and abs(pz["ci95"][0]) < 0.1 and abs(pz["ci95"][1]) < 0.1)
    verdict = {"bracketWidthHighMinusUZ0": wid, "bandRangeOnlyOver2": [b for b, w in wid.items() if w is not None and b in ("0.5-1", "1-2") and abs(w) > 2.0],
               "uz0MinusU": pz, "uz0MinusUByRow": mov,
               "noMovementAtMargin": bool(all(abs(v) < 0.1 for v in mov.values() if v is not None)), "pooledWithinMargin": pooled_ok,
               "note": "noMovementAtMargin is the pre-registered rule over every row (false: the short bands move); pooledWithinMargin tests the pooled 0.5 km-and-up row only (point and paired interval inside +-0.1 L/100 km); the sentence that the exclusion does not move the rate is never shown"}
    return {"counterStepL": {"min": step_min, "median": step_med, "p95": step_p95}, "legacyResetThresholdL": reset_thr, "arms": arms, "paired": pr, "R1": R1, "R2": R2, "R3": R3, "rows": rows_out, "belowHalfKm": below, "shares": shares,
            "classesByCadence": by_cad, "classesByMonth": by_month, "qDiagnostics": qdiag, "sensitivities": sens, "sideChange": side, "verdict": verdict,
            "zEvidence": {"Z0": int(mZ0.sum()), "Zunk": int(mZu.sum()), "reclassifiedToQ": int((F.zFromRpm == "Zq").sum())}}


# ---------------------------------------------------------------- driver
def block_from(res):
    keep = {k: res[k] for k in ("counterStepL", "arms", "paired", "R1", "R2", "R3", "rows", "belowHalfKm", "shares", "classesByCadence", "classesByMonth", "qDiagnostics", "sensitivities", "sideChange", "verdict", "zEvidence")}
    return {"_provenance": "GENERATED by tools/fuel_short_trips.py (M931, spec analyses/M931_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "from raw/ = sha256-verified originals (M366): the logged / app-calculated fuel counter and rate, the logged rpm and the logged trip-meter distance (M926 full-resolution distance basis); beside fuelAnalytics and fuelTripEligibility, master columns unchanged",
            "inputs": {"driveMasterMd5": res["masterMd5"], "rawListSha256": res["rawListSha256"]},
            "rule": {"bands": [b[0] for b in BANDS], "classes": {"U": "counter moves, rate positive somewhere (the counter-based set)", "C": "counter moves, rate never positive", "Z0": "flat counter, rate samples all <= 0, rpm logged and never above the engine rule (displayed as no-fuel-logged trips)",
                                                                "Zunk": "flat counter, rate samples all <= 0, no rpm evidence (bracket only)", "Q": "flat counter, rate positive somewhere (bracket) or a flat-counter trip whose rpm shows the engine turning", "X": "counter with fewer than two values, or flat with no usable rate column (counted, never in a rate)"},
                     "flatCounter": "a flat counter means a volume below one counter step, never a proven zero", "seed": FT.SEED, "draws": FT.DRAWS, "clusteringUnit": "calendar day", "minRpmSamples": MIN_RPM_SAMPLES},
            **keep,
            "limits": ["the fuel counter and rate are logged / app-calculated, not an external calibration; the rates are not SoC-corrected: no-fuel-logged trips draw battery energy that later trips repay, so band rates are not SoC-corrected and say nothing about how much fuel a short trip needs",
                       "the 226 drives without a fuel counter column (fuel coverage starts in August) are not included in any figure here",
                       "a flat counter and no positive logged rate is read as the engine not turning only where the logged rpm corroborates it; otherwise the trip enters the bracket",
                       "the unlogged 20-30 s after key-on and 10-15 s before key-off weigh most on short trips",
                       "the bracket rows keep the pre-registered upper bound for the trips with a flat counter and an engine that the rpm shows turning; for those trips (the rate integral is zero) the upper bound is not informative and the rows are payload-only, not displayed; "
                       "the bracket spread is the stated uncertainty from the selection, not an interval; band membership differs between the master and the full-resolution distance, so band rows are descriptive",
                       "the day-clustered intervals cover day sampling only; no cadence contrast is drawn; not cleared for the article"],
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
              computationStatusNote="M931: computed by tools/fuel_short_trips.py from the raw fuel, rpm and distance channels; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(block["inputs"]))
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
    recs, stats = FT.load_records(only)
    st2 = load_extra(recs, only)
    payload = json.load(open(ARR, encoding="utf-8"))
    res = build(recs, dm, payload)
    res.update(milestone="M931", spec="analyses/M931_spec.md Rev 2", stats={**stats, "m931": st2}, extractorSourceHash=_src_hash() + "+" + FT._src_hash(), seed=FT.SEED, draws=FT.DRAWS, pandasVersion=pd.__version__,
               masterMd5=hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               rawListSha256=hashlib.sha256(json.dumps(sorted((r["file"], r.get("rawSha256", "")) for r in recs)).encode()).hexdigest(),
               toolSha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest())
    path = OUT if not only else OUT.replace(".json", "_sample.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, default=float)
    stop = (not only) and not (res["R1"]["exact"] and res["R2"]["exact"])
    print(json.dumps({"ok": not stop, "out": os.path.relpath(path, ROOT), "stats": res["stats"], "R1exact": res["R1"]["exact"], "R2exact": res["R2"]["exact"], "R3": res["R3"], "arms": res["arms"], "paired": res["paired"],
                      "verdict": res["verdict"], "shares": res["shares"], "zEvidence": res["zEvidence"]}, default=float))
    if stop:
        print(json.dumps({"STOP": "reproduction layer failed (R1 and R2 must be exact); return to the Director"})); sys.exit(2)
    if "--splice" in sys.argv and not only:
        splice(res)


if __name__ == "__main__":
    main()
