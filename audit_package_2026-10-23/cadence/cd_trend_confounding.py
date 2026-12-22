#!/usr/bin/env python3
"""CD stream: independent re-implementation of the released cell-spread trend (degradationTrends.cellSpread: y ~ months + T + I, OLS, day-cluster CR1, t(G-1))
and of the resistance-proxy trend (powerFade S0/S1), followed by confounding, uncertainty-structure, influence and eligibility sensitivities.
Master-level only (no raw read). Usage: python -I cd_trend_confounding.py <work_dir> <inventory_csv> <out_json> [ycol]"""
import sys, os, json
import numpy as np, pandas as pd
from scipy import stats

MONTH_DAYS = 30.4375
SEED, NB = 42, 4000


def as_bool(s):
    return s.map(lambda x: x is True or str(x).strip().lower() == 'true').astype(bool)


def ols(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b, y - X @ b


def cr_se(X, e, g, j=1):
    """CR1 cluster-robust SE of coefficient j (statsmodels convention)."""
    n, k = X.shape
    XtXi = np.linalg.pinv(X.T @ X)
    ug = pd.DataFrame(X * e[:, None]).groupby(np.asarray(g)).sum().values
    G = ug.shape[0]
    meat = ug.T @ ug
    V = XtXi @ meat @ XtXi * (G / (G - 1)) * ((n - 1) / (n - k))
    return float(np.sqrt(V[j, j])), G


def fit(d, covs, y='y', cl='day', j=1):
    X = np.column_stack([np.ones(len(d)), d['months'].values] + [d[c].values.astype(float) for c in covs])
    yy = d[y].values.astype(float)
    b, e = ols(X, yy)
    se, G = cr_se(X, e, d[cl].values, j)
    tc = stats.t.ppf(0.975, G - 1)
    return {'slope': round(float(b[j]), 4), 'se': round(se, 4), 'ci95': [round(float(b[j] - tc * se), 4), round(float(b[j] + tc * se), 4)], 'n': int(len(d)), 'nDays': int(d['day'].nunique()), 'G': G,
            'ciExcludesZero': bool(b[j] - tc * se > 0 or b[j] + tc * se < 0)}


def boot_pairs(d, covs, cl, nb=NB, seed=SEED):
    X = np.column_stack([np.ones(len(d)), d['months'].values] + [d[c].values.astype(float) for c in covs]); yy = d['y'].values.astype(float)
    labs = d[cl].values; u = np.unique(labs); idx = {k: np.where(labs == k)[0] for k in u}
    rng = np.random.default_rng(seed); out = []
    for _ in range(nb):
        ii = np.concatenate([idx[k] for k in rng.choice(u, len(u), replace=True)])
        if len(np.unique(d['months'].values[ii])) < 3:
            continue
        out.append(np.linalg.lstsq(X[ii], yy[ii], rcond=None)[0][1])
    lo, hi = np.percentile(out, [2.5, 97.5])
    return {'ci95': [round(float(lo), 4), round(float(hi), 4)], 'nBlocks': int(len(u)), 'nDraws': len(out)}


def moving_block(d, covs, L, nb=NB, seed=SEED):
    """circular moving-block bootstrap over the ordered sequence of OBSERVED days (blocks of L consecutive observed days)."""
    X = np.column_stack([np.ones(len(d)), d['months'].values] + [d[c].values.astype(float) for c in covs]); yy = d['y'].values.astype(float)
    days = np.sort(d['day'].unique()); D = len(days); pos = {k: np.where(d['day'].values == k)[0] for k in days}
    rng = np.random.default_rng(seed); out = []
    nblk = int(np.ceil(D / L))
    for _ in range(nb):
        st = rng.integers(0, D, nblk)
        sel = np.concatenate([[(s + i) % D for i in range(L)] for s in st])[:D]
        ii = np.concatenate([pos[days[k]] for k in sel])
        out.append(np.linalg.lstsq(X[ii], yy[ii], rcond=None)[0][1])
    lo, hi = np.percentile(out, [2.5, 97.5])
    return {'L_days': L, 'ci95': [round(float(lo), 4), round(float(hi), 4)]}


def hac_daily(d, covs, L):
    """Newey-West on day-level means (time series of observed days, spacing ignored), Bartlett kernel."""
    g = d.groupby('day')
    dd = g[['y', 'months'] + covs].mean().sort_values('months')
    X = np.column_stack([np.ones(len(dd)), dd['months'].values] + [dd[c].values for c in covs]); yy = dd['y'].values
    b, e = ols(X, yy); n, k = X.shape
    XtXi = np.linalg.pinv(X.T @ X); u = X * e[:, None]
    S = u.T @ u
    for l in range(1, L + 1):
        w = 1 - l / (L + 1); G = u[l:].T @ u[:-l]; S += w * (G + G.T)
    V = XtXi @ S @ XtXi * n / (n - k)
    se = float(np.sqrt(V[1, 1])); tc = stats.t.ppf(0.975, n - k)
    return {'L': L, 'nDays': n, 'slope': round(float(b[1]), 4), 'se': round(se, 4), 'ci95': [round(float(b[1] - tc * se), 4), round(float(b[1] + tc * se), 4)]}


def main():
    work, inv, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    ycol = sys.argv[4] if len(sys.argv) > 4 else 'cell_spread_loaded_p95_mv'
    dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
    r = pd.read_csv(inv)
    cr = pd.read_csv(os.path.join(work, 'cadence_regime.csv'))
    dm = dm.merge(cr[['file', 'regime']], on='file', how='left').merge(r[['file', 'I_quantum', 'I_dt_med', 'I_n', 'n_rows', 'spread_pair_absgap_med', 'IV_absgap_med']], on='file', how='left')
    dm['date'] = pd.to_datetime(dm['date'])
    dm['int1A'] = (dm['I_quantum'].round(2) >= 0.99).astype(float)
    dm['coarseI'] = (dm['I_quantum'].round(2) >= 0.099).astype(float)
    dm['fast'] = (dm['regime'] == 'fast').astype(float)
    ds = dm['date'].dt.strftime('%Y-%m-%d')
    era = np.select([ds < '2026-08-14', ds < '2026-08-29', ds < '2026-09-07', ds < '2026-10-01'], ['E1_slow_fine', 'E2_fast_fine', 'E3_fast_int', 'E4_slow_int'], 'E5_fast_fine')
    dm['era'] = era
    for e in ['E2_fast_fine', 'E3_fast_int', 'E4_slow_int', 'E5_fast_fine']:
        dm['era_' + e[:2]] = (dm['era'] == e).astype(float)
    dm['coverage'] = dm['I_n'] / dm['n_rows']
    dm['log_nload'] = np.log(dm['n_loaded_spread_samples'])
    dm['week'] = dm['date'].dt.strftime('%G-W%V')
    dm['monthcal'] = dm['date'].dt.strftime('%Y-%m')
    keep = ~as_bool(dm['ens_outlier_v2'])
    is_spread = ycol.startswith('cell_spread')
    icol = 'peak_I_discharge' if is_spread else 'vreg_I_p95_A'

    def prep(mask, extra=()):
        d = dm[mask].dropna(subset=[ycol, 'date', 'T_pack_mean_avg', icol] + list(extra)).copy()
        t0 = d['date'].min()
        d['months'] = (d['date'] - t0).dt.total_seconds() / (MONTH_DAYS * 86400)
        d['day'] = d['date'].dt.strftime('%Y-%m-%d'); d['y'] = d[ycol].astype(float)
        d['T'] = d['T_pack_mean_avg'].astype(float); d['I'] = d[icol].astype(float)
        return d
    out = {'ycol': ycol, 'model': 'y ~ months + T + I, OLS, CR1 day-cluster, t(G-1); independent re-implementation (numpy)', 'seed': SEED, 'nBoot': NB}
    d = prep(keep)
    base = ['T', 'I']
    out['released_reproduction'] = fit(d, base)
    out['era_counts'] = d.groupby('era').agg(n=('y', 'size'), nDays=('day', 'nunique'), yMedian=('y', 'median'), TMedian=('T', 'median'), IMedian=('I', 'median'), first=('day', 'min'), last=('day', 'max')).round(2).reset_index().to_dict('records')
    # ---- uncertainty structure for the released design ----
    U = {'iid_OLS': None}
    X = np.column_stack([np.ones(len(d)), d['months'], d['T'], d['I']]); b, e = ols(X, d['y'].values)
    s2 = (e @ e) / (len(d) - 4); se_iid = float(np.sqrt(s2 * np.linalg.pinv(X.T @ X)[1, 1])); tc = stats.t.ppf(0.975, len(d) - 4)
    U['iid_OLS'] = {'slope': round(float(b[1]), 4), 'se': round(se_iid, 4), 'ci95': [round(float(b[1] - tc * se_iid), 4), round(float(b[1] + tc * se_iid), 4)]}
    U['cr1_day'] = fit(d, base, cl='day'); U['cr1_week'] = fit(d, base, cl='week'); U['cr1_calmonth'] = fit(d, base, cl='monthcal')
    U['pairs_boot_day'] = boot_pairs(d, base, 'day'); U['pairs_boot_week'] = boot_pairs(d, base, 'week')
    U['moving_block_7obsdays'] = moving_block(d, base, 7); U['moving_block_14obsdays'] = moving_block(d, base, 14)
    U['hac_daily_L3'] = hac_daily(d, base, 3); U['hac_daily_L7'] = hac_daily(d, base, 7); U['hac_daily_L14'] = hac_daily(d, base, 14)
    out['uncertainty'] = U
    # ---- confounding / era sensitivity ----
    C = {}
    C['plus_fast'] = fit(d, base + ['fast'])
    C['plus_int1A'] = fit(d, base + ['int1A'])
    C['plus_fast_int1A'] = fit(d, base + ['fast', 'int1A'])
    C['plus_era_dummies'] = fit(d, base + ['era_E2', 'era_E3', 'era_E4', 'era_E5'])
    C['plus_Iperiod'] = fit(d.dropna(subset=['I_dt_med']), base + ['I_dt_med'])
    C['plus_Iperiod_coverage'] = fit(d.dropna(subset=['I_dt_med', 'coverage']), base + ['I_dt_med', 'coverage'])
    if is_spread:
        C['plus_log_nloaded'] = fit(d, base + ['log_nload'])
        C['plus_pairgap'] = fit(d.dropna(subset=['spread_pair_absgap_med']), base + ['spread_pair_absgap_med'])
    for c in ['rf_socmean_wtd_pct', 'pct_highway', 'speed_mean', 'duration_s', 'soc_min', 'T_pack_mean_max', 'peak_discharge_kw', 'engine_on_pct']:
        dd = d.dropna(subset=[c]); C['plus_' + c] = fit(dd, base + [c])
    dd = d.dropna(subset=['rf_socmean_wtd_pct', 'pct_highway', 'speed_mean', 'duration_s'])
    C['plus_soc_route_duration'] = fit(dd, base + ['rf_socmean_wtd_pct', 'pct_highway', 'speed_mean', 'duration_s'])
    C['plus_soc_route_duration_eras'] = fit(dd, base + ['rf_socmean_wtd_pct', 'pct_highway', 'speed_mean', 'duration_s', 'era_E2', 'era_E3', 'era_E4', 'era_E5'])
    C['T_only'] = fit(d, ['T']); C['no_covariates'] = fit(d, [])
    out['confounding'] = C
    # within-era slopes (eras with >= 10 days)
    W = {}
    for e, g in d.groupby('era'):
        if g['day'].nunique() >= 10:
            g = g.copy(); g['months'] = (g['date'] - g['date'].min()).dt.total_seconds() / (MONTH_DAYS * 86400)
            W[e] = fit(g, base)
    sl = d[d['fast'] == 0].copy(); W['slow_regime_only'] = fit(sl, base)
    fa = d[d['fast'] == 1].copy(); W['fast_regime_only'] = fit(fa, base + ['era_E5'])
    fi = d[d['int1A'] == 0].copy(); W['fine_current_only'] = fit(fi, base)
    out['within_era'] = W
    # ---- influence ----
    I = {}
    for lab, col in (('day', 'day'), ('week', 'week'), ('calmonth', 'monthcal')):
        vals = []
        for k in sorted(d[col].unique()):
            dd = d[d[col] != k]
            ff = fit(dd, base); vals.append((k, ff['slope'], ff['ci95'][0]))
        v = np.array([x[1] for x in vals]); lo = np.array([x[2] for x in vals])
        I['leave_one_' + lab + '_out'] = {'nLeft': len(vals), 'slopeMin': round(float(v.min()), 4), 'slopeMax': round(float(v.max()), 4), 'ciLowMin': round(float(lo.min()), 4),
                                          'nCiLowLE0': int((lo <= 0).sum()), 'mostInfluential': [x[0] for x in sorted(vals, key=lambda z: abs(z[1] - out['released_reproduction']['slope']), reverse=True)[:3]]}
    for lab, m in (('drop_first_cal_month', d['monthcal'] != d['monthcal'].min()), ('drop_last_cal_month', d['monthcal'] != d['monthcal'].max()),
                   ('drop_May', d['monthcal'] != '2026-05'), ('to_2026-08-13', d['day'] < '2026-08-14'), ('from_2026-06-01', d['day'] >= '2026-06-01')):
        dd = d[m].copy(); dd['months'] = (dd['date'] - dd['date'].min()).dt.total_seconds() / (MONTH_DAYS * 86400); I[lab] = fit(dd, base)
    out['influence'] = I
    # ---- eligibility ----
    E = {}
    E['all_rows_no_exclusion'] = fit(prep(pd.Series(True, index=dm.index)), base)
    if is_spread:
        for nmin in (20, 50, 100, 200):
            E[f'n_loaded_ge{nmin}'] = fit(d[d['n_loaded_spread_samples'] >= nmin], base)
    out['eligibility'] = E
    # day-level aggregation (one value per day)
    g = d.groupby('day').agg(y=('y', 'mean'), months=('months', 'mean'), T=('T', 'mean'), I=('I', 'mean')).reset_index()
    g['week'] = pd.to_datetime(g['day']).dt.strftime('%G-W%V')
    X = np.column_stack([np.ones(len(g)), g['months'], g['T'], g['I']]); b, e = ols(X, g['y'].values)
    se, G = cr_se(X, e, g['week'].values); tc = stats.t.ppf(0.975, G - 1)
    out['day_mean_regression_week_cluster'] = {'slope': round(float(b[1]), 4), 'se': round(se, 4), 'ci95': [round(float(b[1] - tc * se), 4), round(float(b[1] + tc * se), 4)], 'nDays': len(g), 'nWeeks': G}
    json.dump(out, open(outp, 'w', encoding='utf-8'), indent=1, default=float)
    print(json.dumps({'repro': out['released_reproduction'], 'U': {k: v.get('ci95') for k, v in U.items()}}, default=float))


if __name__ == '__main__':
    main()
