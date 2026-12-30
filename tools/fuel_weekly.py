#!/usr/bin/env python3
"""M986 weekly and monthly fuel consumption beside ambient temperature and thermal class (spec analyses/M986_spec.md Rev 2).
Writes the payload key `fuelWeekly` (additive splice; every other leaf unchanged). Reads summary_arrays.json (`fuelAnalytics.trips` and
`fuelAnalytics.fuel11.trend.windows7`, so the trips and the counter are those of M337), seasonal_drive_master.csv (driver-recorded ambient)
and drive_master.csv (MD5 only). Run AFTER tools/fuel_analytics.py. Descriptive: no slope, fit or between-class test.
Usage: python tools/fuel_weekly.py [--no-write]   (--no-write: only analyses/M986_preview.json)"""
import copy, datetime, hashlib, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
from fuel_analytics import ratio_ci, support, read_trip, key_digits, NB, SEED, MIN_DAYS_LOWCLUSTER

ARR = os.path.join(ROOT, "summary_arrays.json")
BANDS = [("<5", 0.0, 5.0), ("5-20", 5.0, 20.0), (">=20", 20.0, np.inf)]
E2_MIN_TRIPS, E2_MIN_DAYS, E2_MAX_DROPPED = 3, 2, 0.05
SOLID_MIN_DAYS, SOLID_MIN_KM = 5, 100.0
CLASSES = ("warm", "shoulder", "cold")
FEW_LONG_TRIPS = 10   # post-audit display marker (Director ruling), not part of the pre-registered E2 rules


def drive_key(name):
    return re.sub(r"\D", "", name)[:14]


def band_of(km):
    return next(n for n, lo, hi in BANDS if lo <= km < hi)


def composition(g):
    """companions of a set of trips: km-weighted ambient, km share by thermal class, shading class, largest single-day km share."""
    km = float(g.km.sum())
    a = g[g.amb.notna()]
    share = {c: round(float(g[g.cohort == c].km.sum()) / km, 3) for c in CLASSES}
    top = max(share, key=share.get)
    day_share = float(g.groupby("day").km.sum().max()) / km
    return {"ambientKmWeightedC": round(float(np.average(a.amb, weights=a.km)), 2) if len(a) else None,
            "ambientMissingKm": round(km - float(a.km.sum()), 1),
            "classKmShare": share, "shadeClass": top if share[top] >= 0.5 else "mixed",
            "maxSingleDayKmShare": round(day_share, 3), "singleDayDominated": bool(day_share > 0.5)}


def standardised(g, weights):
    """E2: sum_b w_b * r_b, r_b = 100*litres/km of band b. Returns est, ci95 (day resample) or the reason it is not shown."""
    cells = {n: g[g.band == n] for n, _, _ in BANDS}
    counts = {n: {"nTrips": int(len(c)), "nDays": int(c.day.nunique())} for n, c in cells.items()}
    if any(v["nTrips"] < E2_MIN_TRIPS or v["nDays"] < E2_MIN_DAYS for v in counts.values()):
        return {"est": None, "ci95": None, "bands": counts, "reason": "a trip-length band has under 3 trips or 2 days"}
    w = np.array([weights[n] for n, _, _ in BANDS])
    days = sorted(g.day.unique())
    lit = np.array([[float(c[c.day == d].V_cnt.sum()) for n, c in cells.items()] for d in days])
    km = np.array([[float(c[c.day == d].km.sum()) for n, c in cells.items()] for d in days])
    est = float((100.0 * lit.sum(0) / km.sum(0)) @ w)
    out = {"est": round(est, 5), "ci95": None, "bands": counts}
    nd = len(days)
    if nd >= MIN_DAYS_LOWCLUSTER:
        rng = np.random.default_rng(SEED)
        cnt = np.stack([np.bincount(rng.integers(0, nd, nd), minlength=nd) for _ in range(NB)])
        L, K = cnt @ lit, cnt @ km
        ok = (K > 0).all(axis=1)
        out["droppedDrawShare"] = round(float(1 - ok.mean()), 4)
        if out["droppedDrawShare"] <= E2_MAX_DROPPED:
            r = (100.0 * L[ok] / K[ok]) @ w
            out["ci95"] = [round(float(np.percentile(r, 2.5)), 5), round(float(np.percentile(r, 97.5)), 5)]
        else:
            out["reason"] = "too many resamples lack a trip-length band"
    return out


def excluded_drives(dm, raw_dir, first_day, used):
    """Drives from the first fuel-logged day on that are not in the trip set, by reason. `zero` = counter and rate columns present,
    counter flat and rate never above 0: these are the trips the sensitivity counts as 0 L."""
    names = {key_digits(n): n for n in os.listdir(raw_dir) if key_digits(n)}
    out = {"zero": [], "noCounterColumn": [], "outlierOrNoKm": [], "other": []}
    for _, m in dm.iterrows():
        k = key_digits(m["file"])
        day = k[:4] + "-" + k[4:6] + "-" + k[6:8]
        if day < first_day or k in used:
            continue
        rec = {"id": k, "day": day, "km": float(m["distance_km"])}
        T = read_trip(os.path.join(raw_dir, names[k]))
        if not T["colCounter"]:
            out["noCounterColumn"].append(rec)
        elif str(m.get("ens_outlier_v2")) == "True" or not rec["km"] > 0:
            out["outlierOrNoKm"].append(rec)
        elif T["colRate"] and T["counter"].notna().sum() >= 2 and not T["counterUsable"] and not T["rateUsable"]:
            out["zero"].append(rec)
        else:
            out["other"].append(rec)
    return out


def zero_sensitivity(d, excluded):
    """monthly and weekly pooled rate with the flat-counter trips counted as 0 L (E1 stays primary)."""
    z = pd.DataFrame(excluded["zero"], columns=["id", "day", "km"]).assign(V_cnt=0.0)
    a = pd.concat([d[["id", "day", "km", "V_cnt"]], z], ignore_index=True)
    a["date"] = pd.to_datetime(a.day)
    months = {}
    for per, g in a.groupby(a.date.dt.to_period("M")):
        r = ratio_ci(g, "V_cnt", "km", 100.0)
        months[str(per)] = {"l100": r["est"], "ci95": r["ci95"] if support(r["nDays"]) != "points only" else None, "nTrips": r["nTrips"], "nDays": r["nDays"]}
    monday = lambda x: x - pd.to_timedelta(x.dt.weekday, unit="D")
    w = a.groupby(monday(a.date))[["V_cnt", "km"]].sum()
    b = d.groupby(monday(d.date))[["V_cnt", "km"]].sum()
    shift = (100 * w.V_cnt / w.km - 100 * b.V_cnt / b.km).dropna()
    worst = shift.abs().idxmax()
    count = lambda k: {"nTrips": len(excluded[k]), "km": round(sum(t["km"] for t in excluded[k]), 1)}
    return {"rule": "drives from the first fuel-logged day with counter and rate columns present, counter flat and rate never above 0, canonical-clean, km > 0, counted as 0 L",
            "months": months, "maxWeeklyShift": {"weekStart": str(worst.date()), "l100": round(float(shift[worst]), 5)},
            "excluded": {k: count(k) for k in excluded}}


def build(trips, windows7, ambient, excluded=None):
    """trips: list of fuelAnalytics trips; windows7: its weekly windows; ambient: {drive_key: deg C}."""
    d = pd.DataFrame(trips)
    d = d[~d.reset.astype(bool)].copy()
    d["amb"] = [ambient.get(drive_key(i)) for i in d["id"]]
    d["amb"] = d.amb.astype(float)
    d["date"] = pd.to_datetime(d.day)
    d["band"] = d.km.map(band_of)
    first, last = d.date.min(), d.date.max()
    anchor = first - pd.Timedelta(days=first.weekday())
    d["wk"] = (d.date - anchor).dt.days // 7
    src = {w["start"]: w for w in windows7}
    weeks = []
    for i in range(int(d.wk.max()) + 1):
        start = anchor + pd.Timedelta(days=7 * i)
        iso = str(start.date())
        g = d[d.wk == i]
        if not len(g):
            assert iso not in src, f"M986: window {iso} has no trips here"
            weeks.append({"start": iso, "empty": True})
            continue
        s = src[iso]   # E1 is the M337 weekly window, not a recomputation
        assert s["nTrips"] == len(g) and s["nDays"] == g.day.nunique(), f"M986: window {iso} support differs from the trips"
        assert abs(s["km"] - float(g.km.sum())) <= 0.11 and abs(s["litres"] - float(g.V_cnt.sum())) <= 0.05, f"M986: window {iso} totals differ from the trips"
        e = {"start": iso, "empty": False, "nTrips": s["nTrips"], "nDays": s["nDays"], "km": s["km"], "litres": s["litres"], "support": s["support"],
             "l100": s["pooledL100"]["est"], "ci95": s["pooledL100"]["ci95"], "shareKmUnder5km": s["shareKmInTripsUnder5km"],
             "solid": bool(s["nDays"] >= SOLID_MIN_DAYS and s["km"] >= SOLID_MIN_KM),
             "partial": bool(start < first or start + pd.Timedelta(days=6) > last)}
        e.update(composition(g))
        weeks.append(e)
    weights = {n: float(d[d.band == n].km.sum() / d.km.sum()) for n, _, _ in BANDS}
    months = []
    for per, g in d.groupby(d.date.dt.to_period("M")):
        r = ratio_ci(g, "V_cnt", "km", 100.0)
        sup = support(r["nDays"])
        e = {"month": str(per), "nTrips": r["nTrips"], "nDays": r["nDays"], "km": round(float(g.km.sum()), 1), "litres": round(float(g.V_cnt.sum()), 3),
             "support": sup, "l100": r["est"], "ci95": r["ci95"] if sup != "points only" else None,
             "shareKmUnder5km": round(float(g[g.km < 5].km.sum() / g.km.sum()), 3),
             "partial": bool(per.start_time < first or per.end_time.normalize() > last),
             "standardised": standardised(g, weights)}
        e.update(composition(g))
        g2 = g[g.km >= 2]
        e["km2plus"] = ratio_ci(g2, "V_cnt", "km", 100.0) if len(g2) else None
        e["fewLongTrips"] = bool(e["standardised"]["bands"][">=20"]["nTrips"] < FEW_LONG_TRIPS)
        months.append(e)
    assert sum(w.get("nTrips", 0) for w in weeks) == len(d) == sum(m["nTrips"] for m in months), "M986: trips not reconciled"
    extra = {"zeroLitre": zero_sensitivity(d, excluded)} if excluded is not None else {}
    return {**extra, "weeks": weeks, "months": months,
            "reference": {"trips": int(len(d)), "km": round(float(d.km.sum()), 1), "litres": round(float(d.V_cnt.sum()), 3),
                          "firstDay": str(first.date()), "lastDay": str(last.date()), "bandKmWeights": {k: round(v, 5) for k, v in weights.items()},
                          "ambientMissingKm": round(float(d[d.amb.isna()].km.sum()), 1), "ambientTrips": int(d.amb.notna().sum())},
            "rules": {"solidMinDays": SOLID_MIN_DAYS, "solidMinKm": SOLID_MIN_KM, "e2MinTrips": E2_MIN_TRIPS, "e2MinDays": E2_MIN_DAYS,
                      "e2MaxDroppedDraws": E2_MAX_DROPPED, "draws": NB, "seed": SEED, "bandsKm": [n for n, _, _ in BANDS],
                      "shadeClassMinKmShare": 0.5, "fewLongTripsBelow": FEW_LONG_TRIPS, "fewLongTripsStatus": "post-audit display marker"}}


def main():
    A = json.load(open(ARR, encoding="utf-8"))
    fa = A["fuelAnalytics"]
    md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
    assert fa["inputs"]["driveMasterMd5"] == md5, "M986: fuelAnalytics is stale against the master; run tools/fuel_analytics.py first"
    sm = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), usecols=["file", "ambient_time_mean_c"])
    ambient = {drive_key(f): float(a) for f, a in zip(sm.file, sm.ambient_time_mean_c) if pd.notna(a)}
    used = {t["id"] for t in fa["trips"]}
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "distance_km", "ens_outlier_v2"])
    excluded = excluded_drives(dm, os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"), min(t["day"] for t in fa["trips"]), used)
    block = build(fa["trips"], fa["fuel11"]["trend"]["windows7"], ambient, excluded)
    assert block["reference"]["trips"] == fa["reconciliation"]["analysisEligible"], "M986: trip count differs from analysisEligible"
    block = {"_provenance": "GENERATED by tools/fuel_weekly.py (M986, spec analyses/M986_spec.md) from fuelAnalytics and seasonal_drive_master.csv. Do not hand-edit.",
             "schemaVersion": 1, "basis": "logged/app-calculated fuel counter (Car Scanner ELM OBD2), not SoC-corrected; ambient is driver-recorded, km-weighted over fuel-logged trips",
             "inputs": {"driveMasterMd5": md5},
             "method": "weekly E1 = fuelAnalytics weekly windows (ratio of sums, day-clustered percentile bootstrap); monthly the same; monthly trip-length-standardised = fixed whole-set km weights per band",
             **block}
    block = json.loads(json.dumps(block))
    with open(os.path.join(ROOT, "analyses", "M986_preview.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(block, f, indent=1, ensure_ascii=False)
    if "--no-write" in sys.argv:
        print(json.dumps({"fuelWeekly": "preview only"}))
        return
    before = {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in ("fuelWeekly", "_artifactStamps")}
    status = "added" if "fuelWeekly" not in A else ("unchanged" if A["fuelWeekly"] == block else "replaced")
    A["fuelWeekly"] = block
    old = A["_artifactStamps"].get("fuelWeekly")
    if not (isinstance(old, dict) and old.get("upstreamHashes") == block["inputs"] and old.get("corpusHash") == md5):
        st = copy.deepcopy(A["_artifactStamps"]["fuelAnalytics"])
        st.update(corpusHash=md5, generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
                  computationStatusNote="M986: computed by tools/fuel_weekly.py from fuelAnalytics and the driver-recorded ambient; additive, no published value recomputed.",
                  upstreamHashes=dict(block["inputs"]))
        st.pop("carriedForward", None)
        st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
        A["_artifactStamps"]["fuelWeekly"] = st
        status = "stamp-updated" if status == "unchanged" else status
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in ("fuelWeekly", "_artifactStamps")}
    if status != "unchanged":
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            json.dump(A, f, ensure_ascii=False, indent=1)
    print(json.dumps({"fuelWeekly": status}))


if __name__ == "__main__":
    main()
