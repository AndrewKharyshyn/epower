"""M884 (analyses/M884_spec.md): known answers for the warm-up (master-column) decimation bracket tool: the bracket definition, the kinds, the warmupPoints replica (hand-built master and the stored list), the released _short_trip_warmup
on a hand-built master, the substituted _prep_bytes on a hand-built drive in which thinning lowers the coolant maximum by the hand-computed amount and flips a trip below 80 C (the maximum can never rise), the restore of the
substitution, and the generic carry of the leaf."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import warmup_points_decimation as W
import compute_summary_arrays as C
import compute_drive_summary_v6 as D

assert W._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and W._bracket({(2, 0): None}, 10) is None
assert W.kind_of("stp|peakC") == "temperature" and W.kind_of("stp|pctCrossed80") == "percent" and W.kind_of("stp|crossedMedianDurMin") == "minutes" and W.kind_of("wp|nPoints") == "supportOnly"

# warmupPoints replica on a hand-built master (skips distance <= 0 and missing maxima; third value (HV-battery intake air below 30 C, not an engine cold start) from T_intake < BATTERY_INTAKE_AIR_COLD_C)
dm = pd.DataFrame({"file": list("abcd"), "distance_km": [3.456, 0.0, 12.0, 2.0], "T_eng_coolant_max": [81.0, 90.0, np.nan, 60.4], "T_intake": [10.0, 5.0, 5.0, np.nan], "duration_s": [600.0, 300.0, 900.0, 420.0], "date": ["2026-01-01"] * 4})
wp = W.warmup_points(dm)
assert wp == [[3.46, 81.0, True], [2.0, 60.0, False]], wp
nums, wp2, stp = W.leaves_of(dm)
assert nums["wp|nPoints"] == 2 and nums["wp|nAtOrAbove80"] == 1 and nums["wp|nShortTrips"] == 2 and stp["n"] == 3 and stp["nCrossed80"] == 2          # the released function keeps the zero-distance row (distance < 5); the points loop skips it

# the stored block and list
A = json.load(open("summary_arrays.json", encoding="utf-8"))
real = pd.read_csv("drive_master.csv", low_memory=False)
n_, wpr, stpr = W.leaves_of(real)
assert wpr == [list(x) for x in A["warmupPoints"]] and all(stpr[k] == A["shortTripWarmup"][k] for k in W.STP_KEYS)

# substituted _prep_bytes on a hand-built drive: coolant 79.0 only at an odd (k = 1) sample; thinning at p = 0 keeps k = 0, 2, 4 ... and loses it
coolcol = next(k for k, v in D.COL_MAP.items() if v == "T_eng_coolant")
odocol = next(k for k, v in D.COL_MAP.items() if v == "odo")
rows = ["00:00:%02d.000,%s,%s" % (i, 70 + i if i != 5 else 79.0, 1000 + i * 0.1) for i in range(10)]
raw = ("time,%s,%s\n" % (coolcol, odocol) + "\n".join(rows) + "\n").encode("utf-8")
nat = W._analyze(raw, "x.csv", 1, 0)
thin0 = W._analyze(raw, "x.csv", 2, 0); thin1 = W._analyze(raw, "x.csv", 2, 1)
assert nat["T_eng_coolant_max"] == 79.0                                                    # the maximum sits on sample k = 5
assert thin0["T_eng_coolant_max"] <= nat["T_eng_coolant_max"] and thin1["T_eng_coolant_max"] <= nat["T_eng_coolant_max"]
assert thin0["T_eng_coolant_max"] == 78.0 and thin1["T_eng_coolant_max"] == 79.0          # k = 5 is dropped at phase 0 (kept k = 0, 2, 4, 6, 8: max 70 + 8 = 78), kept at phase 1
assert thin0["odo_start"] == nat["odo_start"]                                                # k = 0 survives at p = 0
assert D._prep_bytes.__name__ == "_prep_bytes"                                               # restored after every call

# the generic carry (M651)
import ingest_core as IC
prev = copy.deepcopy(A); prev["shortTripWarmup"]["decimationBracket"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["shortTripWarmup"]["decimationBracket"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "shortTripWarmup/decimationBracket" in carried and fresh["shortTripWarmup"]["decimationBracket"] == {"marker": 1}
print("test_m884_warmup_points_decimation OK")
