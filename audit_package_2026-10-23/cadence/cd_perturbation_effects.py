#!/usr/bin/env python3
"""CD stream: effects of the raw-level timing perturbations (cd_raw_metrics.csv) on per-drive values, eligibility and the released trend designs.
Usage: python -I cd_perturbation_effects.py <work_dir> <raw_metrics_csv> <inventory_csv> <out_json>"""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cd_trend_confounding import fit, as_bool, MONTH_DAYS

SEED, NB = 42, 4000


def day_boot_mean(x, days, nb=NB, seed=SEED):
    s = pd.Series(x).groupby(np.asarray(days)).mean(); v = s.values
    rng = np.random.default_rng(seed)
    bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(nb)]
    return [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main():
    work, rm, inv, outp = sys.argv[1:5]
    dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
    R = pd.read_csv(rm); r = pd.read_csv(inv)
    cr = pd.read_csv(os.path.join(work, 'cadence_regime.csv'))
    d = dm.merge(R, on='file').merge(cr[['file', 'regime']], on='file', how='left').merge(r[['file', 'I_quantum']], on='file', how='left')
    d['date'] = pd.to_datetime(d['date']); d['day'] = d['date'].dt.strftime('%Y-%m-%d'); d['week'] = d['date'].dt.strftime('%G-W%V')
    d['int1A'] = (d['I_quantum'].round(2) >= 0.099).astype(float)
    ds = d['day']
    d['era'] = np.select([ds < '2026-08-14', ds < '2026-08-29', ds < '2026-09-07', ds < '2026-10-01'], ['E1_slow_fine', 'E2_fast_fine', 'E3_fast_int', 'E4_slow_int'], 'E5_fast_fine')
    keep = ~as_bool(d['ens_outlier_v2'])
    out = {}
    # ---- validation of the independent base re-implementation against the master ----
    def agree(a, b, tol):
        both = a.notna() & b.notna()
        return {'nBoth': int(both.sum()), 'nExact': int(((a - b).abs() <= tol)[both].sum()), 'maxAbsDiff': float((a - b).abs()[both].max()) if both.any() else None,
                'nOnlyMaster': int((b.notna() & a.isna()).sum()), 'nOnlyOwn': int((a.notna() & b.isna()).sum())}
    out['validation'] = {'cell_spread_loaded_p95_mv': agree(d['sp95_base'], d['cell_spread_loaded_p95_mv'], 0.051),
                         'n_loaded_spread_samples': agree(d['nsp_base'].where(d['nsp_base'] > 0), d['n_loaded_spread_samples'], 0),
                         'vreg_R_pack_mohm': agree(d['R_base'], d['vreg_R_pack_mohm'], 0.011),
                         'note': 'own parser, own pairing, sklearn HuberRegressor as in production; production additionally despikes SoC (soc_spike_mask), the own code does not'}
    # ---- per-drive paired differences by regime/era ----
    P = {}
    for pref, base in (('sp95', 'sp95_base'), ('R', 'R_base')):
        vs = [c for c in R.columns if c.startswith(pref + '_') and c != base]
        for c in vs:
            v = c[len(pref) + 1:]
            blk = {}
            for lab, m in (('all', keep), ('fast', keep & (d['regime'] == 'fast')), ('slow', keep & (d['regime'] == 'slow'))):
                dd = d[m]
                both = dd[base].notna() & dd[c].notna()
                x = (dd[c] - dd[base])[both]
                blk[lab] = {'nBase': int(dd[base].notna().sum()), 'nVariant': int(dd[c].notna().sum()), 'nLost': int((dd[base].notna() & dd[c].isna()).sum()),
                            'nGained': int((dd[base].isna() & dd[c].notna()).sum()), 'nPaired': int(both.sum()),
                            'meanDiff': round(float(x.mean()), 3) if len(x) else None, 'medianDiff': round(float(x.median()), 3) if len(x) else None,
                            'ci95DayBoot': day_boot_mean(x.values, dd.loc[both, 'day'].values) if len(x) > 5 else None}
            P[f'{pref}:{v}'] = blk
    out['paired_differences'] = P
    # ---- trend refits with perturbed per-drive values ----
    T = {}

    def trend(ycol, icol, covs=('T', 'I'), mask=None, label=None):
        m = keep if mask is None else (keep & mask)
        dd = d[m].dropna(subset=[ycol, 'T_pack_mean_avg', icol]).copy()
        t0 = dd['date'].min(); dd['months'] = (dd['date'] - t0).dt.total_seconds() / (MONTH_DAYS * 86400)
        dd['y'] = dd[ycol].astype(float); dd['T'] = dd['T_pack_mean_avg']; dd['I'] = dd[icol]
        dd['fast'] = (dd['regime'] == 'fast').astype(float)
        return fit(dd, list(covs))
    T['spread_master_column'] = trend('cell_spread_loaded_p95_mv', 'peak_I_discharge')
    for v in ['base', 'sync', 'steady', 'skew+0.3', 'skew-0.3', 'tol0.1', 'dec2', 'dec3', 'drop30', 'gaps', 'quant', 'band30', 'band100', 'dis_only']:
        T[f'spread_{v}_all_drives'] = trend(f'sp95_{v}', 'peak_I_discharge')
    # slow-equivalent: fast-regime drives at dec2 (about 1.6-1.8 s), slow drives unchanged
    d['sp95_slowEq'] = np.where(d['regime'] == 'fast', d['sp95_dec2'], d['sp95_base'])
    d['R_slowEq'] = np.where(d['regime'] == 'fast', d['R_dec2'], d['R_base'])
    d['R_quantEq'] = d['R_quant']                       # every drive at 1 A / 0.1 V
    T['spread_slowEquivalent_fast_dec2'] = trend('sp95_slowEq', 'peak_I_discharge')
    T['spread_sync_plus_fast'] = trend('sp95_sync', 'peak_I_discharge', covs=('T', 'I', 'fast'))
    # resistance: S0 design (months + T + vreg_I_p95_A) on own values
    for v in ['base', 'sync', 'steady', 'skew+0.3', 'skew-0.3', 'dec2', 'dec3', 'drop30', 'gaps', 'quant']:
        d[f'Ip95x_{v}'] = d[f'Ip95_{v}'].where(d[f'R_{v}'].notna())
        T[f'vreg_{v}_S0'] = trend(f'R_{v}', f'Ip95x_{v}')
    d['Ip95x_slowEq'] = np.where(d['regime'] == 'fast', d['Ip95x_dec2'], d['Ip95x_base'])
    T['vreg_slowEquivalent_fast_dec2_S0'] = trend('R_slowEq', 'Ip95x_slowEq')
    T['vreg_master_S0'] = trend('vreg_R_pack_mohm', 'vreg_I_p95_A')
    out['trend_refits'] = T
    # ---- spread level by era for base vs sync (artifact magnitude by era) ----
    E = []
    for e, g in d[keep].groupby('era'):
        b = g.dropna(subset=['sp95_base', 'sp95_sync'])
        E.append({'era': e, 'n': int(len(b)), 'base_median': float(b['sp95_base'].median()), 'sync_median': float(b['sp95_sync'].median()),
                  'mean_base_minus_sync': round(float((b['sp95_base'] - b['sp95_sync']).mean()), 3),
                  'mean_skew+0.3_minus_base': round(float((g['sp95_skew+0.3'] - g['sp95_base']).mean()), 3)})
    out['spread_artifact_by_era'] = E
    json.dump(out, open(outp, 'w', encoding='utf-8'), indent=1, default=float)
    print(json.dumps(out['validation']))


if __name__ == '__main__':
    main()
