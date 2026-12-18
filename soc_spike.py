"""M390 (analyses/M390_spec.md): single-sample SoC logger-glitch rejection, shared by the per-drive code, the arrays code and the raw frame loader.
Pure numpy/pandas on purpose (drive_raw_cache must not import the heavy per-drive module).

Rule (fixed, M388c + the M390 short-side guard): on the time-ordered SoC samples, sample b with neighbours a (previous) and c (next) is a spike iff
|b - a| >= 20 pp and |b - c| >= 20 pp and |a - c| <= 1.0 pp and, when times are given, min(t_b - t_a, t_c - t_b) <= 5 s (at least one side of the
spike is a short interval: a move of >= 20 pp within 5 s implies about 300 kW on the 2.1 kWh pack, above the motor rating, so it is not a battery state;
SoC is polled about every 1.2 s, median). A spike whose both sides are long gaps is NOT flagged (a genuine excursion hidden by a logging gap stays).
First and last samples are never spikes. A non-monotonic time pair (midnight roll-over of HH:MM:SS strings) fails the guard, i.e. is NOT a spike.
Corpus evidence: 22 SoC intervals exceed 60 s (max 1791 s); the one glitch follows a 45.8 s dropout and returns after 1.6 s.

M919 (analyses/M919_spec.md Rev 2): physical-range quarantine. A SoC sample below 0 or above 100 is not a battery state and is set to missing BEFORE the spike
rule is evaluated on the surviving samples (order: range, then spike on the survivors). 0 and 100 are valid; the first and last samples ARE subject to the range
rule (the spike rule never flags edges). The spike constants and soc_spike_mask are unchanged. Every reader of the SoC PID goes through soc_quarantine_mask /
despike_frame, never a local copy of the rule."""
import numpy as np

SOC_SPIKE_JUMP_PP = 20.0
SOC_SPIKE_NEIGHBOUR_TOL_PP = 1.0
SOC_SPIKE_MAX_GAP_S = 5.0
SOC_PHYS_MIN_PCT = 0.0          # M919: physical range of a state of charge in percent (inclusive bounds are valid)
SOC_PHYS_MAX_PCT = 100.0
SOC_RAW_COL = '[BMS] HV State of charge (%)'

REASON_NONE, REASON_RANGE, REASON_SPIKE = 0, 1, 2


def soc_spike_mask(v, t=None, max_gap_s=SOC_SPIKE_MAX_GAP_S):
    """True where a time-ordered SoC sample is a single-sample spike. v: values; t: optional matching times (datetime64 / Timestamps / seconds)."""
    v = np.asarray(v, dtype=float)
    m = np.zeros(len(v), dtype=bool)
    if len(v) < 3:
        return m
    a, b, c = v[:-2], v[1:-1], v[2:]
    ok = (np.abs(b - a) >= SOC_SPIKE_JUMP_PP) & (np.abs(b - c) >= SOC_SPIKE_JUMP_PP) & (np.abs(a - c) <= SOC_SPIKE_NEIGHBOUR_TOL_PP)
    if t is not None:
        tt = np.asarray(t)
        nat = np.zeros(len(tt), dtype=bool)
        if np.issubdtype(tt.dtype, np.datetime64):
            nat = np.isnat(tt)
            tt = tt.astype('datetime64[ns]').astype('int64') / 1e9          # explicit ns -> s (pandas 3 frames are datetime64[us])
        else:
            tt = tt.astype(float)
            nat = np.isnan(tt)
        dab, dbc = tt[1:-1] - tt[:-2], tt[2:] - tt[1:-1]
        ok &= (dab >= 0) & (dbc >= 0) & (np.minimum(dab, dbc) <= max_gap_s) & ~(nat[:-2] | nat[1:-1] | nat[2:])      # a missing time on any of the three fails the guard
    m[1:-1] = ok
    return m


def soc_range_mask(v):
    """M919: True where a SoC sample is outside [SOC_PHYS_MIN_PCT, SOC_PHYS_MAX_PCT]. NaN is not flagged (it is already missing)."""
    v = np.asarray(v, dtype=float)
    with np.errstate(invalid='ignore'):
        return (v < SOC_PHYS_MIN_PCT) | (v > SOC_PHYS_MAX_PCT)


def soc_range_clean(v):
    """M919: copy of v (float array) with out-of-range SoC samples set to NaN. For raw readers that take first/last values, means or thresholds from a 1 s grid or a
    plain series and carry no time vector: they get the range test only (the M390 spike rule needs the sample times and is NOT extended to them)."""
    v = np.array(v, dtype=float, copy=True)
    v[soc_range_mask(v)] = np.nan
    return v


def soc_quarantine_reasons(v, t=None, max_gap_s=SOC_SPIKE_MAX_GAP_S):
    """M919: per-sample reason codes (REASON_NONE / REASON_RANGE / REASON_SPIKE). Range first; the spike rule is evaluated on the samples that survive it,
    so an invalid value never serves as a neighbour. t (if given) is subset together with v."""
    v = np.asarray(v, dtype=float)
    reasons = np.zeros(len(v), dtype=np.int8)
    rng = soc_range_mask(v)
    reasons[rng] = REASON_RANGE
    keep = np.where(~rng)[0]
    if len(keep) >= 3:
        tt = None if t is None else np.asarray(t)[keep]
        sp = soc_spike_mask(v[keep], tt, max_gap_s)
        reasons[keep[sp]] = REASON_SPIKE
    return reasons


def soc_quarantine_mask(v, t=None, max_gap_s=SOC_SPIKE_MAX_GAP_S):
    """M919: True where a SoC sample is quarantined (range or spike). The one entry point for every reader of the SoC PID."""
    return soc_quarantine_reasons(v, t, max_gap_s) != REASON_NONE


def despike_frame(df, col=SOC_RAW_COL, tcol='time'):
    """Frame-level form for the raw frame loader: the quarantined SoC cells (M919: out of range, then M390 spike on the survivors) are set to NaN (row alignment
    with the other channels is kept). Works on the non-null subseries of col. Returns df itself when nothing is flagged, otherwise a shallow copy with only that
    column replaced."""
    if df is None or col not in df.columns:
        return df
    s = df[col]
    nn = s.notna().to_numpy()
    if nn.sum() < 1:
        return df
    vals = pd_to_numeric(s[nn])
    t = None
    if tcol in df.columns:
        import pandas as pd
        t = pd.to_datetime(df.loc[nn, tcol], errors='coerce').to_numpy()          # string times coerced; unparseable -> NaT -> guard fails (not a spike)
    m = soc_quarantine_mask(vals, t)
    if not m.any():
        return df
    out = df.copy(deep=False)
    col_new = s.astype(float).copy()
    col_new.iloc[np.where(nn)[0][m]] = np.nan
    out[col] = col_new
    return out


def pd_to_numeric(s):
    import pandas as pd
    return pd.to_numeric(s, errors='coerce').to_numpy(dtype=float)
