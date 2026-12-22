"""RC stream: compare the independent recomputation (rc_perdrive.csv) with drive_master.csv, ah_throughput.csv, fuelAnalytics.trips,
fuel_recon_master.csv, seasonal_drive_master.csv and the aggregate summary_arrays.json values. Tolerances = half the last published
decimal of the compared column (+1e-9), i.e. a pure-rounding tolerance; anything beyond is a discrepancy. Writes rc_compare.json and
rc_discrepancies.csv. Usage: python rc_compare.py <work_dir>"""
import sys, os, json, re
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rc_lib

work = sys.argv[1]
rc = pd.read_csv(os.path.join(HERE, 'rc_perdrive.csv'), low_memory=False)
dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
rc['key'] = rc['file'].map(rc_lib.digits_key); dm['key'] = dm['file'].map(rc_lib.digits_key)
M = dm.set_index('key'); R = rc.set_index('key').reindex(M.index)

# column -> (tolerance, note)
TOL = {
    'duration_s': (0.05 + 1e-6, '1 dp'), 'odo_start': (0.05 + 1e-9, '1 dp'), 'odo_end': (0.05 + 1e-9, '1 dp'), 'distance_km': (0.005 + 1e-9, '2 dp of rounded endpoints'),
    'n_I_samples': (0, 'count'), 'gross_discharge_kwh': (5e-5 + 1e-9, '4 dp'), 'gross_charge_kwh': (5e-5 + 1e-9, '4 dp'), 'gross_throughput_kwh': (1e-4 + 1e-9, 'sum of two 4-dp roundings'),
    'net_draw_kwh': (1e-4 + 1e-9, 'difference of two 4-dp roundings'), 'n_sign_crossings': (0, 'count'), 'integr_time_h': (5e-5 + 1e-9, '4 dp'),
    'V_pack_median': (0.05 + 1e-9, '1 dp'), 'peak_discharge_kw': (0.05 + 1e-9, '1 dp'), 'peak_charge_kw': (0.05 + 1e-9, '1 dp'), 'peak_I_discharge': (0.05 + 1e-9, '1 dp'), 'peak_I_charge': (0.05 + 1e-9, '1 dp'),
    'charge_eng_on_kwh': (5e-5 + 1e-9, '4 dp'), 'charge_eng_off_kwh': (5e-5 + 1e-9, '4 dp'), 'charge_pure_regen_kwh': (5e-5 + 1e-9, '4 dp'), 'charge_dual_kwh': (5e-5 + 1e-9, '4 dp'),
    'charge_eng_only_kwh': (5e-5 + 1e-9, '4 dp'), 'charge_lowtq_engoff_kwh': (5e-5 + 1e-9, '4 dp'),
    'soc_start': (0.05 + 1e-9, '1 dp'), 'soc_end': (0.05 + 1e-9, '1 dp'), 'soc_min': (0.05 + 1e-9, '1 dp'), 'soc_max': (0.05 + 1e-9, '1 dp'),
    'soc_delta_kwh': (5e-5 + 1e-9, '4 dp'), 'energy_residual_kwh': (1.5e-4 + 1e-9, '4 dp of a value built from 4-dp inputs'),
    'rf_efc': (5e-5 + 1e-9, '4 dp'), 'rf_efc_f05': (5e-5 + 1e-9, '4 dp'), 'rf_n_cycles': (0.05 + 1e-9, '1 dp'),
    'stationary_pct': (0.05 + 1e-9, '1 dp'), 'engine_on_pct': (0.05 + 1e-9, '1 dp'),
}
res = {}
disc = []
for c, (tol, note) in TOL.items():
    if c not in M.columns or c not in R.columns:
        res[c] = {'status': 'not compared (missing column)', 'inMaster': c in M.columns, 'inRC': c in R.columns}
        continue
    a = pd.to_numeric(M[c], errors='coerce'); b = pd.to_numeric(R[c], errors='coerce')
    both = a.notna() & b.notna()
    nullmis = a.isna() != b.isna()
    d = (a - b).abs()
    bad = both & (d > tol)
    res[c] = {'tol': tol, 'tolBasis': note, 'nBoth': int(both.sum()), 'nNullPatternMismatch': int(nullmis.sum()), 'nOverTol': int(bad.sum()),
              'maxAbsDiff': float(d[both].max()) if both.any() else None, 'masterSum': float(a[both].sum()), 'rcSum': float(b[both].sum()),
              'nullMismatchFiles': list(M.index[nullmis])[:20], 'overTolFiles': list(M.index[bad])[:20]}
    for k in M.index[bad | nullmis]:
        disc.append({'file': k, 'column': c, 'master': a.get(k), 'rc': b.get(k), 'absDiff': d.get(k), 'tol': tol})
# string columns
for c in ('speed_source',):
    eq = (M[c].astype(str) == R[c].astype(str))
    res[c] = {'nEqual': int(eq.sum()), 'nDiffer': int((~eq).sum()), 'files': list(M.index[~eq])[:20]}
# derived ratio columns rebuilt from master inputs (internal consistency, not raw)
cons = {}
thr = M['gross_throughput_kwh']
cons['gtc_eq_thr_over_2p1'] = int(((M['gtc'] - (thr / 2.1).round(4)).abs() > 1.01e-4).sum())
cons['fce_eq_thr_over_4p2'] = int(((M['fce'] - (thr / 4.2).round(4)).abs() > 1.01e-4).sum())
nd = M['net_draw_kwh'] / M['distance_km'] * 100
okd = M['distance_km'] > 0
cons['net_draw_per100km_rebuild_overTol'] = int(((M['net_draw_per100km'] - nd).abs()[okd] > 0.0051 + 1e-4 * nd.abs()[okd]).sum())
off = M['I_offset_2p_A_applied']
cons['offset2p_values'] = sorted(set(off.dropna().round(6)))
h = M['integr_time_h'].fillna(M['duration_s'] / 3600)
exp_off = off.dropna().iloc[0] * M['V_pack_median'] * h / 1000
cons['offset_2p_kwh_removed_overTol'] = int(((M['offset_2p_kwh_removed'] - exp_off).abs() > 6e-5).sum())
cons['net_draw_kwh_corr2p_overTol'] = int(((M['net_draw_kwh_corr2p'] - (M['net_draw_kwh'] - exp_off)).abs() > 1.6e-4).sum())
cons['residual_eq_net_minus_socdelta_overTol'] = int(((M['energy_residual_kwh'] - (M['net_draw_kwh'] - M['soc_delta_kwh'])).abs() > 1.6e-4).sum())
cons['socdelta_eq_dsoc_x_2p1_overTol'] = int(((M['soc_delta_kwh'] - (M['soc_start'] - M['soc_end']) / 100 * 2.1).abs() > 6e-5).sum())
cons['charge_split_sum_eq_gross_charge_overTol'] = int(((M['charge_eng_on_kwh'] + M['charge_eng_off_kwh'] - M['gross_charge_kwh']).abs() > 2.1e-4).sum())
four = M[['charge_eng_only_kwh', 'charge_dual_kwh', 'charge_pure_regen_kwh', 'charge_lowtq_engoff_kwh']].sum(axis=1, min_count=4)
cons['charge_4way_sum_eq_gross_charge_overTol'] = int(((four - M['gross_charge_kwh']).abs() > 3.1e-4).sum())
cons['cap_ah_est_eq_2100_over_Vmed_overTol'] = int(((M['cap_ah_est'] - 2100 / M['V_pack_median']).abs() > 0.011).sum())
res['_internalConsistency'] = cons

# ---- Ah sidecar ----
A = pd.read_csv(os.path.join(work, 'ah_throughput.csv')); A['key'] = A['file'].map(rc_lib.digits_key); A = A.set_index('key').reindex(M.index)
ah = {}
for c in ('ah_discharge', 'ah_charge', 'ah_throughput', 'ah_net'):
    a, b = A[c], R[c]
    both = a.notna() & b.notna()
    ah[c] = {'nBoth': int(both.sum()), 'nNullMismatch': int((a.isna() != b.isna()).sum()), 'maxAbsDiff': float((a - b).abs()[both].max()),
             'nOver_1e-5': int(((a - b).abs()[both] > 1.01e-6 * 10).sum()), 'sidecarSum': float(a[both].sum()), 'rcSum': float(b[both].sum())}
res['ahSidecar'] = ah

# ---- fuel ----
S = json.load(open(os.path.join(work, 'summary_arrays.json'), encoding='utf-8'))
trips = pd.DataFrame(S['fuelAnalytics']['trips']); trips['key'] = trips['id'].map(rc_lib.digits_key); trips = trips.set_index('key')
Rf = R.reindex(trips.index)
fu = {'nTrips': int(len(trips)),
      'V_cnt_maxAbsDiff': float((trips['V_cnt'] - Rf['fuel_counter_L']).abs().max()),
      'V_cnt_nOver_5e-5': int(((trips['V_cnt'] - Rf['fuel_counter_L']).abs() > 5e-5 + 1e-9).sum()),
      'V_int_maxAbsDiff_vs_rc_zohright': float((trips['V_int'] - Rf['fuel_rate_int_L_zohright']).abs().max()),
      'V_int_nOver_5e-4': int(((trips['V_int'] - Rf['fuel_rate_int_L_zohright']).abs() > 5e-4).sum()),
      'sum_V_cnt_payload': float(trips['V_cnt'].sum()), 'sum_V_cnt_rc': float(Rf['fuel_counter_L'].sum()),
      'sum_V_int_payload': float(trips['V_int'].sum()), 'sum_rate_int_rc_zohright': float(Rf['fuel_rate_int_L_zohright'].sum()),
      'sum_rate_int_rc_trap': float(Rf['fuel_rate_int_L_trap'].sum()), 'fuelStates_all_litres': S['fuelStates']['groups']['all']['litres'],
      'nRcCounterAvailable_allCanonical': int(R['fuel_counter_L'].notna().sum()), 'rcCounterPositive_allCanonical': int((R['fuel_counter_L'] > 0).sum())}
fu['worstVcnt'] = [{'file': k, 'payload': float(trips.loc[k, 'V_cnt']), 'rc': float(Rf.loc[k, 'fuel_counter_L'])}
                   for k in (trips['V_cnt'] - Rf['fuel_counter_L']).abs().sort_values(ascending=False).index[:5]]
FR = pd.read_csv(os.path.join(work, 'fuel_recon_master.csv')); FR['key'] = FR['file'].map(rc_lib.digits_key); FR = FR.set_index('key')
Rr = R.reindex(FR.index)
L_recon = FR['fuel_L_per_100km'] * FR['distance_km'] / 100
m = Rr['fuel_counter_L'].notna() & L_recon.notna() & (FR['distance_km'] > 0)
fu['recon'] = {'nRows': int(len(FR)), 'nCompared': int(m.sum()), 'sum_L_recon_from_L100xkm': float(L_recon[m].sum()), 'sum_counter_rc': float(Rr['fuel_counter_L'][m].sum()),
               'sum_rateint_rc': float(Rr['fuel_rate_int_L_zohright'][m].sum()),
               'medianRelDiff_recon_vs_counter': float(((L_recon - Rr['fuel_counter_L']) / Rr['fuel_counter_L'])[m & (Rr['fuel_counter_L'] > 0.05)].median()),
               'medianRelDiff_recon_vs_rateint': float(((L_recon - Rr['fuel_rate_int_L_zohright']) / Rr['fuel_rate_int_L_zohright'])[m & (Rr['fuel_rate_int_L_zohright'] > 0.05)].median()),
               'distance_recon_vs_master_nDiff': int((FR['distance_km'] - M.reindex(FR.index)['distance_km']).abs().gt(1e-6).sum())}
res['fuel'] = fu

# ---- aggregates ----
meta = S['meta']; mc = S['metricConvention']
agg = {
    'totalKm': {'payload': meta['totalKm'], 'rc': round(float(R['distance_km'].sum()), 1), 'master': round(float(M['distance_km'].sum()), 1)},
    'totalHours': {'payload': meta['totalHours'], 'rc': round(float(R['duration_s'].sum()) / 3600, 1)},
    'grossThroughputKwh': {'payload': meta['grossThroughputKwh'], 'rc': round(float(R['gross_throughput_kwh'].sum()), 1)},
    'mc.grossDischargeKwh': {'payload': mc['grossDischargeKwh'], 'rc': round(float(R['gross_discharge_kwh'].sum()), 2)},
    'mc.grossChargeKwh': {'payload': mc['grossChargeKwh'], 'rc': round(float(R['gross_charge_kwh'].sum()), 2)},
    'mc.grossDischargeAh': {'payload': mc['grossDischargeAh'], 'rc': round(float(R['ah_discharge'].sum()), 1)},
    'mc.grossChargeAh': {'payload': mc['grossChargeAh'], 'rc': round(float(R['ah_charge'].sum()), 1)},
    'gtcSum(rated5Ah: Ah_thr/5)': {'payload': meta['gtcSum'], 'rc': round(float(R['ah_throughput'].sum()) / 5, 1)},
    'fceSum(rated5Ah: Ah_thr/10)': {'payload': meta['fceSum'], 'rc': round(float(R['ah_throughput'].sum()) / 10, 1)},
    'mc.efcStandard(Ah_dis/5)': {'payload': mc['efcStandard'], 'rc': round(float(R['ah_discharge'].sum()) / 5, 1)},
    'legacy gtc sum (kWh_thr/2.1) [master column]': {'payload_meta_gtcSum': meta['gtcSum'], 'rc': round(float(R['gross_throughput_kwh'].sum()) / 2.1, 1), 'master_sum_gtc_column': round(float(M['gtc'].sum()), 1)},
    'rfEfcSum': {'payload': meta['rfEfcSum'], 'rc': round(float(R['rf_efc'].sum()), 1)},
    'engineOnHours': {'payload': meta['engineOnHours'], 'rc': round(float((R['engine_on_pct'] / 100 * R['duration_s']).sum()) / 3600, 1)},
    'stationaryHours': {'payload': meta['stationaryHours'], 'rc': round(float((R['stationary_pct'] / 100 * R['duration_s']).sum()) / 3600, 1)},
    'energyPath.chargeKwh(clean)': {'payload': S['energyPath']['chargeKwh'], 'rc': round(float(R.loc[~M['ens_outlier_v2'].astype(str).eq('True'), 'gross_charge_kwh'].sum()), 2)},
    'energyPath.pure_regen(clean)': {'payload': [x for x in S['energyPath']['chargeSources'] if x['key'] == 'pure_regen'][0]['kwh'],
                                     'rc': round(float(R.loc[~M['ens_outlier_v2'].astype(str).eq('True'), 'charge_pure_regen_kwh'].sum()), 2)},
    'ahSummary.ahNet': {'payload': json.load(open(os.path.join(work, 'ah_throughput_summary.json'), encoding="utf-8"))['totals']['ahNet'], 'rc': round(float(R['ah_net'].sum()), 4)},
}
for k, v in agg.items():
    if 'payload' in v:
        v['absDiff'] = round(abs(v['payload'] - v['rc']), 6)
res['aggregates'] = agg
json.dump(res, open(os.path.join(HERE, 'rc_compare.json'), 'w', encoding="utf-8"), indent=1, default=float)
pd.DataFrame(disc).to_csv(os.path.join(HERE, 'rc_discrepancies.csv'), index=False)
for c, v in res.items():
    print(c, json.dumps(v, default=float)[:600])
