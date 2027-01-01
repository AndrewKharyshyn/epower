"""M1031 known-answer tests: the week-block and 1 s shift flags of a power-map cell, and the month-implied residual of the closure term."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd

import compute_summary_arrays as C
import m1005_companions as M


def cell(days, value, lag, lead):
    rows = [{"day": d, "soc": 60.0, "speed": 40.0, "netKw": value, "netLag": lag, "netLead": lead} for d in days for _ in range(12)]
    return pd.DataFrame(rows)


def main():
    prim = {"values": [[5.0]], "lo": [[4.0]], "hi": [[6.0]]}
    days = [str(d.date()) for d in pd.date_range("2026-06-01", periods=12, freq="7D")]
    f = C._soc_map_cell_flags(cell(days, 5.0, 5.4, 4.8), prim, [60.0], [40.0], 2.5, 5.0, nb=200)
    assert f["nWeeks"] == [[12]] and f["weekSensitive"] == [[False]] and f["timing"] == [["stable"]] and f["lagKw"] == [[5.4]]
    f = C._soc_map_cell_flags(cell(days, 5.0, 6.5, 5.0), prim, [60.0], [40.0], 2.5, 5.0, nb=200)
    assert f["timing"] == [["sensitive"]] and f["counts"]["timingSensitive"] == 1          # change above half the interval width
    assert f["counts"]["signReversed"] == 0
    f = C._soc_map_cell_flags(cell(days, 5.0, -0.5, 5.0), prim, [60.0], [40.0], 2.5, 5.0, nb=200)
    assert f["counts"]["signReversed"] == 1 and f["counts"]["timingSensitive"] == 1
    f = C._soc_map_cell_flags(cell(days, 5.0, float("nan"), 5.0), prim, [60.0], [40.0], 2.5, 5.0, nb=200)
    assert f["timing"] == [["notComparable"]] and f["counts"]["notComparable"] == 1
    f = C._soc_map_cell_flags(cell(days[:3], 5.0, 5.0, 5.0), prim, [60.0], [40.0], 2.5, 5.0, min_days=1, nb=200)
    assert f["weekSensitive"] == [[None]] and f["counts"]["fewWeeks"] == 1                 # below 4 weeks: not assessed
    # N08: two months, the first with a residual equal to +0.1 A for one month of its own, the second -0.1 A; pooled zero
    rows = []
    for month, sign in (("06", 1.0), ("07", -1.0)):
        for k in range(12):
            rows.append({"date": "2026-%s-%02d" % (month, k + 1), "integr_time_h": 1.0, "duration_s": 3600.0, "V_pack_median": 350.0, "f_domain_2p": False,
                         "energy_residual_kwh": sign * 0.035, "energy_residual_kwh_corr2p": sign * 0.035, "soc_start": 60.0, "soc_end": 61.0})
    r = M.monthly_residual(pd.DataFrame(rows), {"offsetUncertainty": {"pointEstimateA": 0.0}})
    assert [x["impliedA"] for x in r["rows"]] == [0.1, -0.1] and r["rows"][0]["netSocChangePct"] == 12.0 and r["rows"][0]["ci95A"] == [0.1, 0.1]
    try:
        M.monthly_residual(pd.DataFrame(rows), {"offsetUncertainty": {"pointEstimateA": 0.5}})
    except SystemExit:
        pass
    else:
        raise AssertionError("the gate must stop when the pooled term does not reproduce the solve")
    print("PASS test_m1031_uncertainty")


if __name__ == "__main__":
    main()
