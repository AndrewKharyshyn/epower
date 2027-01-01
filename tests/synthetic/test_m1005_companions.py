#!/usr/bin/env python3
"""M1005 known answers: the supported-off rule of tools/engine_start_rate.py, and the slope / contrast estimator of tools/m1005_companions.py."""
import os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import numpy as np
import pandas as pd
import engine_start_rate as E
import m1005_companions as M

grid = np.arange(10, dtype=float)                                                   # grid second k starts at k
ts, rv = np.array([0.2, 1.2, 2.2, 3.2, 4.2]), np.array([0.0, 0.0, 0.0, 0.0, 900.0])
assert E.support_class(ts, rv, grid, 4, 3) == "supported"
assert E.support_class(ts, rv, grid, 2, 3) == "beforeLog"
assert E.support_class(ts, np.array([0.0, 900.0, 0.0, 0.0, 900.0]), grid, 4, 3) == "observedOn"
assert E.support_class(np.array([0.2, 8.2]), np.array([0.0, 900.0]), grid, 8, 3) == "noFreshSample"      # the last sample before the window is far too old
assert E.support_class(np.array([5.2, 8.2]), np.array([0.0, 900.0]), grid, 5, 3) == "noFreshSample"      # nothing at all before the first window seconds
assert E.support_class(ts, rv, grid, 4, 4) == "supported"
# M1012 (audit N07): the age is taken at the end of the second: a sample 2.95 s before that end is stale
assert E.support_class(np.array([0.05, 3.2]), np.array([0.0, 900.0]), grid, 3, 1) == "noFreshSample"
rng = np.random.default_rng(1)
day = ["2026-01-%02d" % (1 + i // 4) for i in range(80)]
m = np.repeat(np.arange(20), 4) / 10.0
d = pd.DataFrame({"day": day, "months": m, "T_pack_mean_avg": rng.normal(25, 5, 80), "I_discharge": rng.normal(80, 5, 80), "I_charge": rng.normal(70, 5, 80)})
d["p95_discharge"] = 10 + 2.0 * d.months + 0.1 * d.T_pack_mean_avg + 0.05 * d.I_discharge
d["p95_charge"] = 8 + 0.5 * d.months + 0.1 * d.T_pack_mean_avg + 0.05 * d.I_charge
r = M.fit_state(d, "discharge")
assert abs(r["slopeMvPerMonth"] - 2.0) < 1e-6 and r["nDays"] == 20 and abs(r["ci95"][0] - 2.0) < 1e-6
c = M.fit_contrast(d, "discharge", "charge")
assert abs(c["diffMvPerMonth"] - 1.5) < 1e-6 and c["nDrives"] == 80
assert M.fit_state(d[d.day < "2026-01-05"], "discharge")["slopeMvPerMonth"] is None            # under 7 days: not established
print("OK test_m1005_companions")
