#!/usr/bin/env python3
"""M868: known answers of tools/peak_temp_decimation.py on synthetic inputs (bracket definition, derive rule, bootstrap guard)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import peak_temp_decimation as P


def main():
    # b = max over f of the mean over phases of |native - value|
    per = {(2, 0): 9.0, (2, 1): 13.0, (3, 0): 10.0, (3, 1): 10.0, (3, 2): 10.0}
    assert abs(P._bracket(per, 10.0) - 2.0) < 1e-12          # f = 2: mean(1, 3) = 2 ; f = 3: 0
    assert P._bracket({(2, 0): None}, 1.0) is None and P._bracket({(2, 0): 1.0}, None) is None
    # derive: a record that is not ok has tier none and no value; a late-tier record carries the 10 s value
    assert P.derive({"ok": False}) == {"ok": False, "tier": "none", "acTier": "none"}
    r = {"ok": True, "peakKwRebuilt": -30.0, "peakDisRebuilt": 40.0, "ageKwS": 5.0, "T1AtPeakKw": None, "T1AtPeakKw_10s": 21.0, "tPeakI": "t", "ageI_any": 0.5, "T1AtPeakI": 20.0, "ageDisS": 0.4, "T1AtPeakDis": 22.0}
    d = P.derive(r)
    assert d["tier"] == "late" and d["x"] == 21.0 and d["acTier"] == "cotimed" and d["acX"] == 20.0 and d["kw"] == -30.0
    r["ageKwS"] = 11.0
    assert P.derive(r)["tier"] == "none" and P.derive(r)["x"] is None
    # bootstrap guard: fewer than MIN_DAYS clusters gives no interval
    b = P._boot_signed([1.0, 2.0, 3.0], ["a", "a", "b"])
    assert b["ci95"] is None and b["median"] == 2.0 and b["nDays"] == 2
    b = P._boot_signed(list(range(10)), list("abcde") * 2)
    assert b["ci95"] is not None and b["nDays"] == 5
    # thinning rule shared with M864: rank k mod f == p among the non-missing samples
    import numpy as np
    out = P.PDD.thin_series([1, np.nan, 2, 3, 4, 5], 2, 1)
    assert [x for x in out if x == x] == [2.0, 4.0]      # ranks 1 and 3 of the five non-missing samples
    print("OK test_m868_peak_temp_decimation")


if __name__ == "__main__":
    main()
