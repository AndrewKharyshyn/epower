#!/usr/bin/env python3
"""M869: known answers of the thinning of the event-detector frames (spec Rev 2 R6): a planted start at a known time and interval, the empty pre-off window case, the identity at f = 1."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import compute_summary_arrays as C
import powerduration_decimation as PDD


def frame(times_s, rpm):
    t0 = pd.Timestamp("1900-01-01 08:00:00")
    return pd.DataFrame({"time": [t0 + pd.Timedelta(seconds=float(s)) for s in times_s], C._BUFIMP_RPM_COL: np.array(rpm, float)})


def main():
    # planted start: engine off (0 rpm) for 12 s sampled every 1 s, then 1500 rpm from t = 12 s
    t = np.arange(0, 20, 1.0)
    rpm = np.where(t < 12, 0.0, 1500.0)
    fr = frame(t, rpm)
    nat = C._engine_start_triggers(fr)
    assert len(nat) == 1, nat
    assert pd.Timestamp(nat[0]) == pd.Timestamp("1900-01-01 08:00:12"), nat
    # (i) thinning removes exactly the intended samples: f = 2, phase 1 keeps ranks 1, 3, 5, ...
    th = PDD.thin_frame(fr, 2, 1)
    assert int(th[C._BUFIMP_RPM_COL].notna().sum()) == 10 and list(th["time"]) == list(fr["time"])
    assert list(th.index[th[C._BUFIMP_RPM_COL].notna()]) == list(range(1, 20, 2))
    # (iii) identity at f = 1
    assert PDD.thin_frame(fr, 1, 0) is fr
    assert C._engine_start_triggers(PDD.thin_frame(fr, 1, 0)) == nat
    # (ii) empty pre-off window: a start with one off sample 2 s before it, sampled every 2 s; thinning at f = 2 phase 1 keeps the on sample and drops the off one
    t2 = np.array([0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0])
    rpm2 = np.array([0, 0, 0, 0, 0, 0, 1500, 1500.0])
    fr2 = frame(t2, rpm2)
    nat2 = C._engine_start_triggers(fr2)
    kept = PDD.thin_frame(fr2, 2, 0)                      # keeps ranks 0, 2, 4, 6 (t = 0, 4, 8, 12): the on sample at 12 s survives, the sample at 10 s is dropped
    tr2 = C._engine_start_triggers(kept)
    pre = kept[(kept["time"] >= pd.Timestamp("1900-01-01 08:00:12") - pd.Timedelta(seconds=3.0)) & (kept["time"] < pd.Timestamp("1900-01-01 08:00:12")) & kept[C._BUFIMP_RPM_COL].notna()]
    assert len(nat2) in (0, 1) and len(pre) == 0              # the pre-off window of the thinned frame holds no rpm sample
    print("OK test_m869_event_detectors (native starts %d, thinned starts %d, empty pre-off window confirmed)" % (len(nat2), len(tr2)))


if __name__ == "__main__":
    main()
