"""M932 known-answer tests: half-open bin edges, per-cohort blocks on toy drives (counts add, shares sum to 1, flagged counts, bin changes against the master distance), the build() population rules
(zero distance excluded and counted, flagged drives kept, cohorts plus no-regime equal all), an independent pandas recount of the live master distances against the payload, delta-report readings."""
import json, os, re, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import trip_distance_bins as T

# ---- half-open bins, lower edge inclusive, the last bin open
vals = [0.0, 0.4999, 0.5, 0.9999, 1.0, 1.99, 2.0, 4.99, 5.0, 9.99, 10.0, 19.99, 20.0, 49.99, 50.0, 1000.0]
assert list(T.bin_index(vals)) == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7]
assert len(T.LABELS) == len(T.SHORT) == len(T.EDGES) - 1 == 8

# ---- cohort block on toy drives
D = [0.3, 0.8, 1.2, 1.5, 3.0, 7.0, 12.0, 30.0, 80.0, 80.0]
K = [0.3, 0.8, 1.2, 1.5, 3.0, 7.0, 12.0, 30.0, 80.0, 79.95]                    # master distance (0.1 km rounding in the real data)
df = pd.DataFrame({"D": D, "km": [1.0, 0.8, 1.2, 2.0, 3.0, 7.0, 12.0, 30.0, 80.0, 79.95], "flagged": [False, False, False, True, False, False, False, False, False, True]})
b = T.cohort_block(df)
assert b["nDrives"] == 10 and sum(r["nDrives"] for r in b["bins"]) == 10 and abs(sum(r["shareDrives"] for r in b["bins"]) - 1.0) < 1e-3 and abs(sum(r["shareKm"] for r in b["bins"]) - 1.0) < 1e-3
assert sum(r["nFlagged"] for r in b["bins"]) == b["nFlagged"] == 2
assert [r["nDrives"] for r in b["bins"]] == [1, 1, 2, 1, 1, 1, 1, 2]
assert b["nChangeBinAgainstMasterDistance"] == 2                               # 0.3 vs 1.0 (bin 0 vs 2) and 1.5 vs 2.0 (bin 2 vs 3); 0.8, and 80.0 vs 79.95 inside the open bin, stay
assert b["under2km"]["nDrives"] == 4 and b["under1km"]["nDrives"] == 2
assert abs(b["under2km"]["shareDrives"] - 0.4) < 1e-9

# ---- build(): zero distance excluded and counted, flagged kept, cohorts plus no-regime equal all, master-distance fallback counted
master = pd.DataFrame({"file": ["20260101_100000.csv", "20260102_100000.csv", "20260103_100000.csv", "20260104_100000.csv", "20260105_100000.csv"],
                       "distance_km": [0.0, 1.5, 3.0, 40.0, 0.7], "ens_outlier_v2": [False, True, False, False, False], "ens_invalid": [False, True, False, False, False]})
seas = pd.DataFrame({"file": master.file[1:].tolist(), "thermal_regime": ["cold", "warm", "warm", "shoulder"]})
dfr = {"20260102100000": 1.46, "20260103100000": 3.04, "20260104100000": 39.9}                 # the last drive has no full-resolution distance: falls back to the master value
src = {k: "tripMeter" for k in dfr}
r = T.build(master, seas, dfr, src)
P = r["population"]
assert P["nMasterDrives"] == 5 and P["nZeroOrMissingDistance"] == 1 and P["nDrives"] == 4 and P["nFlagged"] == 1 and P["nMasterDistanceFallback"] == 1 and P["nNoRegime"] == 0
assert r["byCohort"]["all"]["nDrives"] == 4 and sum(r["byCohort"][c]["nDrives"] for c in T.COHORTS) + P["nNoRegime"] == 4
assert r["byCohort"]["cold"]["nDrives"] == 1 and r["byCohort"]["warm"]["nDrives"] == 2 and r["byCohort"]["shoulder"]["nDrives"] == 1
assert sum(x["nFlagged"] for x in r["byCohort"]["all"]["bins"]) == 1

# ---- the live payload: independent recount of the master distances, bins and cohorts add up
A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, "summary_arrays.json")) else {}
blk = A.get("tripDistanceBins")
if blk:
    m = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "distance_km", "ens_outlier_v2", "ens_invalid"])
    mm = m[m.distance_km > 0]
    cuts = pd.cut(mm.distance_km, T.EDGES, right=False).value_counts().sort_index().tolist()
    allb = blk["byCohort"]["all"]
    assert [x["nMasterBasis"] for x in allb["bins"]] == cuts, "master-basis counts differ from the independent recount"
    assert allb["nDrives"] == len(mm) == blk["population"]["nDrives"] and sum(x["nDrives"] for x in allb["bins"]) == allb["nDrives"]
    assert blk["population"]["nZeroOrMissingDistance"] == int((~(m.distance_km > 0)).sum())
    assert sum(blk["byCohort"][c]["nDrives"] for c in T.COHORTS) + blk["population"]["nNoRegime"] == allb["nDrives"]
    assert sum(x["nFlagged"] for x in allb["bins"]) == allb["nFlagged"] == int(((mm.ens_outlier_v2.astype(str) == "True") | (mm.ens_invalid.astype(str) == "True")).sum())
    if blk["population"]["nNoRegime"] == 0:
        for i in range(len(T.LABELS)):
            assert sum(blk["byCohort"][c]["bins"][i]["nDrives"] for c in T.COHORTS) == allb["bins"][i]["nDrives"]

# ---- delta-report readings for the new block
import delta_report as DR
toy = {"tripDistanceBins": {"byCohort": {"all": {"nDrives": 875, "under2km": {"nDrives": 266}, "under1km": {"nDrives": 77}}}}}
rd = DR.readings_of(toy)
assert rd["tripDistanceBins.nDrives"] == "875" and rd["tripDistanceBins.under2kmDrives"] == "266" and rd["tripDistanceBins.under1kmDrives"] == "77"
fl = DR.reading_flags({"tripDistanceBins.nDrives": "875"}, {"tripDistanceBins.nDrives": "880"})
assert fl and fl[0].startswith("tripDistanceBins: changed")

print("test_m932_trip_distance_bins: OK")
