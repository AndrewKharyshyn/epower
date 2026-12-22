"""Per-drive time-slice arrays (K equal-duration slices) used by the thermal state model and the scenario model."""
import os, numpy as np, pandas as pd
from common import *

K = 16
CB = [0, 2, 5, 10, 15, 20, 30, np.inf]      # charge C-rate bins on the rated 5 Ah basis (verified:false)
g = load_grid()
D = pd.read_csv(os.path.join(OUT, 'drives.csv'), dtype={'key': str})
order = list(D['key'])
n = len(order)
A = {k: np.full((n, K), np.nan) for k in ['i2', 'ahc', 'ahd', 'soc', 'Tobs', 'Tlo', 'spd', 'engon']}
A['ahc_cb'] = np.zeros((n, K, len(CB) - 1)); A['ahcC_cb'] = np.zeros((n, K, len(CB) - 1))
A['ep10c'] = np.zeros((n, K)); A['ep20c'] = np.zeros((n, K)); A['ep10d'] = np.zeros((n, K)); A['ep20d'] = np.zeros((n, K))
A['icov'] = np.zeros(n)
idx = {k: i for i, k in enumerate(order)}
for key, d in g.groupby('key', sort=False):
    i = idx[key]; m = len(d)
    I = d['I'].values.astype(float); ok = np.isfinite(I)
    A['icov'][i] = ok.mean()
    ch = np.where(ok, np.clip(I, 0, None), 0.0); di = np.where(ok, np.clip(-I, 0, None), 0.0)
    Tm = d['Tm'].ffill().bfill(limit=180).values.astype(float); Tlo = d['Tmin'].ffill().bfill(limit=180).values.astype(float)
    soc = d['soc'].ffill().bfill(limit=60).values.astype(float)
    spd = d['spd'].values.astype(float); rpm = d['rpm'].values.astype(float)
    cmax = np.where(np.isfinite(d['Imax'].values), d['Imax'].values, ch) / CAP_AH_RATED
    dmax = -np.where(np.isfinite(d['Imin'].values), d['Imin'].values, -di) / CAP_AH_RATED
    sl = np.minimum((np.arange(m) * K) // m, K - 1)
    cb = np.digitize(ch / CAP_AH_RATED, CB[1:-1])
    for k in range(K):
        mk = sl == k
        if not mk.any():
            continue
        A['i2'][i, k] = np.mean(np.where(ok[mk], I[mk] ** 2, np.nan)) if ok[mk].any() else np.nan
        A['ahc'][i, k] = ch[mk].sum() / 3600; A['ahd'][i, k] = di[mk].sum() / 3600
        with np.errstate(all='ignore'):
            A['soc'][i, k] = np.nanmean(soc[mk]) if np.isfinite(soc[mk]).any() else np.nan
            A['Tobs'][i, k] = np.nanmean(Tm[mk]) if np.isfinite(Tm[mk]).any() else np.nan
            A['Tlo'][i, k] = np.nanmean(Tlo[mk]) if np.isfinite(Tlo[mk]).any() else np.nan
            A['spd'][i, k] = np.nanmean(spd[mk]) if np.isfinite(spd[mk]).any() else np.nan
            A['engon'][i, k] = np.nanmean(rpm[mk] > 400) if np.isfinite(rpm[mk]).any() else np.nan
        for b in range(len(CB) - 1):
            mb = mk & (cb == b) & (ch > 0)
            A['ahc_cb'][i, k, b] = ch[mb].sum() / 3600
            A['ahcC_cb'][i, k, b] = (ch[mb] ** 2).sum() / 3600 / CAP_AH_RATED
        for nm, arr, thr in (('ep10c', cmax, 10), ('ep20c', cmax, 20), ('ep10d', dmax, 10), ('ep20d', dmax, 20)):
            mm = arr > thr; st = mm & ~np.r_[False, mm[:-1]]
            A[nm][i, k] = (st & mk).sum()
np.savez_compressed(os.path.join(OUT, 'slices.npz'), keys=np.array(order), K=K, CB=np.array(CB), **A)
print('slices', n, K, 'ah check', np.nansum(A['ahc']) + np.nansum(A['ahd']), 'cb check', A['ahc_cb'].sum(), np.nansum(A['ahc']))
