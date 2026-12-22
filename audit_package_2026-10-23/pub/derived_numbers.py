"""Derived quantities used in pub/REPORT.md, computed from summary_arrays.json (read-only). Writes derived_numbers.json.
All are simple arithmetic on payload leaves; formulas are stated per entry. Approximations are labelled as such."""
import json, os, sys
root = sys.argv[1]
S = json.load(open(os.path.join(root, "summary_arrays.json"), encoding="utf-8"))
pf = S["powerFade"]; eq = S["powerFadeEquivalence"]; wc = S["windowCaveat"]["window"]
out = {}
# 1. temperature coefficient vs time slope of the resistance proxy
out["monthsOfSlopePerDegC"] = {"value": round(abs(pf["bTMohmPerDegC"]) / pf["slopeMohmPerMoTctrl"], 2),
    "formula": "|powerFade.bTMohmPerDegC| / powerFade.slopeMohmPerMoTctrl", "inputs": [pf["bTMohmPerDegC"], pf["slopeMohmPerMoTctrl"]]}
# 2. window needed for SE <= seMax (approximation: OLS slope SE ~ T^-1.5 at constant sampling density and no extra dependence)
se, semax, T = eq["s1"]["se"], eq["s1"]["seMaxForEquivalence"], wc["spanMonths"]
out["approxWindowMonthsForSeMax"] = {"value": round(T * (se / semax) ** (2.0 / 3.0), 2),
    "formula": "spanMonths * (se/seMax)^(2/3); assumes uniform sampling, stationary residual dependence, no added season confounding (approximation, not a power analysis)",
    "inputs": {"spanMonths": T, "se": se, "seMax": semax}}
out["slopeVsBound"] = {"s1Slope": eq["s1"]["slope"], "bound": eq["bound"]["value"],
    "note": "a point slope above the bound cannot become 'equivalent' by precision alone"}
# 3. OEM bound derivation check: 75 % of baseline over 14 years
b = eq["bound"]["baselineMedianMohm"]
out["oemBoundRecompute"] = {"value": round(0.75 * b / (14 * 12), 4), "formula": "0.75 * baselineMedianMohm / 168 months", "payloadBound": eq["bound"]["value"]}
# 4. stationary-vs-high start ratio range across SoC bins
c = S["socHysteresis"]["stationaryVsHighwayContrast"]
out["startRatioAcrossBins"] = {"min": min(r["ratio"] for r in c), "max": max(r["ratio"] for r in c), "headlineBin": c[0]["socBin"], "headlineRatio": c[0]["ratio"], "nBins": len(c)}
# 5. GTR non-closure
f = S["generatorTractionRecon"]["flows"]
out["gtrGeneratorExcessKwh100"] = {"value": round(f["genToTraction"] + f["genToBatt"] - f["generatorElec"], 2), "formula": "genToTraction + genToBatt - generatorElec"}
# 6. regen v2 slow/fast support
out["regenB6"] = S["regenDisplayV2"]["b6Reference"]
# 7. window
out["window"] = {"spanMonths": wc["spanMonths"], "nDays": wc["nDays"], "firstDay": wc["firstDay"], "lastDay": wc["lastDay"]}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "derived_numbers.json"), "w", encoding="utf-8"), indent=1)
print(json.dumps(out, indent=1))
