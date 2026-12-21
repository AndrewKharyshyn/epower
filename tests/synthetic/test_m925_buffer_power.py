"""M925 (analyses/M925_spec.md Rev 2): known-answer tests of the pure kernels of tools/buffer_power_band.py on toy frames (no raw data)."""
import os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import buffer_power_band as B


def F(t, speed, rpm, Id, V=360.0, age=0.0):
    """the arrays dict of frame_from_series for a toy drive: t in seconds."""
    t = np.asarray(t, float)
    raw = np.concatenate([[0.0], np.diff(t)])
    n = len(t)
    full = lambda x: np.broadcast_to(np.asarray(x, float), (n,)).copy()
    return {"tns": (t * 1e9).astype("int64"), "dt": np.clip(raw, 0, 5.0), "raw": raw, "Id": full(Id), "V": full(V), "speed": full(speed), "rpm": full(rpm),
            "ageSpeed": full(age), "ageRpm": full(age), "fuelClass": np.zeros(n, dtype=np.int8), "nDroppedNoV": 0}


# 1. zones are half-open, the merged band is inclusive, a missing speed is no zone
assert list(B.zone_index(np.array([10, 20, 39.99, 80, 119.99, 120, 121, np.nan]))) == [0, 1, 1, 4, 5, 6, 6, -1]
assert list(B.rpm_state(np.array([np.nan, 400.0, 401.0, 0.0]))) == [2, 1, 0, 1]

# 2. sign-aware energy, tau classes, rpm states: four steps of 4 s (the first has no previous sample, dt 0)
f = F([0, 4, 8, 12, 16], speed=[80, 80, 120, 100, 100], rpm=[2000, 2000, 2000, 300, np.nan], Id=[10, 10, 3, 10, -10])
s = B.band_stats(f)
m = s["80-120"]
assert abs(m["B"] - 16.0) < 1e-9                                                    # all five samples lie in the inclusive 80-120 band: dt 0 + 4 + 4 + 4 + 4
assert abs(s["100-120"]["B"] - 8.0) < 1e-9 and abs(s["120+"]["B"] - 4.0) < 1e-9 and abs(s["80-100"]["B"] - 4.0) < 1e-9, {k: v["B"] for k, v in s.items()}      # 120 km/h is in 120+ (half-open), not in 100-120
rot0 = m["tau"]["0"]["rotating"]
assert abs(rot0["secDis"] - 8.0) < 1e-9 and abs(rot0["ePlus"] - (3.6 * 4 + 1.08 * 4) / 3600.0) < 1e-12, rot0   # Id 10 and Id 3 (P 3.6 and 1.08 kW) over two 4 s steps
assert abs(m["tau"]["5"]["rotating"]["secDis"] - 4.0) < 1e-9 and abs(m["tau"]["10"]["rotating"]["secDis"] - 0.0) < 1e-9      # Id 3 is below 5 A
assert abs(m["tau"]["0"]["stopped"]["secDis"] - 4.0) < 1e-9 and m["rs"]["stopped"] == 4.0 and m["rs"]["unknown"] == 4.0
# the charge sample (Id -10 at 100 km/h, rpm NaN -> unknown) is a CHARGE second with positive charge energy, never netted into the discharge energy
assert abs(m["tau"]["0"]["unknown"]["secChg"] - 4.0) < 1e-9 and abs(m["tau"]["0"]["unknown"]["eMinus"] - 3.6 * 4 / 3600.0) < 1e-12 and m["tau"]["0"]["unknown"]["ePlus"] == 0.0
# the partition: the three rpm states add up to the band seconds
assert abs(sum(m["rs"].values()) - m["B"]) < 1e-9
# power histogram: dt-weighted, 0.1 kW bins (rotating, discharge, tau 0)
h = rot0 and m["tau"]["0"]["powerHist"]
assert h == {"36": 4.0, "11": 4.0}, h

# 3. alignment perturbation: shifting (I, V) by one index moves the discharge samples against speed and rpm
f2 = F([0, 1, 2, 3], speed=[100] * 4, rpm=[2000] * 4, Id=[10, -10, 10, -10])
a = B.band_stats(f2, shift=0, hist=False)["80-120"]["tau"]["0"]["rotating"]["secDis"]
b = B.band_stats(f2, shift=1, hist=False)["80-120"]["tau"]["0"]["rotating"]["secDis"]
assert (a, b) == (1.0, 2.0), (a, b)                                                 # shift +1: [nan, 10, -10, 10] -> two discharge steps of 1 s

# 4. episodes: strict = consecutive qualifying samples within G; duration = the sum of the intervals; the capped version joins across gaps up to 5 s and counts each sample's dt
f3 = F([0, 1, 2, 6, 7], speed=[100] * 5, rpm=[2000] * 5, Id=[10] * 5)
st = B.episodes(f3, 0.0)
assert [round(d, 6) for d, _ in st] == [2.0, 1.0], st                               # 0-1-2 (gap 4 s > 2.5 s) then 6-7
cp = B.episodes(f3, 0.0, strict=False)
assert [round(d, 6) for d, _ in cp] == [0 + 1 + 1 + 4 + 1], cp                      # per-sample capped dt: one run of 7 s
assert abs(st[0][1] - 3.6 * 2 / 3600.0) < 1e-12                                     # energy of the first episode: P x interval at the end samples
assert B.episodes(f3, 5.0) != [] and B.episodes(F([0, 1], [100] * 2, [2000] * 2, [3.0] * 2), 5.0) == []

# 5. strict 130+ run: both ends discharge, age <= 2 s, interval <= G; never above the capped run of the same frame
g = F([0, 1, 2, 3, 4], speed=[135] * 5, rpm=[2000] * 5, Id=[5] * 5)
assert abs(B.strict_run(g, 2.5)[0] - 4.0) < 1e-9 and B.strict_run(g, 2.5)[1] == int(4e9)
g2 = F([0, 1, 2, 5, 6], speed=[135] * 5, rpm=[2000] * 5, Id=[5] * 5)
assert abs(B.strict_run(g2, 2.5)[0] - 2.0) < 1e-9 and abs(B.strict_run(g2, 5.0)[0] - 6.0) < 1e-9 and abs(B.strict_run(g2, 1.6)[0] - 2.0) < 1e-9
g3 = F([0, 1, 2, 3, 4], speed=[135] * 5, rpm=[2000] * 5, Id=[5] * 5); g3["ageSpeed"][2] = 3.0
assert abs(B.strict_run(g3, 2.5)[0] - 1.0) < 1e-9                                  # the sample whose speed is 3 s old breaks the run: 0-1 (1 s), 3-4 (1 s)
g4 = F([0, 1, 2], speed=[135, 135, 125], rpm=[2000, 300, 2000], Id=[5, 5, 5])
assert B.strict_run(g4, 2.5)[0] == 0.0
for ff in (g, g2, g3, g4, f3):
    assert B.strict_run(ff, 2.5)[0] <= B.capped_run(ff) + 1e-9                    # strict is a subset condition on the same samples plus gap rules
assert abs(B.capped_run(g2) - (0 + 1 + 1 + 3 + 1)) < 1e-9                          # capped dt: 3 s gap kept (<= 5 s), the first sample's dt is 0

# 6. frame_from_series: a current sample without a voltage within 1.5 s is dropped (its time moves into the next step); fuel classes
T0 = pd.Timestamp("2026-01-01 12:00:00")
mk = lambda ts, vs: pd.DataFrame({"t": [T0 + pd.Timedelta(seconds=x) for x in ts], "v": vs})
I = mk([0, 1, 2, 3, 4], [-10.0] * 5); V = mk([0, 1, 2], [360.0] * 3)
spd = mk([0, 1, 2, 3, 4], [100.0] * 5); eng = mk([0, 1, 2, 3, 4], [2000.0] * 5)
fr = B.frame_from_series(I, V, spd, eng, None, False)
assert fr["nDroppedNoV"] == 1 and len(fr["dt"]) == 4 and set(fr["fuelClass"]) == {3}, (fr["nDroppedNoV"], len(fr["dt"]))      # the sample at 3 s is 1 s from V at 2 s (kept); 4 s is 2 s away (dropped)
assert list(fr["Id"]) == [10.0] * 4 and list(fr["dt"]) == [0.0, 1.0, 1.0, 1.0] and fr["ageSpeed"].max() == 0.0
fz = mk([0, 1, 2, 3], [5.0, 0.0, 0.0, np.nan])
fr = B.frame_from_series(I, V, spd, eng, mk([0, 1], [4.0, 0.0]), True)
assert list(fr["fuelClass"]) == [0, 1, 1, 1], list(fr["fuelClass"])                  # positive, zero (nearest 0.0 at 1 s), ...
fr = B.frame_from_series(I, V, spd, eng, mk([-10], [4.0]), True)
assert list(fr["fuelClass"]) == [2, 2, 2, 2], list(fr["fuelClass"])                  # instrumented drive, no fuel sample within 3 s: instrumented-not-aligned
fr = B.frame_from_series(I, V, spd, eng, mk([0], [4.0]), True)
assert list(fr["fuelClass"]) == [0, 0, 0, 0], list(fr["fuelClass"])                  # the tolerance is inclusive: the sample 3 s away still matches
assert set(B.frame_from_series(I, V, spd, eng, None, True, constant_flow=True)["fuelClass"]) == {4}
# a missing speed series: the zone is unknown (no zone, no band second)
fr = B.frame_from_series(I, V, None, eng, None, False)
assert np.isnan(fr["speed"]).all() and B.band_stats(fr)["80-120"]["B"] == 0.0

# 7. pooled ratio and the dt-weighted quantile from day histograms
recs = [{"day": "d%d" % (i // 2), "stats": {"0": {"80-120": {"B": 100.0, "rs": {"rotating": 100.0, "stopped": 0.0, "unknown": 0.0},
         "tau": {"0": {"rotating": {"secDis": 50.0}, "powerHist": {"40": 3.0, "100": 1.0}}}}}}} for i in range(12)]
est = B.boot_ratio(recs, lambda r: r["stats"]["0"]["80-120"]["tau"]["0"]["rotating"]["secDis"], lambda r: r["stats"]["0"]["80-120"]["B"])
assert abs(est["est"] - 0.5) < 1e-12 and est["nDays"] == 6 and est["ci95"] is not None and est["ci95"][0] <= 0.5 <= est["ci95"][1]
pq = B.power_quantiles(recs, "80-120", 0.0)
assert abs(pq["p50"]["est"] - 4.0) < 1e-9 and abs(pq["p90"]["est"] - 10.0) < 1e-9, pq                  # weights 3 : 1 at 4.0 and 10.0 kW (the weighted CDF at the 0.5 and 0.9 level)
print("test_m925_buffer_power: OK")

# 8. delta-report helpers (Director): strict winner / value and zone display are readings; a strict run above the capped run and a shift above 3 pp are flags
import delta_report as D
arr = {"bufferPowerBand": {"strictNotAboveCapped": False, "alignmentShift": {"changeVsZero": {"-1": {"joint_tau0_pooled": -0.012}, "1": {"joint_tau0_pooled": 0.041}}},
                           "regions": {"80-120": {}, "100-120": {"belowDisplayFloor": True}, "80-100": {}},
                           "strictRecord": {"2.5": {"canonicalCleanLegacyPopulation": {"record": {"drive": "a.csv", "value": 18.004}}}}}}
rd = D.readings_of(arr)
assert rd["bufferPowerBand.strict.winner"] == "a.csv" and rd["bufferPowerBand.strict.value"] == "18.0" and rd["bufferPowerBand.zone.100-120.display"] == "hidden" and rd["bufferPowerBand.zone.80-100.display"] == "shown", rd
fl = D.buffer_power_flags(arr)
assert len(fl) == 2 and "exceeds the capped run" in fl[0] and "shift 1 moves" in fl[1], fl
assert D.buffer_power_flags({"bufferPowerBand": {"strictNotAboveCapped": True, "alignmentShift": {"changeVsZero": {"1": {"joint_tau0_pooled": 0.018}}}}}) == []
assert D.reading_flags({"bufferPowerBand.strict.value": "18.0"}, {"bufferPowerBand.strict.value": "17.9"}) == ["bufferPowerBand: changed (bufferPowerBand.strict.value: 18.0 -> 17.9)"]
print("test_m925_buffer_power: delta-report helpers OK")
