"""M1028 known-answer tests: band edges, the hold rule with its unknown remainder, and the three placements of a drive's seconds."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np

import m1028_temp_hours as H


def main():
    assert [H.band_of(x) for x in (9.9, 10.0, 24.9, 25.0, 35.0)] == ["lt10", "10to25", "10to25", "25to35", "ge35"]
    # first reading at 20 s; 30 s step; a 200 s gap held for 60 s only; last reading cut at the drive end
    sec, unk = H.held([20.0, 50.0, 250.0], [9.0, 20.0, 36.0], 280.0, 60.0)
    assert sec == {"lt10": 30.0, "10to25": 60.0, "25to35": 0.0, "ge35": 30.0}, sec
    assert unk["beforeFirst"] == 20.0 and unk["gapRemainder"] == 140.0
    assert H.n_bands([20.0, 50.0, 250.0], [9.0, 20.0, 36.0], 280.0, 60.0) == 1
    assert H.n_bands([20.0, 50.0, 250.0], [9.0, 20.0, 36.0], 280.0, None) == 3
    rows = [({"file": "a", "date": "d", "total": 280.0, "avg": 20.0, "readings": (np.array([20.0, 50.0, 250.0]), np.array([9.0, 20.0, 36.0]), 280.0)}, None),
            ({"file": "b", "date": "d", "total": 100.0, "avg": float("nan"), "readings": None}, "channelAbsent")]
    a, b = H.seconds(rows, 60.0)
    assert a["time"]["unknown"] == 160.0 and a["average"]["10to25"] == 280.0
    assert a["matched"]["10to25"] == 120.0 and a["matched"]["unknown"] == 160.0
    assert b["time"]["unknown"] == 100.0 and b["average"]["unknown"] == 100.0 and b["causes"]["channelAbsent"] == 100.0
    assert H.AE.QS[-1] == "h_unknown" and H.AE.FIELDS[-1] == "b_unknown"
    print("PASS test_m1028_temp_hours")


if __name__ == "__main__":
    main()
