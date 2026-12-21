"""M926 known-answer tests: sample quarantine, the running-maximum distance kernel, reset segments, resolution classes, the paired day-clustered arms.
Toy data only; nothing here reads the corpus."""
import os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuel_trip_fullres as F

# ---- quarantine: range first, then the isolated spike; a permanent fall is NOT a spike
t = np.arange(10, dtype=float)
v = np.array([0, .01, .02, 500.0, .04, .05, -1.0, .07, .08, .09])
keep, c = F.quarantine(v, t, 0.0, 2000.0)
assert c["range"] == 1 and c["spike"] == 1 and c["samples"] == 10, c      # -1 is out of range; 500 km is an isolated spike (implied speed above 250 km/h both ways, neighbours consistent)
assert keep.sum() == 8 and not keep[3] and not keep[6]
v2 = np.array([7969.46, 7969.47, 7969.48, 7966.99, 7967.00, 7967.01])      # permanent fall of 2.49 km (the 2026-09-06 odometer shape): not a spike
k2, c2 = F.quarantine(v2, np.arange(6, dtype=float), 0.0, 1.0e6)
assert c2["spike"] == 0 and k2.all(), c2

# ---- kernel: jitter at the channel resolution is held, not inflated
x = np.array([0.0, 0.0005, 0.0010, 0.0005, 0.0010, 0.0015, 0.0010, 0.0020])      # jitter +-0.0005
k = F.dist_kernel(x)
assert abs(k["D"] - 0.0020) < 1e-12 and k["segments"] == 1 and k["held"] >= 2 and not k["reset"], k
naive = float(np.sum(np.clip(np.diff(x), 0, None)))
assert naive > k["D"]                                                            # the naive positive-difference sum inflates it

# ---- kernel: a reset starts a new segment; the pieces are summed separately
y = np.array([0.0, 1.0, 2.0, 2.5, 0.0, 0.4, 0.9])                                 # fall of 2.5 km, resolution 0.1 -> threshold max(0.5 * 1, 0.05)
k = F.dist_kernel(y)
assert k["reset"] and k["segments"] == 2 and abs(k["D"] - (2.5 + 0.9)) < 1e-12, k
# a fall below the threshold is held, never a segment
z = np.array([0.0, 1.0, 2.0, 1.97, 2.5])                                          # res 0.03, thr max(0.15, 0.05) = 0.15; fall 0.03 held
k = F.dist_kernel(z)
assert not k["reset"] and abs(k["D"] - 2.5) < 1e-12 and k["held"] == 1, k

# ---- last-minus-first differs from the kernel on a reset trip (sensitivity, never primary)
assert abs((y[-1] - y[0]) - 0.9) < 1e-12 and abs(F.dist_kernel(y)["D"] - 3.4) < 1e-12

# ---- the 2026-09-06 shape: trip meter clean, odometer falls -> D_fr from the trip meter, reset only on the odometer channel
trip = np.array([0.0, 0.11, 0.22, 0.33, 0.443])
odo = np.array([7969.46, 7969.57, 7969.68, 7966.99, 7966.96])
rec = {"trip": {**F.dist_kernel(trip), "n": 5, "Dmaxmin": 0.443}, "odo": {**F.dist_kernel(odo), "n": 5, "Dmaxmin": 2.72}}
src, ch = F.derive_fr(rec)
assert src == "tripMeter" and abs(ch["D"] - 0.443) < 1e-12 and not ch["reset"] and rec["odo"]["reset"]
src, ch = F.derive_fr({"trip": None, "odo": rec["odo"]})
assert src == "odometerFallback" and ch["reset"]
assert F.derive_fr({"trip": None, "odo": None}) == (None, None)

# ---- resolution classes
assert [F.res_class(r) for r in (0.1, 0.05, 0.01, 0.0049, 0.0005, float("nan"))] == ["0.1", "0.1", "0.01", "finer", "finer", "unknown"]
assert abs(F.resolution(np.array([0.0, 0.1, 0.2, 0.2, 0.5])) - 0.1) < 1e-12

# ---- side change: rounded 1.96 vs raw 2.04 crosses; rounded 1.96 vs raw 1.96 does not
assert (2.04 >= F.THRESH_KM) != (1.96 >= F.THRESH_KM) and (1.96 >= F.THRESH_KM) == (1.96 >= F.THRESH_KM)

# ---- ratio of sums and own interval
df = pd.DataFrame({"day": ["d1", "d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8"], "V": [1.0, 1.0, 2.0, 3.0, 1.0, 2.0, 2.0, 3.0, 1.0], "K": [10.0, 10.0, 30.0, 40.0, 20.0, 30.0, 25.0, 40.0, 15.0]})
a = F.arm_stats(df, "V", "K")
assert a["nTrips"] == 9 and a["nDays"] == 8 and abs(a["est"] - 100 * df.V.sum() / df.K.sum()) < 1e-4 and a["support"] == "ci" and a["ci95"][0] <= a["est"] <= a["ci95"][1]
assert F.arm_stats(df.iloc[:0], "V", "K")["est"] is None

# ---- paired arms: identical arms -> zero difference with a zero interval; an absent day contributes 0; interaction term
arms = {"L": (df, "V", "K"), "P": (df, "V", "K")}
pr = F.paired(arms, [("P-L", [("P", 1), ("L", -1)])])
assert pr["P-L"]["est"] == 0 and pr["P-L"]["ci95"] == [0.0, 0.0] and pr["P-L"]["nDaysUnion"] == 8
sub = df[df.day != "d8"]
pr2 = F.paired({"L": (df, "V", "K"), "S": (sub, "V", "K")}, [("S-L", [("S", 1), ("L", -1)])])
assert pr2["S-L"]["nDaysUnion"] == 8 and pr2["S-L"]["est"] != 0
four = {"L": (df, "V", "K"), "S": (sub, "V", "K"), "N": (df, "V", "K"), "P": (sub, "V", "K")}
pr3 = F.paired(four, [("interaction", [("P", 1), ("S", -1), ("N", -1), ("L", 1)])])
assert abs(pr3["interaction"]["est"]) < 1e-9                                      # additive by construction here (N == L, P == S)

# ---- delta-report readings and flag for the new block
import delta_report as DR
toy = {"fuelTripEligibility": {"arms": {"L": {"est": 6.02179}, "P": {"est": 6.00463}}, "inventory": {"sideChangeAt2km": {"n": 16}}, "R1": {"exact": True}}}
rdg = DR.readings_of(toy)
assert rdg["fuelTripEligibility.armL"] == "6.022" and rdg["fuelTripEligibility.armP"] == "6.005" and rdg["fuelTripEligibility.sideChange"] == "16" and rdg["fuelTripEligibility.R1exact"] == "True"
fl = DR.reading_flags({"fuelTripEligibility.armP": "6.005"}, {"fuelTripEligibility.armP": "6.100"})
assert fl and fl[0].startswith("fuelTripEligibility: changed")
print("test_m926_fuel_fullres: OK")
