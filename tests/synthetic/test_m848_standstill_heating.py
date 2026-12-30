"""M848 known answers: segment cutting, the 2-readings window rule and the ratio-of-sums rate."""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m848_standstill_heating as M  # noqa: E402


def ok(name, cond):
    assert cond, name
    print("  ok:", name)


def ch(t, speed, rpm):
    return {"speed": (np.asarray(t, float), np.asarray(speed, float)), "rpm": (np.asarray(t, float), np.asarray(rpm, float))}


t = np.arange(0.0, 301.0)
ok("one stationary engine-on run is one segment", M.segments(ch(t, np.zeros(301), np.full(301, 900))) == [(0.0, 300.0)])
speed = np.zeros(301)
speed[150] = 5.0
ok("a speed excursion cuts the run", M.segments(ch(t, speed, np.full(301, 900))) == [(0.0, 149.0), (151.0, 300.0)])
ok("engine off gives no segment", M.segments(ch(t, np.zeros(301), np.full(301, 0))) == [])
gappy = np.concatenate([np.arange(0.0, 131.0), np.arange(150.0, 301.0)])
ok("a gap over 10 s cuts the run", M.segments(ch(gappy, np.zeros(gappy.size), np.full(gappy.size, 900))) == [(0.0, 130.0), (150.0, 300.0)])

probe = (np.array([1.0, 2.0, 298.0, 299.0]), np.array([5.0, 5.0, 6.0, 6.0]))
ok("two readings in each end window are accepted", M.windows({p: probe for p in M.PROBES}, 0.0, 300.0, 30.0) is not None)
thin = dict({p: probe for p in M.PROBES}, T4=(np.array([1.0, 298.0, 299.0]), np.array([5.0, 6.0, 6.0])))
ok("one reading in a window excludes the segment", M.windows(thin, 0.0, 300.0, 30.0) is None)

rows = [{"file": f"f{i}", "day": f"d{i}", "dur": 630.0, "dt": 600.0, "dT": 1.0 + (i % 2), "dT1": 1.0} for i in range(10)]
e = M.estimate(rows)
ok("rate is the ratio of sums per 10 minutes", abs(e["rateCPer10Min"] - 1.5) < 1e-9 and e["drives"] == 10 and e["days"] == 10)
ok("interval brackets the estimate and leave-one-day-out has one value per day", e["ci95"][0] <= 1.5 <= e["ci95"][1] and len(e["leaveOneDayOut"]) == 10)
print("test_m848_standstill_heating: OK")
