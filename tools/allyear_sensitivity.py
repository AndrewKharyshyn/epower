#!/usr/bin/env python3
"""M853 (analyses/M853_spec.md): execution of the registered M852 All-year model sensitivities. No new method:
the same estimators of tools/allyear_mix.py and tools/allyear_exposure.py are rerun with the registered alternatives.
  V0 reference (1991-2025 Kyiv means, cold <= 5 / warm >= 15 C, legacy 2.1 kWh FCE);
  V1 withdrawn by the owner (spec Rev 3: the temperature basis stays the 1991-2025 series);
  V2 thresholds 7 / 18 C; V3 season from the logged monthly ambient (unsupported months keep the 1991-2025 mean);
  V4 rated-basis FCE (tools/exposure_frame.py, rated 5 Ah reference).
A variant MOVES a quantity when its point differs from V0 by more than 5 percentage points (mix classes) or more than 10 %
(annual quantities); moves are reported, never swapped for the headline.
Usage: python tools/allyear_sensitivity.py --build   (writes analyses/M853_allyear_sensitivities.json)"""
import hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import allyear_mix as AM
import allyear_exposure as AX
import exposure_frame as EF

SPEC = os.path.join(ROOT, "analyses", "M853_spec.md")
OUT = os.path.join(ROOT, "analyses", "M853_allyear_sensitivities.json")
MOVE_PP, MOVE_REL, MOVE_STRESS = 5.0, 0.10, 0.05
SHIFT_C = 1.1
VARIANTS = (
    ("V0", "reference: 1991-2025 Kyiv means, cold <= 5 C / warm >= 15 C, legacy 2.1 kWh FCE reference"),
    ("V2", "thresholds cold <= 7 C / warm >= 18 C"),
    ("V3", "season from the logged monthly ambient (unsupported months keep the 1991-2025 mean)"),
    ("V4", "rated-basis FCE (5 Ah reference)"),
    ("V5", "A1 shifted by -1.1 C in every month"),
    ("V6", "A1 shifted by +1.1 C in every month"),
    ("V7", "Rainflow-EFC replaces FCE for Y3 (a different EFC quantity)"),
    ("V8", "the earlier user-supplied monthly temperature table (source and period undeclared)"),
)


def _find_key(o, key):
    if isinstance(o, dict):
        if key in o:
            return o[key]
        for v in o.values():
            r = _find_key(v, key)
            if r is not None:
                return r
    return None


def old_user_table():
    return [float(x) for x in _find_key(json.load(open(os.path.join(ROOT, "summary_config.json"), encoding="utf-8")), "monthlyTempC")]


def logged_ambient_means(base_means, support, nb=AM.NB, seed=AM.SEED):
    """V3: day-clustered mean of the driver-recorded ambient for each supported month (unrounded); an unsupported month keeps the base mean.
    A month is boundary-ambiguous when its 95 % day-clustered interval includes 5 or 15 C."""
    s = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), encoding="utf-8", usecols=["date", "ambient_time_mean_c"])
    s["month"] = pd.to_datetime(s["date"]).dt.month
    rng = np.random.default_rng(seed)
    out, amb = list(base_means), []
    for m in range(1, 13):
        if support[m]["supported"]:
            g = s[s["month"] == m].groupby("date")["ambient_time_mean_c"].mean().values
            out[m - 1] = float(g.mean())
            bs = g[rng.integers(0, len(g), size=(nb, len(g)))].mean(1)
            lo, hi = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
            if lo <= AM.COLD_MAX <= hi or lo <= AM.WARM_MIN <= hi:
                amb.append(m)
    return out, amb


def run_variant(name, sc, d, first, last, base_means, support, real_km, unlogged_km):
    thr, means, dd, extra = None, base_means, d, {}
    if name == "V2":
        thr = (7.0, 18.0)
    elif name == "V3":
        means, amb = logged_ambient_means(base_means, support)
        extra["boundaryAmbiguousMonths"] = amb
        extra["note"] = "drive-time driver-recorded ambient, not a 24 h mean; hybrid with the 1991-2025 means for unsupported months"
    elif name == "V4":
        dd = EF.exposure_frame(d, basis=EF.RATED)
        both = np.isfinite(dd["fce"]) & np.isfinite(d["fce"]) & (d["fce"] > 0)
        extra["fceRatioRatedOverLegacy"] = float(dd.loc[both, "fce"].sum() / d.loc[both, "fce"].sum())
        extra["ahThroughputCoverage"] = {"drivesWithRatedValue": int(np.isfinite(dd["fce"]).sum()), "eligibleDrives": int(len(d))}
    elif name == "V5":
        means = [x - SHIFT_C for x in base_means]
    elif name == "V6":
        means = [x + SHIFT_C for x in base_means]
    elif name == "V7":
        dd = d.copy()
        dd["fce"] = pd.to_numeric(d["rf_efc"], errors="coerce")
        extra["note"] = "Rainflow-EFC from the master column rf_efc; a different EFC quantity, shown separately from FCE"
    elif name == "V8":
        means = old_user_table()
    mix = AM.build(sc, a1_means=means, real_km=real_km, unlogged_km=unlogged_km, thresholds=thr)
    exp = AX.build(dd, first, last, a1_means=means, cloud_km=unlogged_km, thresholds=thr)
    ay = mix["allYear"]
    an = exp["annual"]
    return {"seasonOfMonth": mix["a1"]["seasonOfMonth"], "monthMeansC": [round(x, 2) for x in means],
            "supportedMonthsBySeason": {s: v["months"] for s, v in mix["seasons"].items()},
            "mix": {"exactPct": ay["exactPct"], "bracketPct": ay["bracketPct"], "ci95": ay["ci95"], "gapShare": ay["unobservedCalendarShare"]},
            "annual": {q: {"point": an[q]["point"], "bracket": an[q]["bracket"]} for q in ("km", "kWh", "fce", "driveH")},
            "stressIndex": {k: exp["stressIndex"][k]["point"] for k in ("lo", "mid", "hi")}, **extra}


def moves(v0, v):
    out = {"mixClassesMoved": [], "annualMoved": []}
    for c in AM.CLASSES:
        if abs(v["mix"]["exactPct"][c] - v0["mix"]["exactPct"][c]) > MOVE_PP:
            out["mixClassesMoved"].append({"class": c, "differencePp": round(v["mix"]["exactPct"][c] - v0["mix"]["exactPct"][c], 3)})
    for q in v0["annual"]:
        r = v["annual"][q]["point"] / v0["annual"][q]["point"] - 1.0
        if abs(r) > MOVE_REL:
            out["annualMoved"].append({"quantity": q, "relativeDifference": round(r, 4)})
    d_s = v["stressIndex"]["mid"] - v0["stressIndex"]["mid"]
    out["stressMoved"] = bool(abs(d_s) > MOVE_STRESS)
    out["stressMidDifference"] = round(d_s, 4)
    out["methodDisagreement"] = bool(out["mixClassesMoved"])
    out["anyMove"] = bool(out["mixClassesMoved"] or out["annualMoved"] or out["stressMoved"])
    out["escalate"] = out["anyMove"]
    out["seasonAssignmentDiffersFromV0"] = None
    return out


def main(argv):
    if "--build" not in argv:
        print(__doc__)
        return 2
    sc = AM.in_window(pd.read_csv(AM.SIDECAR, encoding="utf-8"))
    support = AM.support_table(AM.eligible(sc))
    d = AM.in_window(AX.load())
    first, last = (x[:10] for x in AM.export_span())
    base = AM.kyiv_monthly_means()
    real_km, unlogged = AM.real_km_by_month(), AM.cloud_outside_by_month()
    res = {"variants": {}, "reading": "registered sensitivities of the All-year model; a move is reported with its size, never swapped for the headline"}
    for name, desc in VARIANTS:
        r = run_variant(name, sc, d, first, last, base, support, real_km, unlogged)
        r["description"] = desc
        res["variants"][name] = r
    v0 = res["variants"]["V0"]
    for name, _ in VARIANTS[1:]:
        v = res["variants"][name]
        v["movesVersusV0"] = moves(v0, v)
        v["movesVersusV0"]["seasonAssignmentDiffersFromV0"] = v["seasonOfMonth"] != v0["seasonOfMonth"]
    res["thresholds"] = {"mixPp": MOVE_PP, "annualRelative": MOVE_REL, "stressMidAbsolute": MOVE_STRESS}
    res["anyMoveFlagFired"] = any(res["variants"][n]["movesVersusV0"]["anyMove"] for n, _ in VARIANTS[1:])
    res["blindReproductionRequired"] = res["anyMoveFlagFired"]
    res["headlineBracketInvariantAcrossSeasonVariants"] = all(
        res["variants"][n]["mix"]["bracketPct"] == res["variants"]["V0"]["mix"]["bracketPct"] for n in ("V2", "V3", "V5", "V6", "V8"))
    res["notRun"] = ["bootstrap inclusion frequency of the stage-0 selection (needs hundreds of nested reruns)", "1 Hz sample occupancy for the drive hours by pack-temperature band (a new extractor)"]
    res["provenance"] = {"masterMd5": hashlib.md5(open(AX.MASTER, "rb").read()).hexdigest(), "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(),
                         "parentSpecSha256": hashlib.sha256(open(AM.SPEC, "rb").read()).hexdigest(),
                         "ahThroughputSha256": hashlib.sha256(open(EF.SIDECAR, "rb").read()).hexdigest()}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
