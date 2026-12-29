"""M986 known-answer tests for tools/fuel_weekly.py (spec analyses/M986_spec.md Rev 2): hand-computed weeks, empty-week gap, solid flag,
single-day domination, shading class, trip-length-standardised month and a missing band. Synthetic data only."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuel_weekly as fw

fails = 0
def ok(label, c, extra=""):
    global fails
    print(("PASS " if c else "FAIL ") + label + ((" - " + str(extra)) if (not c and extra) else ""))
    fails += 0 if c else 1


def trip(day, n, km, rate, cohort="warm"):
    return {"id": day.replace("-", "") + "_%06d.csv" % n, "day": day, "km": km, "V_cnt": km * rate / 100.0, "cohort": cohort, "reset": False}


def window(start, trips):
    km, lit = sum(t["km"] for t in trips), sum(t["V_cnt"] for t in trips)
    return {"start": start, "nTrips": len(trips), "nDays": len({t["day"] for t in trips}), "km": round(km, 1), "litres": round(lit, 3), "support": "points only",
            "pooledL100": {"est": round(100 * lit / km, 5), "ci95": None}, "shareKmInTripsUnder5km": 0.0}


# week 1 (Mon 2026-09-07): three days with one trip of each length band; week 2 empty; week 3: one short trip
w1 = [trip(d, i * 3 + j, km, r) for i, d in enumerate(["2026-09-07", "2026-09-08", "2026-09-09"]) for j, (km, r) in enumerate([(4.0, 10.0), (10.0, 6.0), (30.0, 5.0)])]
w3 = [trip("2026-09-21", 90, 4.0, 10.0, "shoulder")]
amb = {fw.drive_key(t["id"]): (20.0 if t["km"] > 20 else 10.0) for t in w1 + w3}
out = fw.build(w1 + w3, [window("2026-09-07", w1), window("2026-09-21", w3)], amb)
wk = out["weeks"]
ok("three calendar weeks, the middle one empty", [w["empty"] for w in wk] == [False, True, False])
ok("E1 comes from the weekly window", abs(wk[0]["l100"] - 100 * (0.4 + 0.6 + 1.5) / 44.0) < 1e-4, wk[0]["l100"])
ok("ambient is km-weighted", abs(wk[0]["ambientKmWeightedC"] - (14 * 10 + 30 * 20) / 44.0) < 0.01, wk[0]["ambientKmWeightedC"])
ok("3 days is not solid", wk[0]["solid"] is False)
ok("one trip: single-day dominated, shoulder shade", wk[2]["singleDayDominated"] and wk[2]["shadeClass"] == "shoulder")
m = out["months"][0]
w = out["reference"]["bandKmWeights"]
ok("band weights are whole-set km shares", abs(w["<5"] - 16.0 / 136.0) < 1e-4 and abs(w[">=20"] - 90.0 / 136.0) < 1e-4, w)
ok("standardised = fixed weights on band rates", abs(m["standardised"]["est"] - (10 * w["<5"] + 6 * w["5-20"] + 5 * w[">=20"])) < 1e-3, m["standardised"])
# a month lacking the >=20 band has no standardised point
short = [t for t in w1 if t["km"] < 20]
out2 = fw.build(short, [window("2026-09-07", short)], amb)
ok("missing band: no standardised value", out2["months"][0]["standardised"]["est"] is None)
# a reset trip is excluded
bad = dict(trip("2026-09-09", 99, 50.0, 99.0), reset=True)
out3 = fw.build(w1 + [bad], [window("2026-09-07", w1)], amb)
ok("reset trip excluded", out3["reference"]["trips"] == len(w1))
# flat-counter sensitivity: a 6 km zero-litre trip on a fuel-logged day lowers the month; E1 is unchanged
ex = {"zero": [{"id": "z", "day": "2026-09-07", "km": 6.0}], "noCounterColumn": [], "outlierOrNoKm": [], "other": []}
out4 = fw.build(w1, [window("2026-09-07", w1)], amb, ex)
z = out4["zeroLitre"]
ok("zero-litre month = litres over km plus 6", abs(z["months"]["2026-09"]["l100"] - 100 * 7.5 / 138.0) < 1e-4, z["months"])
ok("E1 unchanged by the sensitivity", out4["months"][0]["l100"] == fw.build(w1, [window("2026-09-07", w1)], amb)["months"][0]["l100"])
ok("weekly shift and counts stored", z["maxWeeklyShift"]["l100"] < 0 and z["excluded"]["zero"] == {"nTrips": 1, "km": 6.0})
ok("few long trips marked", out4["months"][0]["fewLongTrips"] is True)
sys.exit(1 if fails else 0)
