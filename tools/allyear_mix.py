#!/usr/bin/env python3
"""M852 (analyses/M852_spec.md, frozen 2026-12-08): estimated drive-class distance mix of this vehicle,
equal weight per calendar month, averaged by season, then the all-year mix (the usage-mix part of the
"All-year model"). Master-only: reads the tracked sidecar driving_mix_sidecar.csv (keyed to the master MD5)
and the stored Kyiv series analyses/M852_kyiv_monthly_1991_2025.csv (sha256 verified).

Rules (spec sections 15-20, later sections govern):
  - eligible drive: ens_outlier_v2 clean, drive_type known, distance_km > 0; classes city / mixed / highway
    (mixed_highway merged into highway, tie-break order city > mixed > highway);
  - month support floor: >= 10 drives on >= 5 days, >= 5 effective days (1 / sum(day km share^2)), >= 100 km;
    calendar months are pooled across years;
  - season of a calendar month from the UNROUNDED 1991-2025 monthly mean: cold <= 5 C, shoulder 5 < t < 15,
    warm >= 15; month counts 5 / 2 / 5 of 12;
  - season mix = unweighted mean of the supported months' mixes; all-year = sum_s (months_s / 12) x season mix over
    observed seasons, renormalised; gap share = calendar months without a supported month / 12 (> 20 %: headline is a range only, bracket from the supported months' min / max);
  - rounding once by largest remainder from exact values; all-year computed from exact seasonal values;
  - interval: day-clustered percentile bootstrap (seed 42, 4000 draws), days re-drawn within each month.
The first result on the real corpus is read only after the winter ingestion and the frozen month support table.
Usage: python tools/allyear_mix.py --support   (month support table only, no mixes)
       python tools/allyear_mix.py --build     (writes analyses/M852_allyear_mix.json)"""
import calendar
import datetime
import hashlib, json, math, os, sys
from zoneinfo import ZoneInfo
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cloud_registration as CR  # noqa: E402
import numpy as np, pandas as pd

CLASSES = ("city", "mixed", "highway")
CLASS_OF = {"urban": "city", "mixed": "mixed", "mixed_highway": "highway", "highway": "highway"}
SEASONS = ("cold", "shoulder", "warm")
NB, SEED = 4000, 42
FLOOR_DRIVES, FLOOR_DAYS, FLOOR_EFF_DAYS, FLOOR_KM = 10, 5, 5.0, 100.0
COLD_MAX, WARM_MIN = 5.0, 15.0
GAP_BOUND = 0.20
SIDECAR = os.path.join(ROOT, "driving_mix_sidecar.csv")
KYIV = os.path.join(ROOT, "analyses", "M852_kyiv_monthly_1991_2025.csv")
KYIV_SHA256 = "9a86e9a5cec79b37cd51d2d6a8184c45d01ef2a63d07cb09167eca0e4c561077"
OUT = os.path.join(ROOT, "analyses", "M852_allyear_mix.json")
SPEC = os.path.join(ROOT, "analyses", "M852_spec.md")


def kyiv_monthly_means(path=KYIV, check=True):
    raw = open(path, "rb").read()
    if check and hashlib.sha256(raw).hexdigest() != KYIV_SHA256:
        raise SystemExit("STOP: Kyiv series sha256 mismatch")
    df = pd.read_csv(path, encoding="utf-8", na_values=["MISSING"])
    cols = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
    return [float(df[c].mean()) for c in cols]


def season_of(t, cold=COLD_MAX, warm=WARM_MIN):
    return "cold" if t <= cold else ("warm" if t >= warm else "shoulder")


def month_seasons(means, cold=COLD_MAX, warm=WARM_MIN):
    return {m + 1: season_of(t, cold, warm) for m, t in enumerate(means)}


def eligible(sc):
    d = sc.copy()
    d["ens_outlier_v2"] = d["ens_outlier_v2"].map(lambda v: str(v).strip().lower() in ("true", "1", "1.0"))
    d["distance_km"] = pd.to_numeric(d["distance_km"], errors="coerce")
    d = d[(~d["ens_outlier_v2"]) & d["drive_type"].isin(CLASS_OF) & (d["distance_km"] > 0)].copy()
    d["cls"] = d["drive_type"].map(CLASS_OF)
    d["month"] = pd.to_datetime(d["date"]).dt.month
    return d


def effective_days(day_km):
    s = np.asarray(day_km, float)
    s = s[s > 0]
    if s.size == 0:
        return 0.0
    p = s / s.sum()
    return float(1.0 / np.sum(p * p))


def support_table(d):
    rows = {}
    for m in range(1, 13):
        g = d[d["month"] == m]
        dk = g.groupby("date")["distance_km"].sum().values if len(g) else np.array([])
        r = {"drives": int(len(g)), "days": int(g["date"].nunique()), "km": round(float(g["distance_km"].sum()), 1),
             "effectiveDays": round(effective_days(dk), 2),
             "years": sorted(set(pd.to_datetime(g["date"]).dt.year.astype(int).tolist())) if len(g) else []}
        r["supported"] = bool(r["drives"] >= FLOOR_DRIVES and r["days"] >= FLOOR_DAYS and r["effectiveDays"] >= FLOOR_EFF_DAYS and r["km"] >= FLOOR_KM)
        rows[m] = r
    return rows


def largest_remainder(shares_pct):
    """shares_pct: dict class -> exact percent (sums to ~100). Whole percent summing to 100, ties by CLASSES order."""
    exact = [shares_pct[c] for c in CLASSES]
    fl = [math.floor(x + 1e-12) for x in exact]
    rem = 100 - sum(fl)
    order = sorted(range(len(CLASSES)), key=lambda i: (-(exact[i] - fl[i]), i))
    for i in order[:max(rem, 0)]:
        fl[i] += 1
    return {c: int(v) for c, v in zip(CLASSES, fl)}


def _month_matrix(g):
    pv = g.pivot_table(index="date", columns="cls", values="distance_km", aggfunc="sum", fill_value=0.0)
    return pv.reindex(columns=list(CLASSES), fill_value=0.0).values.astype(float)


def _mix(M):
    tot = M.sum(-1, keepdims=True)
    return 100.0 * M / tot


def compose(month_mix, support, seasons):
    """month_mix: {month: (3,) pct}. Returns seasonal exact mixes, all-year exact mix and gap accounting."""
    season_mix, months_by = {}, {s: [] for s in SEASONS}
    for m, mix in month_mix.items():
        if support[m]["supported"]:
            months_by[seasons[m]].append(m)
    cal = {s: sum(1 for m in range(1, 13) if seasons[m] == s) for s in SEASONS}
    for s in SEASONS:
        if months_by[s]:
            season_mix[s] = np.mean([month_mix[m] for m in months_by[s]], axis=0)
    observed = [s for s in SEASONS if s in season_mix]
    if not observed:
        return {"seasonMix": {}, "allYear": None, "monthsBySeason": months_by, "calendarMonths": cal, "unobservedCalendarShare": 1.0}
    w = np.array([cal[s] for s in observed], float)
    allyear = np.sum([wi * season_mix[s] for wi, s in zip(w, observed)], axis=0) / w.sum()
    n_sup = sum(len(v) for v in months_by.values())
    unobs = 1.0 - n_sup / 12.0          # gap rule counts calendar MONTHS without a supported month (spec 14C, 20 % bound)
    return {"seasonMix": season_mix, "allYear": allyear, "monthsBySeason": months_by, "calendarMonths": cal, "unobservedCalendarShare": float(unobs)}


def bracket(month_mix):
    """lo / hi of the all-year class share when every month without a supported month takes the min / max of the
    supported months' class shares (bracket between supported neighbours, spec 14C)."""
    if not month_mix:
        return None
    arr = np.array(list(month_mix.values()))
    n = len(arr)
    base = arr.sum(0) / 12.0
    miss = (12 - n) / 12.0
    return base + miss * arr.min(0), base + miss * arr.max(0)


def bootstrap(d, support, seasons, nb=NB, seed=SEED):
    rng = np.random.default_rng(seed)
    mats = {m: _month_matrix(d[d["month"] == m]) for m in range(1, 13) if support[m]["supported"]}
    sup = {m: support[m] for m in mats}
    draws_month = {m: np.empty((nb, 3)) for m in mats}
    for m, M in mats.items():
        n = M.shape[0]
        idx = rng.integers(0, n, size=(nb, n))
        draws_month[m] = _mix(M[idx].sum(1))
    seas = {s: [] for s in SEASONS}
    for m in mats:
        seas[seasons[m]].append(m)
    cal = {s: sum(1 for m in range(1, 13) if seasons[m] == s) for s in SEASONS}
    sm, ay_num, ay_w = {}, np.zeros((nb, 3)), 0.0
    for s in SEASONS:
        if seas[s]:
            sm[s] = np.mean([draws_month[m] for m in seas[s]], axis=0)
            ay_num += cal[s] * sm[s]
            ay_w += cal[s]
    ay = ay_num / ay_w if ay_w else None
    return draws_month, sm, ay


def ci(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


# M1004 (spec analyses/M852_spec.md section 27): the month km weights come from the currently registered monthly cloud result, not from a frozen first snapshot.
CLOUD_MONTHLY = os.path.join(ROOT, *CR.get("monthlyDir", "analyses/M985_cloud_monthly").split("/"), "M776_cloud_monthly.json")
CLOUD_MONTHLY_SHA256 = CR.get("monthlyPins", {}).get("M776_cloud_monthly.json", "7d8bf667f8056e211640c5b673376e4ba64f1d50fe7d4f0691ffe7e0c764cc3f")
MASTER_CSV = os.path.join(ROOT, "drive_master.csv")
S1_ESCALATE_PP = 5.0


def read_cloud_monthly(path=CLOUD_MONTHLY, check=True):
    raw = open(path, "rb").read()
    if check and hashlib.sha256(raw).hexdigest() != CLOUD_MONTHLY_SHA256:
        raise SystemExit("STOP: cloud monthly result sha256 mismatch")
    j = json.loads(raw.decode("utf-8"))
    if check:
        with open(MASTER_CSV, "rb") as f:
            if j.get("masterMd5") != hashlib.md5(f.read()).hexdigest():
                raise SystemExit("STOP: the registered cloud monthly result was built on another drive list (run tools/cloud_refresh.py)")
    return j


def _days_in_window(year, month, span):
    """Days of one calendar month inside the export span (both ends counted)."""
    n = calendar.monthrange(year, month)[1]
    a, b = datetime.date(year, month, 1), datetime.date(year, month, n)
    lo, hi = (datetime.date.fromisoformat(x[:10]) for x in span)
    return max((min(b, hi) - max(a, lo)).days + 1, 0)


def pooled_months(j):
    """{calendar month: (obd km, cloud km outside the logs, years)}. A month seen in two years is one month: distances are summed over the years and rescaled
    to one month (pooled km / pooled in-window days x days in the month), so that it is not counted twice."""
    rows = {}
    for r in j["months"]:
        k = str(r["month"])
        if len(k) == 7 and k[4] == "-":                               # the "month unknown" bucket carries no calendar month
            rows.setdefault(int(k[5:7]), []).append((int(k[:4]), float(r.get("obdKm", 0.0)), float(r["cloudOutsideKm"])))
    out = {}
    for m, rs in rows.items():
        obd, outside = sum(x[1] for x in rs), sum(x[2] for x in rs)
        days = sum(_days_in_window(y, m, j["exportSpanKyiv"]) for y, _, _ in rs)          # section 28.4: every month, partial ones included
        if days <= 0:
            if obd or outside:
                raise SystemExit("STOP: a month with distance has no day inside the export span")
        else:
            scale = calendar.monthrange(rs[0][0], m)[1] / days
            obd, outside = obd * scale, outside * scale
        out[m] = (obd, outside, [x[0] for x in rs])
    return out


def cloud_outside_by_month(path=CLOUD_MONTHLY, check=None):
    return {m: v[1] for m, v in pooled_months(read_cloud_monthly(path, path == CLOUD_MONTHLY if check is None else check)).items()}


def cloud_outside_in_window(path=CLOUD_MONTHLY, check=True):
    """Unscaled cloud-outside km per calendar month (all years summed): for per-day quantities divided by the in-window days."""
    out = {}
    for r in read_cloud_monthly(path, check)["months"]:
        k = str(r["month"])
        if len(k) == 7 and k[4] == "-":
            out[int(k[5:7])] = out.get(int(k[5:7]), 0.0) + float(r["cloudOutsideKm"])
    return out


# section 28 (2027-01-02): one common window for every reader of drives.
def export_span(path=CLOUD_MONTHLY, check=True):
    return read_cloud_monthly(path, check)["exportSpanKyiv"]


def drive_start(file_name):
    """Kyiv wall-clock start from the file name (YYYYMMDD_HHMMSS or YYYY-MM-DD_HH-MM-SS)."""
    digits = "".join(ch for ch in os.path.basename(str(file_name)) if ch.isdigit())[:14]
    return datetime.datetime.strptime(digits, "%Y%m%d%H%M%S").replace(tzinfo=ZoneInfo("Europe/Kyiv"))


def split_window(d, span):
    """(drives starting inside the export span, drives starting after it). A drive crossing the end is inside."""
    lo, hi = (datetime.datetime.fromisoformat(x) for x in span)
    t = d["file"].map(drive_start)
    return d[(t >= lo) & (t <= hi)].copy(), d[t > hi].copy()


def in_window(d, span=None):
    return split_window(d, span or export_span())[0]


def crossing_files(m, end):
    """Files whose time span contains the window end (start at or before it, end after it)."""
    return {f for f, secs in zip(m["file"], m["duration_s"]) if drive_start(f) <= end < drive_start(f) + datetime.timedelta(seconds=float(secs or 0.0))}


def tail_block(tail_sc):
    t = eligible(tail_sc)
    return {"drives": int(len(t)), "days": int(t["date"].nunique()), "km": round(float(t["distance_km"].sum()), 1),
            "kmByClass": {c: round(float(t.loc[t["cls"] == c, "distance_km"].sum()), 1) for c in CLASSES},
            "lastDate": None if not len(t) else str(t["date"].max()),
            "holdsASupportedMonth": bool(any(v["supported"] for v in support_table(t).values())) if len(t) else False}


def real_km_by_month(path=CLOUD_MONTHLY, check=True):
    """real monthly km = logged OBD km + speed-supported cloud movement outside the logs (registered monthly result)."""
    return {m: v[0] + v[1] for m, v in pooled_months(read_cloud_monthly(path, check)).items()}


def km_weight_source(class_cutoff, path=CLOUD_MONTHLY):
    j = read_cloud_monthly(path)
    return {"classShareCutoff": str(class_cutoff)[:10], "kmWeightCutoff": j["exportSpanKyiv"][1][:10], "kmSource": os.path.relpath(path, ROOT).replace(os.sep, "/"),
            "kmSourceSha256": CLOUD_MONTHLY_SHA256, "monthsInTwoYears": sorted(m for m, v in pooled_months(j).items() if len(v[2]) > 1)}


def s1_real_km_mix(month_mix, real_km):
    """sensitivity S1: all-year mix with each supported month weighted by its real monthly km."""
    ms = [m for m in month_mix if m in real_km and real_km[m] > 0]
    if not ms:
        return None
    w = np.array([real_km[m] for m in ms], float)
    return np.sum([wi * month_mix[m] for wi, m in zip(w, ms)], axis=0) / w.sum()


def s1_decomposition(month_mix, support, seasons, real_km, unlogged_km):
    """Scripted decomposition of the headline vs real-km weighting gap (Director ruling, 2026-12-08):
    headline = equal month weight, calendar 5/2/5 season weights; S1a = km weights WITHIN season, same calendar season weights;
    S1b = km weights pooled over all supported months (no season calendar); plus the bound that the unlogged-km mix assumption
    (all city / all highway) puts on S1b."""
    ms = [m for m in month_mix if m in real_km and real_km[m] > 0]
    if not ms:
        return None
    cal = {s: sum(1 for m in range(1, 13) if seasons[m] == s) for s in SEASONS}
    by = {s: [m for m in ms if seasons[m] == s] for s in SEASONS}
    obs = [s for s in SEASONS if by[s]]
    seas = {s: np.sum([real_km[m] * month_mix[m] for m in by[s]], axis=0) / sum(real_km[m] for m in by[s]) for s in obs}
    w = np.array([cal[s] for s in obs], float)
    s1a = np.sum([wi * seas[s] for wi, s in zip(w, obs)], axis=0) / w.sum()
    tot = sum(real_km[m] for m in ms)
    s1b = np.sum([real_km[m] * month_mix[m] for m in ms], axis=0) / tot
    bound = {}
    for name, ext in (("allCity", np.array([100.0, 0.0, 0.0])), ("allHighway", np.array([0.0, 0.0, 100.0]))):
        adj = 0.0
        for m in ms:
            u = min(max(unlogged_km.get(m, 0.0) / real_km[m], 0.0), 1.0)
            adj = adj + real_km[m] * ((1 - u) * month_mix[m] + u * ext)
        bound[name] = dict(zip(CLASSES, np.round(adj / tot, 3).tolist()))
    unlogged_share = {str(m): round(unlogged_km.get(m, 0.0) / real_km[m], 4) for m in ms}
    return {"headlineEqualMonthCalendarWeights": None, "S1a_kmWithinSeasonCalendarBetween": dict(zip(CLASSES, np.round(s1a, 3).tolist())),
            "S1b_kmPooledAllSupportedMonths": dict(zip(CLASSES, np.round(s1b, 3).tolist())),
            "unloggedKmBoundOnS1b": bound, "unloggedShareOfRealKmByMonth": unlogged_share,
            "reading": "method disagreement: calendar-month composition versus distribution of logged km; not a measure of accuracy"}


def per_year_mix(sc, seasons):
    """Sensitivity (section 28.5): a month seen in two years takes the day-weighted mean of the per-year class shares."""
    d = eligible(sc)
    d["year"] = pd.to_datetime(d["date"]).dt.year
    if not any(d[d["month"] == m]["year"].nunique() > 1 for m in range(1, 13)):
        return None
    sup, span, mm = support_table(d), export_span(), {}
    for m in range(1, 13):
        if sup[m]["supported"]:
            g = d[d["month"] == m]
            years = sorted(g["year"].unique())
            w = np.array([_days_in_window(int(y), m, span) for y in years], float)
            mixes = np.array([_mix(_month_matrix(g[g["year"] == y]).sum(0)) for y in years])
            mm[m] = (w[:, None] * mixes).sum(0) / w.sum()
    a = compose(mm, sup, seasons)["allYear"]
    return None if a is None else dict(zip(CLASSES, np.round(a, 3).tolist()))


def build(sc, a1_means=None, real_km=None, unlogged_km=None, thresholds=None):
    d = eligible(sc)
    means = a1_means if a1_means is not None else kyiv_monthly_means()
    seasons = month_seasons(means, *(thresholds or (COLD_MAX, WARM_MIN)))
    sup = support_table(d)
    mats = {m: _month_matrix(d[d["month"] == m]) for m in range(1, 13) if sup[m]["supported"]}
    month_mix = {m: _mix(M.sum(0)) for m, M in mats.items()}
    comp = compose(month_mix, sup, seasons)
    dm, sm, ay = bootstrap(d, sup, seasons)
    out = {"a1": {"monthlyMeanC": [round(x, 3) for x in means], "seasonOfMonth": {str(m): s for m, s in seasons.items()}, "seriesSha256": KYIV_SHA256},
           "supportTable": {str(m): sup[m] for m in sup},
           "months": {}, "seasons": {}, "allYear": None}
    for m, mix in month_mix.items():
        out["months"][str(m)] = {"mixPct": dict(zip(CLASSES, np.round(mix, 3).tolist())), "season": seasons[m],
                                 "ci95": {c: [round(v, 3) for v in ci(dm[m][:, i])] for i, c in enumerate(CLASSES)}}
    for s, mix in comp["seasonMix"].items():
        out["seasons"][s] = {"exactPct": dict(zip(CLASSES, np.round(mix, 3).tolist())), "roundedPct": largest_remainder(dict(zip(CLASSES, mix))),
                             "months": comp["monthsBySeason"][s], "ci95": {c: [round(v, 3) for v in ci(sm[s][:, i])] for i, c in enumerate(CLASSES)}}
    if comp["allYear"] is not None:
        a = comp["allYear"]
        lo, hi = bracket(month_mix)
        out["allYear"] = {"exactPct": dict(zip(CLASSES, np.round(a, 3).tolist())), "roundedPct": largest_remainder(dict(zip(CLASSES, a))),
                          "ci95": {c: [round(v, 3) for v in ci(ay[:, i])] for i, c in enumerate(CLASSES)},
                          "monthsObserved": int(sum(1 for m in sup if sup[m]["supported"])), "monthsOfTwelve": 12,
                          "unobservedCalendarShare": round(comp["unobservedCalendarShare"], 4),
                          "headlineRangeOnly": bool(comp["unobservedCalendarShare"] > GAP_BOUND),
                          "bracketPct": {"lo": dict(zip(CLASSES, np.round(lo, 3).tolist())), "hi": dict(zip(CLASSES, np.round(hi, 3).tolist()))},
                          "pointInsideBracket": {c: bool(lo[i] - 1e-9 <= a[i] <= hi[i] + 1e-9) for i, c in enumerate(CLASSES)},
                          "bracketReading": "conditional range: unsupported months take the lowest and highest class share of the supported months; per-class ends do not sum to 100; not a bound on the unobserved months"}
    s1 = None
    if real_km is not None and comp["allYear"] is not None:
        mix1 = s1_real_km_mix(month_mix, real_km)
        if mix1 is not None:
            diff = {c: float(mix1[i] - comp["allYear"][i]) for i, c in enumerate(CLASSES)}
            s1 = {"exactPct": dict(zip(CLASSES, np.round(mix1, 3).tolist())), "roundedPct": largest_remainder(dict(zip(CLASSES, mix1))),
                  "differenceToHeadlinePp": {c: round(v, 3) for c, v in diff.items()}, "weights": "logged OBD km + speed-supported cloud movement outside the logs (registered monthly cloud result)",
                  "methodDisagreement": bool(max(abs(v) for v in diff.values()) > S1_ESCALATE_PP)}
    if s1 is not None and unlogged_km is not None:
        dec = s1_decomposition(month_mix, sup, seasons, real_km, unlogged_km)
        dec["headlineEqualMonthCalendarWeights"] = dict(zip(CLASSES, np.round(comp["allYear"], 3).tolist()))
        s1["decomposition"] = dec
    out["sensitivityS1_realKmWeights"] = s1
    out["provenance"] = {"method": "equal weight per calendar month; day-clustered bootstrap seed 42, 4000 draws", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest()}
    return out


def main(argv):
    sc = pd.read_csv(SIDECAR, encoding="utf-8")
    if "--support" in argv:
        d = eligible(sc)
        print(json.dumps({str(m): v for m, v in support_table(d).items()}, indent=1))
        return 0
    if "--build" in argv:
        before = None
        if os.path.exists(OUT):
            with open(OUT, "rb") as f:
                raw = f.read()
            old = json.loads(raw.decode("utf-8"))
            before = old.get("beforeAmendment") or {"sourceSha256": hashlib.sha256(raw).hexdigest(), "seasons": old["seasons"], "allYear": old["allYear"],
                                                    "sensitivityS1_realKmWeights": old["sensitivityS1_realKmWeights"], "kmWeights": old["kmWeights"]}
        span = export_span()
        if "file" not in sc.columns:
            raise SystemExit("STOP: the sidecar carries no file column")
        inside, tail = split_window(sc, span)
        real, unlogged = real_km_by_month(), cloud_outside_by_month()
        res = build(inside, real_km=real, unlogged_km=unlogged)
        res["kmWeights"] = km_weight_source(eligible(inside)["date"].max())
        res["window"] = {"startKyiv": span[0], "endKyiv": span[1], "rule": "common cut-off: drives starting inside the cloud export span"}
        res["tail"] = tail_block(tail)
        m = pd.read_csv(MASTER_CSV, usecols=["file", "duration_s"], encoding="utf-8")
        end = datetime.datetime.fromisoformat(span[1])
        crossing = crossing_files(m, end)
        res["crossingDrives"] = {"n": len(crossing), "km": round(float(inside.loc[inside["file"].isin(crossing), "distance_km"].sum()), 1)}
        variants = {"crossingDriveExcluded": inside[~inside["file"].isin(crossing)], "noCutoff": sc}
        res["cutoffSensitivities"] = {k: {"allYearExactPct": build(v)["allYear"]["exactPct"]} for k, v in variants.items()}
        res["cutoffSensitivities"]["dayWeightedPerYearMix"] = per_year_mix(inside, month_seasons(kyiv_monthly_means()))
        res["beforeAmendment"] = before
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
        print("wrote", OUT)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
