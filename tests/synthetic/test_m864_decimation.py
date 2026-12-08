"""M864 known-answer tests (synthetic only): the thinning rule, the analytic window-mean loss of a pulse, identity, and the pairing rule of b."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as DD


def test_thin_series_rank_rule():
    v = [1.0, np.nan, 2.0, 3.0, np.nan, 4.0, 5.0]                         # non-missing at rows 0, 2, 3, 5, 6 with ranks 0..4
    a = DD.thin_series(v, 2, 0); b = DD.thin_series(v, 2, 1)
    assert [i for i in range(7) if not np.isnan(a[i])] == [0, 3, 6] and [i for i in range(7) if not np.isnan(b[i])] == [2, 5]
    assert [i for i in range(7) if not np.isnan(DD.thin_series(v, 3, 2)[i])] == [3]
    assert len(a) == 7                                                      # every row kept


def test_thin_frame_columns_independent_gps_and_time_untouched():
    df = pd.DataFrame({"time": np.arange(6.0), "Latitude": np.arange(6.0), "I": [1.0, 2, 3, 4, 5, 6], "V": [np.nan, 1, 2, 3, 4, 5]})
    d = DD.thin_frame(df, 2, 0)
    assert list(d["time"]) == list(df["time"]) and list(d["Latitude"]) == list(df["Latitude"])
    assert [i for i in range(6) if not np.isnan(d["I"][i])] == [0, 2, 4] and [i for i in range(6) if not np.isnan(d["V"][i])] == [1, 3, 5]    # each column ranked on its own samples
    assert DD.thin_frame(df, 1, 0) is df and len(d) == 6


def brute(ts, P, W):
    g = np.arange(ts[0], ts[-1] + 1e-9, 0.001)
    Pf = np.interp(g, ts, P)
    c = np.concatenate([[0.0], np.cumsum((Pf[1:] + Pf[:-1]) / 2 * 0.001)])
    n = int(round(W / 0.001))
    m = (c[n:] - c[:-n]) / W
    return float(m.max()), float(m.min())


def test_pulse_analytic_peak_and_decimation_loss():
    ts = np.arange(0.0, 60.0, 1.0); P = np.maximum(0.0, 100.0 * (1 - np.abs(ts - 30.0) / 10.0))
    nat, _ = DD.extremes_from_stream(ts, P, (5,))
    mx, mn = brute(ts, P, 5)
    assert abs(nat[5][0] - max(0, mx)) < 2e-3 and nat[5][2] is True
    for f, p in ((2, 0), (2, 1), (3, 0), (3, 1), (3, 2)):
        d, _ = DD.extremes_from_stream(ts[p::f], P[p::f], (5,))
        bx, _ = brute(ts[p::f], P[p::f], 5)
        assert abs(d[5][0] - max(0, bx)) < 2e-3, (f, p)                       # the exact extremum of the thinned piecewise-linear signal
    lost = DD.extremes_from_stream(ts[1::2], P[1::2], (5,))[0][5][0]         # phase 1 drops the peak sample at t = 30
    assert lost < nat[5][0]


def test_identity_gives_zero_b_and_unsupported_drive_counts_zero():
    files = ["a", "b", "c"]
    native = {f: {5: (float(10 + i), float(i), True)} for i, f in enumerate(files)}
    same = {k: {f: native[f] for f in files} for k in DD.VARIANTS_FAST}
    base, b = DD.aggregate(native, same, (5,))
    assert all(v == 0.0 for cell in b.values() for v in cell.values())
    half = {k: {f: (native[f] if f != "c" else {5: (0.0, 0.0, False)}) for f in files} for k in DD.VARIANTS_FAST}      # drive c has no eligible segment after thinning
    base2, b2 = DD.aggregate(native, half, (5,))
    assert b2[(5, "discharge")][50] > 0 and abs(b2[(5, "discharge")][50] - (np.percentile([10, 11, 12], 50) - np.percentile([10, 11, 0], 50))) < 1e-9


def test_b_is_max_over_f_of_mean_over_phases():
    files = ["a", "b"]
    native = {"a": {5: (10.0, 0.0, True)}, "b": {5: (10.0, 0.0, True)}}
    var = {(2, 0): {f: {5: (9.0, 0.0, True)} for f in files}, (2, 1): {f: {5: (7.0, 0.0, True)} for f in files},
           (3, 0): {f: {5: (9.5, 0.0, True)} for f in files}, (3, 1): {f: {5: (9.5, 0.0, True)} for f in files}, (3, 2): {f: {5: (9.5, 0.0, True)} for f in files}}
    _, b = DD.aggregate(native, var, (5,))
    assert abs(b[(5, "discharge")][50] - 2.0) < 1e-12                          # f=2: mean(1, 3) = 2; f=3: 0.5; max = 2


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m864_decimation ({n} tests)")
