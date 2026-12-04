"""M831 C1: known-answer test of the winter v2 support counting (planted frame)."""
import os, sys
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import winter_v2_support as s  # noqa: E402


def frame(rows):
    return pd.DataFrame(rows, columns=["key", "day", "Tlo_min"]).assign(h_lt0=lambda d: (d["Tlo_min"] < 0) * 60.0 / 3600.0)


def test_cells_and_floor():
    # 10 drives below 0 on 5 days (2 per day): sub-zero cell meets floor; window includes -5 and 3 inclusive, excludes -5.1 and 3.1
    rows = [("a%d" % i, "2026-12-%02d" % (1 + i // 2), -1.0) for i in range(10)]
    rows += [("w1", "2026-12-20", -5.0), ("w2", "2026-12-21", 3.0), ("w3", "2026-12-22", -5.1), ("w4", "2026-12-23", 3.1)]
    amb = {"a%d" % i: 5.0 for i in range(10)}
    amb.update({"w1": 20.0, "w2": 19.9})
    c = s.counts(frame(rows), amb)
    assert c["subZeroCell"] == {"nDrives": 12, "nDays": 7, "meetsFloor": True}
    assert c["probeWindowCell"] == {"nDrives": 12, "nDays": 7, "meetsFloor": True}
    assert c["ambientBelow20Cell"] == {"nDrives": 11, "nDays": 6, "meetsFloor": True}
    assert c["curvatureArmed"] is True


def test_below_floor_is_not_armed():
    # 9 drives on 5 days, and 10 drives on 4 days: neither meets the 10 / 5 floor
    r9 = [("b%d" % i, "2026-12-%02d" % (1 + i // 2), -2.0) for i in range(9)]
    c = s.counts(frame(r9), {})
    assert c["subZeroCell"]["nDrives"] == 9 and c["subZeroCell"]["nDays"] == 5 and not c["curvatureArmed"]
    r10 = [("c%d" % i, "2026-12-%02d" % (1 + i // 3), -2.0) for i in range(10)]
    c = s.counts(frame(r10), {})
    assert c["subZeroCell"]["nDays"] == 4 and not c["subZeroCell"]["meetsFloor"]
    assert "not estimable" in c["status"]


if __name__ == "__main__":
    test_cells_and_floor()
    test_below_floor_is_not_armed()
    print("ok")
