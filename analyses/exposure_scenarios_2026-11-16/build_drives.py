"""Per-drive exposure table from the independent 1 Hz grid (own estimators). Writes results/drives.csv and events."""
import os, numpy as np, pandas as pd
from common import *

g = load_grid()
SPB = [0, 1, 20, 40, 60, 90, 120, 400]; SPL = ['stop', '1-20', '20-40', '40-60', '60-90', '90-120', '120+']
rows = []; events = []
for key, d in g.groupby('key', sort=True):
    d = d.reset_index(drop=True)
    n = len(d)
    I = d['I'].values.astype(float); V = d['V'].values.astype(float)
    okI = np.isfinite(I)
    Tm = d['Tm'].ffill().bfill(limit=180).values.astype(float)
    Tlo = d['Tmin'].ffill().bfill(limit=180).values.astype(float)
    T1 = d['T1'].ffill().bfill(limit=180).values.astype(float)
    soc = d['soc'].ffill().bfill(limit=60).values.astype(float)
    spd = d['spd'].values.astype(float)
    rpm = d['rpm'].values.astype(float)
    ch = np.where(okI, np.clip(I, 0, None), 0.0); di = np.where(okI, np.clip(-I, 0, None), 0.0)
    r_ = {'key': key, 'n_s': n, 'I_s': int(okI.sum()), 'ah_chg': ch.sum() / 3600, 'ah_dis': di.sum() / 3600}
    P = np.where(okI & np.isfinite(V), I * V / 1000.0, 0.0)
    r_['kwh_chg'] = np.clip(P, 0, None).sum() / 3600; r_['kwh_dis'] = np.clip(-P, 0, None).sum() / 3600
    r_['i2_a2h'] = np.where(okI, I * I, 0).sum() / 3600
    r_['V_med'] = np.nanmedian(V) if np.isfinite(V).any() else np.nan
    # temperature
    tb = np.digitize(Tm, TBINS[1:-1]); tv = np.isfinite(Tm)
    for i, lab in enumerate(TLAB):
        mk = tv & (tb == i)
        r_[f'h_T_{lab}'] = mk.sum() / 3600
        r_[f'ahc_T_{lab}'] = ch[mk].sum() / 3600; r_[f'ahd_T_{lab}'] = di[mk].sum() / 3600
    r_['ah_noT'] = (ch + di)[~tv].sum() / 3600
    sb = np.digitize(soc, SOCBINS[1:-1]); sv = np.isfinite(soc)
    for i, lab in enumerate(SOCLAB):
        mk = sv & (sb == i)
        r_[f'h_S_{lab}'] = mk.sum() / 3600; r_[f'ah_S_{lab}'] = (ch + di)[mk].sum() / 3600
    for ea in (40, 50, 60):
        af = arrh(Tm, ea)
        r_[f'afh_{ea}'] = np.nansum(af) / 3600           # Arrhenius-weighted hours (time dose)
        r_[f'afah_{ea}'] = np.nansum(af * (ch + di)) / 3600  # Arrhenius-weighted Ah (cycle dose)
    r_['T_valid_h'] = tv.sum() / 3600
    fv = np.flatnonzero(np.isfinite(d['Tm'].values))
    if len(fv):
        r_['T_start'] = d['Tm'].values[fv[0]]; r_['T_start_lag_s'] = int(fv[0]); r_['T_end'] = d['Tm'].values[fv[-1]]
        r_['T_max'] = np.nanmax(Tm); r_['T_mean'] = np.nanmean(Tm); r_['T1_max'] = np.nanmax(T1)
        r_['T1_start'] = T1[fv[0]]; r_['Tlo_start'] = Tlo[fv[0]]; r_['Tlo_min'] = np.nanmin(Tlo)
        r_['probe_spread_max'] = np.nanmax(d['Tmax'].values - d['Tmin'].values)
        r_['probe_spread_mean'] = np.nanmean(d['Tmax'].values - d['Tmin'].values)
        r_['T1_minus_Tm_mean'] = np.nanmean(d['T1'].values - d['Tm'].values)
    if sv.any():
        fs = np.flatnonzero(sv)
        r_['soc_start'] = soc[fs[0]]; r_['soc_end'] = soc[fs[-1]]; r_['soc_mean'] = np.nanmean(soc)
        r_['soc_min'] = np.nanmin(soc); r_['soc_max'] = np.nanmax(soc)
    # speed / distance
    sp = np.where(np.isfinite(spd), spd, 0.0)
    r_['km'] = sp.sum() / 3600; r_['spd_s'] = int(np.isfinite(spd).sum()); r_['moving_s'] = int((sp > 1).sum())
    spb = np.digitize(sp, SPB[1:-1])
    for i, lab in enumerate(SPL):
        mk = np.isfinite(spd) & (spb == i)
        r_[f's_v_{lab}'] = int(mk.sum()); r_[f'km_v_{lab}'] = sp[mk].sum() / 3600
        r_[f'ah_v_{lab}'] = (ch + di)[mk].sum() / 3600; r_[f'ahc_v_{lab}'] = ch[mk].sum() / 3600
    # dynamics from speed derivative (1 Hz central difference)
    a = np.gradient(np.where(np.isfinite(spd), spd, np.nan)) / 3.6
    mv = np.isfinite(a) & (sp > 1)
    if mv.sum() > 10:
        r_['a_rms'] = float(np.sqrt(np.mean(a[mv] ** 2))); r_['a_p95'] = float(np.percentile(a[mv], 95)); r_['a_p05'] = float(np.percentile(a[mv], 5))
        j = np.gradient(a); r_['jerk_rms'] = float(np.sqrt(np.nanmean(j[mv] ** 2)))
        v = sp / 3.6; dv2 = np.diff(v ** 2); r_['pke_m_s2'] = float(np.clip(dv2, 0, None).sum() / max(sp.sum() / 3.6, 1.0))
        r_['n_hard_acc'] = int(((a > 2.0) & mv).sum()); r_['n_hard_dec'] = int(((a < -2.0) & mv).sum())
    # engine
    on = np.where(np.isfinite(rpm), rpm > 400, False)
    r_['rpm_s'] = int(np.isfinite(rpm).sum()); r_['eng_on_s'] = int(on.sum())
    st = np.flatnonzero(on[1:] & ~on[:-1]) + 1
    st = [s for s in st if on[s:s + 2].all()]
    r_['eng_starts'] = len(st)
    # engine-start buffer impulse: max discharge current in the 3 s around each start
    imp = [np.nanmax(di[max(0, s - 2):s + 3]) for s in st] if st else []
    r_['start_imp_A_med'] = float(np.median(imp)) if imp else np.nan
    r_['charge_eng_on_ah'] = ch[on].sum() / 3600; r_['charge_eng_off_ah'] = ch[~on].sum() / 3600
    # C-rate episodes on native per-second extremes (rated 5 Ah basis, verified:false)
    cmax = np.where(np.isfinite(d['Imax'].values), d['Imax'].values, np.where(okI, I, 0)) / CAP_AH_RATED
    dmax = -np.where(np.isfinite(d['Imin'].values), d['Imin'].values, np.where(okI, I, 0)) / CAP_AH_RATED
    r_['peak_c_chg'] = float(np.nanmax(cmax)) if n else np.nan; r_['peak_c_dis'] = float(np.nanmax(dmax)) if n else np.nan
    for nm, arr in (('chg', cmax), ('dis', dmax)):
        for thr in (10, 15, 20, 30):
            m = arr > thr
            stt = np.flatnonzero(m & ~np.r_[False, m[:-1]]); en = np.flatnonzero(m & ~np.r_[m[1:], False])
            r_[f'ep_{nm}_{thr}'] = len(stt); r_[f'eps_{nm}_{thr}'] = int(m.sum())
            if thr in (10, 20):
                for s, e in zip(stt, en):
                    events.append({'key': key, 'dir': nm, 'thr': thr, 'dur_s': int(e - s + 1), 'peakC': float(arr[s:e + 1].max()),
                                   'Tm': Tm[s], 'Tlo': Tlo[s], 'soc': soc[s], 'spd': sp[s], 'eng_on': bool(on[s]),
                                   'tq': float(d['tq'].values[s]) if np.isfinite(d['tq'].values[s]) else np.nan})
    # cold charge indices (coldest probe)
    for thr in (15, 10, 5, 0):
        mk = np.isfinite(Tlo) & (Tlo < thr)
        r_[f'ahc_lt{thr}'] = ch[mk].sum() / 3600
        r_[f'ccs_lt{thr}'] = (ch[mk] * ch[mk] / CAP_AH_RATED).sum() / 3600     # Ah x C-rate
        r_[f'h_lt{thr}'] = mk.sum() / 3600
        r_[f'peakc_chg_lt{thr}'] = float(cmax[mk].max()) if mk.any() else np.nan
    for thr in (35, 40, 45):
        mk = np.isfinite(Tm) & (Tm >= thr)
        r_[f'ahc_ge{thr}'] = ch[mk].sum() / 3600; r_[f'ah_ge{thr}'] = (ch + di)[mk].sum() / 3600; r_[f'h_ge{thr}'] = mk.sum() / 3600
    pin = d['Pin'].values.astype(float); pout = d['Pout'].values.astype(float)
    r_['pin_med'] = np.nanmedian(pin) if np.isfinite(pin).any() else np.nan
    r_['pin_min'] = np.nanmin(pin) if np.isfinite(pin).any() else np.nan
    r_['pout_med'] = np.nanmedian(pout) if np.isfinite(pout).any() else np.nan
    for c in ('iat', 'Thvc', 'Tcool', 'Tbin'):
        x = d[c].values.astype(float); f_ = np.flatnonzero(np.isfinite(x))
        r_[f'{c}_start'] = x[f_[0]] if len(f_) else np.nan
        r_[f'{c}_min'] = np.nanmin(x) if len(f_) else np.nan
        r_[f'{c}_max'] = np.nanmax(x) if len(f_) else np.nan
    r_['lat_med'] = np.nanmedian(d['lat'].values) if np.isfinite(d['lat'].values).any() else np.nan
    r_['alt_range'] = (np.nanmax(d['alt'].values) - np.nanmin(d['alt'].values)) if np.isfinite(d['alt'].values).any() else np.nan
    r_['t0_s'] = float(d['sec'].iloc[0]); r_['t1_s'] = float(d['sec'].iloc[-1])
    rows.append(r_)

D = pd.DataFrame(rows)
D['day'] = D['key'].map(lambda k: f"{k[:4]}-{k[4:6]}-{k[6:8]}")
D['start'] = pd.to_datetime(D['day']) + pd.to_timedelta(D['t0_s'], unit='s')
D['end'] = pd.to_datetime(D['day']) + pd.to_timedelta(D['t1_s'], unit='s')
D = D.sort_values('start').reset_index(drop=True)
D['dur_h'] = (D['t1_s'] - D['t0_s']) / 3600
D['gap_before_h'] = (D['start'] - D['end'].shift(1)).dt.total_seconds() / 3600
D['gap_after_h'] = D['gap_before_h'].shift(-1)
D['month'] = D['start'].dt.month; D['hour'] = D['start'].dt.hour + D['start'].dt.minute / 60; D['wd'] = D['start'].dt.weekday
D['ah'] = D['ah_chg'] + D['ah_dis']; D['kwh'] = D['kwh_chg'] + D['kwh_dis']
D['gtc_5ah'] = D['ah'] / CAP_AH_RATED; D['gtc_2p1'] = D['kwh'] / CAP_KWH_LEGACY
# joins: master (cross-check inputs + exclusion flag + drive type) and seasonal master (ambient)
m = pd.read_csv(os.path.join(REPO, 'drive_master.csv'), low_memory=False)
m['key'] = m['file'].str.replace(r'\D', '', regex=True).str[:14]
D = D.merge(m[['key', 'file', 'drive_type', 'distance_km', 'gross_throughput_kwh', 'gtc', 'ens_outlier_v2', 'engine_on_pct', 'vreg_R_pack_mohm',
               'n_vreg_samples', 'cell_spread_loaded_p95_mv', 'peak_I_charge', 'peak_I_discharge', 'vsag_R_pack_mohm', 'vsag_soc_mean',
               'rf_efc', 'rf_n_cycles', 'rf_dod_wmean_pct', 'I_sample_period_s']].rename(columns={'distance_km': 'm_km', 'gtc': 'm_gtc'}), on='key', how='left')
s = pd.read_csv(os.path.join(REPO, 'seasonal_drive_master.csv'), low_memory=False)
s['key'] = s['file'].str.replace(r'\D', '', regex=True).str[:14]
D = D.merge(s[['key', 'ambient_start_c', 'ambient_end_c', 'ambient_time_mean_c', 'ambient_source_primary', 'thermal_regime', 'unlogged_distance_est_km', 'local_iso']], on='key', how='left')
c = pd.read_csv(os.path.join(REPO, 'cadence_regime.csv')); c['key'] = c['file'].str.replace(r'\D', '', regex=True).str[:14]
D = D.merge(c[['key', 'regime']], on='key', how='left')
D['season'] = np.where(D['month'] <= 8, 'summer', 'autumn')
D.to_csv(os.path.join(OUT, 'drives.csv'), index=False)
pd.DataFrame(events).to_csv(os.path.join(OUT, 'crate_events.csv'), index=False)
v = D[D['I_s'] > 0]
chk = {'nDrives': len(D), 'nDays': D['day'].nunique(), 'nWithCurrent': int((D['I_s'] > 0).sum()),
       'ahTotal_own': r(D['ah'].sum(), 1), 'ahProject_exposureVector': 5148.08, 'kwhTotal_own': r(D['kwh'].sum(), 1), 'kwhProject': 1866.95,
       'km_own': r(D['km'].sum(), 1), 'km_master': r(D['m_km'].sum(), 1),
       'startVsLocalIso_maxAbs_s': r((pd.to_datetime(D['local_iso'].str[:19]) - D['start']).dt.total_seconds().abs().max(), 1),
       'kwh_perDrive_medianRelDiff': r(((v['kwh'] - v['gross_throughput_kwh']) / v['gross_throughput_kwh']).median(), 4),
       'kwh_perDrive_p95AbsRelDiff': r(((v['kwh'] - v['gross_throughput_kwh']) / v['gross_throughput_kwh']).abs().quantile(.95), 4),
       'ambientSources': D['ambient_source_primary'].value_counts(dropna=False).to_dict(),
       'drivesWithPackT': int(D['T_start'].notna().sum()), 'drivesWithPin': int(D['pin_med'].notna().sum())}
print(chk); jdump(chk, 'validation.json')
