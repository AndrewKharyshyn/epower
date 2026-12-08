#!/usr/bin/env python3
"""M852 (analyses/M852_spec.md sections 14 and 22): annual distance, gross pack throughput, FCE, drive hours by
pack-temperature band and the relative generic-weight stress index of the All-year model, composed from logged
months (equal weight per calendar month, seasons from tools/allyear_mix.py). Master-only: reads drive_master.csv.

Nothing here is a life prediction: there is no years-of-life output, no parked hours (M686), no Arrhenius calendar
term. Quantities are reconstructed / model-derived. Months without a supported month are bracketed (min / max of the
supported months' per-day vector); above 20 % unsupported calendar months the headline is a range only.
Usage: python tools/allyear_exposure.py --build   (writes analyses/M852_allyear_exposure.json)"""
import hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import allyear_mix as AM

MASTER = os.path.join(ROOT, "drive_master.csv")
OUT = os.path.join(ROOT, "analyses", "M852_allyear_exposure.json")
BANDS = (("lt10", -np.inf, 10.0), ("10to25", 10.0, 25.0), ("25to35", 25.0, 35.0), ("ge35", 35.0, np.inf))
W_PLATING = {"lo": 1.5, "mid": 2.0, "hi": 2.5}
W_HOT = {"lo": 1.5, "mid": 2.0, "hi": 2.5}
SEASON_DAYS = {"cold": 151, "shoulder": 61, "warm": 153}      # non-leap: Nov-Mar, Apr + Oct, May-Sep
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
NB, SEED = AM.NB, AM.SEED
FIELDS = ["km", "km1", "gross1", "fce1", "dur"] + ["b_" + b[0] for b in BANDS]


def load(master=MASTER):
    d = pd.read_csv(master, encoding="utf-8")
    d["ens_outlier_v2"] = d["ens_outlier_v2"].map(lambda v: str(v).strip().lower() in ("true", "1", "1.0"))
    d["distance_km"] = pd.to_numeric(d["distance_km"], errors="coerce")
    d = d[(~d["ens_outlier_v2"]) & d["drive_type"].isin(AM.CLASS_OF) & (d["distance_km"] > 0)].copy()
    d["month"] = pd.to_datetime(d["date"]).dt.month
    return d


def day_tables(d, first, last):
    """per month: DataFrame over ALL calendar days of the month inside [first, last], zeros on days without a drive."""
    out = {}
    cal = pd.date_range(first, last, freq="D")
    for m in range(1, 13):
        days = cal[cal.month == m]
        if len(days) == 0:
            continue
        g = d[d["month"] == m]
        t = pd.DataFrame(0.0, index=days.strftime("%Y-%m-%d"), columns=FIELDS)
        if len(g):
            ok1 = (g["distance_km"] >= 1.0) & np.isfinite(pd.to_numeric(g["gross_throughput_kwh"], errors="coerce")) & np.isfinite(pd.to_numeric(g["fce"], errors="coerce"))
            tp = pd.to_numeric(g["T_pack_mean_avg"], errors="coerce")
            dur = pd.to_numeric(g["duration_s"], errors="coerce").fillna(0.0)
            rows = pd.DataFrame({"date": g["date"], "km": g["distance_km"], "dur": dur})
            rows["km1"] = np.where(ok1, g["distance_km"], 0.0)
            rows["gross1"] = np.where(ok1, pd.to_numeric(g["gross_throughput_kwh"], errors="coerce").fillna(0.0), 0.0)
            rows["fce1"] = np.where(ok1, pd.to_numeric(g["fce"], errors="coerce").fillna(0.0), 0.0)
            for name, lo, hi in BANDS:
                rows["b_" + name] = np.where(np.isfinite(tp) & (tp >= lo) & (tp < hi), dur, 0.0)
            s = rows.groupby("date")[FIELDS].sum()
            t.loc[s.index.intersection(t.index), FIELDS] = s.loc[s.index.intersection(t.index)].values
        out[m] = t
    return out


def per_day_vector(sums, n):
    """sums: (..., len(FIELDS)) column sums over the month's days; n days. Returns dict of per-calendar-day quantities."""
    ix = {f: i for i, f in enumerate(FIELDS)}
    km = sums[..., ix["km"]]
    km1 = np.where(sums[..., ix["km1"]] > 0, sums[..., ix["km1"]], np.nan)
    rate = sums[..., ix["gross1"]] / km1                       # kWh per km (Y2 / 100)
    fcek = sums[..., ix["fce1"]] / km1                         # FCE per km (Y3)
    kmday = km / n
    v = {"km": kmday, "kWh": kmday * rate, "fce": kmday * fcek, "driveH": sums[..., ix["dur"]] / 3600.0 / n}
    for name, _, _ in BANDS:
        v["h_" + name] = sums[..., ix["b_" + name]] / 3600.0 / n
    return v


QS = ["km", "kWh", "fce", "driveH"] + ["h_" + b[0] for b in BANDS]


def stress(h, w_plat, w_hot):
    tot = h["h_lt10"] + h["h_10to25"] + h["h_25to35"] + h["h_ge35"]
    return (h["h_lt10"] * w_plat + h["h_10to25"] + h["h_25to35"] + h["h_ge35"] * w_hot) / tot


def annual_from_months(vec_by_month, support, seasons):
    """vec_by_month: {month: dict q -> value (scalar or (nb,) array)}. Returns annual dict + gap accounting."""
    by = {s: [m for m in vec_by_month if support[m]["supported"] and seasons[m] == s] for s in AM.SEASONS}
    sdays = {s: sum(DAYS_IN_MONTH[m - 1] for m in range(1, 13) if seasons[m] == s) for s in AM.SEASONS}      # from the data-assigned seasons (non-leap)
    ann, tot_days = {q: 0.0 for q in QS}, 0
    for s in AM.SEASONS:
        if by[s]:
            for q in QS:
                ann[q] = ann[q] + sdays[s] * np.mean([vec_by_month[m][q] for m in by[s]], axis=0)
            tot_days += sdays[s]
    if tot_days == 0:
        return None, by
    scale = 365.0 / tot_days                                     # unobserved seasons: scaled up (point), bracketed separately
    return {q: ann[q] * scale for q in QS}, by


def bracket(vec_by_month, support):
    sup = [m for m in vec_by_month if support[m]["supported"]]
    if not sup:
        return None
    lo, hi = {}, {}
    for q in QS:
        arr = np.array([vec_by_month[m][q] for m in sup])
        base = sum(DAYS_IN_MONTH[m - 1] * vec_by_month[m][q] for m in sup)
        miss = 365 - sum(DAYS_IN_MONTH[m - 1] for m in sup)
        lo[q], hi[q] = base + miss * arr.min(), base + miss * arr.max()
    return lo, hi


def summarise(a, with_stress=True):
    r = {q: a[q] for q in QS}
    if with_stress:
        r["stress"] = {k: stress({k2: a[k2] for k2 in a}, W_PLATING[k], W_HOT[k]) for k in ("lo", "mid", "hi")}
    return r


def ci(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def build(d, first, last, a1_means=None, cloud_km=None, thresholds=None):
    means = a1_means if a1_means is not None else AM.kyiv_monthly_means()
    seasons = AM.month_seasons(means, *(thresholds or (AM.COLD_MAX, AM.WARM_MIN)))
    sc = pd.DataFrame({"date": d["date"], "drive_type": d["drive_type"], "distance_km": d["distance_km"], "ens_outlier_v2": False})
    support = AM.support_table(AM.eligible(sc))
    tabs = day_tables(d, first, last)
    sums = {m: t.values.sum(0) for m, t in tabs.items()}
    n = {m: len(t) for m, t in tabs.items()}
    point = {m: per_day_vector(sums[m], n[m]) for m in tabs}
    ann, by = annual_from_months(point, support, seasons)
    if ann is None:
        return {"annual": None}
    unobs = 1.0 - sum(1 for m in support if support[m]["supported"]) / 12.0
    rng = np.random.default_rng(SEED)
    draws = {}
    for m in tabs:
        if not support[m]["supported"]:
            continue
        M = tabs[m].values
        idx = rng.integers(0, n[m], size=(NB, n[m]))
        draws[m] = per_day_vector(M[idx].sum(1), n[m])
    ann_d, _ = annual_from_months(draws, support, seasons)
    lo, hi = bracket(point, support)
    res = {"annual": {}, "gap": {"monthsSupported": sum(1 for m in support if support[m]["supported"]), "monthsOfTwelve": 12,
                                  "unobservedCalendarShare": round(unobs, 4), "headlineRangeOnly": bool(unobs > AM.GAP_BOUND)}}
    for q in QS:
        res["annual"][q] = {"point": float(ann[q]), "ci95": ci(ann_d[q]), "bracket": [float(lo[q]), float(hi[q])],
                            "pointInsideBracket": bool(lo[q] - 1e-9 <= ann[q] <= hi[q] + 1e-9)}
    sd = {k: stress({q: ann_d[q] for q in QS}, W_PLATING[k], W_HOT[k]) for k in ("lo", "mid", "hi")}
    sp = {k: float(stress(ann, W_PLATING[k], W_HOT[k])) for k in ("lo", "mid", "hi")}
    res["stressIndex"] = {k: {"point": sp[k], "ci95": ci(sd[k])} for k in sp}
    if cloud_km is not None:
        # sensitivity S2: km per calendar day including speed-supported cloud movement outside the logs (energy and FCE of that movement are unknown)
        v2 = {}
        for m in point:
            v = dict(point[m]); v["km"] = v["km"] + cloud_km.get(m, 0.0) / n[m]; v2[m] = v
        a2, _ = annual_from_months(v2, support, seasons)
        res["sensitivityS2_kmInclCloudOutside"] = {"annualKm": float(a2["km"]), "note": "adds registered cloud movement outside the OBD logs (M776 snapshot); energy, FCE and hours of that movement are not estimated"}
    res["stressIndex"]["note"] = "generic-weight stress index (not fitted to this pack); 1.00 = all drive time at weight 1; no years, no parked hours, no Arrhenius term"
    res["monthly"] = {str(m): {q: float(point[m][q]) for q in QS} for m in point if support[m]["supported"]}
    res["rates"] = {"gross_kWh_per_100km": {q: None for q in ()}}
    return res


def cloud_outside_km(path=AM.CLOUD_MONTHLY):
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != AM.CLOUD_MONTHLY_SHA256:
        raise SystemExit("STOP: cloud monthly snapshot sha256 mismatch")
    return AM.cloud_outside_by_month(path)


def main(argv):
    d = load()
    first, last = d["date"].min(), d["date"].max()
    if "--build" in argv:
        res = build(d, first, last, cloud_km=cloud_outside_km())
        res["provenance"] = {"window": [first, last], "masterMd5": hashlib.md5(open(MASTER, "rb").read()).hexdigest(),
                             "specSha256": hashlib.sha256(open(AM.SPEC, "rb").read()).hexdigest(), "method": "equal weight per calendar month; calendar-day bootstrap seed 42, 4000 draws",
                             "years": sorted(set(pd.to_datetime(d["date"]).dt.year.astype(int)))}
        res.pop("rates", None)
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)
        print("wrote", OUT)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
