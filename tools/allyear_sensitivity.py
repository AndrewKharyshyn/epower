#!/usr/bin/env python3
"""M853 (analyses/M853_spec.md): execution of the registered M852 All-year model sensitivities. No new method:
the same estimators of tools/allyear_mix.py and tools/allyear_exposure.py are rerun with the registered alternatives.
  V0 reference (1991-2025 Kyiv means, cold <= 5 / warm >= 15 C, legacy 2.1 kWh FCE);
  V1 official 1991-2020 normal (analyses/M853_kyiv_normal_1991_2020.json);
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

NORMAL = os.path.join(ROOT, "analyses", "M853_kyiv_normal_1991_2020.json")
SPEC = os.path.join(ROOT, "analyses", "M853_spec.md")
OUT = os.path.join(ROOT, "analyses", "M853_allyear_sensitivities.json")
MOVE_PP, MOVE_REL = 5.0, 0.10
VARIANTS = (
    ("V0", "reference: 1991-2025 Kyiv means, cold <= 5 C / warm >= 15 C, legacy 2.1 kWh FCE reference"),
    ("V1", "season from the official 1991-2020 normal"),
    ("V2", "thresholds cold <= 7 C / warm >= 18 C"),
    ("V3", "season from the logged monthly ambient (unsupported months keep the 1991-2025 mean)"),
    ("V4", "rated-basis FCE (5 Ah reference)"),
)


def logged_ambient_means(base_means, support):
    s = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), encoding="utf-8", usecols=["date", "ambient_time_mean_c"])
    s["month"] = pd.to_datetime(s["date"]).dt.month
    out = list(base_means)
    for m in range(1, 13):
        if support[m]["supported"]:
            out[m - 1] = float(s[s["month"] == m].groupby("date")["ambient_time_mean_c"].mean().mean())
    return out


def run_variant(name, sc, d, first, last, base_means, support, real_km, unlogged_km):
    thr, means, dd = None, base_means, d
    if name == "V1":
        means = json.load(open(NORMAL, encoding="utf-8"))["monthlyNormalC"]
    elif name == "V2":
        thr = (7.0, 18.0)
    elif name == "V3":
        means = logged_ambient_means(base_means, support)
    elif name == "V4":
        dd = EF.exposure_frame(d, basis=EF.RATED)
    mix = AM.build(sc, a1_means=means, real_km=real_km, unlogged_km=unlogged_km, thresholds=thr)
    exp = AX.build(dd, first, last, a1_means=means, cloud_km=unlogged_km, thresholds=thr)
    ay = mix["allYear"]
    an = exp["annual"]
    return {"seasonOfMonth": mix["a1"]["seasonOfMonth"], "monthMeansC": [round(x, 2) for x in means],
            "supportedMonthsBySeason": {s: v["months"] for s, v in mix["seasons"].items()},
            "mix": {"exactPct": ay["exactPct"], "bracketPct": ay["bracketPct"], "ci95": ay["ci95"], "gapShare": ay["unobservedCalendarShare"]},
            "annual": {q: {"point": an[q]["point"], "bracket": an[q]["bracket"]} for q in ("km", "kWh", "fce", "driveH")},
            "stressIndex": {k: exp["stressIndex"][k]["point"] for k in ("lo", "mid", "hi")}}


def moves(v0, v):
    out = {"mixClassesMoved": [], "annualMoved": []}
    for c in AM.CLASSES:
        if abs(v["mix"]["exactPct"][c] - v0["mix"]["exactPct"][c]) > MOVE_PP:
            out["mixClassesMoved"].append({"class": c, "differencePp": round(v["mix"]["exactPct"][c] - v0["mix"]["exactPct"][c], 3)})
    for q in v0["annual"]:
        r = v["annual"][q]["point"] / v0["annual"][q]["point"] - 1.0
        if abs(r) > MOVE_REL:
            out["annualMoved"].append({"quantity": q, "relativeDifference": round(r, 4)})
    out["methodDisagreement"] = bool(out["mixClassesMoved"])
    out["seasonAssignmentDiffersFromV0"] = None
    return out


def main(argv):
    if "--build" not in argv:
        print(__doc__)
        return 2
    sc = pd.read_csv(AM.SIDECAR, encoding="utf-8")
    support = AM.support_table(AM.eligible(sc))
    d = AX.load()
    first, last = d["date"].min(), d["date"].max()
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
    res["thresholds"] = {"mixPp": MOVE_PP, "annualRelative": MOVE_REL}
    res["notRun"] = ["bootstrap inclusion frequency of the stage-0 selection (needs hundreds of nested reruns)", "1 Hz sample occupancy for the drive hours by pack-temperature band (a new extractor)"]
    res["provenance"] = {"masterMd5": hashlib.md5(open(AX.MASTER, "rb").read()).hexdigest(), "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(),
                         "parentSpecSha256": hashlib.sha256(open(AM.SPEC, "rb").read()).hexdigest(),
                         "normalSha256": hashlib.sha256(open(NORMAL, "rb").read()).hexdigest(), "ahThroughputSha256": hashlib.sha256(open(EF.SIDECAR, "rb").read()).hexdigest()}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
