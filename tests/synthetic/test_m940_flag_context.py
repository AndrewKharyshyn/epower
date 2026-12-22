"""M940 known-answer tests for tools/m940_flag_context.py: event merging, edge distance, the circular-shift co-occurrence null, the exact binomial interval and the day bootstrap."""
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m940_flag_context as M

# merge: samples closer than the gap form one event
assert M.merge_events([0.0, 3.0, 5.0, 100.0, 104.0, 300.0]) == [(0.0, 5.0), (100.0, 104.0), (300.0, 300.0)]
assert M.merge_events([]) == []
# edge-to-edge distance
assert M.edge_distance(0, 5, 10, 12) == 5 and M.edge_distance(20, 25, 10, 12) == 8 and M.edge_distance(0, 5, 3, 9) == 0
assert M.nearest((0.0, 1.0), []) == math.inf
# circular shift keeps the length and stays inside the window
sh = M.shift_events([(90.0, 95.0)], 0.0, 100.0, 20.0)
assert abs(sh[0][0] - 10.0) < 1e-9 and abs((sh[0][1] - sh[0][0]) - 5.0) < 1e-9
# known answer 1: flagged events sit on the other events in 5 files of a 100000 s window: observed share 1, null near 0, p = 1/(N+1)
files = [{"flag_ivs": [(500.0, 500.0)], "other_ivs": [(510.0, 515.0)], "t0": 0.0, "t1": 100000.0} for _ in range(6)]
r = M.cooccurrence(files, windows=(120.0,), draws=400, seed=42)
w = r["windows"]["120"]
assert r["nInformativeFiles"] == 6 and w["observedShare"] == 1.0 and w["nullMean"] < 0.05 and abs(w["mcP"] - 1 / 401) < 1e-5, r
# known answer 2: events far from the flags: observed 0, the null is at or above it every time, p = 1
far = [{"flag_ivs": [(500.0, 500.0)], "other_ivs": [(50000.0, 50001.0)], "t0": 0.0, "t1": 100000.0} for _ in range(6)]
r2 = M.cooccurrence(far, windows=(120.0,), draws=400, seed=42)
assert r2["windows"]["120"]["observedShare"] == 0.0 and r2["windows"]["120"]["mcP"] == 1.0, r2
# files without another event are not informative
r3 = M.cooccurrence([{"flag_ivs": [(1.0, 1.0)], "other_ivs": [], "t0": 0.0, "t1": 10.0}], windows=(120.0,), draws=50)
assert r3["nInformativeFiles"] == 0 and r3["windows"] == {}
# exact binomial interval (Clopper-Pearson): 0 of 10 -> upper 0.3085; 5 of 10 -> [0.1871, 0.8129]
assert M.clopper_pearson(0, 10) == [0.0, 0.3085], M.clopper_pearson(0, 10)
cp = M.clopper_pearson(5, 10)
assert abs(cp[0] - 0.1871) < 1e-3 and abs(cp[1] - 0.8129) < 1e-3, cp
assert M.clopper_pearson(0, 0) == [None, None]
# neighbour steps
vals = [20.0, 21.0, -36.0, 22.0]
p, n, j = M.neighbour_steps(vals, 2)
assert p == 57.0 and n == 58.0 and j == 58.0
assert M.neighbour_steps(vals, 0) == (None, 1.0, 1.0)
# day bootstrap: all hits -> the interval is [1, 1]
assert M.day_bootstrap_share([("d1", 1), ("d2", 1), ("d3", 1)], draws=200) == [1.0, 1.0]
print("test_m940_flag_context: OK")
