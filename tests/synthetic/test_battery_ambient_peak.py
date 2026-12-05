"""M817 (analyses/M817_spec.md Rev 2): known-answer tests of tools/battery_ambient_peak_sensitivity.py (statistics, block shape, additive splice).

(a) hand-computed census of two row lists (peak lower in some rows, none higher; deltaPeak re-rounding); (b) the registered list function on a toy table gives the documented deltas (peak minus the END ambient, start minus the START ambient);
(c) the block carries the definitions and the scope text without forbidden wording; (d) the splice adds exactly the new key and its stamp and refuses a change elsewhere.
"""
import copy, json, os, sys

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import battery_ambient_peak_sensitivity as B  # noqa: E402
import compute_summary_arrays as C  # noqa: E402

fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

def row(bp, dp, dist=12.0):
    return {"batPeak": bp, "deltaPeak": dp, "distKm": dist}
reg = [row(40, 20), row(35, 15), row(30, 10), row(28, 8, 3.0)]
alt = [row(37, 17), row(34, 14), row(30, 10), row(28, 8, 3.0)]
s = B.row_stats(reg, alt)
ok("(a) 4 rows: peak changed in 2, both lower, one by 3 and one by 1, none by 2", s["nRows"] == 4 and s["nBatPeakChanged"] == 2 and s["nBatPeakLower"] == 2 and s["nBatPeakHigher"] == 0 and s["batPeakByAbsDiff"] == {"1": 1, "2": 0, "3+": 1} and s["largestAbsBatPeakChange"] == 3, s)
ok("(a) 2 rows by 2 C or more is 1 (the 3 C change)", s["nBatPeak2COrMore"] == 1)
ok("(a) the largest peak delta falls from 20 to 17; rows at or above +15: 2 registered, 1 under all-four (17 only; 14 is below)", s["deltaPeakRegistered"]["largest"] == 20 and s["deltaPeakAllFour"]["largest"] == 17 and s["deltaPeakRegistered"]["atOrAbove15"] == 2 and s["deltaPeakAllFour"]["atOrAbove15"] == 1, s["deltaPeakRegistered"])
ok("(a) the 10 km or more subset has 3 rows", s["longDrives10kmOrMore"]["nRows"] == 3)
alt2 = [row(37, 18), row(34, 14), row(30, 10), row(28, 8, 3.0)]      # first row: peak -3 but the delta moves -2 (re-rounding against a fractional ambient)
ok("(a) a row whose delta change differs from its peak change is counted as re-rounded", B.row_stats(reg, alt2)["nDeltaPeakRerounded"] == 1)
try:
    B.row_stats(reg, alt[:3]); stopped = False
except B.Stop:
    stopped = True
ok("(a) lists of different length raise Stop", stopped)

# (b) the registered list function: deltaStart = first pack mean minus the START ambient, deltaPeak = peak pack mean minus the END ambient
dm = pd.DataFrame({"file": ["f1.csv"], "date": ["2026-05-11"], "time_start": ["18:57:00.000"], "time_end": ["19:20:00.000"], "distance_km": [3.2]})
traj = {"f1.csv": {"pm_start": 33, "pm_peak": 41, "pm_end": 36}}
rows = C._battery_vs_ambient(dm, traj, {"f1.csv": [19.7, 21.3, 19.2]})
ok("(b) delta start = 33 - 19.7 rounded = 13; delta peak = 41 - 19.2 (the LAST ambient value) = 22", rows[0]["deltaStart"] == 13 and rows[0]["deltaPeak"] == 22 and rows[0]["ambEnd"] == 19.2, rows[0])

# (c) the block
blk = B.build_block(s, {"driveMasterMd5": "x"}, {"pmStartChangedDrives": 114, "pmEndChangedDrives": 128, "nDrivesWithAlternative": 709}, n_drives=796)
txt = json.dumps(blk).lower()
ok("(c) the block carries both definitions, neither convention preferred, master untouched, and no forbidden wording", "peak = maximum" in txt and "neither convention is preferred" in txt and "t_pack_mean_max" in txt and not any(w in txt for w in ("corrected", "more accurate", "measured", "typical")), txt[:200])

# (d) the splice
A = {"x": {"a": 1}, "_artifactStamps": {"fuelContract": {"corpusHash": "old", "carriedForward": True, "computedAt": "t"}, "x": {"k": 1}}}
Bn = B.splice_block(A, blk, "md5new")
ok("(d) the splice adds exactly the new key and its stamp (carriedForward removed, master hash set) and leaves the rest identical",
   (Bn["x"] == A["x"] and B.KEY in Bn and B.KEY in Bn["_artifactStamps"] and "carriedForward" not in Bn["_artifactStamps"][B.KEY] and Bn["_artifactStamps"][B.KEY]["corpusHash"] == "md5new" and Bn["_artifactStamps"]["x"] == A["_artifactStamps"]["x"] and set(Bn) == {"x", "_artifactStamps", B.KEY}))
ok("(d) the input is not mutated", B.KEY not in A and B.KEY not in A["_artifactStamps"])

# (e) M837 Rev 3: the refresh replaces the carried 717-drive block; the block names its master (no pin: recomputed on the live master) and the 717 control constants are recorded
Aold = {"x": {"a": 1}, B.KEY: {"old": 1}, "_artifactStamps": {"fuelContract": {"corpusHash": "m", "computedAt": "t"}, B.KEY: {"carriedForward": True, "basisNDrives": 717}, "x": {"k": 1}}}
Bn2 = B.splice_block(Aold, blk, "md5new")
ok("(e) the refresh replaces the old block and its carried stamp and nothing else", Bn2[B.KEY] == blk and Bn2["x"] == Aold["x"] and "carriedForward" not in Bn2["_artifactStamps"][B.KEY] and Bn2["_artifactStamps"]["x"] == Aold["_artifactStamps"]["x"])
ok("(e) the block names its master (no pin: recomputed on the live master) and the 717 control constants equal the M815 record", blk["registeredMasterMd5"] == "x" and B.BASIS717_MASTER == "d514d6009d6d9a0a168ad4fb09b9bb98" and B.CONTROL_717 == {"peak": (346, 709), "start": 114, "end": 128})

print("test_battery_ambient_peak: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
