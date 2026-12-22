"""RC stream: secondary analyses on rc_perdrive.csv (all from the independent recomputation): distance resolution, integrator alternatives,
gap/cap loss, SoC quantisation, cohort assignment, basis mixing, stratified sample + special cases. Writes rc_analysis.json, rc_sample.csv.
Usage: python rc_analysis.py <work_dir>"""
import sys, os, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rc_lib

work = sys.argv[1]
rc = pd.read_csv(os.path.join(HERE, 'rc_perdrive.csv'), low_memory=False)
dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
sm = pd.read_csv(os.path.join(work, 'seasonal_drive_master.csv'), low_memory=False)
for f in (rc, dm, sm):
    f['key'] = f['file'].map(rc_lib.digits_key)
R = rc.set_index('key'); M = dm.set_index('key').reindex(R.index); SM = sm.set_index('key').reindex(R.index)
out = {}

# ---- 1. distance ----
du = R['distance_unrounded_km']; dmk = M['distance_km']
rep = M['distance_reset_repaired'].astype(str).eq('True')
d = (dmk - du)[~rep]
short = (du < 2) & ~rep
out['distance'] = {
    'channel': 'Пройдений шлях(загальний) (km): logger-app cumulative distance counter (raw resolution about 1e-6 km), not the vehicle odometer',
    'masterRule': 'round(odo_end,1) - round(odo_start,1) (endpoint rounding before differencing)',
    'nCompared': int(d.notna().sum()), 'maxAbsDiff_master_vs_unrounded_km': float(d.abs().max()), 'meanAbsDiff_km': float(d.abs().mean()),
    'sumDiff_km': float(d.sum()), 'n_absDiff_gt_0p05': int((d.abs() > 0.05).sum()),
    'shortTrips_lt2km': {'n': int(short.sum()), 'medianAbsRelErr': float((d[short].abs() / du[short]).median()), 'p95AbsRelErr': float((d[short].abs() / du[short]).quantile(.95)),
                         'maxAbsRelErr': float((d[short].abs() / du[short][du[short] > 0]).max())},
    'repairedRow': {k: (None if pd.isna(v) else (v if isinstance(v, str) else float(v))) for k, v in M.loc[rep, ['distance_km', 'distance_endpoint_raw_km', 'odo_start', 'odo_end']].iloc[0].items()} | {
        'file': str(M.index[rep][0]), 'rc_trip_meter_km': float(R.loc[rep, 'trip_meter_km'].iloc[0]), 'rc_speed_obd_integral_km': float(R.loc[rep, 'speed_obd_dist_km'].iloc[0])},
}
tm = R['trip_meter_km']; ok = tm.notna() & du.notna() & ~rep & (du > 0.5)
out['distance']['tripMeter_vs_odoCounter'] = {'n': int(ok.sum()), 'medianRel': float(((tm - du) / du)[ok].median()), 'p05': float(((tm - du) / du)[ok].quantile(.05)), 'p95': float(((tm - du) / du)[ok].quantile(.95))}
for sk in ('speed_obd', 'speed_vcm'):
    sd = R[sk + '_dist_km']; ok = sd.notna() & du.notna() & ~rep & (du > 0.5)
    out['distance'][sk + 'Integral_vs_odoCounter'] = {'n': int(ok.sum()), 'medianRel': float(((sd - du) / du)[ok].median()), 'p05': float(((sd - du) / du)[ok].quantile(.05)),
                                                     'p95': float(((sd - du) / du)[ok].quantile(.95)), 'sumRel': float((sd[ok].sum() - du[ok].sum()) / du[ok].sum())}

# ---- 2. integrator alternatives ----
E = R['gross_throughput_kwh'].notna()
base_thr, base_net = R.loc[E, 'gross_throughput_kwh'], R.loc[E, 'net_draw_kwh']
alts = {}
for c in [c for c in R.columns if c.startswith('alt_') and c.endswith('_thr')]:
    nm = c[4:-4]
    a = R.loc[E, c]; n = R.loc[E, 'alt_' + nm + '_net']
    rel = (a - base_thr) / base_thr
    alts[nm] = {'corpusThrKwh': float(a.sum()), 'corpusThrRelToBaseline': float(a.sum() / base_thr.sum() - 1), 'corpusNetKwh': float(n.sum()),
                'corpusNetShiftKwh': float(n.sum() - base_net.sum()), 'perDriveRelThr_p05_p50_p95': [float(rel.quantile(q)) for q in (.05, .5, .95)],
                'perDriveMaxAbsRelThr': float(rel.abs().max()), 'nDrives': int(a.notna().sum())}
out['integrators'] = {'baseline': {'name': 'piecewise-linear power with exact zero-crossing split, V nearest within 1.5 s, step cap 5 s', 'corpusThrKwh': float(base_thr.sum()), 'corpusNetKwh': float(base_net.sum()), 'nDrives': int(E.sum())}, 'alternatives': alts}

# ---- 3. gap / cap loss ----
gap_h = (R['span_paired_h'] - R['integr_time_h'])[E]
out['gapCap'] = {'corpusIntegrTimeH': float(R.loc[E, 'integr_time_h'].sum()), 'corpusPairedSpanH': float(R.loc[E, 'span_paired_h'].sum()), 'corpusDurationH_allRows': float(R.loc[E, 'duration_s'].sum() / 3600),
                 'timeLostToCapH': float(gap_h.sum()), 'nDrivesLosingGt1pctTime': int((gap_h / R.loc[E, 'span_paired_h'] > 0.01).sum()),
                 'note': 'energy across a step longer than 5 s is credited for 5 s only; the uncapped variant (pwl_nocap) bounds the effect'}

# ---- 4. SoC ----
out['soc'] = {'shareDrivesAllSamplesOn0p5Grid': float((R['soc_resid_frac'] == 0).mean()), 'minNonzeroStep_pp_median': float(R['soc_step_min'].median()),
              'nDrivesWithSpikeRemoved': int((R['n_soc_spikes'] > 0).sum()), 'spikeFiles': list(R.index[R['n_soc_spikes'] > 0]),
              'socDeltaKwhQuantum': 0.5 / 100 * rc_lib.CAP_KWH, 'endpointQuantisationBound_kwh': 2 * 0.25 / 100 * rc_lib.CAP_KWH,
              'note': 'SoC is logged on a 0.5 pp grid: soc_delta_kwh has a quantum of 0.0105 kWh (CAP_KWH=2.1, verified:false), so per-drive residuals below ~0.01 kWh are not resolvable'}
big = (R['soc_end'] - R['soc_start']).abs()
out['soc']['largestAbsDeltaSoc_pp'] = [{'file': k, 'dsoc_pp': float(R.loc[k, 'soc_end'] - R.loc[k, 'soc_start']), 'km': float(du.get(k, np.nan)), 'net_kwh': float(R.loc[k, 'net_draw_kwh']) if pd.notna(R.loc[k, 'net_draw_kwh']) else None,
                                         'residual_kwh': float(R.loc[k, 'energy_residual_kwh']) if pd.notna(R.loc[k, 'energy_residual_kwh']) else None} for k in big.sort_values(ascending=False).index[:6]]
res = R['energy_residual_kwh']; h = R['integr_time_h']; V = R['V_pack_median']
okr = res.notna() & ~M['f_domain_2p'].astype(str).eq('True')
out['soc']['impliedGlobalOffsetA_rc'] = float(res[okr].sum() * 1000 / (h[okr].sum() * (V[okr] * h[okr]).sum() / h[okr].sum()))
Sx = json.load(open(os.path.join(work, 'summary_arrays.json'), encoding='utf-8'))
pay = {r['capKwh']: r['offsetA'] for r in Sx['offsetUncertainty']['capacitySensitivity']['rows']}
sweep = {}
for cap in sorted(pay):
    resc = R['net_draw_kwh'] - (R['soc_start'] - R['soc_end']) / 100 * cap
    Vw = (V[okr] * h[okr]).sum() / h[okr].sum()
    sweep[str(cap)] = {'rc': round(float(resc[okr].sum() * 1000 / (h[okr].sum() * Vw)), 4), 'payload': pay[cap]}
out['soc']['offsetCapacitySweep_rc_vs_payload'] = sweep
out['soc']['nInSolve_rc'] = int(okr.sum())
out['soc']['publishedOffset2pA'] = float(M['I_offset_2p_A_applied'].dropna().iloc[0])

# ---- 5. cohort assignment ----
cfg = json.load(open(os.path.join(work, 'seasonal_config.json'), encoding='utf-8'))
th = cfg.get('thermalRegime', {}).get('thresholds') or cfg.get('thresholds') or {'cold_max_c': 5.0, 'warm_min_c': 15.0}
amb = SM['ambient_time_mean_c']
phys = np.where(amb.isna(), None, np.where(amb <= th.get('cold_max_c', 5.0), 'cold', np.where(amb >= th.get('warm_min_c', 15.0), 'warm', 'shoulder')))
ovr = {rc_lib.digits_key(k): v['regime'] for k, v in cfg['cohorts'].get('regimeOverrides', {}).items()}
eff = pd.Series(phys, index=SM.index).copy()
for k, v in ovr.items():
    if k in eff.index:
        eff[k] = v
out['cohort'] = {'thresholdsUsed': th, 'nPhysicalMismatch_vs_thermal_regime_physical': int((pd.Series(phys, index=SM.index).astype(str) != SM['thermal_regime_physical'].astype(str)).sum()),
                 'nEffectiveMismatch_vs_thermal_regime_raw': int((eff.astype(str) != SM['thermal_regime_raw'].astype(str)).sum()),
                 'counts_thermal_regime': SM['thermal_regime'].value_counts(dropna=False).to_dict(), 'overrides': ovr,
                 'nearBoundary_within0p5C': int(((amb - 5).abs() <= 0.5).sum() + ((amb - 15).abs() <= 0.5).sum()),
                 'ambientSourcePrimary': SM['ambient_source_primary'].value_counts(dropna=False).to_dict()}
for c in ('distance_km', 'duration_s', 'gross_throughput_kwh', 'integr_time_h'):
    out['cohort']['seasonalMaster_' + c + '_nDiff_vs_master'] = int(((SM[c] - M[c]).abs() > 1e-9).sum() + (SM[c].isna() != M[c].isna()).sum())
ratio = SM['gtc'] / M['gtc']
out['basisMixing'] = {'seasonalMaster_gtc_sum': float(SM['gtc'].sum()), 'driveMaster_gtc_sum': float(M['gtc'].sum()),
                      'perDriveRatio_seasonal_over_master_p05_p50_p95': [float(ratio.quantile(q)) for q in (.05, .5, .95)],
                      'rc_rated_gtc_sum_AhThr_over_5': float(R['ah_throughput'].sum() / 5), 'rc_legacy_gtc_sum_kWhThr_over_2p1': float(R['gross_throughput_kwh'].sum() / 2.1),
                      'rc_kwh_per_ah_median_V': float((R['gross_throughput_kwh'] * 1000 / R['ah_throughput']).median()),
                      'impliedRatedEnergy_5Ah_x_Veff_kWh': float(5 * (R['gross_throughput_kwh'].sum() * 1000 / R['ah_throughput'].sum()) / 1000)}

# ---- 6. stratified sample (seeded) + special cases ----
strata = pd.DataFrame({'month': M['date'].str[:7], 'type': M['drive_type'].fillna('unknown'), 'cohort': SM['thermal_regime'].fillna('none')}, index=R.index)
rng = np.random.default_rng(42)
pick = []
for _, g in strata.groupby(['cohort', 'month', 'type']):
    pick += list(rng.choice(g.index, size=min(len(g), 2), replace=False))
special = set(R.index[R['gross_throughput_kwh'].isna()]) | set(R.index[R['n_dup_time_rows'] > 0]) | set(R.index[R['n_soc_spikes'] > 0]) | set(R.index[rep]) \
          | set(R.sort_values('max_gap_any_s').index[-10:])
cmp = json.load(open(os.path.join(HERE, 'rc_compare.json'), encoding="utf-8"))
overtol = {}
for c, v in cmp.items():
    if isinstance(v, dict) and 'overTolFiles' in v:
        for f in v['overTolFiles'] + v.get('nullMismatchFiles', []):
            overtol.setdefault(f, []).append(c)
samp = sorted(set(pick) | special)
S = pd.DataFrame({'file': samp, 'stratifiedPick': [k in pick for k in samp], 'specialCase': [k in special for k in samp],
                  'cohort': strata.loc[samp, 'cohort'].values, 'month': strata.loc[samp, 'month'].values, 'type': strata.loc[samp, 'type'].values,
                  'columnsOutsideTolerance': [';'.join(overtol.get(k, [])) for k in samp]})
S.to_csv(os.path.join(HERE, 'rc_sample.csv'), index=False)
out['sample'] = {'nStratified': len(set(pick)), 'nSpecial': len(special), 'nTotal': len(samp), 'nStrata': int(strata.groupby(['cohort', 'month', 'type']).ngroups),
                 'cohortCounts': S.loc[S.stratifiedPick, 'cohort'].value_counts().to_dict(), 'nWithAnyOverTol': int((S.columnsOutsideTolerance != '').sum()),
                 'note': 'the full corpus (606) was recomputed; the sample is the reported stratified subset; seed 42, up to 2 drives per cohort x month x drive_type stratum'}
out['specialCases'] = {'noEnergy_noIVseries': list(R.index[R['gross_throughput_kwh'].isna() & R['n_pairs'].isna()]),
                       'noEnergy_noIntegrablePairs': list(R.index[R['gross_throughput_kwh'].isna() & R['n_pairs'].notna()]),
                       'zeroBms19colSchema_briefs2': ['20260816_124817.csv', '20260816_144003.csv'],
                       'dupTimestampFiles': int((R['n_dup_time_rows'] > 0).sum()), 'midnightRollovers': int(R['n_rollovers'].sum()), 'backwardSteps': int(R['n_backward_steps'].sum()),
                       'unparsedTimes': int(R['n_time_unparsed'].sum()), 'largestGapS': float(R['max_gap_any_s'].max())}
json.dump(out, open(os.path.join(HERE, 'rc_analysis.json'), 'w', encoding="utf-8"), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
print(json.dumps(out, default=str)[:6000])
