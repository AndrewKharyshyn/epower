#!/usr/bin/env python3
"""CD stream: sample-level covariates of the loaded cell spread (production-like pairing) per drive: the current, SoC and pack temperature AT the loaded
samples, the narrow-band spread (50-80 A), the loaded median, and the sample-weighted spread-vs-current slope. Used to test whether the drive-level
controls of the released model (T_pack_mean_avg, peak_I_discharge) adequately control the current/SoC/temperature mix of the loaded samples.
Usage: python -I cd_raw_spread_bands.py <work_dir> <out_csv>"""
import sys, os, re
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cd_raw_metrics as M

TCOLS = ['[BMS] HV Battery Temperature Sensor %d (℃)' % k for k in (1, 2, 3, 4)]


def one(args):
    work, key = args
    p = M.raw_path(work, key); o = {'file': key}
    if p is None:
        return o
    df = pd.read_csv(p, usecols=lambda c: c in ['time'] + list(M.C.values()) + TCOLS, low_memory=False)
    for c in list(M.C.values()) + TCOLS:
        if c not in df.columns:
            df[c] = np.nan
    t = M.tsec(df['time'])
    S = {k: M.series(df, t, k, *({'V': (200, 450), 'vmax': (2, 5), 'vmin': (2, 5)}.get(k, (None, None)))) for k in M.C}
    ti, vi = S['I']; m = np.abs(vi) < 900; S['I'] = (ti[m], vi[m])
    tM, vM = S['vmax']; tm, vm = S['vmin']; tI, vI = S['I']
    if len(tM) == 0 or len(tm) == 0 or len(tI) == 0:
        return o
    mn, _ = M.nearest(tM, tm, vm, 0.3); ii, _ = M.nearest(tM, tI, vI, 1.5); so, _ = M.nearest(tM, S['soc'][0], S['soc'][1], 1.5) if len(S['soc'][0]) else (np.full(len(tM), np.nan), None)
    Tm = []
    for c in TCOLS:
        mm = df[c].notna().values & np.isfinite(t)
        tv = pd.to_numeric(df[c][mm], errors='coerce').values; tt = t[mm]; ok = np.isfinite(tv) & (tv >= -40) & (tv <= 90)
        if ok.sum():
            oo = np.argsort(tt[ok]); Tm.append(M.nearest(tM, tt[ok][oo], tv[ok][oo], 30.0)[0])
    Tp = np.nanmean(np.vstack(Tm), axis=0) if Tm else np.full(len(tM), np.nan)
    sp = (vM - mn) * 1000.0
    L = np.isfinite(sp) & np.isfinite(ii) & (np.abs(ii) > 50)
    if L.sum() == 0:
        return o
    a = np.abs(ii[L])
    o.update(nL=int(L.sum()), Iabs_mean_loaded=float(a.mean()), Iabs_p95_loaded=float(np.quantile(a, 0.95)), dis_share_loaded=float((ii[L] < 0).mean()),
             soc_mean_loaded=float(np.nanmean(so[L])) if np.isfinite(so[L]).any() else np.nan, T_mean_loaded=float(np.nanmean(Tp[L])) if np.isfinite(Tp[L]).any() else np.nan,
             sp_median_loaded=float(np.median(sp[L])), sp_mean_loaded=float(sp[L].mean()))
    B = L & (np.abs(ii) <= 80)
    o['nB50_80'] = int(B.sum()); o['sp95_50_80'] = float(np.quantile(sp[B], 0.95)) if B.sum() >= 10 else np.nan
    o['spmed_50_80'] = float(np.median(sp[B])) if B.sum() >= 10 else np.nan
    if L.sum() >= 10 and np.ptp(a) > 5:
        o['sp_vs_I_slope_mv_per_A'] = float(np.polyfit(a, sp[L], 1)[0])
    R = np.isfinite(sp) & np.isfinite(ii) & (np.abs(ii) < 5)
    o['nRest'] = int(R.sum()); o['sp_median_rest'] = float(np.median(sp[R])) if R.sum() >= 10 else np.nan
    return o


if __name__ == '__main__':
    work, outp = sys.argv[1], sys.argv[2]
    dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(one, [(work, f) for f in dm['file']], chunksize=2))
    pd.DataFrame(rows).to_csv(outp, index=False, lineterminator='\n'); print('done', len(rows))
