"""Predictive layer prototype for the OBSERVABLE proxies (own pulse-resistance proxy, loaded p95 cell spread from the master):
Arrhenius-in-T regression with a calendar term and the fixed 2026-09-30 logger-change step, identification diagnostics, hold-out by
month and a power projection for the full year. No end-of-life output. Day-clustered bootstrap, seed 42, 4000 draws."""
import os, json, numpy as np, pandas as pd
from common import *

PR = pd.read_csv(os.path.join(OUT, 'pulse_R.csv'), dtype={'key': str}, parse_dates=['start'])
D = pd.read_csv(os.path.join(OUT, 'drives.csv'), dtype={'key': str}, parse_dates=['start'])
D = D.sort_values('start'); D['cumAh'] = D['ah'].cumsum(); D['cumAfAh'] = D['afah_50'].cumsum(); D['cumKm'] = D['km'].cumsum()
PR = PR.merge(D[['key', 'cumAh', 'cumAfAh', 'cumKm', 'cell_spread_loaded_p95_mv', 'peak_I_discharge', 'T_mean']], on='key')
PR['y'] = np.log(PR['R_pulse_mohm'])
PR['invT'] = 1 / (PR['T_pulse'] + 273.15) - 1 / 298.15; PR['soc_c'] = PR['soc_pulse'] - 60
res = {}


def fit(df, ycol, cols, nb=NBOOT):
    X = np.column_stack([np.ones(len(df))] + [df[c].values for c in cols]); y = df[ycol].values
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    dl = df['day'].unique(); gi = {d_: np.flatnonzero(df['day'].values == d_) for d_ in dl}
    rng = np.random.default_rng(SEED); bs = np.empty((nb, len(b)))
    for i in range(nb):
        ix = np.concatenate([gi[dl[j]] for j in rng.integers(0, len(dl), len(dl))])
        bs[i] = np.linalg.lstsq(X[ix], y[ix], rcond=None)[0]
    return b, bs, X


out = {}
for nm, cols in {'M0_T_soc_cadence': ['invT', 'soc_c', 'slow'], 'M1_plus_time': ['invT', 'soc_c', 'slow', 't_days'], 'M2_plus_time_step': ['invT', 'soc_c', 'slow', 't_days', 'post'],
                 'M3_step_only': ['invT', 'soc_c', 'slow', 'post']}.items():
    b, bs, X = fit(PR, 'y', cols)
    e = PR['y'].values - X @ b
    o = {'n': len(PR), 'nDays': int(PR['day'].nunique()), 'resid_sd_log': r(e.std(), 4)}
    for j, c in enumerate(cols, start=1):
        sc = 365.0 * 100 if c == 't_days' else (100 if c in ('post', 'slow') else 1)
        o[c] = [r(b[j] * sc, 4), r(np.percentile(bs[:, j], 2.5) * sc, 4), r(np.percentile(bs[:, j], 97.5) * sc, 4)]
    out[nm] = o
out['units'] = 't_days: percent per year; post, slow: percent level; invT: K (Ea = coef x 8.314e-3 kJ/mol)'
res['pulseResistance'] = out
# identification diagnostics
c = PR[['t_days', 'cumAh', 'cumAfAh', 'cumKm', 'post', 'invT']].corr().round(4)
res['identification'] = {'corr_calendarDays_vs_cumAh': float(c.loc['t_days', 'cumAh']), 'corr_calendarDays_vs_cumArrheniusAh': float(c.loc['t_days', 'cumAfAh']),
                         'corr_calendarDays_vs_step': float(c.loc['t_days', 'post']), 'corr_calendarDays_vs_invT': float(c.loc['t_days', 'invT']),
                         'corr_step_vs_invT': float(c.loc['post', 'invT'])}
# VIF of t_days in M2 and with cumAh added
def vif(cols, target):
    X = np.column_stack([np.ones(len(PR))] + [PR[c_].values for c_ in cols if c_ != target]); y = PR[target].values
    b = np.linalg.lstsq(X, y, rcond=None)[0]; r2 = 1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return float(1 / max(1 - r2, 1e-9))
res['identification']['VIF_time_in_M2'] = r(vif(['invT', 'soc_c', 'slow', 't_days', 'post'], 't_days'), 2)
res['identification']['VIF_time_when_cumAh_added'] = r(vif(['invT', 'soc_c', 'slow', 't_days', 'post', 'cumAh'], 't_days'), 1)
res['identification']['reading'] = 'calendar time and cumulative throughput are nearly collinear on one vehicle: a calendar term and a cycle term cannot be separated by regression; only their sum (a time trend) is estimable, and the step shares variance with it'
# day-level residual autocorrelation and power projection
b, bs, X = fit(PR, 'y', ['invT', 'soc_c', 'slow'], nb=10)
PR['e'] = PR['y'].values - X @ b
de = PR.groupby('day').agg(e=('e', 'mean'), t=('t_days', 'mean'), n=('e', 'size')).reset_index().sort_values('t')
rho = float(np.corrcoef(de['e'].values[:-1], de['e'].values[1:])[0, 1]); sd_day = float(de['e'].std())
def trend_se(tdays, sd, rho_, step_at=None):
    """GLS-free approximation: OLS slope SE with AR(1) day errors (sandwich), optional step covariate."""
    n = len(tdays); Xd = np.column_stack([np.ones(n), tdays / 365.0] + ([(tdays >= step_at).astype(float)] if step_at is not None else []))
    lag = np.abs(np.subtract.outer(np.arange(n), np.arange(n))); S = sd ** 2 * rho_ ** lag
    XtXi = np.linalg.inv(Xd.T @ Xd); V = XtXi @ Xd.T @ S @ Xd @ XtXi
    return float(np.sqrt(V[1, 1]))
t_now = de['t'].values
dens = len(t_now) / (t_now.max() - t_now.min())
proj = {}
for span in (183, 365, 730):
    tt = np.linspace(0, span, int(dens * span))
    for st in (None, 142.0):
        se = trend_se(tt, sd_day, max(rho, 0.0), st)
        proj[f'span{span}d_{"withStep" if st else "noStep"}'] = {'se_pctPerYear': r(se * 100, 2), 'mde80_pctPerYear': r(2.8 * se * 100, 2)}
res['power'] = {'dayResidual_sd_log': r(sd_day, 4), 'dayResidual_lag1_autocorr': r(rho, 3), 'nDays': len(de), 'projection': proj,
                'note': 'minimum detectable linear trend of the resistance proxy (80 % power, two-sided 5 %), AR(1) day errors, same day density; the step at day 142 (2026-09-30) costs precision because it sits inside the window'}
# hold-out by month: fit the T/SoC/cadence model on May-Aug, predict Sep-Nov (the template of the winter test)
tr = PR[PR['month'] <= 8]; te = PR[PR['month'] >= 9]
b, bs, X = fit(tr, 'y', ['invT', 'soc_c', 'slow'], nb=NBOOT)
Xt = np.column_stack([np.ones(len(te)), te['invT'], te['soc_c'], te['slow']]); pe = te['y'].values - Xt @ b
te = te.assign(pe=pe)
ho = {'train': {'n': len(tr), 'nDays': int(tr['day'].nunique()), 'EaR_kJmol': [r(b[1] * RGAS / 1000, 2), r(np.percentile(bs[:, 1], 2.5) * RGAS / 1000, 2), r(np.percentile(bs[:, 1], 97.5) * RGAS / 1000, 2)],
                'T_range': [r(tr['T_pulse'].min(), 1), r(tr['T_pulse'].max(), 1)]},
      'test': {'n': len(te), 'nDays': int(te['day'].nunique()), 'T_range': [r(te['T_pulse'].min(), 1), r(te['T_pulse'].max(), 1)],
               'meanLogError_pct': {k: r(v * 100 if isinstance(v, float) else v, 2) for k, v in day_boot_stat(te, 'pe', 'mean').items() if k in ('est', 'lo', 'hi')},
               'rmse_log': r(float(np.sqrt((pe ** 2).mean())), 4),
               'byTband': [{'T': f'{lo}-{hi}', 'n': int(((te['T_pulse'] >= lo) & (te['T_pulse'] < hi)).sum()), 'meanErr_pct': r(te.loc[(te['T_pulse'] >= lo) & (te['T_pulse'] < hi), 'pe'].mean() * 100, 2)} for lo, hi in [(5, 15), (15, 20), (20, 25), (25, 30), (30, 45)]]}}
res['holdoutByMonth_resistance'] = ho
# cell spread (master column, project estimator; used only as an observable to be predicted)
CS = D[D['cell_spread_loaded_p95_mv'].notna() & D['T_mean'].notna() & D['peak_I_discharge'].notna() & (D['ens_outlier_v2'] != True)].copy()
CS['t_days'] = (CS['start'] - pd.Timestamp('2026-05-11')).dt.total_seconds() / 86400; CS['post'] = (CS['start'] >= pd.Timestamp('2026-09-30')).astype(float)
CS['slow'] = (CS['regime'] == 'slow').astype(float); CS['Tc'] = CS['T_mean'] - 25; CS['Ipk'] = CS['peak_I_discharge'].abs() / 100
o = {}
for nm, cols in {'time_only': ['Tc', 'Ipk', 'slow', 't_days'], 'time_and_step': ['Tc', 'Ipk', 'slow', 't_days', 'post']}.items():
    b, bs, X = fit(CS, 'cell_spread_loaded_p95_mv', cols)
    o[nm] = {'n': len(CS), 'nDays': int(CS['day'].nunique()), **{c_: [r(b[j] * (365 if c_ == 't_days' else 1), 3), r(np.percentile(bs[:, j], 2.5) * (365 if c_ == 't_days' else 1), 3),
                                                              r(np.percentile(bs[:, j], 97.5) * (365 if c_ == 't_days' else 1), 3)] for j, c_ in enumerate(cols, start=1)}}
o['units'] = 'mV; t_days per year; Tc per C; Ipk per 100 A; model-derived association, cause unidentified'
res['cellSpread'] = o
jdump(res, 'predictive.json')
print(json.dumps(res, indent=1)[:6000])
