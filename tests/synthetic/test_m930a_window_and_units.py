"""M930a items 1 and 3 known-answer tests (analyses/M930_spec.md Rev 2): window-intersected ambient coverage (tools/mynissan_thermal.py trap_window / screened_mean clip)
and the strict-unlogged-unit recomputation (tools/mynissan_unlogged.py strict_unlogged_units). Constructed series; no store needed."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import mynissan_thermal as th
import mynissan_unlogged as mu

# ---- item 3: window intersection
amb = [(float(t), 10.0) for t in range(0, 1000, 10)]                       # constant 10 C, 10 s cadence
m, cov, n = th.trap_window(amb, 200.0, 600.0)
assert abs(m - 10.0) < 1e-12 and abs(cov - 400.0) < 1e-9 and n == 41, (m, cov, n)   # coverage never exceeds the window; 41 samples at 200..600
# linear ramp: the mean over [200, 600] of v = t/100 is 4.0 (interpolation at the clipped ends is exact on a ramp)
ramp = [(float(t), t / 100.0) for t in range(0, 1000, 20)]
m2, cov2, _ = th.trap_window(ramp, 210.0, 590.0)
assert abs(m2 - 4.0) < 1e-9 and abs(cov2 - 380.0) < 1e-9, (m2, cov2)
# a gap above 35 s contributes nothing
gappy = [(0.0, 1.0), (10.0, 1.0), (100.0, 1.0), (110.0, 1.0)]
_, cov3, _ = th.trap_window(gappy, 0.0, 110.0)
assert abs(cov3 - 20.0) < 1e-9, cov3
# registered rule: samples to drive end + PAD make 'represented' exceed 1; the clipped rule cannot
t_end, m0, cut = 600.0, 100.0, 180.0
legacy = th.screened_mean(amb, m0, t_end, cut, clip=False)
clipped = th.screened_mean(amb, m0, t_end, cut, clip=True)
assert legacy["represented"] > 1.0 and abs(clipped["represented"] - 1.0) < 1e-9, (legacy["represented"], clipped["represented"])
assert abs(legacy["mean"] - 10.0) < 1e-9 and abs(clipped["mean"] - 10.0) < 1e-9
# coverage below 70 % of the window or fewer than 5 samples inside: not eligible under the clipped rule
sparse = [(float(t), 10.0) for t in range(300, 400, 10)]
assert th.screened_mean(sparse, 0.0, 600.0, 180.0, clip=True) is None
few = [(300.0, 1.0), (330.0, 1.0), (360.0, 1.0), (390.0, 1.0)]
assert th.screened_mean(few, 100.0, 400.0, 100.0, clip=True) is None
# the module switch defaults to the registered rule (the permanent 717 control relies on it)
assert th.CLIP_WINDOW is False

# ---- item 1: strict unlogged units
odo, spd = [], []
t, k = 1000.0, 100.0
for i in range(5):                                                           # 4 steps of 0.3 km in 30 s = 36 km/h, 1.2 km: strict unit
    odo.append((t, k)); spd.append((t, 36.0)); t += 30.0; k += 0.3
odo.append((t, k)); spd.append((t, 36.0))
t2, k2 = 5000.0, k
for i in range(5):                                                           # second unit, overlapping a drive window
    odo.append((t2, k2)); spd.append((t2, 36.0)); t2 += 30.0; k2 += 0.3
odo.append((t2, k2)); spd.append((t2, 36.0))
master = [{"t0": 5000.0 - 20.0, "t1": 5200.0}]
u = mu.strict_unlogged_units(odo, spd, master)
assert len(u) == 1 and abs(u[0][2] - 1.5) < 1e-9 and u[0][0] == 1000.0, u        # 5 steps of 0.3 km; only the unit outside every padded drive window

# ---- Director C2 (M930a): under the window rule no drive of the registered live result has a coverage ratio above 1 (the registered rule reaches 1.318)
import csv
_p = os.path.join(HERE, "..", "..", "analyses", "M734_ambient_drives.csv")
if os.path.exists(_p):
    with open(_p, encoding="utf-8", newline="") as _fh:
        _r = [float(x["represented_180"]) for x in csv.DictReader(_fh) if x.get("represented_180") not in (None, "")]
    assert _r and max(_r) <= 1.0 + 1e-9, max(_r)
print("OK test_m930a_window_and_units")
