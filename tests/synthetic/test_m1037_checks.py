"""M1037 known-answer test: the supported engine-off second rule agrees with the onset rule of M1005 and with hand-built samples."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np

import engine_start_rate as ESR
import m1037_checks as M


def main():
    ts = np.array([0.5, 1.5, 6.5, 7.5, 8.2, 8.8])
    rv = np.array([0.0, 0.0, 0.0, 900.0, 0.0, 0.0])
    grid = np.arange(0.0, 11.0)
    off = M.off_seconds(ts, rv, grid)
    # s0, s1 fresh; s2: sample 1.5 is 1.5 s old at t=3; s3..s5 stale (>2 s); s6 fresh; s7 has a sample above the threshold; s8 fresh; s9 sample 8.8 is 1.2 s old; s10 is 2.2 s old
    assert off.tolist() == [True, True, True, False, False, False, True, False, True, True, False]
    for j in range(1, len(grid)):
        assert (ESR.support_class(ts, rv, grid, j, 1) == "supported") == bool(off[j - 1]), j
    rng = np.random.default_rng(1)
    ts = np.sort(rng.uniform(0, 300, 120))
    rv = rng.choice([0.0, 300.0, 1200.0], 120)
    grid = np.arange(0.0, 300.0)
    off = M.off_seconds(ts, rv, grid)
    assert all((ESR.support_class(ts, rv, grid, j, 1) == "supported") == bool(off[j - 1]) for j in range(1, 300))
    b = M.block(0.5, 0.0, 1.0, 10, 5)
    assert b["includesZero"] and b["absSlopeOverHalfWidth"] == 1.0
    print("PASS test_m1037_checks")


if __name__ == "__main__":
    main()
