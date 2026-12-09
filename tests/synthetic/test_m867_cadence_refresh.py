#!/usr/bin/env python3
"""M867: strata rule and pinned seeds of tools/cadence_refresh.py (known answers on synthetic headers)."""
import os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import cadence_refresh as R


def _write(head):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.csv")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + "\n1,2\n")
    return p


def main():
    a = _write('"SECONDS","[BMS] HV Battery Intake Air Temperature (C)","G01 Cell Voltage  (V)"')
    b = _write('"SECONDS","[VCM] Motor Power Consumption (%)","Latitude"')
    c = _write('"SECONDS","[VCM] Motor Power Consumption (%)","G01 Cell Voltage  (V)"')
    assert R.stratum_of(a) == "A" and R.stratum_of(b) == "B" and R.stratum_of(c) == "B"
    assert R.seed_index("20261103150748") == 20261103150748 % 1000003 and R.seed_index("20261103150748") == R.seed_index("20261103150748")
    pm = [3.0, 1.0, 2.0]
    r = R.interval_match([{"n": 10, "mean": 1.0, "median": 1.0}, {"n": 30, "mean": 2.0, "median": 2.0}], pm)
    assert abs(r["emulatedMeanWeighted"] - 1.75) < 1e-12 and abs(r["slowPoolMean"] - 2.0) < 1e-12 and r["withinFivePercent"] is False
    print("OK test_m867_cadence_refresh")


if __name__ == "__main__":
    main()
