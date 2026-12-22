#!/usr/bin/env python3
"""CD stream: independent per-drive re-implementation of the loaded cell-spread p95 (M10) and the vreg pack-resistance proxy (M25b), with timing
perturbations applied to the REAL raw logs (read-only; nothing written next to them).
Variants (all on the same drive):
  base          production-like: Vmax<->Vmin nearest within 0.3 s on Vmax times, I nearest within 1.5 s, |I|>50 A, p95; vreg: V,soc nearest within 1.5 s on I times
  sync          synchronous: Vmin (and I) linearly interpolated at each Vmax time (bracket <= 2.5 s); vreg: V and soc interpolated at each I time
  steady        base, restricted to quasi-steady current (|I(k)-I(k-1)| <= 10 A and |I(k+1)-I(k)| <= 10 A around the paired I sample)
  skew+0.3/-0.3 the paired partner (Vmin for spread, V for vreg) taken by interpolation at t +/- 0.3 s (injected asynchrony)
  tol0.1        spread pairing tolerance 0.1 s, I tolerance 0.3 s
  dec2/dec3     poll-cycle decimation: keep every 2nd / 3rd polling cycle (cycle = rows from one HV-current sample to the next), intra-cycle order kept
  drop30        mixed polling: each BMS PID sample dropped independently with p = 0.3 (seeded per drive)
  gaps          injected outages: all rows removed in a 60 s window every 300 s
  quant         I rounded to 1 A and V to 0.1 V (the 2026-08-29..09-30 export resolution), then base
  band30/band100  base with |I| > 30 A / |I| > 100 A
  dis_only      base with discharge only (I < -50 A)
Usage: python -I cd_raw_metrics.py <work_dir> <out_csv> [nproc]"""
import sys, os, re, io, warnings
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
warnings.filterwarnings('ignore')

C = {'I': '[BMS] HV Battery Current (A)', 'V': '[BMS] HV Battery voltage (V)', 'vmax': '[BMS] Max Cell Voltage (V)', 'vmin': '[BMS] Min Cell Voltage (V)', 'soc': '[BMS] HV State of charge (%)'}
VARIANTS = ['base', 'sync', 'steady', 'skew+0.3', 'skew-0.3', 'tol0.1', 'dec2', 'dec3', 'drop30', 'gaps', 'quant', 'band30', 'band100', 'dis_only']


def raw_path(work, key):
    dg = re.sub(r'\D', '', key)
    y, mo, d, h, mi, s = dg[:4], dg[4:6], dg[6:8], dg[8:10], dg[10:12], dg[12:14]
    for c in (f'{y}-{mo}-{d} {h}-{mi}-{s}.csv', f'{y}-{mo}-{d}_{h}-{mi}-{s}.csv', key):
        p = os.path.join(work, 'raw', c)
        if os.path.exists(p):
            return p
    return None


def tsec(ts):
    m = ts.astype(str).str.extract(r'^(\d{1,2}):(\d{2}):(\d{2})\.(\d+)$')
    t = m[0].astype(float) * 3600 + m[1].astype(float) * 60 + m[2].astype(float) + m[3].astype(float) / 10 ** m[3].str.len().astype(float)
    t = np.array(t.values, dtype=float)
    ok = np.isfinite(t); tv = t[ok]; back = np.diff(tv) < -43200
    t[ok] = tv + np.concatenate([[0], np.cumsum(back)]) * 86400.0
    return t


def series(df, t, k, lo=None, hi=None):
    m = df[C[k]].notna().values & np.isfinite(t)
    v = pd.to_numeric(df[C[k]][m], errors='coerce').values; tt = t[m]
    ok = np.isfinite(v)
    if lo is not None:
        ok &= v >= lo
    if hi is not None:
        ok &= v <= hi
    tt, v = tt[ok], v[ok]
    o = np.argsort(tt, kind='stable')
    return tt[o], v[o]


def nearest(ta, tb, vb, tol):
    if len(tb) == 0:
        return np.full(len(ta), np.nan), np.full(len(ta), -1)
    j = np.searchsorted(tb, ta); j0 = np.clip(j - 1, 0, len(tb) - 1); j1 = np.clip(j, 0, len(tb) - 1)
    jn = np.where(np.abs(tb[j0] - ta) <= np.abs(tb[j1] - ta), j0, j1)
    out = vb[jn].astype(float); out[np.abs(tb[jn] - ta) > tol] = np.nan
    return out, jn


def interp(ta, tb, vb, maxbr=2.5):
    if len(tb) < 2:
        return np.full(len(ta), np.nan)
    j = np.searchsorted(tb, ta)
    ok = (j > 0) & (j < len(tb))
    j0 = np.clip(j - 1, 0, len(tb) - 1); j1 = np.clip(j, 0, len(tb) - 1)
    br = tb[j1] - tb[j0]
    ok &= br <= maxbr
    w = np.where(br > 0, (ta - tb[j0]) / np.where(br > 0, br, 1), 0)
    out = vb[j0] + w * (vb[j1] - vb[j0])
    exact = np.isclose(tb[j0], ta) | np.isclose(tb[j1], ta)
    out = np.where(ok | exact, out, np.nan)
    return out


def spread_p95(S, variant):
    tM, vM = S['vmax']; tm, vm = S['vmin']; tI, vI = S['I']
    if len(tM) == 0 or len(tm) == 0:
        return np.nan, 0
    if variant == 'sync':
        mn = interp(tM, tm, vm); ii = interp(tM, tI, vI) if len(tI) else np.full(len(tM), np.nan)
    elif variant in ('skew+0.3', 'skew-0.3'):
        dlt = 0.3 if variant == 'skew+0.3' else -0.3
        mn = interp(tM + dlt, tm, vm); ii, _ = nearest(tM, tI, vI, 1.5)
    else:
        tol, itol = (0.1, 0.3) if variant == 'tol0.1' else (0.3, 1.5)
        mn, _ = nearest(tM, tm, vm, tol); ii, jn = nearest(tM, tI, vI, itol)
    sp = (vM - mn) * 1000.0
    thr = {'band30': 30, 'band100': 100}.get(variant, 50)
    if variant == 'dis_only':
        m = ii < -50
    else:
        m = np.abs(ii) > thr
    m &= np.isfinite(sp) & np.isfinite(ii)
    if variant == 'steady' and len(tI) > 2:
        dI = np.abs(np.diff(vI)); before = np.concatenate([[np.inf], dI]); after = np.concatenate([dI, [np.inf]])
        _, jn = nearest(tM, tI, vI, 1.5)
        m &= (before[jn] <= 10) & (after[jn] <= 10)
    x = sp[m]
    if len(x) == 0:
        return np.nan, 0
    return float(np.round(np.quantile(x, 0.95), 1)), int(len(x))


def vreg(S, variant):
    from sklearn.linear_model import HuberRegressor
    tI, vI = S['I']; tV, vV = S['V']; ts, vs = S['soc']
    if len(tI) < 100 or len(tV) == 0 or len(ts) == 0:
        return np.nan, 0, np.nan
    if variant == 'sync':
        V = interp(tI, tV, vV); so = interp(tI, ts, vs)
    elif variant in ('skew+0.3', 'skew-0.3'):
        dlt = 0.3 if variant == 'skew+0.3' else -0.3
        V = interp(tI + dlt, tV, vV); so, _ = nearest(tI, ts, vs, 1.5)
    else:
        V, _ = nearest(tI, tV, vV, 1.5); so, _ = nearest(tI, ts, vs, 1.5)
    Id = -vI
    m = np.isfinite(V) & np.isfinite(so)
    if m.sum() < 100:
        return np.nan, 0, np.nan
    reg = m & (Id > -5.0)
    if variant == 'steady':
        dI = np.abs(np.diff(vI)); before = np.concatenate([[np.inf], dI]); after = np.concatenate([dI, [np.inf]])
        reg &= (before <= 10) & (after <= 10)
    if reg.sum() < 300:
        return np.nan, int(reg.sum()), np.nan
    p95 = float(np.quantile(Id[reg], 0.95))
    if p95 < 40.0:
        return np.nan, int(reg.sum()), p95
    try:
        h = HuberRegressor(epsilon=1.35, max_iter=500).fit(np.column_stack([so[reg], Id[reg]]), V[reg])
        R = -float(h.coef_[1])
    except Exception:
        return np.nan, int(reg.sum()), p95
    if not (0.0 < R < 0.5):
        return np.nan, int(reg.sum()), p95
    return round(R * 1000, 2), int(reg.sum()), round(p95, 1)


def transform(df, t, variant, seed):
    """row-level perturbations of the raw log (returns new df, t)."""
    if variant in ('dec2', 'dec3'):
        k = 2 if variant == 'dec2' else 3
        mI = df[C['I']].notna().values & np.isfinite(t)       # cycle id: index of the time-nearest HV-current sample (keeps each poll group together)
        tI = t[mI]
        if len(tI) < 3:
            return df, t
        j = np.searchsorted(tI, t); j0 = np.clip(j - 1, 0, len(tI) - 1); j1 = np.clip(j, 0, len(tI) - 1)
        cyc = np.where(np.abs(tI[j0] - t) <= np.abs(tI[j1] - t), j0, j1)
        keep = ((cyc % k) == 0) & np.isfinite(t)
        return df[keep].reset_index(drop=True), t[keep]
    if variant == 'gaps':
        t0 = np.nanmin(t); keep = ((t - t0) % 300.0) >= 60.0
        return df[keep].reset_index(drop=True), t[keep]
    if variant == 'drop30':
        df = df.copy(); rng = np.random.default_rng(seed)
        for k in C:
            m = df[C[k]].notna().values & (rng.random(len(df)) < 0.3)
            df.loc[m, C[k]] = np.nan
        return df, t
    if variant == 'quant':
        df = df.copy()
        df[C['I']] = np.round(pd.to_numeric(df[C['I']], errors='coerce'))
        df[C['V']] = np.round(pd.to_numeric(df[C['V']], errors='coerce'), 1)
        return df, t
    return df, t


def one(args):
    work, key = args
    p = raw_path(work, key)
    out = {'file': key}
    if p is None:
        return out
    df = pd.read_csv(p, usecols=lambda c: c in ['time'] + list(C.values()), low_memory=False)
    for k in C:
        if C[k] not in df.columns:
            df[C[k]] = np.nan
    t = tsec(df['time'])
    seed = int(re.sub(r'\D', '', key)[-8:])
    cache = {}
    for v in VARIANTS:
        base_v = v if v in ('dec2', 'dec3', 'gaps', 'drop30', 'quant') else 'none'
        if base_v not in cache:
            d2, t2 = transform(df, t, base_v, seed)
            S = {'I': series(d2, t2, 'I'), 'V': series(d2, t2, 'V', 200, 450), 'vmax': series(d2, t2, 'vmax', 2, 5), 'vmin': series(d2, t2, 'vmin', 2, 5), 'soc': series(d2, t2, 'soc')}
            ti, vi = S['I']; m = np.abs(vi) < 900; S['I'] = (ti[m], vi[m])
            cache[base_v] = S
        S = cache[base_v]
        mode = 'base' if base_v != 'none' else v
        sp, ns = spread_p95(S, mode)
        out[f'sp95_{v}'] = sp; out[f'nsp_{v}'] = ns
        if v in ('base', 'sync', 'steady', 'skew+0.3', 'skew-0.3', 'dec2', 'dec3', 'drop30', 'gaps', 'quant'):
            R, n, p95 = vreg(S, mode)
            out[f'R_{v}'] = R; out[f'nR_{v}'] = n; out[f'Ip95_{v}'] = p95
        if v in ('base', 'dec2', 'dec3', 'drop30', 'gaps'):
            ti = S['I'][0]
            out[f'Idt_{v}'] = float(np.median(np.diff(ti))) if len(ti) > 2 else np.nan
    return out


def main():
    work, outp = sys.argv[1], sys.argv[2]
    npr = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
    with ProcessPoolExecutor(npr) as ex:
        rows = list(ex.map(one, [(work, f) for f in dm['file']], chunksize=2))
    pd.DataFrame(rows).to_csv(outp, index=False, lineterminator='\n')
    print('done', len(rows))


if __name__ == '__main__':
    main()
