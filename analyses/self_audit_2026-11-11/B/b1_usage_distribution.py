"""Workstream B, script 1: real-use distribution from drive_master.csv (+ seasonal_drive_master.csv, ah_throughput.csv).
Read-only on inputs. Output: b1_usage_distribution.json (same folder)."""
import json, os, hashlib
import numpy as np, pandas as pd
from scipy.optimize import least_squares
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
CAP_AH = 5.0  # rated reference (documentary, verified:false)


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


def load():
    dm = pd.read_csv(os.path.join(ROOT, 'drive_master.csv'))
    sm = pd.read_csv(os.path.join(ROOT, 'seasonal_drive_master.csv'))
    ah = pd.read_csv(os.path.join(ROOT, 'ah_throughput.csv'))
    keep = ['file', 'ambient_start_c', 'ambient_time_mean_c', 'pack_temp_time_mean_c', 'pack_temp_max_c', 'pack_temp_start_c',
            'oil_temp_start_c', 'engine_coolant_start_c', 'batt_intake_start_c', 'logged_gap_h', 'cold_soak_status',
            'thermal_regime', 'local_iso', 'unlogged_distance_est_km', 'soc_mean_wtd_pct']
    d = dm.merge(sm[keep], on='file', how='left').merge(ah[['file', 'ah_discharge', 'ah_charge', 'ah_throughput']], on='file', how='left')
    d['t0'] = pd.to_datetime(d['local_iso'].str.slice(0, 19))
    d['t1'] = d['t0'] + pd.to_timedelta(d['duration_s'], unit='s')
    d = d.sort_values('t0').reset_index(drop=True)
    d['gap_h'] = (d['t0'] - d['t1'].shift(1)).dt.total_seconds() / 3600
    d['date'] = pd.to_datetime(d['date'])
    d['month'] = d['date'].dt.month
    d['clean'] = d['ens_outlier_v2'].astype(str).str.lower().isin(['false', '0', '0.0'])
    d['dclass'] = d['drive_type'].replace({'mixed_highway': 'highway'})
    return d


def q(s, ps=(5, 25, 50, 75, 95)):
    s = pd.Series(s).replace([np.inf, -np.inf], np.nan).dropna().astype(float)
    if not len(s):
        return None
    o = {f'p{p}': round(float(np.percentile(s, p)), 3) for p in ps}
    o.update(n=int(len(s)), mean=round(float(s.mean()), 3), min=round(float(s.min()), 3), max=round(float(s.max()), 3))
    return o


def main():
    d = load()
    out = {'inputs': {'drive_master_md5': md5(os.path.join(ROOT, 'drive_master.csv')), 'nRows': len(d), 'nClean': int(d.clean.sum())}}
    span = (d.date.max() - d.date.min()).days + 1
    days = d.groupby('date')
    wk = d.date.dt.to_period('W')
    out['frequency'] = {
        'firstDate': str(d.date.min().date()), 'lastDate': str(d.date.max().date()), 'spanDays': span, 'loggedDays': int(days.ngroups),
        'loggedDayShare': round(days.ngroups / span, 3), 'drivesPerLoggedDay': q(days.size()), 'drivesPerCalendarDay': round(len(d) / span, 2),
        'drivesPerWeek': q(d.groupby(wk).size()), 'loggedDaysPerWeek': q(d.groupby(wk).date.nunique()),
        'kmPerLoggedDay': q(days.distance_km.sum()), 'hoursPerLoggedDay': q(days.duration_s.sum() / 3600),
        'loggedKmTotal': round(float(d.distance_km.sum()), 1), 'loggedKmPerYearRate': round(float(d.distance_km.sum()) / span * 365.25),
        'unloggedKmEstTotal': round(float(d.unlogged_distance_est_km.fillna(0).sum()), 1), 'loggedHoursTotal': round(float(d.duration_s.sum() / 3600), 1),
        'driveTimeShareOfCalendar': round(float(d.duration_s.sum() / 3600) / (span * 24), 4)}
    out['perDrive'] = {
        'distanceKm': q(d.distance_km), 'durationMin': q(d.duration_s / 60), 'shareUnder2km': round(float((d.distance_km < 2).mean()), 3),
        'shareUnder5km': round(float((d.distance_km < 5).mean()), 3), 'shareUnder10min': round(float((d.duration_s < 600).mean()), 3),
        'kmShareOfDrivesOver50km': round(float(d.loc[d.distance_km > 50, 'distance_km'].sum() / d.distance_km.sum()), 3)}
    g = d.gap_h.dropna()
    bins = [-1e9, 0.25, 1, 4, 12, 24, 1e9]
    labs = ['<15min', '15min-1h', '1-4h', '4-12h', '12-24h', '>24h']
    d['gapClass'] = pd.cut(d.gap_h, bins, labels=labs)
    out['interDriveGaps'] = {
        'hours': q(g), 'classShare': {k: round(float(v), 3) for k, v in d.gapClass.value_counts(normalize=True).reindex(labs).items()},
        'longestGapsH': [round(float(x), 1) for x in g.sort_values().tail(5)], 'nGapsOver48h': int((g > 48).sum())}
    d['packMinusAmbStart'] = d.pack_temp_start_c - d.ambient_start_c
    d['coolMinusAmbStart'] = d.engine_coolant_start_c - d.ambient_start_c
    out['startState'] = {
        'packStartC': q(d.pack_temp_start_c), 'coolantStartC': q(d.engine_coolant_start_c), 'oilStartC': q(d.oil_temp_start_c), 'ambientStartC': q(d.ambient_start_c),
        'packMinusAmbientStartC': q(d.packMinusAmbStart), 'coolantWarmStartShare_ge60C': round(float((d.engine_coolant_start_c >= 60).mean()), 3),
        'coolantStartShare_lt40C': round(float((d.engine_coolant_start_c < 40).mean()), 3),
        'coolantNearAmbientShare_within5C': round(float((d.coolMinusAmbStart.abs() <= 5).mean()), 3),
        'coldSoakStatus': d.cold_soak_status.value_counts().to_dict(), 'packStartBelow10C_n': int((d.pack_temp_start_c < 10).sum()),
        'packStartBelow15C_n': int((d.pack_temp_start_c < 15).sum()), 'packStartGe35C_n': int((d.pack_temp_start_c >= 35).sum()),
        'byGapClass': {k: {'n': int(len(x)), 'packMinusAmbMed': round(float(x.packMinusAmbStart.median()), 1),
                           'coolantMinusAmbMed': round(float(x.coolMinusAmbStart.median()), 1),
                           'coolantStartMed': round(float(x.engine_coolant_start_c.median()), 1)} for k, x in d.groupby('gapClass', observed=True)}}
    # pack cool-down time constant from consecutive drives (proxy: previous drive's max mean-pack T as its end temperature)
    p = d.copy()
    p['prevMax'] = p.pack_temp_max_c.shift(1)
    p['prevAmb'] = p.ambient_time_mean_c.shift(1)
    p = p[(p.gap_h > 0.25) & (p.gap_h < 36)].copy()
    amb = (p.prevAmb + p.ambient_start_c) / 2
    p['e0'] = p.prevMax - amb
    p['e1'] = p.pack_temp_start_c - amb
    p = p[(p.e0 > 4)].dropna(subset=['e0', 'e1'])

    def fit(s, x0):
        return least_squares(lambda th: s.e0.values * np.exp(-s.gap_h.values / th[0]) + th[1] - s.e1.values, x0, loss='soft_l1',
                             bounds=([0.2, -10], [200, 20]))
    f = fit(p, [6.0, 2.0])
    rng = np.random.default_rng(42)
    grp = {k: v for k, v in p.groupby('date')}
    dd = list(grp)
    taus = []
    for _ in range(400):
        s = pd.concat([grp[dd[i]] for i in rng.integers(0, len(dd), len(dd))])
        taus.append(fit(s, f.x).x[0])
    out['packCooldown'] = {
        'model': 'T_start_next - amb = (Tmax_prev - amb)*exp(-gap/tau) + c; amb = mean of the two drives ambient; soft-L1; day-cluster bootstrap 400',
        'nPairs': int(len(p)), 'tauH': round(float(f.x[0]), 2),
        'tauCi95': [round(float(np.percentile(taus, 2.5)), 2), round(float(np.percentile(taus, 97.5)), 2)], 'offsetC': round(float(f.x[1]), 2),
        'caveat': 'previous-drive max is a proxy for end temperature; ambient is the uncalibrated vehicle sensor; parked location (sun/garage) unobserved'}
    c = d[d.clean].copy()
    c['crD'] = c.peak_I_discharge.abs() / CAP_AH
    c['crC'] = c.peak_I_charge.abs() / CAP_AH
    c['meanC'] = c.ah_throughput / c.integr_time_h / CAP_AH
    c['ahPerKm'] = np.where(c.distance_km > 0.5, c.ah_throughput / c.distance_km, np.nan)
    c['fcePerH'] = c.ah_throughput / (2 * CAP_AH) / c.integr_time_h
    out['intensityClean'] = {
        'capRefAh': CAP_AH, 'peakDischargeCrate': q(c.crD), 'peakChargeCrate': q(c.crC), 'meanAbsCrate': q(c.meanC), 'fcePerHour': q(c.fcePerH),
        'ahPerKm': q(c.ahPerKm), 'peakDischargeKw': q(c.peak_discharge_kw), 'peakChargeKw': q(c.peak_charge_kw.abs()), 'socMin': q(c.soc_min),
        'socMax': q(c.soc_max), 'socBandPp': q(c.soc_band), 'socStart': q(c.soc_start), 'socMeanWtd': q(c.soc_mean_wtd_pct),
        'rfDodWmeanPct': q(c.rf_dod_wmean_pct), 'rfDodMaxPct': q(c.rf_dod_max_pct), 'packTmeanC': q(c.T_pack_mean_avg), 'packTmaxC': q(c.T_pack_mean_max),
        'corr_peakChargeCrate_vs_packT': round(float(c[['crC', 'T_pack_mean_avg']].corr().iloc[0, 1]), 3),
        'peakChargeCrate_packLt15_med': round(float(c.loc[c.T_pack_mean_avg < 15, 'crC'].median()), 2),
        'peakChargeCrate_packGe25_med': round(float(c.loc[c.T_pack_mean_avg >= 25, 'crC'].median()), 2)}

    def cls(x):
        km = x.distance_km.sum()
        return {'n': int(len(x)), 'km': round(float(km), 0), 'h': round(float(x.duration_s.sum() / 3600), 1),
                'ahPerKm': round(float(x.ah_throughput.sum() / km), 4) if km > 0 else None,
                'fcePer100km': round(float(x.ah_throughput.sum() / (2 * CAP_AH) / km * 100), 3) if km > 0 else None,
                'meanAbsCrateMed': round(float(x.meanC.median()), 2), 'peakChargeCrateMed': round(float(x.crC.median()), 1),
                'socBandMed': round(float(x.soc_band.median()), 1),
                'packTmeanTw': round(float(np.average(x.pack_temp_time_mean_c.fillna(x.pack_temp_time_mean_c.median()), weights=x.duration_s)), 1),
                'distMedKm': round(float(x.distance_km.median()), 1)}
    tot = c.distance_km.sum()
    out['mixClean'] = {k: dict(cls(x), kmShare=round(float(x.distance_km.sum() / tot), 3), countShare=round(len(x) / len(c), 3),
                               timeShare=round(float(x.duration_s.sum() / c.duration_s.sum()), 3)) for k, x in c.groupby('drive_type')}
    mo = {}
    for m, x in c.groupby('month'):
        w = x.duration_s
        tp = x.pack_temp_time_mean_c
        nd = x.date.nunique()
        mo[int(m)] = dict(
            cls(x), days=int(nd), kmPerLoggedDay=round(float(x.distance_km.sum() / nd), 1), drivesPerLoggedDay=round(len(x) / nd, 2),
            ambientTwC=round(float(np.average(x.ambient_time_mean_c, weights=w)), 1),
            ambientDailyMin=round(float(x.groupby('date').ambient_time_mean_c.mean().min()), 1),
            packStartMedC=round(float(x.pack_temp_start_c.median()), 1), packStartMinC=round(float(x.pack_temp_start_c.min()), 1),
            urbanKmShare=round(float(x.loc[x.drive_type == 'urban', 'distance_km'].sum() / x.distance_km.sum()), 3),
            highwayKmShare=round(float(x.loc[x.dclass == 'highway', 'distance_km'].sum() / x.distance_km.sum()), 3),
            driveTimeSharePackLt15=round(float(w[tp < 15].sum() / w.sum()), 3), driveTimeSharePackLt10=round(float(w[tp < 10].sum() / w.sum()), 3),
            driveTimeSharePackGe35=round(float(w[tp >= 35].sum() / w.sum()), 3),
            ahSharePackLt15=round(float(x.ah_throughput[tp < 15].sum() / x.ah_throughput.sum()), 3),
            coolantColdStartShare=round(float((x.engine_coolant_start_c < 40).mean()), 3), under5kmShare=round(float((x.distance_km < 5).mean()), 3))
    out['monthlyClean'] = mo
    json.dump(out, open(os.path.join(HERE, 'b1_usage_distribution.json'), 'w', encoding="utf-8"), indent=1, default=str)
    print(json.dumps(out, default=str))


if __name__ == '__main__':
    main()
