"""M1000 known-answer tests for the charge-level by speed map (analyses/M1000_spec.md Rev 2): each day counts equally, days under 10 s are dropped,
a cell shows from 10 days and is exploratory below 20, engine on is rpm > 400, and a sign flip in a sensitivity marks the cell."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import compute_summary_arrays as C

# one cell: day a 90 s at +1 kW, day b 10 s at +3 kW, day c 9 s at -100 kW (dropped)
day = np.array(["a"] * 90 + ["b"] * 10 + ["c"] * 9); val = np.array([1.0] * 90 + [3.0] * 10 + [-100.0] * 9)
c = C._soc_map_cell(day, val)
assert c["value"] == 2.0 and c["pooled"] == 1.2 and c["nDays"] == 2 and c["n"] == 100 and c["nShort"] == 9
assert c["lo"] == 1.0 and c["hi"] == 3.0
assert C._soc_map_cell(day[:0], val[:0])["value"] is None

def frame(n_days, value):
    return pd.DataFrame(dict(soc=60.0, speed=50.0, netKw=value, day=np.repeat(["d%02d" % i for i in range(n_days)], 10)[: n_days * 10]))
for n_days, shown, expl in ((9, False, False), (10, True, True), (19, True, True), (20, True, False)):
    s = C._soc_map_surface(frame(n_days, -1.0), "netKw", [60.0], [50.0], 2.5, 5.0)
    assert (s["values"][0][0] == (-1.0 if shown else None)) and s["thin"][0][0] is (not shown) and s["exploratory"][0][0] is expl and s["nDays"][0][0] == n_days

prim = dict(values=[[1.0, 1.0, -1.0]], lo=[[0.5, -0.5, -2.0]], hi=[[2.0, 2.0, -0.5]])
r = C._soc_map_sign_check(prim, [[-1.0, -1.0, None]])
assert r["nCellsExcludingZero"] == 2 and r["nSignDiffers"] == 1 and r["cells"] == [[0, 0]] and r["nNotComparable"] == 1 and r["share"] == 0.5

import engine_on_rule as E
assert list(E.engine_on(np.array([400.0, 401.0]))) == [False, True]
print("OK test_m1000_soc_speed_map")
