"""M969 (analyses/M969_spec.md Rev 1, section 4): known answers. A: a 0.3 km drive cannot win the floored net-draw row and a drive of exactly 1.0 km is eligible. C: a pair at a current step is not a steady pair; 19 steady pairs
fail the floor and 20 pass; the random subset has the size of the steady set, repeats, and stays inside the drive's loaded pairs."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import numpy as np
import pandas as pd
import cell_spread_support as CS
import compute_summary_arrays as C
import records_disclosure as RD
import steady_spread_records as S

# ---- A
dm = pd.DataFrame({"file": ["a.csv", "b.csv", "c.csv", "d.csv", "e.csv", "f.csv"], "date": ["2026-06-01", "2026-06-01", "2026-06-02", "2026-06-03", "2026-06-04", "2026-06-05"],
                   "time_start": ["08:00:00", "09:00:00", "08:00:00", "08:00:00", "08:00:00", "08:00:00"], "distance_km": [0.3, 1.0, 0.999, 6.0, 7.0, 3.0],
                   "net_draw_per100km": [46.0, 12.0, 20.0, 5.0, 99.0, np.nan], "ens_invalid": [False] * 6, "ens_outlier_v2": [False, False, False, False, True, False]})
F = C._net_draw_floor(dm)
by = {r["floorKm"]: r for r in F["byFloor"]}
assert by[1.0]["file"] == "b.csv" and by[1.0]["value"] == 12.0 and by[1.0]["nEligible"] == 2 and by[1.0]["nExcludedByFloor"] == 2, by[1.0]
assert by[1.0]["runnerUpOtherDay"]["file"] == "d.csv" and by[1.0]["runnerUpOtherDay"]["margin"] == 7.0
assert by[0.5]["file"] == "c.csv" and by[5.0]["file"] == "d.csv" and F["dependsOnFloor"] and F["nPopulation"] == 4      # the flagged and the empty drive are outside the population
assert "depends on the distance floor" in C._net_draw_floor_note(F)
G = C._net_draw_floor(dm[dm.file == "d.csv"])
assert not G["dependsOnFloor"] and "The same drive holds the record" in C._net_draw_floor_note(G) and G["byFloor"][0]["runnerUpOtherDay"] is None
assert C._net_draw_floor(dm[dm.file == "a.csv"]) is None
F.pop("_idx")
r = RD.apply({"records": [{"metric": "x", "drive": "", "distanceFloor": F}]}, dm)["records"][0]["disclosure"]
assert r["minDistanceKm"] == 1.0 and r["nEligible"] == 2 and r["excludedByDistanceFloor"] == 2 and r["excludedByCap"] == 0

# ---- C: 1 Hz series, one current step of 60 A in the middle; the pair at the step has the largest spread
n = 41
t = pd.date_range("2026-06-01 08:00:00", periods=n, freq="s")
cur = np.where(np.arange(n) < 20, -60.0, -120.0)
spread = np.full(n, 0.010); spread[19] = 0.100; spread[30] = 0.020
p = CS.build_pairs(t.values, 3.7 + spread, np.full(n, 3.7), cur)
d = CS.drive_stats(p)
s = S.two_stats(S.drive_sets(dict(d, file="2026-06-01_08-00-00.csv"))["steady"])
assert abs(d["max"] - 100.0) < 1e-6 and abs(s["max"] - 20.0) < 1e-6, (d["max"], s)
assert d["nTight"] == n - 2      # the pair before the step and the last pair (no later current sample)
ld = p.sort_values("t").reset_index(drop=True)
assert list(S.tight_mask(ld)) == [bool(x) for x in d["tightMask"]] and S.detail(ld, True)["nPairsUsed"] == n - 2 and S.detail(ld, True)["maxClock"] == "08:00:30"


def rec(f, day, sp, mask):
    return {"file": f, "day": day, "cadence": "fast", "canonClean": True, "nLoaded": len(sp), "nTight": int(sum(mask)), "spread": sp, "tightMask": mask}


A = rec("2026-06-01_08-00-00.csv", "2026-06-01", [50.0] * 5 + [30.0] * 19, [0] * 5 + [1] * 19)
B = rec("2026-06-02_08-00-00.csv", "2026-06-02", [40.0] * 5 + [12.0] * 20, [0] * 5 + [1] * 20)
D = rec("2026-06-03_08-00-00.csv", "2026-06-03", [11.5] * 20, [1] * 20)
R = S.build_sets([A, B, D, {"none": True, "file": "x"}])
c2 = R["steadyPairs"]["floor20"]
assert c2["nDrives"] == 2 and c2["max"]["drive"] == B["file"] and c2["max"]["value"] == 12.0      # 19 pairs fail, 20 pass
assert c2["max"]["runnerUpOtherDay"]["marginMv"] == 0.5 and c2["max"]["rankingResolved"] is False
assert R["loadedPairs"]["floor20"]["max"]["value"] == 50.0 and R["steadyPairs"]["floor50"]["max"] is None and R["sameDrives"]["floor50"]["steady"] is None
sd = R["sameDrives"]["floor20"]
assert sd["allLoaded"]["max"]["value"] == 40.0 and sd["steadyMaxEqualsAllPairsMax"] is False and sd["steady"]["max"]["value"] <= sd["randomSubset"]["max"]["value"] <= 40.0
x = S.drive_sets(B)["randomSubset"]
assert len(x) == 20 and np.array_equal(x, S.drive_sets(B)["randomSubset"]) and set(x) <= {40.0, 12.0}
assert np.array_equal(np.sort(S.random_subset([1.0, 2.0, 3.0], 3, "7.csv")), [1.0, 2.0, 3.0])      # without replacement
ids = [z["id"] for z in json.load(open(os.path.join(ROOT, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]]
assert ids.index("steady_spread_records") > ids.index("cell_spread_support")
print("OK test_m969_record_floors")
