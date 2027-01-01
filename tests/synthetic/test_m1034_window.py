"""M1034 (M852 section 28): common window by drive start, tail listing, and full-month km weights."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd

import allyear_mix as A


def main():
    span = ["2026-05-10T12:00:00+03:00", "2026-12-27T11:34:39+02:00"]
    files = ["20260511_080000.csv", "2026-12-27_10-45-00.csv", "2026-12-27_11-40-00.csv", "20261228_090000.csv"]
    sc = pd.DataFrame({"file": files, "date": ["2026-05-11", "2026-12-27", "2026-12-27", "2026-12-28"], "drive_type": ["urban", "highway", "highway", "urban"],
                       "distance_km": [10.0, 165.0, 50.0, 5.0], "ens_outlier_v2": [False] * 4})
    inside, tail = A.split_window(sc, span)
    assert list(inside["file"]) == files[:2], "a drive crossing the end is kept whole"
    t = A.tail_block(tail)
    assert t["drives"] == 2 and t["km"] == 55.0 and t["lastDate"] == "2026-12-28" and t["kmByClass"]["highway"] == 50.0 and t["holdsASupportedMonth"] is False
    end = A.datetime.datetime.fromisoformat(span[1])
    m = pd.DataFrame({"file": files, "duration_s": [60.0, 7200.0, 60.0, 60.0]})
    assert A.crossing_files(m, end) == {files[1]} and A.crossing_files(m.assign(duration_s=60.0), end) == set()
    m.loc[0, "duration_s"] = 3e7
    assert A.crossing_files(m, end) == {files[0], files[1]}
    j = {"exportSpanKyiv": span, "months": [{"month": "2026-05", "obdKm": 220.0, "cloudOutsideKm": 22.0}, {"month": "2026-07", "obdKm": 300.0, "cloudOutsideKm": 10.0}]}
    m = A.pooled_months(j)
    assert abs(m[5][0] - 220.0 * 31 / 22) < 1e-9 and abs(m[5][1] - 22.0 * 31 / 22) < 1e-9, "a partial month is rescaled to its full length"
    assert m[7][:2] == (300.0, 10.0)
    print("PASS test_m1034_window")


if __name__ == "__main__":
    main()