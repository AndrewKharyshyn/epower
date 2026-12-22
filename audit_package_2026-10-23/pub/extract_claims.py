"""Extract headline claim values from summary_arrays.json into pub/claims_extract.json (read-only, audit stream pub)."""
import json, hashlib, os, sys
ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claims_extract.json")
p = os.path.join(ROOT, "summary_arrays.json")
S = json.load(open(p, encoding="utf-8"))
md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
def g(*path):
    v = S
    for k in path:
        if isinstance(v, dict):
            v = v.get(k)
        else:
            return None
    return v
dt = g("degradationTrends") or {}
cs = dt.get("cellSpread") if isinstance(dt, dict) else None
out = {
    "source": "summary_arrays.json", "driveMasterMd5": md5,
    "meta": {k: g("meta", k) for k in ["totalDrives", "totalKm", "totalHours", "loggedDates", "daysSpan", "dateRange",
             "gtcSum", "fceSum", "rfEfcSum", "deficitMeanPct", "deficitValidN", "odometer", "grossThroughputKwh"]},
    "gtrCorpus": g("generatorTractionRecon", "corpus"),
    "gtrNProduction": g("generatorTractionRecon", "nProduction"),
    "powerFade": {k: g("powerFade", k) for k in ["slopeMohmPerMoTctrl", "ci95MohmPerMo", "nClean", "rMedianMohm"]},
    "powerFadeEquivalenceVerdict": g("powerFadeEquivalence", "verdict"),
    "powerFadeEquivalenceBound": g("powerFadeEquivalence", "bound", "value"),
    "powerFadeS1": g("powerFadeEquivalence", "s1"),
    "cellSpreadAuthoritative": {k: (cs or {}).get(k) for k in ["slope", "slopeMvPerMo", "ci95", "n", "nDays", "tost", "verdict"]} if isinstance(cs, dict) else None,
    "cellSpreadKeys": list(cs.keys())[:40] if isinstance(cs, dict) else None,
    "cellHealthTrendNonAuth": {k: g("cellHealthTrend", k) for k in ["olsSlopeMvPerMo", "ci95", "n", "authoritative"]},
    "windowSpanMonths": g("windowCaveat", "window", "spanMonths"),
    "socBandStats": g("socBandStats"),
    "stationaryVsHighwayContrast": g("socHysteresis", "stationaryVsHighwayContrast"),
    "evTraction": {k: g("evTraction", k) for k in ["evPctDistance", "evPctTime", "nValid"]},
    "loggerCadenceCounts": g("loggerCadence", "counts"),
    "regenDisplayV2Label": g("regenDisplayV2", "label"),
    "regenDisplayV2Reading": g("regenDisplayV2", "reading"),
    "rollingOriginKeys": list((g("socHysteresisV2", "rollingOriginEvaluation") or {}).keys())[:30],
    "rollingOriginVerdict": (g("socHysteresisV2", "rollingOriginEvaluation") or {}).get("verdict") if isinstance(g("socHysteresisV2", "rollingOriginEvaluation"), dict) else None,
    "cycleLifeThresholdVerified": g("cycleLife", "thresholdVerified"),
    "capacityBasisAhPer100": g("capacityBasis", "ahPer100"),
    "crossVehicleNAux": g("crossVehicle", "_meta", "nAux"),
}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
print(json.dumps(out, ensure_ascii=False, default=str)[:6000])
