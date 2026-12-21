"""M931 known-answer tests: drive classes, the rpm split of the flat-counter class, volume brackets, band edges, rates of the sets on toy trips, delta-report readings.
Toy data only; nothing here reads the corpus."""
import os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuel_short_trips as M

# ---- classes: every drive with a counter column lands in exactly one class
assert M.classify(500, 12.3, 0.0, 480, 6.2) == "U"                   # counter moves, rate positive somewhere
assert M.classify(500, 12.3, 0.0, 480, 0.0) == "C"                   # counter moves, rate never positive
assert M.classify(500, 12.3, 0.0, 0, 0.0) == "C"                     # counter moves, rate column without numeric samples (kept as C by the spec)
assert M.classify(500, 4.0, 4.0, 480, 0.0) == "Z"                    # flat counter, rate samples all <= 0
assert M.classify(500, 4.0, 4.0, 480, -0.5) == "Z"
assert M.classify(500, 4.0, 4.0, 480, 1.7) == "Q"                    # flat counter, rate positive somewhere
assert M.classify(500, 4.0, 4.0, 0, 0.0) == "X"                      # flat counter and no usable rate column: unobserved
assert M.classify(1, 4.0, 4.0, 480, 2.0) == "X"                      # fewer than two counter values
assert M.classify(0, 0.0, 0.0, 480, 2.0) == "X"

# ---- the rpm split of Z: corroborated engine-off, engine turning (reclassified), no evidence
assert M.z_state(300, 0) == "Z0" and M.z_state(300, 5) == "Zq" and M.z_state(M.MIN_RPM_SAMPLES - 1, 0) == "Zunk" and M.z_state(0, 0) == "Zunk"
assert M.z_state(M.MIN_RPM_SAMPLES, 0) == "Z0"

# ---- volume bounds: counter delta for U and C, point 0 only for Z0, brackets elsewhere, Q upper = max(step, rate-integral bound)
step = 9e-6
assert M.volume_bounds("U", 0.123, 0.5, step) == (0.123, 0.123, 0.123) and M.volume_bounds("C", 0.2, None, step) == (0.2, 0.2, 0.2)
assert M.volume_bounds("Z0", None, None, step) == (0.0, 0.0, step)
assert M.volume_bounds("Zunk", None, None, step) == (None, 0.0, step)
assert M.volume_bounds("Q", None, 0.04, step) == (None, 0.0, 0.04)
assert M.volume_bounds("Q", None, float("nan"), step) == (None, 0.0, step) and M.volume_bounds("Q", None, 1e-9, step)[2] == step
assert M.volume_bounds("X", None, None, step) == (None, None, None)

# ---- band edges: half-open, 0.5 and 1 belong to the band above; 5+ is open
assert [M.band_of(x) for x in (0.0, 0.499, 0.5, 0.999, 1.0, 1.999, 2.0, 4.999, 5.0, 40.0)] == ["below0.5", "below0.5", "0.5-1", "0.5-1", "1-2", "1-2", "2-5", "2-5", "5+", "5+"]

# ---- rates on toy trips: counter-based set against the set with the zero-fuel trips put back (ratio of sums, not a mean of trip rates)
days = [f"2026-09-{d:02d}" for d in range(1, 11)]
rows = []
for i, dy in enumerate(days):                                         # five short trips with fuel, five zero-fuel short trips, one per day each
    rows.append({"day": dy, "Dfr": 0.8, "V": 0.10, "cls": "U"})
    rows.append({"day": dy, "Dfr": 0.8, "V": np.nan, "cls": "Z0"})
df = pd.DataFrame(rows)
df["vU"] = df.V; df["vUZ0"] = np.where(df.cls == "U", df.V, np.where(df.cls == "Z0", 0.0, np.nan))
a = M.rate(df, df.cls == "U", "vU")
b = M.rate(df, df.cls.isin(["U", "Z0"]), "vUZ0")
assert a["nTrips"] == 10 and abs(a["est"] - 100 * 1.0 / 8.0) < 1e-4                  # 0.10 L / 0.8 km
assert b["nTrips"] == 20 and abs(b["est"] - 100 * 1.0 / 16.0) < 1e-4                 # the zero-fuel trips halve the pooled rate
assert b["est"] < a["est"] and b["ci95"] is not None
assert M.rate(df, df.cls == "Q", "vU")["est"] is None                                # an empty set is reported, not an error

# ---- temperature bands as the existing M337 bands
assert [M.temp_band(x) for x in (None, float("nan"), 20.0, 40.0, 59.9, 60.0)] == ["unknown", "unknown", "<40C", "40-60C", "40-60C", ">=60C"]

# ---- the SoC fallback follows the master sign (positive = drawn): (start - end) / 100 x 2.1
assert abs((63.0 - 61.0) / 100.0 * M.CAPE_KWH - 0.042) < 1e-12

# ---- delta-report readings and flags for the new block
import delta_report as DR
toy = {"fuelShortTrips": {"rows": {"0.5+": {"U": {"est": 6.22764}, "UplusZ0": {"est": 6.17825}}, "0.5-1": {"UplusZ0": {"est": 5.4484}}, "1-2": {"UplusZ0": {"est": 9.56049}}}, "R1": {"exact": True}, "R2": {"exact": True}}}
rd = DR.readings_of(toy)
assert rd["fuelShortTrips.U05"] == "6.228" and rd["fuelShortTrips.UZ0_05"] == "6.178" and rd["fuelShortTrips.UZ0_0.5-1"] == "5.448" and rd["fuelShortTrips.R1R2exact"] == "True"
fl = DR.reading_flags({"fuelShortTrips.U05": "6.228"}, {"fuelShortTrips.U05": "6.500"})
assert fl and fl[0].startswith("fuelShortTrips: changed")

print("test_m931_fuel_short: OK")
