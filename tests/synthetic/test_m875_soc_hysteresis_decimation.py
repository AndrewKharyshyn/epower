#!/usr/bin/env python3
"""M875 (spec Rev 2 R5): known answers of the thinning of the socHysteresis frames: a planted engine start at a known SoC and time, exact thinning, the forward-fill filling a gap only within 5 s, a bridged transition and the identity at f = 1."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import compute_summary_arrays as C
import powerduration_decimation as PDD
import soc_hysteresis_decimation as X

SOC = "[BMS] HV State of charge (%)"
SPD = "[VCM] Vehicle Speed (km/h)"


def frame(t_s, soc, spd, rpm):
    stamps = ["%02d:%02d:%06.3f" % (8, int(s // 60), s % 60) for s in t_s]
    return pd.DataFrame({"time": stamps, SOC: np.array(soc, float), SPD: np.array(spd, float), C._BUFIMP_RPM_COL: np.array(rpm, float)})


def main():
    t = np.arange(0.0, 40.0, 1.0)
    rpm = np.where(t < 20, 0.0, 1500.0)                       # one planted start at t = 20 s
    fr = frame(t, np.full(len(t), 60.0), np.full(len(t), 50.0), rpm)
    res = C._soc_hysteresis_transitions(fr)
    ars, aro = res
    assert int(ars["isStart"].sum()) == 1 and abs(float(ars[ars["isStart"]]["soc"].iloc[0]) - 60.0) < 1e-9
    # (i) exact thinning (rank k mod f = p among the non-missing samples)
    th = PDD.thin_frame(fr, 2, 1)
    assert int(th[C._BUFIMP_RPM_COL].notna().sum()) == 20 and list(th.index[th[C._BUFIMP_RPM_COL].notna()]) == list(range(1, 40, 2))
    # the forward-fill (limit 5 s) fills the removed seconds of the 1 Hz grid, so the thinned grid still holds the planted start
    d_thin = X._transitions_diag(C, th)
    d_nat = X._transitions_diag(C, fr)
    assert d_nat["valid"] == 40 and d_nat["bridged"] == 0 and len(d_nat["trans"]) == 1
    assert len(d_thin["trans"]) == 1 and abs(d_thin["trans"][0] - d_nat["trans"][0]) <= 2.0
    # (ii) a gap above the 5 s forward-fill limit is not filled: rpm samples at t = 0..9 and 20..39 (a 10 s hole) leave dropped grid seconds
    keep = [i for i in range(40) if not (10 <= i < 20)]
    fr2 = frame(t[keep], np.full(len(keep), 60.0), np.full(len(keep), 50.0), rpm[keep])
    g2 = C._soc_hysteresis_grid(fr2).dropna(subset=["rpm", "soc"])
    assert len(g2) < 40 and len(g2) >= 30                      # 5 of the 10 hole seconds are filled, 5 are dropped
    # (iii) a bridged transition: the transition across the hole is counted as bridged (> 1 s between the retained seconds)
    d_hole = X._transitions_diag(C, fr2)
    assert d_hole["bridged"] == 1 and len(d_hole["trans"]) == 1
    # (iv) identity at f = 1
    assert PDD.thin_frame(fr, 1, 0) is fr
    print("OK test_m875_soc_hysteresis_decimation")


if __name__ == "__main__":
    main()
