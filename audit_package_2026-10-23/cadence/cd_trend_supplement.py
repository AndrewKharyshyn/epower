#!/usr/bin/env python3
"""CD stream: supplementary trend designs for the released cell-spread slope and the vreg proxy slope.
(1) cell spread with SAMPLE-LEVEL controls (current/SoC/temperature at the loaded samples), narrow-band outcome, median outcome, rest-spread outcome, nonlinear (binned) controls;
(2) vreg with the own synchronous (interpolated) I-V alignment under S0/S1/S2 and the week-block / moving-block / HAC uncertainty structures.
Usage: python -I cd_trend_supplement.py <work_dir> <inventory_csv> <raw_metrics_csv> <bands_csv> <out_json>"""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cd_trend_confounding import fit, as_bool, MONTH_DAYS, boot_pairs, moving_block, hac_daily

work, inv, rm, bands, outp = sys.argv[1:6]
dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
cr = pd.read_csv(os.path.join(work, 'cadence_regime.csv'))
d = dm.merge(cr[['file', 'regime']], on='file', how='left').merge(pd.read_csv(inv)[['file', 'I_quantum', 'I_dt_med', 'I_n', 'n_rows']], on='file', how='left')
d = d.merge(pd.read_csv(rm), on='file', how='left').merge(pd.read_csv(bands), on='file', how='left')
d['date'] = pd.to_datetime(d['date']); d['day'] = d['date'].dt.strftime('%Y-%m-%d'); d['week'] = d['date'].dt.strftime('%G-W%V')
d['fast'] = (d['regime'] == 'fast').astype(float); d['coarseI'] = (d['I_quantum'].round(2) >= 0.099).astype(float)
d['coverage'] = d['I_n'] / d['n_rows']
keep = ~as_bool(d['ens_outlier_v2'])
out = {}


def prep(ycol, extra, mask=None):
    m = keep if mask is None else keep & mask
    x = d[m].dropna(subset=[ycol, 'T_pack_mean_avg'] + list(extra)).copy()
    x['months'] = (x['date'] - x['date'].min()).dt.total_seconds() / (MONTH_DAYS * 86400)
    x['y'] = x[ycol].astype(float); x['T'] = x['T_pack_mean_avg']; x['I'] = x['peak_I_discharge']
    return x


S = {}
x = prep('cell_spread_loaded_p95_mv', ['peak_I_discharge'])
S['released'] = fit(x, ['T', 'I'])
x = prep('cell_spread_loaded_p95_mv', ['peak_I_discharge', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded', 'T_mean_loaded', 'dis_share_loaded'])
S['sample_level_controls'] = fit(x, ['T_mean_loaded', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded', 'dis_share_loaded'])
S['sample_level_plus_drive_controls'] = fit(x, ['T', 'I', 'T_mean_loaded', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded', 'dis_share_loaded'])
# binned (nonlinear) controls: quintile dummies of T and of loaded p95 |I|
for c in ('T_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded'):
    q = pd.qcut(x[c], 5, labels=False, duplicates='drop')
    for k in range(1, int(q.max()) + 1):
        x[f'{c}_q{k}'] = (q == k).astype(float)
bins = [c for c in x.columns if '_q' in c and c.split('_q')[0] in ('T_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded')]
S['binned_T_I_soc_quintiles'] = fit(x, bins)
x2 = prep('sp95_50_80', ['peak_I_discharge', 'soc_mean_loaded', 'T_mean_loaded'])
S['narrow_band_50_80A_p95'] = fit(x2, ['T_mean_loaded', 'soc_mean_loaded'])
x2b = x2[x2['nB50_80'] >= 30]; S['narrow_band_50_80A_p95_nB_ge30'] = fit(x2b, ['T_mean_loaded', 'soc_mean_loaded'])
x3 = prep('spmed_50_80', ['soc_mean_loaded', 'T_mean_loaded']); S['narrow_band_50_80A_median'] = fit(x3, ['T_mean_loaded', 'soc_mean_loaded'])
x4 = prep('sp_median_rest', ['soc_mean_loaded']); S['rest_spread_median_abs_I_lt5A_T_only'] = fit(x4, ['T'])
x5 = prep('sp_vs_I_slope_mv_per_A', ['T_mean_loaded']); S['spread_vs_current_slope_mv_per_A_trend'] = fit(x5, ['T_mean_loaded'])
x6 = prep('cell_spread_loaded_mean_mv', ['peak_I_discharge']); S['loaded_mean_outcome_released_controls'] = fit(x6, ['T', 'I'])
# cadence / precision indicators on top of the sample-level design
S['sample_level_plus_fast_coarseI'] = fit(x, ['T_mean_loaded', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded', 'dis_share_loaded', 'fast', 'coarseI'])
# temporal-dependence structures for the sample-level design
S['sample_level_week_cluster'] = fit(x, ['T_mean_loaded', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded', 'dis_share_loaded'], cl='week')
cv = ['T_mean_loaded', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded', 'dis_share_loaded']
S['sample_level_moving_block_14'] = moving_block(x, cv, 14)
S['sample_level_hac_daily_L7'] = hac_daily(x, cv, 7)
S['sample_level_drop_October'] = fit(x[x['day'] < '2026-10-01'], cv)
S['sample_level_to_2026-08-13'] = fit(x[x['day'] < '2026-08-14'], cv)
# drift of the controls themselves (descriptive: what the adjustment extrapolates over)
S['control_drift_by_month'] = x.groupby(x['date'].dt.strftime('%Y-%m'))[['y', 'T', 'I', 'T_mean_loaded', 'Iabs_mean_loaded', 'Iabs_p95_loaded', 'soc_mean_loaded']].median().round(2).to_dict('index')
out['cellSpread'] = S

V = {}
for yv, ic in (('R_base', 'Ip95_base'), ('R_sync', 'Ip95_sync')):
    x = d[keep].dropna(subset=[yv, ic, 'T_pack_mean_avg']).copy()
    x['months'] = (x['date'] - x['date'].min()).dt.total_seconds() / (MONTH_DAYS * 86400)
    x['y'] = x[yv]; x['T'] = x['T_pack_mean_avg']; x['I'] = x[ic]
    V[yv + '_S0'] = fit(x, ['T', 'I'])
    xs = x.dropna(subset=['I_dt_med', 'coverage']); V[yv + '_S1_density'] = fit(xs, ['T', 'I', 'I_dt_med', 'coverage'])
    V[yv + '_S2_fast'] = fit(x, ['T', 'I', 'fast'])
    V[yv + '_S2_fast_coarseI'] = fit(x, ['T', 'I', 'fast', 'coarseI'])
    V[yv + '_S6_slow_only'] = fit(x[x['fast'] == 0], ['T', 'I'])
    V[yv + '_S0_week_cluster'] = fit(x, ['T', 'I'], cl='week')
    V[yv + '_S0_pairs_week'] = boot_pairs(x, ['T', 'I'], 'week')
    V[yv + '_S0_moving_block_14'] = moving_block(x, ['T', 'I'], 14)
    V[yv + '_S0_hac_daily_L7'] = hac_daily(x, ['T', 'I'], 7)
out['vreg'] = V
json.dump(out, open(outp, 'w', encoding='utf-8'), indent=1, default=float)
for blk in out.values():
    for k, v in blk.items():
        if isinstance(v, dict) and 'ci95' in v:
            print(k, v.get('slope'), v['ci95'], v.get('n'), v.get('nDays'))
