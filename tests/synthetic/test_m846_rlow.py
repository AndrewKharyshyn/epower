#!/usr/bin/env python3
"""M846 Rev 2.1: known answers of tools/reverse_rlow.py on synthetic aligned arrays (planted reverse manoeuvre, forward launch, creep, truncated edge, short stop)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import reverse_rlow as R

TAU = 45.0


def arr(v, T, dt=1.0, rpm=0.0, I=0.0, duration=None):
    v = np.array(v, float)
    n = len(v)
    return {"ts": np.arange(n) * dt, "T": np.array(T, float), "v": v, "rpm": np.full(n, rpm), "I": np.full(n, I), "duration": duration if duration is not None else (n - 1) * dt, "speedSource": "VCM"}


def kinds(a, **p):
    return [e["kind"] for e in R.episodes(a, TAU, p)]


def main():
    # reverse manoeuvre at the drive start: rising speed with negative torque, then a stop
    v = [0, 0, 0, 2, 4, 6, 5, 3, 0, 0, 0]
    rev = arr(v, [0, 0, 0, -80, -90, -85, 10, 20, 0, 0, 0])
    assert kinds(rev) == ["rlow"], kinds(rev)
    e = R.episodes(rev, TAU)[0]
    assert e["edge"] is True and e["nUp"] == 3 and abs(e["shareNeg"] - 1.0) < 1e-12 and e["truncated"] is False
    # the same speed profile with positive torque is a forward launch (placebo)
    fwd = arr(v, [0, 0, 0, 80, 90, 85, -10, -20, 0, 0, 0])
    assert kinds(fwd) == ["placebo"]
    # creep: torque inside +-tau0 is neither
    assert kinds(arr(v, [0, 0, 0, 10, 12, 9, 0, 0, 0, 0, 0])) == ["other"]
    # fewer than 3 rising samples: not R-LOW
    assert kinds(arr([0, 0, 0, 3, 6, 4, 0, 0, 0], [0, 0, 0, -80, -80, 0, 0, 0, 0])) == ["other"]
    # the drive starts moving at 8 km/h: edge-truncated (no standstill, speed above 1 km/h at the first row)
    tr = arr([8, 10, 12, 8, 0, 0, 0], [-80, -80, -80, 0, 0, 0, 0])
    es = R.episodes(tr, TAU)
    assert es and es[0]["truncated"] is True
    # a stop shorter than the standstill duration does not bound an episode (stand = 2 s, stop of 1 s)
    short = arr([0, 0, 0, 3, 6, 9, 6, 3, 0, 4, 7, 0, 0, 0], [0, 0, 0, -80, -80, -80, 0, 0, 0, -80, -80, 0, 0, 0])
    assert len(R.episodes(short, TAU, {"stand": 2.0})) <= 1
    # speed cap: vmax above the cap is not an episode
    assert kinds(arr([0, 0, 0, 10, 20, 30, 20, 10, 0, 0, 0], [0, 0, 0, -80, -80, -80, 0, 0, 0, 0, 0])) == []
    # C1 current sign: engine-off rising samples discharge relative to the standstill baseline
    a = arr(v, [0, 0, 0, -80, -90, -85, 10, 20, 0, 0, 0], rpm=0.0)
    a["I"] = np.array([-1, -1, -1, -41, -41, -41, -1, -1, -1, -1, -1], float)       # I negative = discharge (Id = -I): +40 A over a 1 A baseline
    c1 = R.episodes(a, TAU)[0]["c1"]
    assert abs(c1 - 40.0) < 1e-9, c1
    print("OK test_m846_rlow")


if __name__ == "__main__":
    main()
