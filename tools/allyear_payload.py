#!/usr/bin/env python3
"""M852: additive payload block `allYearModel` (+ stamp) assembled from the registered result files
analyses/M852_allyear_mix.json, M852_allyear_exposure.json and M852_stage0.json (all written by their scripts; nothing is typed).
Writes only /allYearModel and its stamp in summary_arrays.json (deep-diff guarded). Idempotent.
Rolling model: rerun the three builders, then this splice, after every ingestion (the spec rules are frozen, never retuned).
Usage: python tools/allyear_payload.py [--splice] [--check]   (no flag = print the block)"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import allyear_mix as AM
KEY = "allYearModel"
A_DIR = os.path.join(ROOT, "analyses")
ARR = os.path.join(ROOT, "summary_arrays.json")
LABELS = {
    "title": "All-year model (estimated mix and exposure from logged months)",
    "mixLabel": "Estimated drive-class distance mix of this vehicle (one vehicle, one driver), equal weight per calendar month",
    "gapLabel": "months observed of 12; while more than a fifth of the calendar months are not observed the headline is the conditional range (unsupported months take the lowest and highest observed values); it is not a bound on the unobserved months",
    "s1Reading": "method disagreement: calendar-month composition versus distribution of logged km; not a measure of accuracy",
    "stressLabel": "generic-weight stress index (not fitted to this pack); 1.00 = all drive time at weight 1; no years, no parked hours",
    "energyDisclosure": "Descriptive recomposition of the logged months, not a season or temperature model. Mean speed and short-trip share predict energy per km out of sample but cannot be composed from the calendar; month, ambient, soak and tyre pressure gave no out-of-sample gain (association only). Whether a day has a drive tracks the logger setting.",
    "notArticleFigure": "Not an article figure.",
}
DISCLOSURES = [
    "2026 only: every month is one year of one vehicle and one driver; the all-year figure is not a typical or representative year",
    "intervals describe sampling variability inside the observed months and exclude the gap; the bracket is not a bound on the unobserved months, which inherit the observed routes (the observed cold-season months stand for the unobserved ones)",
    "S1 (real-km weights) is shown beside the composition point: method disagreement, not a measure of accuracy",
    "stage 0 reuses the same days for selection and estimation; inclusion = chosen in k of 5 outer folds; the Y1b and Y4 mean-speed and stationary-share exclusions were made after the first run; the Y1a factor tracks the logger setting (logging, not driving); the era factor is tested last at half the family alpha",
    "gross throughput per km and FCE per km are proportional on this master, so Y2 and Y3 are one piece of evidence, not two; model fits are km-weighted while the skill metric is unweighted",
    "FCE uses CAP_KWH = 2.1 kWh (verified:false); annual km sensitivity S2 adds cloud movement outside the logs and its mix, energy, FCE and hours are not estimated",
    "logged-share-of-odometer basis: days without logging count as days without a drive; the mix interval re-draws drive days and the exposure interval re-draws calendar days",
]


MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _names(months):
    n = [MONTH_NAMES[int(m) - 1] for m in months]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]


def month_texts(mix):
    """M998 audit: every month named in a text is derived from the month support of this build (typed month lists went stale)."""
    support = mix["supportTable"]
    seen = sorted(int(m) for m, v in support.items() if v["supported"])
    cold = list(mix["seasons"]["cold"]["months"])
    unseen_cold = [m for m, s in mix["a1"]["seasonOfMonth"].items() if s == "cold" and int(m) not in cold]
    profile = "Profile of the supported months (%s %s)" % (_names(seen), ", ".join(str(y) for y in sorted({y for m in seen for y in support[str(m)]["years"]})))
    if unseen_cold:
        profile += "; of the cold season, %s %s not observed or below the support floor, so the stress index and the hours below 10 C are shown as ranges, never as headline points" % (_names(sorted(unseen_cold, key=int)), "is" if len(unseen_cold) == 1 else "are")
    return {"profileNote": profile,
            "coldFloorNote": ("Cold-season months with enough data: %s. The cold part reflects these months only and may understate a full cold season." % (_names(sorted(cold)) if cold else "none")) if unseen_cold else "",
            "coldSupportNote": "the cold season is five of twelve months and rests on %s supported month%s (%s)" % (len(cold), "" if len(cold) == 1 else "s", _names(sorted(cold)) if cold else "none")}


def md5(p):
    return hashlib.md5(open(os.path.join(ROOT, p), "rb").read()).hexdigest()


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def pooling_status(mix):
    """F1' (spec 16.6): pooling the seasons needs >= 2 supported months in every season; otherwise not testable."""
    n = {s: len(v["months"]) for s, v in mix["seasons"].items()}
    ok = all(n.get(s, 0) >= 2 for s in AM.SEASONS)
    return {"testable": bool(ok), "supportedMonthsBySeason": n,
            "reading": "season pooling (every between-season class difference within +-10 pp) is testable only with at least two supported months in each season" if not ok else "testable"}


def legacy_comparison(exp):
    """F3 / R4: the earlier assumption-based all-year block printed beside the new values (payload only, escalated when the new central value is outside its band)."""
    A = json.load(open(ARR, encoding="utf-8"))
    sl = A.get("seasonalLife") or {}
    km_new = exp["annual"]["km"]
    fce = sensitivities_block()["variants"]["V4"]["annual"]["fce"]   # M1007: like bases, the legacy block counts turnover on the rated 5 Ah reference
    rate = sl.get("rate") or {}
    out = {"legacyAnnualKm": sl.get("annualKm"), "newAnnualKmPoint": km_new["point"], "newAnnualKmBracket": km_new["bracket"],
           "legacyRateGtcPerYear": rate, "newGtcPerYearFromFce": 2.0 * fce,
           "note": "comparison only; the legacy rate rests on assumed mixes and a different capacity reference; not tuned to agree; shown in the payload and the audit record, not on the dashboard"}
    if rate.get("lo") is not None and rate.get("hi") is not None:
        g = 2.0 * fce
        out["newCentralOutsideLegacyBand"] = bool(g < rate["lo"] or g > rate["hi"])
        out["escalate"] = out["newCentralOutsideLegacyBand"]
    return out


def monthly_ambient(a1, support):
    """per supported month: logged driver-recorded ambient (day-clustered mean and interval) beside the A1 monthly mean, the anomaly, the across-year SD and the fragile flag."""
    import numpy as np, pandas as pd
    s = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), encoding="utf-8", usecols=["date", "ambient_time_mean_c"])
    s["month"] = pd.to_datetime(s["date"]).dt.month
    ky = pd.read_csv(AM.KYIV, encoding="utf-8", na_values=["MISSING"])
    cols = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
    rng = np.random.default_rng(AM.SEED)
    out = {}
    for m in range(1, 13):
        if not support[str(m)]["supported"]:
            continue
        g = s[s["month"] == m].groupby("date")["ambient_time_mean_c"].mean().values
        a1m = a1["monthlyMeanC"][m - 1]
        idx = rng.integers(0, len(g), size=(AM.NB, len(g)))
        bs = g[idx].mean(1)
        mean = float(g.mean())
        bound = AM.COLD_MAX if abs(a1m - AM.COLD_MAX) < abs(a1m - AM.WARM_MIN) else AM.WARM_MIN
        out[str(m)] = {"loggedAmbientC": round(mean, 2), "ci95": [round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)], "nDays": int(len(g)),
                       "a1MeanC": round(a1m, 2), "anomalyC": round(mean - a1m, 2), "a1AcrossYearSdC": round(float(ky[cols[m - 1]].std()), 2),
                       "season": a1["seasonOfMonth"][str(m)], "fragileSeason": bool(abs(a1m - bound) < 1.1)}
    return out


def sensitivities_block():
    """M853: registered sensitivities (tools/allyear_sensitivity.py); stops when the result is not keyed to the live master or the dated M853 spec text."""
    s = json.load(open(os.path.join(A_DIR, "M853_allyear_sensitivities.json"), encoding="utf-8"))
    if s["provenance"]["masterMd5"] != md5("drive_master.csv"):
        raise SystemExit("STOP: the sensitivity result is not keyed to the current master MD5")
    if s["provenance"]["specSha256"] != sha(os.path.join(A_DIR, "M853_spec.md")):
        raise SystemExit("STOP: the sensitivity result was built under a different M853 spec text; rerun tools/allyear_stage.py")
    out = {"variants": {}, "thresholds": s["thresholds"], "anyMoveFlagFired": s["anyMoveFlagFired"], "blindReproductionRequired": s["blindReproductionRequired"],
           "headlineBracketInvariantAcrossSeasonVariants": s["headlineBracketInvariantAcrossSeasonVariants"], "notRun": s["notRun"], "provenance": s["provenance"]}
    for n, v in s["variants"].items():
        ex = v["mix"]["exactPct"]
        out["variants"][n] = {"description": v["description"], "monthsBySeason": v["supportedMonthsBySeason"], "seasonOfMonth": v["seasonOfMonth"],
                              "mixExactPct": ex, "mixRoundedPct": AM.largest_remainder(ex),
                              "annual": {q: v["annual"][q]["point"] for q in v["annual"]}, "stressMid": v["stressIndex"]["mid"],
                              **{k: v[k] for k in ("boundaryAmbiguousMonths", "fceRatioRatedOverLegacy", "ahThroughputCoverage", "note") if k in v}}
        if "movesVersusV0" in v:
            out["variants"][n]["moves"] = v["movesVersusV0"]
    return out


def block():
    mix = json.load(open(os.path.join(A_DIR, "M852_allyear_mix.json"), encoding="utf-8"))
    exp = json.load(open(os.path.join(A_DIR, "M852_allyear_exposure.json"), encoding="utf-8"))
    s0 = json.load(open(os.path.join(A_DIR, "M852_stage0.json"), encoding="utf-8"))
    if exp["provenance"]["masterMd5"] != md5("drive_master.csv"):
        raise SystemExit("STOP: exposure result is not keyed to the current master MD5")
    spec = sha(AM.SPEC)
    for name, r in (("mix", mix), ("stage0", s0), ("exposure", exp)):
        if r["provenance"]["specSha256"] != spec:
            raise SystemExit(f"STOP: the {name} result was built under a different spec text; rerun tools/allyear_stage.py")
    stage0 = {"provenance": s0["provenance"], "notAvailable": s0["notAvailable"], "outcomes": {}}
    for o, v in s0["outcomes"].items():
        stage0["outcomes"][o] = {k: v[k] for k in ("n", "core", "metric", "outerSkillOfNestedProcedure", "outerSkillCI95", "inclusionFrequencyOutOf5", "finalSet",
                                                    "composableInFinalSet", "candidatesNotTestedForOutcome", "nOuterFitFailures")}
        stage0["outcomes"][o]["candidates"] = {n: {k: c[k] for k in ("gain", "p", "holm", "block", "reason", "status", "gainOverSelected", "coverage", "coverageUnit", "nFailedRows") if k in c}
                                               for n, c in v["candidates"].items()}
    texts = month_texts(mix)
    return {"_provenance": "GENERATED by tools/allyear_payload.py from analyses/M852_allyear_mix.json, M852_allyear_exposure.json and M852_stage0.json (spec analyses/M852_spec.md, frozen 2026-12-08). Do not hand-edit.",
            "sensitivities": sensitivities_block(), "labels": {**LABELS, **texts}, "disclosures": DISCLOSURES, "poolingTest": pooling_status(mix), "legacyComparison": legacy_comparison(exp),
            "monthlyAmbient": monthly_ambient(mix["a1"], mix["supportTable"]), "window": mix["window"], "tail": mix["tail"], "crossingDrives": mix["crossingDrives"], "cutoffSensitivities": mix["cutoffSensitivities"], "a1": mix["a1"], "supportTable": mix["supportTable"], "mix": {k: mix[k] for k in ("months", "seasons", "allYear", "sensitivityS1_realKmWeights")}, "kmWeights": mix["kmWeights"],
            "exposure": {**{k: exp[k] for k in ("annual", "gap", "stressIndex", "monthly", "sensitivityS2_kmInclCloudOutside")}, "profileNote": texts["profileNote"], "coldFloorNote": texts["coldFloorNote"], "coldSupportNote": texts["coldSupportNote"]}, "stage0": stage0,
            "assumptions": {"plating weights lo/mid/hi": [1.5, 2.0, 2.5], "hot-tail weights lo/mid/hi": [1.5, 2.0, 2.5], "temperature bands (drive-average pack C)": ["<10", "10-25", "25-35", ">=35"],
                            "season rule": "cold <= 5 C, shoulder 5 < t < 15 C, warm >= 15 C (1991-2025 Kyiv monthly means)", "month floor": "10 drives on 5 days, 5 effective days, 100 km"},
            "provenance": {"masterMd5": exp["provenance"]["masterMd5"], "window": exp["provenance"]["window"], "years": exp["provenance"]["years"], "specSha256": spec,
                           "a1SeriesSha256": AM.KYIV_SHA256, "cloudSnapshotSha256": AM.CLOUD_MONTHLY_SHA256}}


def splice():
    A = json.load(open(ARR, encoding="utf-8"))
    old = copy.deepcopy(A)
    A[KEY] = block()
    st = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
    st.update(corpusHash=md5("drive_master.csv"), generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M852: computed by tools/allyear_mix.py, allyear_exposure.py, allyear_stage0.py from the master; rolling: rerun after every ingestion")
    st["includedInReleaseAt"] = st["generatedAt"]; st["computedAt"] = st["generatedAt"]
    A["_artifactStamps"][KEY] = st
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert set(changed) <= {KEY, "_artifactStamps"}, changed
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed)


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--splice" in a:
        splice()
    elif "--check" in a:
        A = json.load(open(ARR, encoding="utf-8"))
        assert json.dumps(A.get(KEY), sort_keys=True) == json.dumps(block(), sort_keys=True), "payload block differs from the result files"
        print("OK allYearModel matches its result files")
    else:
        print(json.dumps(block(), indent=1)[:2000])
