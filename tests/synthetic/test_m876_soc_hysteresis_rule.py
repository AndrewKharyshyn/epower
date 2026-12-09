#!/usr/bin/env python3
"""M876 (analyses/M876_spec.md Rev 2): the legacy socHysteresis block reads the ONE engine On/Off rule (rpm > 400, strict). Known answers on a hand-built 1 Hz series (exactly 400 is off, 401 is on,
the former gate 500 only through the named sensitivity constant), the methodology string follows the gate, and the constant equals the rule."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import compute_summary_arrays as C
import engine_on_rule as R

SOC = "[BMS] HV State of charge (%)"
SPD = "[VCM] Vehicle Speed (km/h)"


def frame(rpm):
    t = np.arange(len(rpm), dtype=float)
    stamps = ["%02d:%02d:%06.3f" % (8, int(s // 60), s % 60) for s in t]
    return pd.DataFrame({"time": stamps, SOC: np.full(len(rpm), 60.0), SPD: np.full(len(rpm), 50.0), C._BUFIMP_RPM_COL: np.array(rpm, float)})


def n_starts(fr, gate=None):
    ars, aro = C._soc_hysteresis_transitions(fr, gate)
    return int(ars["isStart"].sum()), int(aro["isStop"].sum())


def main():
    # 1. the constants: the former gate is a NAMED constant, the default is the rule
    assert R.THRESHOLD_RPM == 400.0 and C.SOCHYST_FORMER_RPM == 500
    import inspect
    assert inspect.signature(C._soc_hysteresis_transitions).parameters["engine_on_rpm"].default is None
    assert inspect.signature(C._soc_hysteresis_summary).parameters["engine_on_rpm"].default is None
    # 2. known answers (1 Hz): 0 0 | 400 | 0 | 401 401 | 0 | 501 501 | 0 ; exactly 400 is off, 401 and 501 are on at the rule
    fr = frame([0, 0, 400, 0, 401, 401, 0, 501, 501, 0, 0, 0])
    assert n_starts(fr) == (2, 2), n_starts(fr)                              # default = the rule: starts at 401 and 501
    assert n_starts(fr, 400.0) == n_starts(fr)                               # explicit 400 equals the default
    assert n_starts(fr, C.SOCHYST_FORMER_RPM) == (1, 1), n_starts(fr, 500)   # the former gate keeps only 501
    assert n_starts(frame([0, 0, 400, 400, 400, 0, 0])) == (0, 0)            # strict: a run at exactly 400 never starts
    # 3. the methodology string follows the gate (so the explicit-500 regression reproduces the stored former text exactly)
    rpm = [0, 0, 0, 450, 450, 450, 0, 0, 0, 600, 600, 0, 0, 0] * 3
    fr3 = frame(rpm)
    dm = pd.DataFrame({"file": ["x.csv"]})
    loader = lambda fn: fr3
    b400 = C._soc_hysteresis_summary(dm, frame_loader=loader)
    b500 = C._soc_hysteresis_summary(dm, frame_loader=loader, engine_on_rpm=C.SOCHYST_FORMER_RPM)
    assert "engine-on = rpm>400)" in b400["methodology"] and "engine-on = rpm>500)" in b500["methodology"], (b400["methodology"][:120], b500["methodology"][:120])
    assert b400["nStarts"] == 6 and b500["nStarts"] == 3                    # the 450 rpm runs are on at the rule and off at the former gate; the 600 rpm runs are on at both
    print("OK test_m876_soc_hysteresis_rule")


if __name__ == "__main__":
    main()
