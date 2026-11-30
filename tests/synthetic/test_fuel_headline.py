"""M812 (analyses/M812_spec.md Rev 2): known-answer and consistency tests for fuelAnalytics.headline2km.

(a) a synthetic table with a hand-computed ratio of sums; (b) the carried (rounded) trip rows reproduce the builder value within 0.01 L/100 km and, at the 0.5 km threshold,
fuel01.pooledAll (estimate within 0.01, interval ends within 0.02); (c) the pooled value over >= 2 km equals the km-weighted combination of the bands above 2 km (point values only);
(d) the block's stop rule and display are consistent with its own sensitivities, and its population equals the FUEL-11 primary set.
"""
import json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import fuel_analytics as FA  # noqa: E402

fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

# (a) known answer: three days, sums 3.0 L over 60 km -> 5.0 L/100 km exactly
syn = pd.DataFrame({"day": ["d1", "d1", "d2", "d3"], "V": [1.0, 0.5, 0.9, 0.6], "km": [20.0, 10.0, 18.0, 12.0]})
r = FA.ratio_ci(syn, "V", "km", 100.0)
ok("known answer: ratio of sums is exactly 5.0 L/100 km", abs(r["est"] - 5.0) < 1e-9, r)
ok("known answer: 3 trips-days resampled, interval brackets the estimate and is deterministic", r["ci95"][0] <= r["est"] <= r["ci95"][1] and r == FA.ratio_ci(syn, "V", "km", 100.0), r)
ok("support rule: 3 days is points only, 5 to 6 low-cluster, 7 and above ci", FA.support(3) == "points only" and FA.support(5) == "low-cluster CI" and FA.support(7) == "ci")

A = json.load(open("summary_arrays.json", encoding="utf-8"))["fuelAnalytics"]
H = A.get("headline2km")
ok("the carried block exists in summary_arrays.json (tools/fuel_analytics.py writes it; tools/m812_splice.py applies it to the current payload)", bool(H))
trips = pd.DataFrame(A["trips"])
prim = trips[(~trips.reset) & (trips.km >= 2)]

# (b) rounded rows reproduce the builder value and fuel01.pooledAll
e = FA.ratio_ci(prim, "V_cnt", "km", 100.0)
ok("trip rows (rounded) reproduce the builder E1 within 0.01 L/100 km", abs(e["est"] - H["e1"]["est"]) <= 0.01, (e["est"], H["e1"]["est"]))
ok("the population equals the FUEL-11 primary set (reconciliation and distribution counts)", H["e1"]["nTrips"] == A["reconciliation"]["fuel11PrimaryTrips"] == len(prim) and H["e1"]["nDays"] == A["fuel11"]["distribution"]["primary_km_ge_2"]["nDays"] == prim.day.nunique())
all05 = FA.ratio_ci(trips[(~trips.reset) & (trips.km >= 0.5)], "V_cnt", "km", 100.0)
P = A["fuel01"]["pooledAll"]
ok("threshold 0.5 km reproduces fuel01.pooledAll (estimate within 0.01, interval ends within 0.02, n trips and n days equal)",
   abs(all05["est"] - P["est"]) <= 0.01 and all(abs(a - b) <= 0.02 for a, b in zip(all05["ci95"], P["ci95"])) and all05["nTrips"] == P["nTrips"] and all05["nDays"] == P["nDays"], (all05, P))

# (c) identity on point values: pooled over >= 2 km = km-weighted combination of the bands above 2 km
bands = {b["band"]: b["pooledL100"]["est"] for b in A["fuel01"]["bands"]}
edges = {"2-5": (2, 5), "5-10": (5, 10), "10-20": (10, 20), "20+": (20, 1e9)}
num = den = 0.0
for name, (lo, hi) in edges.items():
    g = prim[(prim.km >= lo) & (prim.km < hi)]
    if len(g) and name in bands:
        num += bands[name] * g.km.sum(); den += g.km.sum()
ok("the pooled value over at least 2 km equals the km-weighted combination of the bands above 2 km (point values, within 0.01)", abs(num / den - H["e1"]["est"]) <= 0.01, (num / den, H["e1"]["est"]))

# (d) stop rule and display consistent with the sensitivities
S = H["sensitivities"]; ci = H["e1"]["ci95"]
out = [k for k in ("S1_rateIntegral", "S2_threshold1p5km", "S3_threshold2p5km") if not (ci[0] <= S[k]["est"] <= ci[1])]
ok("stop rule lists exactly the S1 to S3 points outside the primary interval", H["stopRule"]["pointsOutsidePrimaryInterval"] == out)
ok("display is 'range' exactly when a stop-rule sensitivity lies outside the interval", H["stopRule"]["display"] == ("range" if out else "single"))
ok("the range spans E1 and S1 to S3", (H["stopRule"]["range"] is None) if not out else H["stopRule"]["range"] == [round(min([H["e1"]["est"]] + [S[k]["est"] for k in ("S1_rateIntegral", "S2_threshold1p5km", "S3_threshold2p5km")]), 5), round(max([H["e1"]["est"]] + [S[k]["est"] for k in ("S1_rateIntegral", "S2_threshold1p5km", "S3_threshold2p5km")]), 5)])
ok("S4 to S8 are descriptive (not in the stop rule) and carry n trips and n days", set(H["stopRule"]["checked"]) == {"S1_rateIntegral", "S2_threshold1p5km", "S3_threshold2p5km"} and all("nTrips" in S[k] and "nDays" in S[k] for k in S))
ok("scope and status wording: logged/app-calculated, not SoC-corrected, not annual or official; no 'measured' or 'typical'", "logged/app-calculated" in H["scope"] and "not SoC-corrected" in H["scope"] and "not an annual or official figure" in H["scope"] and not any(w in json.dumps(H).lower() for w in ("measured", "typical")))

print("test_fuel_headline: " + ("FAILED " + str(len(fails)) if fails else "OK"))
sys.exit(1 if fails else 0)
