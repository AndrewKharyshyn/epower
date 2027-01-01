"""M1027 known-answer tests: drive units and the censored median, all-censored cells print no number, support floors, utilisation shares."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd

import m1027_input_limit as L


def units(values, seconds=120.0):
    return pd.DataFrame([{"day": "d%02d" % (i % 12), "file": "f%d" % i, "value": v, "seconds": seconds, "hist": {"%.2f" % v: seconds}} for i, v in enumerate(values)])


def main():
    assert L.soc_label(39.9) == "<40" and L.soc_label(55) == "55-60" and L.soc_label(100) == "72-100"
    # 30 % censored: the median of all units is the true median, not affected by the censoring
    low = np.linspace(30.0, 50.0, 70)
    c = L.unit_cell(units(list(low) + [63.75] * 30), nboot=300)
    assert c["status"] == "supported" and c["shareAtMaximum"]["estimate"] == 0.3
    assert abs(c["medianKw"]["estimate"] - round(float(np.median(np.concatenate([low, [63.75] * 30]))), 2)) < 1e-9 and c["medianKw"]["estimate"] < 50
    assert not c["classDisagrees"]
    # mostly censored: no number
    c = L.unit_cell(units([63.75] * 60 + [40.0] * 20), nboot=300)
    assert c["medianKw"] == "at the logged maximum"
    # floors: short units are dropped, few drives are not shown
    assert L.unit_cell(units([40.0] * 20, seconds=30.0), nboot=50)["status"] == "not shown"
    assert L.unit_cell(units([40.0] * 5, seconds=600.0), nboot=50)["status"] == "not shown"
    # utilisation: planted shares
    rows = pd.DataFrame({"day": ["d%02d" % (i % 12) for i in range(1200)], "file": ["f%d" % (i % 20) for i in range(1200)],
                         "ratio": np.tile([0.2, 0.5, 0.9, 0.3], 300), "w": np.ones(1200)})
    u = L.util_cell(rows, nboot=200)
    assert u["status"] == "supported" and abs(u["shareAbove0.8"]["estimate"] - 0.25) < 1e-9 and u["shareAbove1.0"] == "none observed", u
    assert abs(u["medianRatio"]["estimate"] - 0.3) < 0.006
    print("PASS test_m1027_input_limit")


if __name__ == "__main__":
    main()
