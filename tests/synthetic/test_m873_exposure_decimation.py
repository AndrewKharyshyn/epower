#!/usr/bin/env python3
"""M873 (spec Rev 2 R5): known answers of tools/exposure_decimation.py: exact thinning, interval-cap clipping lengthening under thinning, an alternating I/V pairing loss, the identity at f = 1 and the restore of the scoped substitution."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import compute_drive_summary_v6 as D
import exposure_vector as EV
import exposure_decimation as X
import powerduration_decimation as PDD


def main():
    # (i) exact thinning: rank k mod f = p among the non-missing samples
    v = np.array([1, np.nan, 2, 3, 4, 5, 6.0])
    assert [x for x in PDD.thin_series(v, 3, 1) if x == x] == [2.0, 5.0]
    # (ii) interval-cap clipping lengthens under thinning: constant charge current sampled every 3 s, then every 6 s (above the 5 s cap)
    t = np.array([0.0, 3.0, 6.0, 9.0, 12.0])
    nat = EV.bin_drive(t, np.full(5, -60.0), np.array([]), np.array([]), dt_cap_h=D.DT_CAP_S / 3600.0)
    thin = EV.bin_drive(t[::2], np.full(3, -60.0), np.array([]), np.array([]), dt_cap_h=D.DT_CAP_S / 3600.0)
    assert abs(nat["hours"].sum() - 12.0 / 3600.0) < 1e-12 and abs(thin["hours"].sum() - 10.0 / 3600.0) < 1e-12     # 12 s native, 2 x 5 s after the cap
    # (iii) alternating pairing loss: V present on rows 0, 1, 4, 5 only; thinning by f = 2 keeps rows 0 and 4 of V and rows 0, 2, 4, 6 of I
    rows = np.arange(8.0)
    t0 = pd.Timestamp("1900-01-01")
    I = pd.DataFrame({"t": [t0 + pd.Timedelta(seconds=float(s)) for s in rows], "v": np.arange(8.0)})
    Vfull = pd.DataFrame({"t": [t0 + pd.Timedelta(seconds=float(s)) for s in (0, 1, 4, 5)], "v": [300.0] * 4})
    n_nat = len(D._asof(I.copy(), Vfull, "V", D.V_ALIGN_TOL).dropna(subset=["V"]))
    Ik = I.iloc[[0, 2, 4, 6]].reset_index(drop=True)
    Vk = Vfull.iloc[[0, 2]].reset_index(drop=True)
    n_thin = len(D._asof(Ik.copy(), Vk, "V", D.V_ALIGN_TOL).dropna(subset=["V"]))
    assert n_nat == 7 and n_thin == 2, (n_nat, n_thin)
    # (iv) identity at f = 1 and restore of the scoped substitution
    orig = (D._prep_bytes, D.DT_CAP_S, D.V_ALIGN_TOL)
    apply, restore = X._scoped(2, 0, True)
    apply()
    assert D._prep_bytes is not orig[0] and D.DT_CAP_S == orig[1] * 2 and D.V_ALIGN_TOL == "3000ms"
    restore()
    assert (D._prep_bytes, D.DT_CAP_S, D.V_ALIGN_TOL) == orig
    apply, restore = X._scoped(1, 0, True)
    apply()
    assert D._prep_bytes is orig[0] and D.DT_CAP_S == orig[1]                                                        # f = 1 changes nothing
    restore()
    assert (D._prep_bytes, D.DT_CAP_S, D.V_ALIGN_TOL) == orig
    print("OK test_m873_exposure_decimation")


if __name__ == "__main__":
    main()
