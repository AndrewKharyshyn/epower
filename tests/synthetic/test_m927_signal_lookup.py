"""M927 known-answer tests: tie rule, bracket rule, the common-observation rule, a series with a known +16 s lookup offset, EARLY selection applied to the frozen LATE set,
identifiability (resolution and interior argmin), verdict words and support floors, the frozen LATE key, position screens, store-absent behaviour. Synthetic data only (no cloud store needed)."""
import json, os, sys, tempfile
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import mynissan_signal_lookup as M

OFFS = M.OFFS
assert OFFS[0] == -10 and OFFS[-1] == 40 and len(OFFS) == 51 and OFFS[M.I0] == 0

# ---- tie rule: scores within 1e-9 tie, the smaller |offset| wins, then the lower offset
sc = np.full(51, 5.0); sc[OFFS == 14] = 1.0; sc[OFFS == 15] = 1.0 + 1e-12
assert M.pick_offset(sc) == 14                                         # 14 vs 15 s differing by 1e-12: 14 (smaller |offset|)
sc = np.full(51, 5.0); sc[OFFS == -3] = 1.0; sc[OFFS == 3] = 1.0
assert M.pick_offset(sc) == -3                                         # equal |offset|: the lower
assert M.pick_offset(np.full(51, np.nan)) is None

# ---- bracket rule: valid only when the two OBD samples around the query are at most 3 s apart
ot = np.array([0.0, 1.0, 2.0, 10.0, 11.0]); ov = np.array([0.0, 10.0, 20.0, 100.0, 110.0])
q = np.array([0.5, 1.5, 5.0, 10.5, -1.0, 12.0])
r = M.interp_valid(ot, ov, q)
assert np.allclose(r[:2], [5.0, 15.0]) and np.isnan(r[2]) and abs(r[3] - 105.0) < 1e-9 and np.isnan(r[4]) and np.isnan(r[5])

# ---- a known +16 s lookup offset: the cloud value at t equals the OBD value at t + 16
t = np.arange(0.0, 700.0, 1.0); v = 10.0 + 0.5 * t                      # OBD ramp, 1 s samples
cT = np.arange(100.0, 500.0, 30.0); cV = 10.0 + 0.5 * (cT + 16.0)
D, ok = M.signed_diff_matrix(cT, cV, t, v)
assert ok.all() and D.shape == (len(cT), 51)
med = np.median(np.abs(D), axis=0)
assert M.pick_offset(med) == 16 and abs(med[OFFS == 16][0]) < 1e-9 and abs(med[M.I0] - 8.0) < 1e-9     # 0.5 km/h per s x 16 s

# ---- the common-observation rule: one OBD gap above 3 s near an observation removes that observation at every offset
t2 = np.concatenate([t[t < 250], t[t > 262]])                          # a 13 s hole around 250..262
D2, ok2 = M.signed_diff_matrix(cT, cV, t2, 10.0 + 0.5 * t2)
bad = (cT + OFFS.min() <= 262) & (cT + OFFS.max() >= 250)
assert (~ok2[bad]).all() and ok2[~bad].all() and ok2.sum() < len(cT)

# ---- resolution
assert abs(M.resolution_of(np.array([0.0, 1.0, 3.0, 3.0, 7.0])) - 1.0) < 1e-12 and np.isnan(M.resolution_of(np.array([2.0, 2.0])))

# ---- analysis on synthetic drives: EARLY and frozen LATE with a +16 s lookup offset plus noise
rng = np.random.default_rng(7)


def drive(file, date, group, shift, sig="speed"):
    base = 20.0 + 15.0 * np.sin(t / 60.0) + rng.normal(0, 0.2, len(t))
    cT_ = np.arange(60.0, 560.0, 30.0)
    cv = np.interp(cT_ + shift, t, base) + rng.normal(0, 0.3, len(cT_))
    D_, ok_ = M.signed_diff_matrix(cT_, cv, t, base)
    return {"file": file, "date": date, "month": date[:7], "group": group, "sig": {sig: {"V": cv[ok_], "D": D_[ok_]}}}


early = [drive(f"2026-09-{d:02d}_10-00-00.csv", f"2026-09-{d:02d}", "EARLY", 16.0) for d in range(1, 13)]
late_short = [drive(f"2026-12-{d:02d}_20-00-00.csv", f"2026-12-{d:02d}", "LATE", 16.0) for d in range(2, 8)]
late_long = [drive(f"2026-12-{d:02d}_20-00-00.csv", f"2026-12-{d:02d}", "LATE", 16.0) for d in range(2, 14)]
res6 = M.analyse_signal("speed", early + late_short, (1.0, 1.0))
assert res6["selectedOffsetS"] == 16 and res6["identifiability"]["identifiable"] and res6["identifiability"]["argminInterior"]
assert res6["late"]["nDays"] == 6 and res6["late"]["errAtD"] < 0.25 * res6["late"]["errAt0"] and res6["late"]["diffCi95"][0] > 0
assert res6["monthWise"]["allWithin5s"] and res6["e4OddEven"]["agrees"]
assert res6["verdict"].startswith("exploratory"), res6["verdict"]          # fewer than 10 LATE days: never 'validated'
res12 = M.analyse_signal("speed", early + late_long, (1.0, 1.0))
assert res12["late"]["nDays"] >= 10 and res12["verdict"].startswith("passes the later-file check (auxiliary lookup offset)"), res12["verdict"]

# ---- identifiability: a working resolution above half the score range, and a boundary argmin, are both 'not identifiable'
coarse = M.analyse_signal("speed", early + late_long, (50.0, 50.0))
assert not coarse["identifiability"]["identifiable"] and coarse["verdict"] == "not identifiable at this cadence"
edge = [drive(f"2026-09-{d:02d}_10-00-00.csv", f"2026-09-{d:02d}", "EARLY", 40.0) for d in range(1, 13)] + late_long
edge_r = M.analyse_signal("speed", edge, (1.0, 1.0))
assert edge_r["selectedOffsetS"] == 40 and not edge_r["identifiability"]["argminInterior"] and edge_r["verdict"] == "not identifiable at this cadence"

# ---- LATE support floor: three LATE drives on three days cannot be validated
tiny = M.analyse_signal("speed", early + late_short[:3], (1.0, 1.0))
assert tiny["verdict"].startswith("not validated (later-file sample below the support floor)"), tiny["verdict"]

# ---- no EARLY observations: not identifiable, with the reason recorded (the coolant case)
none_r = M.analyse_signal("coolant", early, (1.0, 1.0))
assert none_r["verdict"] == "not identifiable at this cadence" and "fewer than two EARLY drives" in none_r["identifiability"]["reason"]

# ---- position without later-file pairs never reads as validated
pos = [drive(f"2026-09-{d:02d}_10-00-00.csv", f"2026-09-{d:02d}", "EARLY", 16.0, "position") for d in range(1, 13)]
for x in pos:
    x["sig"]["position"]["D"] = np.abs(x["sig"]["position"]["D"]) + 30.0
pr = M.analyse_signal("position", pos, (1.0, 1.0))
assert pr["late"]["nPairs"] == 0 and pr["verdict"].startswith("no independent later-batch validation")

# ---- frozen LATE set: key cutoff and the list hash recorded in the spec
assert M.LATE_KEY_FROM == "20261201195500"
assert M.drive_group("2026-12-01_19-55-00.csv") == "LATE" and M.drive_group("2026-12-01_19-54-59.csv") == "EARLY" and M.drive_group("20261214_081205.csv") == "LATE" and M.drive_group("20260611_215131.csv") == "EARLY"
import pandas as pd, hashlib
_m = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "date"])
files = sorted(f for f in _m[_m["date"].astype(str) <= "2026-12-14"]["file"] if M.drive_group(f) == "LATE")      # M983: the frozen set ends with the registered export; later ingestions add LATE-keyed drives that are not part of it
assert hashlib.sha256(json.dumps(files).encode()).hexdigest()[:16] == M.LATE_LIST_SHA16 and len(files) == 82

# ---- position kernels
assert abs(float(M.haversine_m(50.0, 30.0, 51.0, 30.0)) - 111195.0) < 200.0
lat = 50.0 + np.arange(0, 100) * 1e-4; lon = np.full(100, 30.0); tt = np.arange(0.0, 100.0)
ok_s, ratio, integ, gps = M.drive_position_screens(tt, np.full(100, 40.0), lat, lon)       # 40 km/h = 11.1 m/s; 1e-4 deg latitude = 11.12 m per s
assert ok_s and 0.95 < ratio < 1.05
ok_bad, ratio_bad, _, _ = M.drive_position_screens(tt, np.full(100, 80.0), lat, lon)
assert not ok_bad and ratio_bad < 0.8

# ---- store absent: --run skips with exit 0, --check reports 'not checkable' with exit 0 (never a failure of release_check)
absent = os.path.join(tempfile.mkdtemp(prefix="m927_absent_"), "nostore")
assert M.main(["--run", "--store", absent]) == 0
assert M.main(["--check", "--store", absent, "--registered", os.path.join(absent, "none.json")]) == 0
assert M.main(["--splice", "--registered", os.path.join(absent, "none.json")]) == 0

print("test_m927_signal_lookup: OK")
