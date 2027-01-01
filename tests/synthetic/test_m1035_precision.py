"""M1035 known-answer test of the energy rule used for the precision figures."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd

import m1035_precision as P


def main():
    t = pd.date_range("2026-06-01 10:00:00", periods=3601, freq="1s")
    volt = pd.DataFrame({"t": t, "V": 360.0})
    cur = pd.DataFrame({"t": t, "v": -10.0})                       # 10 A discharge (logger is charge-positive)
    r = P.integrate(cur, volt)
    # the first step takes the previous power as zero (pipeline rule), so one half step is missing
    assert abs(r["net"] - (3.6 - 0.5 * 3.6 / 3600)) < 1e-9 and abs(r["gross"] - r["net"]) < 1e-9
    assert abs(P.OFFSET_A * r["kVh"] - 0.072) < 1e-9               # 0.2 A x 360 V x 1 h
    swing = pd.DataFrame({"t": t[:3], "v": [0.0, -10.0, 10.0]})
    s = P.integrate(swing, volt.iloc[:3])
    assert s["gross"] > abs(s["net"])                              # a sign crossing does not cancel in gross
    print("PASS test_m1035_precision")


if __name__ == "__main__":
    main()
