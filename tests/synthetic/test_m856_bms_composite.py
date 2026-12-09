"""M856 (analyses/M856_spec.md Rev 3, section 12 test 3): known-answer tests of the BMS composite: two periods on different value grids with one shared calendar day (one cluster), merged cell parts, ESS days on union days,
the 0.1 kW floor of estimatorDependent, maxShareAtFlag vs maxShareAtOwnMaximum known answers, effectivelySingleEra at 10 / 90 %, per-period reproduction through the shared aggregation, no horsepower wording."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import n06_bms_power_map as N
import n06_composite as NC

Q = N.Q
# helpers: a per-drive stat with one cell 20|55-60
def drv(era, value, secs, vmax=None):
    return {"era": era, "nSamples": int(secs), "nDropped": 0, "droppedSeconds": 0.0, "seconds": float(secs), "nOnGrid": int(secs), "medianGapS": 1.0,
            "maxValue": value if vmax is None else vmax, "secondsAtDriveMax": 0.0, "longestRunAtDriveMaxS": 0.0, "secondsAtOrAboveFlag": float(secs) if value >= N.MAX_FLAG_KW else 0.0, "nearMaxValues": [round(value / Q) * Q],
            "cells": {"20|55-60": {"s": float(secs), "n": int(secs), "h": {"%.2f" % (round(value / Q) * Q): float(secs)}}}}

def mk(n_early, n_late, early_v=50.0, late_v=60.0, shared_day=True):
    stats, meta = {}, {}
    k = 0
    for i in range(n_early):
        f = "e%02d.csv" % i; stats[f] = {"file": f, "dir": {"input": drv("hp", early_v, 700)}}
        meta[f] = {"date": "2026-03-%02d" % (1 + i), "period": 1.0}
    for i in range(n_late):
        f = "l%02d.csv" % i; stats[f] = {"file": f, "dir": {"input": drv("kW", late_v, 700)}}
        d = (n_early if (shared_day and i == 0) else n_early + 1 + i)       # the first later-log drive shares the last earlier-log day
        meta[f] = {"date": "2026-03-%02d" % (d if d > 0 else 1), "period": 1.0}
    return stats, meta

stats, meta = mk(8, 8)
# per-period aggregate: hp cell has 8 drives (< 10 floor): not shown; the composite (16 drives) is shown
per = N.aggregate(stats, meta)["eras"]
assert per["hp"]["input"]["cells"]["20|55-60"]["status"] == "not shown" and per["kW"]["input"]["cells"]["20|55-60"]["status"] == "not shown"
saved = {(f, "input"): stats[f]["dir"]["input"]["era"] for f in stats}
for (f, d) in saved:
    stats[f]["dir"][d]["era"] = "hp"
comp = N.aggregate(stats, meta)["eras"]["hp"]["input"]
cc = comp["cells"]["20|55-60"]
assert cc["nDrives"] == 16 and cc["nDays"] == 15, cc                    # 8 + 8 drives, 16 distinct dates minus the one shared day = 15 clusters
assert cc["status"] in ("supported", "exploratory") and abs(cc["seconds"] - 16 * 700) < 1e-6
# ESS days on union days: day seconds are 700 each except the shared day (1400)
ds = [700.0] * 14 + [1400.0]
assert abs(cc["essDays"] - round(sum(ds) ** 2 / sum(x * x for x in ds), 2)) < 1e-9
# time-weighted median: 8 x 700 s at 50.00 and 8 x 700 s at 60.00 -> the lower interpolation median is 50.00; independent
vals = np.array([50.0] * 8 + [60.0] * 8); assert abs(cc["median"] - 50.0) < 1e-9 and abs(cc["maxShare"] - 8 / 16) < 1e-9 + 1.0  # maxShare counts values >= 63.7 only: none here
assert cc["maxShare"] == 0.0
# earlier-log share and effectivelySingleEra edges (10 / 90 %)
assert NC.era_share_flag(9.99) is True and NC.era_share_flag(10.0) is False and NC.era_share_flag(90.0) is False and NC.era_share_flag(90.01) is True and NC.era_share_flag(None) is None

# dual maximum known answer: earlier period own maximum 63.8, later 63.75; samples: early file at 63.8 (at own max and at flag), late file at 63.75 (at own max and at flag), late file at 63.70 (flag only), early at 60 (neither)
parts = [("d1", "a", 100.0, {"63.80": 100.0}), ("d2", "b", 100.0, {"63.75": 100.0}), ("d3", "b", 100.0, {"63.70": 100.0}), ("d4", "a", 100.0, {"60.00": 100.0})]
tot, atm = NC.own_max_share(parts, {"hp": 63.8, "kW": 63.75}, {"a": "hp", "b": "kW"})
assert sum(atm.values()) == 200.0 and sum(tot.values()) == 400.0                  # own maximum: 2 of 4 blocks; flag (>= 63.70) would be 3 of 4
pt, ci = NC.boot_ratio({"d%d" % i: 100.0 for i in range(1, 5)}, {"d1": 100.0, "d2": 100.0})
assert abs(pt - 0.5) < 1e-12 and ci is not None and ci[0] <= 0.5 <= ci[1]
assert NC.intervals_disjoint([0.1, 0.2], [0.3, 0.4]) and not NC.intervals_disjoint([0.1, 0.3], [0.3, 0.4]) and not NC.intervals_disjoint(None, [0, 1])

# the 0.1 kW floor of estimatorDependent: one heavy drive at 50.10, eleven at 50.00, one day each -> median 50.10, median of medians 50.00
parts = [("2026-04-%02d" % (i + 1), "f%d" % i, 700.0, {"0.50": 700.0}) for i in range(11)] + [("2026-04-20", "fh", 9000.0, {"0.60": 9000.0})]
vals_ = np.arange(round(0.0 / Q) * Q, round(1.0 / Q) * Q + Q / 2, Q)
below = vals_ < N.MAX_FLAG_KW
r_hp = N._cell_record(parts, vals_, below, "hp"); r_kw = N._cell_record(parts, vals_, below, "kW")
assert r_hp["median"] == 0.6 and r_hp["medianOfMedians"] == 0.5
assert r_hp["estimatorDependent"] is False and r_kw["estimatorDependent"] is True      # |0.10| > hw only when the minimum half-width is the 0.05 kW grid

# F2 / F4 helpers
early = {"status": "not shown", "nDrives": 8, "essDays": 5.0}; late = {"status": "exploratory", "nDrives": 12, "essDays": 7.0}
assert NC.f2_flag("supported", early, late) is True and NC.f2_flag("supported", early, {"status": "supported", "essDays": 12.0}) is False
assert NC.f2_criteria(early, late, 50.0, False, 20)["eligible"] is True and NC.f2_criteria(early, None, 50.0, False, 20)["eligible"] is False
assert NC.f2_criteria(early, late, 5.0, False, 20)["eligible"] is False and NC.f2_criteria(early, late, 50.0, True, 20)["eligible"] is False and NC.f2_criteria(early, late, 50.0, False, 5)["eligible"] is False
assert NC.f7_spread([10.0, 49.9])["flag"] is False and NC.f7_spread([10.0, 50.1])["flag"] is True
# common grid: later-log values rounded to 0.1 kW
assert NC.regrid_hist({"63.75": 3.0, "63.80": 2.0, "50.04": 1.0}, 0.1) == {"63.80": 5.0, "50.00": 1.0}
# no horsepower wording
assert NC.hp_strings({"a": "all logs (composite, kW)", "b": ["x"]}) == [] and NC.hp_strings({"a": "the hp era"}) != [] and NC.hp_strings({"a": "horse power"}) != []
assert NC.hp_strings(NC.sanitize({"a": "hp era, direction; the hp-era 63.8 count"})) == []
print("test_m856_bms_composite: OK")
