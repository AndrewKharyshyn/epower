"""Scope items 2-6: hot / cold / warm-up / gap / dynamics descriptives from the independent 1 Hz grid.
All quantities are estimated / reconstructed from logged (app-reported) channels. Day-clustered percentile bootstrap (seed 42, 4000 draws)."""
import os, json, numpy as np, pandas as pd
from common import *
import thermal as th

D = pd.read_csv(os.path.join(OUT, 'drives.csv'), dtype={'key': str}, parse_dates=['start', 'end'])
TP = json.load(open(os.path.join(OUT, 'thermal_params.json'), encoding='utf-8'))
AR = pd.read_csv(os.path.join(OUT, 'drive_ambient_recon.csv'), dtype={'key': str})
D = D.merge(AR, on='key')
g = load_grid()
g['day'] = g['key'].str[:4] + '-' + g['key'].str[4:6] + '-' + g['key'].str[6:8]
g['month'] = g['key'].str[4:6].astype(int)
g['season'] = np.where(g['month'] <= 8, 'summer', 'autumn')
g = g.merge(D[['key', 'regime', 'drive_type']], on='key', how='left')
for c in ['Tm', 'Tmin', 'T1', 'soc']:
    g[c + 'f'] = g.groupby('key')[c].transform(lambda x: x.ffill().bfill(limit=180))
I = g['I'].fillna(0).values
g['ch'] = np.clip(I, 0, None) / 3600; g['di'] = np.clip(-I, 0, None) / 3600; g['ah'] = g['ch'] + g['di']
g['one'] = 1 / 3600.0
g['on'] = (g['rpm'] > 400)
g['cC'] = g['Imax'].fillna(g['I']).clip(lower=0) / CAP_AH_RATED
g['dC'] = (-g['Imin'].fillna(g['I'])).clip(lower=0) / CAP_AH_RATED
R = {}
SE = ['summer', 'autumn']


def ratio_ci(df, num, den, scale=1.0):
    return day_boot_ratio(df, num, den, scale=scale)


def fmt(o, n=3):
    return {k: (r(v, n) if isinstance(v, float) else v) for k, v in o.items()}


def gsum(mask_col, val, name):
    g[name] = np.where(g[mask_col], g[val], 0.0)


# ===================== 2. HIGH TEMPERATURE =====================================================================================
H = {}
gv = g[g['Tmf'].notna()]
perday = {}
for sens, col in (('packMean', 'Tmf'), ('T1probe', 'T1f')):
    o = {}
    for thr in (30, 35, 40, 45):
        t = gv.assign(nh=np.where(gv[col] >= thr, gv['one'], 0), na=np.where(gv[col] >= thr, gv['ah'], 0), nc=np.where(gv[col] >= thr, gv['ch'], 0))
        a = t.groupby(['day', 'season'], as_index=False)[['nh', 'na', 'nc', 'one', 'ah', 'ch']].sum()
        o[f'>={thr}C'] = {'timeShare': fmt(ratio_ci(a, 'nh', 'one')), 'ahShare': fmt(ratio_ci(a, 'na', 'ah')), 'chargeAhShare': fmt(ratio_ci(a, 'nc', 'ch')),
                          'hours': r(a['nh'].sum(), 2), 'ah': r(a['na'].sum(), 1),
                          'bySeason': {s: {'timeShare': fmt(ratio_ci(a[a['season'] == s], 'nh', 'one')), 'ahShare': fmt(ratio_ci(a[a['season'] == s], 'na', 'ah'))} for s in SE}}
    H[sens] = o
H['note_ZOH'] = 'Ah on the own zero-order-hold 1 Hz grid; pack mean = mean of the valid probes (>= 2); 107 C logger sentinels dropped'
q = lambda x: [r(v, 1) for v in np.nanpercentile(x, [5, 25, 50, 75, 95, 100])]
H['perDriveQuantiles_p5_25_50_75_95_max'] = {s: {c: q(D.loc[D['season'] == s, c]) for c in ['T_start', 'T_end', 'T_max', 'T1_max', 'probe_spread_max']} for s in SE}
H['T1_minus_packMean_meanC'] = fmt(day_boot_stat(D, 'T1_minus_Tm_mean', 'mean'))
# hot soak after key-off
P = D.copy(); P['p_T_end'] = P['T_end'].shift(1); P['dT'] = P['T_start'] - P['p_T_end']
hs = P[(P['gap_before_h'] < 1.0) & P['dT'].notna()]
H['hotSoak_gapsBelow1h'] = {'n': len(hs), 'meanDeltaC': fmt(day_boot_stat(hs, 'dT', 'mean')), 'shareRising': r((hs['dT'] > 0).mean(), 3),
                            'byPrevEndT': [{'TendBand': f'{lo}-{hi}', 'n': int(((hs['p_T_end'] >= lo) & (hs['p_T_end'] < hi)).sum()),
                                            'meanDeltaC': r(hs.loc[(hs['p_T_end'] >= lo) & (hs['p_T_end'] < hi), 'dT'].mean(), 2)} for lo, hi in [(0, 20), (20, 30), (30, 35), (35, 40), (40, 50)]]}
# heating rate vs intensity
D['rate'] = (D['T_end'] - D['T_start']) / D['dur_h']; D['irms'] = np.sqrt(D['i2_a2h'] / D['dur_h']); D['vmean'] = D['km'] / D['dur_h']
hq = D[(D['dur_h'] > 0.15) & D['rate'].notna() & D['irms'].notna()]
X = np.column_stack([np.ones(len(hq)), hq['irms'] ** 2 / 1000, hq['T_start'] - 25, hq['vmean'] / 100]); y = hq['rate'].values
b = np.linalg.lstsq(X, y, rcond=None)[0]
H['heatingRate_C_per_h'] = {'n': len(hq), 'model': 'rate = b0 + b1*Irms^2/1000 + b2*(Tstart-25) + b3*vmean/100', 'coef': [r(v, 3) for v in b],
                            'r2': r(1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum(), 3),
                            'byType': D.groupby('drive_type').agg(n=('rate', 'count'), rate_med=('rate', 'median'), irms_med=('irms', 'median'), Tmax_med=('T_max', 'median'), dur_med_h=('dur_h', 'median')).round(2).reset_index().to_dict('records')}
# who makes the hot tail: Ah at pack mean >= 35 / >= 40 by drive type and by speed bin
gv2 = gv.assign(sb=pd.cut(gv['spd'].fillna(-1), [-2, -0.5, 1, 20, 40, 60, 90, 120, 400], labels=['noSpeed', 'stop', '1-20', '20-40', '40-60', '60-90', '90-120', '120+']),
                pb=pd.cut((gv['I'].abs() * gv['V'] / 1000).fillna(0), [-1, 5, 15, 30, 50, 200], labels=['<5kW', '5-15', '15-30', '30-50', '>=50']))
for by in ('drive_type', 'sb', 'pb'):
    t = gv2.groupby(by, observed=True).apply(lambda x: pd.Series({'ah': x['ah'].sum(), 'ah35': x.loc[x['Tmf'] >= 35, 'ah'].sum(), 'ah40': x.loc[x['Tmf'] >= 40, 'ah'].sum(),
                                                               'h': x['one'].sum(), 'h35': x.loc[x['Tmf'] >= 35, 'one'].sum()}))
    t['shareOfHotAh35'] = t['ah35'] / t['ah35'].sum(); t['shareOfHotAh40'] = t['ah40'] / t['ah40'].sum(); t['shareOfAllAh'] = t['ah'] / t['ah'].sum(); t['ownAhShare35'] = t['ah35'] / t['ah']
    H[f'hotTailBy_{by}'] = t.round(3).reset_index().to_dict('records')
# trip-length contribution
D['kmband'] = pd.cut(D['km'], [0, 3, 10, 30, 100, 1000], labels=['<3', '3-10', '10-30', '30-100', '>=100'])
t = D.groupby('kmband', observed=True).agg(n=('km', 'size'), km=('km', 'sum'), ah=('ah', 'sum'), ah35=('ah_ge35', 'sum'), ah40=('ah_ge40', 'sum'), afah50=('afah_50', 'sum'))
t['shareHotAh35'] = t['ah35'] / t['ah35'].sum(); t['shareAh'] = t['ah'] / t['ah'].sum(); t['AFcycle50'] = t['afah50'] / t['ah']
H['hotTailBy_tripKm'] = t.round(3).reset_index().to_dict('records')
# SoC at high T and charge-while-hot
hot = gv[gv['Tmf'] >= 35]; cool = gv[gv['Tmf'] < 35]
H['socAtHighT'] = {'meanSoc_ge35': r(hot['socf'].mean(), 2), 'meanSoc_lt35': r(cool['socf'].mean(), 2), 'timeShare_soc>=70_ge35': r((hot['socf'] >= 70).mean(), 3), 'timeShare_soc>=70_lt35': r((cool['socf'] >= 70).mean(), 3)}
t = gv.assign(c40hi=np.where((gv['Tmf'] >= 40) & (gv['cC'] > 10), gv['ch'], 0), c35hi=np.where((gv['Tmf'] >= 35) & (gv['cC'] > 10), gv['ch'], 0)).groupby('day', as_index=False)[['c40hi', 'c35hi', 'ch']].sum()
H['chargeWhileHot'] = {'chargeAhShare_ge35_and_gt10C': fmt(ratio_ci(t, 'c35hi', 'ch')), 'chargeAhShare_ge40_and_gt10C': fmt(ratio_ci(t, 'c40hi', 'ch'))}
# Arrhenius drive-time factors
H['arrheniusDrive'] = {'assumption': 'Ea 40-60 kJ/mol (literature range for calendar/cycle ageing of Li-ion; ASSUMPTION, not identified from this vehicle), reference 25 C'}
for ea in (40, 50, 60):
    H['arrheniusDrive'][f'Ea{ea}'] = {'timeWeightedAF': fmt(ratio_ci(D, f'afh_{ea}', 'T_valid_h')), 'ahWeightedAF': fmt(ratio_ci(D.assign(ahT=D['ah'] - D['ah_noT']), f'afah_{ea}', 'ahT')),
                                      'bySeason_timeAF': {s: fmt(ratio_ci(D[D['season'] == s], f'afh_{ea}', 'T_valid_h')) for s in SE}}
# parked exposure with the fitted cool-down model anchored on each observed key-off temperature
pk = TP['park']
G = D.copy()
for c in ['T_end', 'Abar_e', 'h1', 'season', 'amp', 'hpk', 'soc_end', 'day']:
    G['p_' + c] = G[c].shift(1)
G = G.dropna(subset=['p_T_end', 'gap_before_h', 'Abar_s', 'p_Abar_e'])
G = G[G['gap_before_h'] > 0]
off = np.where(G['p_season'] == 'summer', pk['offset_summer_C'], pk['offset_autumn_C'])
M = 96
path, dtp = th.park_path(G['p_T_end'].values, G['gap_before_h'].values, G['p_h1'].values % 24, G['p_Abar_e'].values, ((G['Abar_s'] - G['p_Abar_e']) / G['gap_before_h']).values,
                         G['p_amp'].values, G['p_hpk'].values, pk['tau_h'], off, M=M)
G['park_h'] = G['gap_before_h']
for thr in (30, 35, 40):
    G[f'pk_ge{thr}'] = (path >= thr).sum(axis=1) * dtp
for thr in (15, 10, 5, 0):
    G[f'pk_lt{thr}'] = (path < thr).sum(axis=1) * dtp
for ea in (40, 50, 60):
    G[f'pk_af{ea}'] = arrh(path, ea).sum(axis=1) * dtp
G['pk_Tmean_h'] = path.sum(axis=1) * dtp
socw = lambda s, gam: np.exp(gam * (s - 50) / 100)
G['pk_af50_soc1'] = G['pk_af50'] * socw(G['p_soc_end'].fillna(60), 1.0)
G['sum_'] = G['p_season']
tot_h = G['park_h'].sum()
Hh = {'label': 'MODELLED parked pack temperature (never logged): cool-down model anchored at each observed key-off temperature; parking outdoors (owner), ambient = vehicle sensor at drives + fitted diurnal term',
      'parkedHours': r(tot_h, 1), 'drivingHours': r(D['dur_h'].sum(), 1), 'nGaps': len(G), 'meanParkedPackT': r(G['pk_Tmean_h'].sum() / tot_h, 2),
      'hours': {f'>={t}': r(G[f'pk_ge{t}'].sum(), 1) for t in (30, 35, 40)} | {f'<{t}': r(G[f'pk_lt{t}'].sum(), 1) for t in (15, 10, 5, 0)}}
G['pday'] = G['p_day']
for ea in (40, 50, 60):
    Hh[f'parkedAF_Ea{ea}'] = fmt(day_boot_ratio(G, f'pk_af{ea}', 'park_h', day='pday'))
    dd_ = D.groupby('day', as_index=False)[[f'afh_{ea}', 'T_valid_h']].sum().merge(G.groupby('pday', as_index=False)[[f'pk_af{ea}', 'park_h']].sum().rename(columns={'pday': 'day'}), on='day', how='outer').fillna(0)
    dd_['tot'] = dd_[f'afh_{ea}'] + dd_[f'pk_af{ea}']
    Hh[f'parkedShareOfArrheniusTimeDose_Ea{ea}'] = fmt(ratio_ci(dd_, f'pk_af{ea}', 'tot'))
Hh['bySeason_parkedAF_Ea50'] = {s: fmt(day_boot_ratio(G[G['p_season'] == s], 'pk_af50', 'park_h', day='pday')) for s in SE}
Hh['parkedSoc_hoursWeighted'] = {'mean': r(np.average(G['p_soc_end'].dropna(), weights=G.loc[G['p_soc_end'].notna(), 'park_h']), 2),
                                 'shareHours_soc>=70': r(G.loc[G['p_soc_end'] >= 70, 'park_h'].sum() / G.loc[G['p_soc_end'].notna(), 'park_h'].sum(), 3),
                                 'shareHours_soc<55': r(G.loc[G['p_soc_end'] < 55, 'park_h'].sum() / G.loc[G['p_soc_end'].notna(), 'park_h'].sum(), 3),
                                 'bySeasonMean': {s: r(np.average(G.loc[(G['p_season'] == s) & G['p_soc_end'].notna(), 'p_soc_end'], weights=G.loc[(G['p_season'] == s) & G['p_soc_end'].notna(), 'park_h']), 2) for s in SE}}
H['parked'] = Hh
# SoC drift while parked
G['soc_drift'] = G['soc_start'] - G['p_soc_end']
H['parked']['socDriftWhileParked'] = [{'gapH': [lo, hi], 'n': int(((G['gap_before_h'] >= lo) & (G['gap_before_h'] < hi) & G['soc_drift'].notna()).sum()),
                                       'meanPts': r(G.loc[(G['gap_before_h'] >= lo) & (G['gap_before_h'] < hi), 'soc_drift'].mean(), 2),
                                       'medianPts': r(G.loc[(G['gap_before_h'] >= lo) & (G['gap_before_h'] < hi), 'soc_drift'].median(), 2)} for lo, hi in [(0, 1), (1, 6), (6, 24), (24, 400)]]
R['hot'] = H

# ===================== 3. LOW TEMPERATURE =====================================================================================
C = {}
C['inventory'] = {'lowestPackMeanStartC': r(D['T_start'].min(), 2), 'lowestProbeC': r(D['Tlo_min'].min(), 1), 'lowestAmbientC': r(min(D['ambient_start_c'].min(), D['ambient_end_c'].min()), 1),
                  'ambientSource': 'vehicle ambient sensor read at drive start / end (ambient_samples.json: source vehicle_sensor, uncalibrated); no independent thermometer',
                  'subZeroPackData': bool((D['Tlo_min'] < 0).any()),
                  'counts': {f'Tstart<{t}': {'nDrives': int((D['T_start'] < t).sum()), 'nDays': int(D.loc[D['T_start'] < t, 'day'].nunique())} for t in (20, 15, 10, 5)} |
                            {f'ambient<{t}': {'nDrives': int((D['ambient_start_c'] < t).sum()), 'nDays': int(D.loc[D['ambient_start_c'] < t, 'day'].nunique())} for t in (10, 5, 0)}}
# warm-up curves from cold starts
wu = []
for key, d in g[g['key'].isin(D.loc[D['T_start'] < 15, 'key'])].groupby('key', sort=False):
    T = d['Tmf'].values; t = np.arange(len(d)); km = np.nancumsum(d['spd'].fillna(0).values) / 3600; ah = np.cumsum(d['ah'].values); chh = np.cumsum(d['ch'].values)
    kwh = np.nancumsum((d['I'].abs() * d['V']).fillna(0).values) / 3.6e6
    o = {'key': key, 'T0': T[0], 'dur_s': len(d), 'T_end': T[-1], 'km': km[-1]}
    for tgt in (10, 15, 20):
        if T[0] < tgt:
            ix = np.flatnonzero(T >= tgt)
            o[f'reach{tgt}'] = len(ix) > 0
            if len(ix):
                o[f't{tgt}_min'] = ix[0] / 60; o[f'km{tgt}'] = km[ix[0]]; o[f'ah{tgt}'] = ah[ix[0]]; o[f'kwh{tgt}'] = kwh[ix[0]]; o[f'chAh{tgt}'] = chh[ix[0]]
    ix = np.flatnonzero(T >= T[0] + 5); o['reach+5'] = len(ix) > 0
    if len(ix):
        o['tplus5_min'] = ix[0] / 60
    for m_ in (5, 10, 20):
        if len(d) > m_ * 60:
            o[f'dT_{m_}min'] = T[m_ * 60] - T[0]
    wu.append(o)
WU = pd.DataFrame(wu).merge(D[['key', 'day', 'irms', 'ambient_start_c', 'gap_before_h']], on='key')
WU.to_csv(os.path.join(OUT, 'warmup_cold_starts.csv'), index=False)
C['warmUp_from_Tstart_lt15'] = {'n': len(WU), 'nDays': int(WU['day'].nunique()), 'medianDurationMin': r(WU['dur_s'].median() / 60, 1),
                               'riseAfter': {f'{m_}min': {'n': int(WU[f'dT_{m_}min'].notna().sum()), 'medianC': r(WU[f'dT_{m_}min'].median(), 2), 'p25': r(WU[f'dT_{m_}min'].quantile(.25), 2), 'p75': r(WU[f'dT_{m_}min'].quantile(.75), 2)} for m_ in (5, 10, 20)},
                               'targets': {}}
for tgt in (10, 15, 20):
    s_ = WU[WU['T0'] < tgt]
    rc = s_[s_[f'reach{tgt}'] == True]
    C['warmUp_from_Tstart_lt15']['targets'][f'{tgt}C'] = {'nStartsBelow': len(s_), 'nReached': len(rc), 'shareReachedWithinDrive': r(len(rc) / max(len(s_), 1), 3),
                                                       'amongReached_median': {'minutes': r(rc[f't{tgt}_min'].median(), 1), 'km': r(rc[f'km{tgt}'].median(), 2), 'ahThroughput': r(rc[f'ah{tgt}'].median(), 2),
                                                                               'kwhThroughput': r(rc[f'kwh{tgt}'].median(), 3), 'chargeAh': r(rc[f'chAh{tgt}'].median(), 2)},
                                                       'note': 'censored: drives that end before the target are not in the medians (short autumn trips end cold)'}
C['warmUp_model'] = {'tau_d_h': TP['drive']['tau_d_h'], 'alpha': TP['drive']['alpha_C_per_A2h'], 'Tc': 'c0 + c1*ambient', 'c0': TP['drive']['c0_C'], 'c1': TP['drive']['c1'],
                     'reading': 'in-drive relaxation time about 1 h towards an effective coolant-air temperature plus I^2 heating; a 10 min trip covers about 15 % of the gap'}
# cold-start fraction by gap class and ambient class
D['gapc'] = pd.cut(D['gap_before_h'], [0, 1, 4, 8, 12, 24, 1000], labels=['<1h', '1-4h', '4-8h', '8-12h', '12-24h', '>=24h'], right=False)
D['ambc'] = pd.cut(D['ambient_start_c'], [-10, 5, 10, 15, 20, 50], labels=['<5', '5-10', '10-15', '15-20', '>=20'], right=False)
t = D.dropna(subset=['T_start']).groupby(['ambc', 'gapc'], observed=True).agg(n=('key', 'size'), nDays=('day', 'nunique'), Tstart_med=('T_start', 'median'),
                                                                               excess_med=('T_start', lambda x: np.median(x - D.loc[x.index, 'ambient_start_c'])),
                                                                               share_lt15=('T_start', lambda x: (x < 15).mean()), share_lt10=('T_start', lambda x: (x < 10).mean())).round(2).reset_index()
C['startTemperatureByGapAndAmbient'] = t.to_dict('records')
# charge C-rate and limits vs coldest probe
gc_ = g[g['Tminf'].notna()].copy()
gc_['tb'] = pd.cut(gc_['Tminf'], [-5, 5, 10, 15, 20, 30, 40, 60], right=False).astype(str)
gc_['Pch'] = (gc_['I'].clip(lower=0) * gc_['V'] / 1000)
rows = []
for tb, x in gc_.groupby('tb'):
    c = x[x['ch'] > 0]
    o = {'TminBand': tb, 'nDrives': int(x['key'].nunique()), 'nDays': int(x['day'].nunique()), 'hours': r(x['one'].sum(), 2), 'chargeAh': r(x['ch'].sum(), 1),
         'chargeAh_regenEngOff': r(x.loc[~x['on'], 'ch'].sum(), 1), 'chargeAh_engOn': r(x.loc[x['on'], 'ch'].sum(), 1),
         'chargeC_p50': r(c['cC'].quantile(.5), 2), 'chargeC_p95': r(c['cC'].quantile(.95), 2), 'chargeC_p99': r(c['cC'].quantile(.99), 2), 'chargeC_max': r(c['cC'].max(), 2),
         'regenC_p99': r(c.loc[~c['on'], 'cC'].quantile(.99), 2) if (~c['on']).sum() > 50 else None, 'engChargeC_p99': r(c.loc[c['on'], 'cC'].quantile(.99), 2) if c['on'].sum() > 50 else None,
         'chargeAhShare_gt10C': r(c.loc[c['cC'] > 10, 'ch'].sum() / max(c['ch'].sum(), 1e-9), 3), 'chargeAhWeightedC': r((c['ch'] * c['cC']).sum() / max(c['ch'].sum(), 1e-9), 2),
         'dischargeC_p99': r(x.loc[x['di'] > 0, 'dC'].quantile(.99), 2), 'engineOnShare': r(x['on'].sum() / max(x['rpm'].notna().sum(), 1), 3)}
    xp_ = x[x['Pin'].notna() & (x['Pch'] > 1)]
    if len(xp_) > 100:
        u = xp_['Pch'] / xp_['Pin']
        o |= {'pin_med_kW': r(xp_['Pin'].median(), 1), 'peakChargePower_kW': r(xp_['Pch'].max(), 1), 'utilisation_p99': r(u.quantile(.99), 3), 'utilisation_max': r(u.max(), 3),
              'shareChargeSeconds_ge80pctOfLimit': r((u >= 0.8).mean(), 4), 'nSecondsWithLimit': len(xp_)}
    rows.append(o)
C['chargeByColdestProbe'] = rows
C['chargeByColdestProbe_note'] = 'C-rate = native per-second peak charge current / 5 A (rated basis, verified:false); "limit" = logged BMS input possible power (channel saturates near 64.6 kW, so warm rows are censored)'
# cold-charge indices
for thr in (15, 10, 5, 0):
    C[f'chargeAhShare_Tmin<{thr}'] = fmt(ratio_ci(D, f'ahc_lt{thr}', 'ah_chg'), 5) | {'ah': r(D[f'ahc_lt{thr}'].sum(), 2), 'nDrives': int((D[f'ahc_lt{thr}'] > 0).sum()), 'nDays': int(D.loc[D[f'ahc_lt{thr}'] > 0, 'day'].nunique()),
                                                                               'coldChargeStress_AhxC': r(D[f'ccs_lt{thr}'].sum(), 1), 'peakChargeC_max': r(D[f'peakc_chg_lt{thr}'].max(), 2)}
cs = D[(D['T_start'] < 10)]
C['perColdStart_Tstart_lt10'] = {'n': len(cs), 'nDays': int(cs['day'].nunique()), 'chargeAhBelow10_median': r(cs['ahc_lt10'].median(), 2), 'coldChargeStress_median_AhxC': r(cs['ccs_lt10'].median(), 2),
                                 'peakChargeC_below10_median': r(cs['peakc_chg_lt10'].median(), 2), 'km_median': r(cs['km'].median(), 2), 'hoursBelow10_median': r(cs['h_lt10'].median(), 3)}
C['bmsChargeLimit'] = TP['bmsChargeLimit']
C['platingNote'] = 'lithium plating is a mechanism-level risk that depends on local anode potential; it is NOT observable from pack-level OBD data. The index counts exposure (Ah x C-rate while cold), not damage.'
R['cold'] = C

# ===================== 4. GAPS, WARM-UP / COOL-DOWN STRUCTURE ===================================================================
W_ = {}
gq = [10, 25, 50, 75, 90]
days_all = pd.date_range('2026-05-11', '2026-11-09')
cal = pd.DataFrame({'day': days_all.strftime('%Y-%m-%d'), 'month': days_all.month, 'wd': days_all.weekday})
cal['season'] = np.where(cal['month'] <= 8, 'summer', 'autumn')
dd = D.groupby('day').agg(n=('key', 'size'), km=('km', 'sum'), ah=('ah', 'sum'), dur_h=('dur_h', 'sum'), starts4h=('gap_before_h', lambda x: (x >= 4).sum()), warm10=('gap_before_h', lambda x: (x < 1 / 6).sum()),
                          cold15=('T_start', lambda x: (x < 15).sum()), eng_starts=('eng_starts', 'sum')).reset_index()
cal = cal.merge(dd, on='day', how='left').fillna({'n': 0, 'km': 0, 'ah': 0, 'dur_h': 0, 'starts4h': 0, 'warm10': 0, 'cold15': 0, 'eng_starts': 0})
cal['one'] = 1.0; cal['drv'] = (cal['n'] > 0).astype(float)
W_['calendar'] = {'windowDays': len(cal), 'daysWithDrives': int(cal['drv'].sum()), 'note': 'days without a log are treated as non-driving days (ASSUMPTION: the annualised logged distance 21.5 thousand km agrees with the odometer lifetime mean 21.1 thousand km per year, so logging is near complete; unlogged driving cannot be excluded)'}
for s in SE + ['all']:
    c_ = cal if s == 'all' else cal[cal['season'] == s]; d_ = D if s == 'all' else D[D['season'] == s]
    o = {'calendarDays': len(c_), 'drivingDayShare': fmt(ratio_ci(c_, 'drv', 'one')), 'drivesPerCalendarDay': fmt(ratio_ci(c_, 'n', 'one')), 'kmPerCalendarDay': fmt(ratio_ci(c_, 'km', 'one')),
         'ahPerCalendarDay': fmt(ratio_ci(c_, 'ah', 'one')), 'driveHoursPerCalendarDay': fmt(ratio_ci(c_, 'dur_h', 'one')), 'startsAfter>=4hPerDay': fmt(ratio_ci(c_, 'starts4h', 'one')),
         'startsWithTstart<15PerDay': fmt(ratio_ci(c_, 'cold15', 'one')), 'engineStartsPerDay': fmt(ratio_ci(c_, 'eng_starts', 'one')),
         'ahPerKm': fmt(ratio_ci(d_, 'ah', 'km'), 4), 'gtcPerKm_5Ah': fmt(ratio_ci(d_.assign(g5=d_['ah'] / 5), 'g5', 'km'), 4), 'gtcPerKm_2p1kWh': fmt(ratio_ci(d_.assign(g2=d_['kwh'] / 2.1), 'g2', 'km'), 4),
         'tripKm_median': fmt(day_boot_stat(d_, 'km')), 'tripMin_median': fmt(day_boot_stat(d_.assign(m=d_['dur_h'] * 60), 'm')), 'share_trips_lt3km': fmt(ratio_ci(d_.assign(s3=(d_['km'] < 3).astype(float), o=1.0), 's3', 'o')),
         'gapQuantiles_h': dict(zip(map(str, gq), [r(v, 2) for v in np.nanpercentile(d_['gap_before_h'].dropna(), gq)])),
         'gapShares': {k: fmt(ratio_ci(d_.dropna(subset=['gap_before_h']).assign(f=f(d_.dropna(subset=['gap_before_h'])['gap_before_h']).astype(float), o=1.0), 'f', 'o'))
                       for k, f in {'<10min': lambda x: x < 1 / 6, '<1h': lambda x: x < 1, '>=4h': lambda x: x >= 4, '>=12h': lambda x: x >= 12}.items()},
         'warmRestart<10min_shareOfAh': fmt(ratio_ci(d_.assign(wa=np.where(d_['gap_before_h'] < 1 / 6, d_['ah'], 0)), 'wa', 'ah')),
         'urbanShareOfKm_speedBelow60': r((d_[['km_v_1-20', 'km_v_20-40', 'km_v_40-60']].sum().sum()) / d_['km'].sum(), 3),
         'Tstart_median': r(d_['T_start'].median(), 1), 'ambient_median': r(d_['ambient_start_c'].median(), 1)}
    W_[s] = o
W_['byMonth'] = cal.groupby('month').agg(calendarDays=('one', 'sum'), drivingDays=('drv', 'sum'), drives=('n', 'sum'), km=('km', 'sum'), ah=('ah', 'sum'), driveHours=('dur_h', 'sum')).round(1).reset_index().to_dict('records')
W_['byWeekday'] = cal.groupby(['season', 'wd']).agg(days=('one', 'sum'), drivesPerDay=('n', 'mean'), kmPerDay=('km', 'mean'), ahPerDay=('ah', 'mean')).round(2).reset_index().to_dict('records')
D['hb'] = pd.cut(D['hour'], [0, 6, 9, 12, 15, 18, 21, 24], right=False).astype(str)
W_['startsByHour'] = D.groupby(['season', 'hb']).agg(n=('key', 'size'), km_med=('km', 'median'), Tstart_med=('T_start', 'median'), gap_med_h=('gap_before_h', 'median')).round(2).reset_index().to_dict('records')
W_['dayNight'] = {s: {'shareOfAh_night_21to06': r(D.loc[(D['season'] == s) & ((D['hour'] >= 21) | (D['hour'] < 6)), 'ah'].sum() / D.loc[D['season'] == s, 'ah'].sum(), 3)} for s in SE}
W_['coolDownModel'] = {k: TP['park'][k] for k in ['tau_h', 'tau_ci', 'offset_summer_C', 'offset_summer_ci', 'offset_autumn_C', 'offset_autumn_ci', 'mae_C', 'bias_C', 'n', 'nDays', 'byGap', 'holdout_fitSummer_predictAutumn']}
W_['diurnalAmbient'] = TP['diurnal']
W_['stateModelValidation'] = TP['freeRun']
R['gapsWarmCool'] = W_

# ===================== 5. DYNAMICS ==============================================================================================
Y = {}
E = pd.read_csv(os.path.join(OUT, 'crate_events.csv'), dtype={'key': str}).merge(D[['key', 'day', 'season', 'regime']], on='key')
D['hours'] = D['dur_h']; D['km100'] = D['km'] / 100
for s in SE + ['all']:
    d_ = D if s == 'all' else D[D['season'] == s]
    o = {'nDrives': len(d_), 'nDays': int(d_['day'].nunique())}
    for nm_ in ('chg', 'dis'):
        for thr in (10, 15, 20, 30):
            o[f'episodes_{nm_}_gt{thr}C_per100km'] = fmt(ratio_ci(d_, f'ep_{nm_}_{thr}', 'km100'), 2)
            o[f'episodes_{nm_}_gt{thr}C_perHour'] = fmt(ratio_ci(d_, f'ep_{nm_}_{thr}', 'hours'), 2)
            o[f'seconds_{nm_}_gt{thr}C_perHour'] = fmt(ratio_ci(d_, f'eps_{nm_}_{thr}', 'hours'), 2)
    o['engineStarts_per100km'] = fmt(ratio_ci(d_, 'eng_starts', 'km100'), 2); o['engineStarts_perHour'] = fmt(ratio_ci(d_, 'eng_starts', 'hours'), 2)
    o['engineOnTimeShare'] = fmt(ratio_ci(d_, 'eng_on_s', 'rpm_s'))
    o['startImpulse_median_A'] = fmt(day_boot_stat(d_, 'start_imp_A_med'), 1)
    o['hardAccel_gt2ms2_per100km'] = fmt(ratio_ci(d_.fillna({'n_hard_acc': 0}), 'n_hard_acc', 'km100'), 2); o['hardDecel_lt-2ms2_per100km'] = fmt(ratio_ci(d_.fillna({'n_hard_dec': 0}), 'n_hard_dec', 'km100'), 2)
    for c in ('a_rms', 'jerk_rms', 'pke_m_s2', 'a_p95', 'a_p05', 'peak_c_chg', 'peak_c_dis'):
        o[f'{c}_medianPerDrive'] = fmt(day_boot_stat(d_, c), 3)
    o['i2h_per_km'] = fmt(ratio_ci(d_, 'i2_a2h', 'km'), 1); o['Irms_A'] = r(np.sqrt(d_['i2_a2h'].sum() / d_['dur_h'].sum()), 2)
    o['byCadenceRegime_chg_gt20C_per100km'] = {rg: fmt(ratio_ci(d_[d_['regime'] == rg], 'ep_chg_20', 'km100'), 2) for rg in ('fast', 'slow')}
    o['byCadenceRegime_dis_gt20C_per100km'] = {rg: fmt(ratio_ci(d_[d_['regime'] == rg], 'ep_dis_20', 'km100'), 2) for rg in ('fast', 'slow')}
    Y[s] = o
Y['cadenceNote'] = 'episode counts depend on the logger polling cadence (fast vs slow regime; the regime mix differs by season, see regimeBySeason), so season contrasts of episode counts are partly confounded with cadence; the cadence strata are shown beside the pooled value'
Y['regimeBySeason'] = D.groupby(['season', 'regime']).size().unstack(fill_value=0).to_dict()
ev = {}
for (dr, thr), x in E.groupby(['dir', 'thr']):
    ev[f'{dr}_gt{thr}C'] = {'n': len(x), 'nDrives': int(x['key'].nunique()), 'nDays': int(x['day'].nunique()), 'duration_s_p50_p95_max': [r(v, 1) for v in np.percentile(x['dur_s'], [50, 95, 100])],
                            'peakC_p50_p95_max': [r(v, 1) for v in np.percentile(x['peakC'], [50, 95, 100])], 'soc_p5_p50_p95': [r(v, 1) for v in np.nanpercentile(x['soc'], [5, 50, 95])],
                            'T_p5_p50_p95': [r(v, 1) for v in np.nanpercentile(x['Tm'], [5, 50, 95])], 'speed_p50': r(x['spd'].median(), 1), 'engineOnShare': r(x['eng_on'].mean(), 3),
                            'share_T>=35': r((x['Tm'] >= 35).mean(), 3), 'share_T<15': r((x['Tm'] < 15).mean(), 3), 'share_soc>=70': r((x['soc'] >= 70).mean(), 3)}
Y['episodes'] = ev
# per speed bin and season: C-rate distributions, Ah per km, engine-on
g['sb'] = pd.cut(g['spd'].fillna(-1), [-2, -0.5, 1, 20, 40, 60, 90, 120, 400], labels=['noSpeed', 'stop', '1-20', '20-40', '40-60', '60-90', '90-120', '120+'])
rows = []
for (s, sb), x in g.groupby(['season', 'sb'], observed=True):
    if sb == 'noSpeed':
        continue
    km = x['spd'].sum() / 3600; h = len(x) / 3600
    rows.append({'season': s, 'speedBin': sb, 'hours': r(h, 1), 'km': r(km, 0), 'ah': r(x['ah'].sum(), 1), 'ahPerKm': r(x['ah'].sum() / km, 4) if km > 1 else None, 'ahPerHour': r(x['ah'].sum() / h, 2),
                 'chargeC_p95': r(x.loc[x['ch'] > 0, 'cC'].quantile(.95), 2), 'chargeC_p99': r(x.loc[x['ch'] > 0, 'cC'].quantile(.99), 2),
                 'dischargeC_p95': r(x.loc[x['di'] > 0, 'dC'].quantile(.95), 2), 'dischargeC_p99': r(x.loc[x['di'] > 0, 'dC'].quantile(.99), 2),
                 'timeShare_chg_gt10C': r((x['cC'] > 10).mean(), 4), 'timeShare_dis_gt10C': r((x['dC'] > 10).mean(), 4), 'engineOnShare': r(x['on'].sum() / max(x['rpm'].notna().sum(), 1), 3),
                 'Irms': r(np.sqrt((x['I'] ** 2).mean()), 1)})
Y['bySpeedBin'] = rows
# SoC dwell (drive time) per season
g['socb'] = pd.cut(g['socf'], SOCBINS, labels=SOCLAB, right=False)
t = g.dropna(subset=['socf']).groupby(['season', 'socb'], observed=True)['one'].sum().unstack(0); Y['socDwell_driveTimeShare'] = (t / t.sum()).round(4).reset_index().to_dict('records')
Y['socWindow'] = {s: {'p1': r(g.loc[g['season'] == s, 'socf'].quantile(.01), 1), 'p50': r(g.loc[g['season'] == s, 'socf'].quantile(.5), 1), 'p99': r(g.loc[g['season'] == s, 'socf'].quantile(.99), 1),
                      'min': r(g.loc[g['season'] == s, 'socf'].min(), 1), 'max': r(g.loc[g['season'] == s, 'socf'].max(), 1)} for s in SE}
# micro-cycles: zig-zag turning points of the cumulative charge (hysteresis 0.05 Ah = 1 % of 5 Ah)
def halfcycles(q, hys=0.05):
    out = []; ext = q[0]; dirn = 0; last = q[0]
    for v in q[1:]:
        if dirn >= 0:
            if v > ext:
                ext = v
            elif ext - v >= hys:
                out.append(abs(ext - last)); last = ext; ext = v; dirn = -1 if dirn != 0 or True else -1
                dirn = -1
                continue
        if dirn <= 0:
            if v < ext:
                ext = v
            elif v - ext >= hys:
                out.append(abs(ext - last)); last = ext; ext = v; dirn = 1
    return out
mc = []
for key, d in g.groupby('key', sort=False):
    qd = np.cumsum(d['I'].fillna(0).values) / 3600
    if len(qd) < 30:
        continue
    hc = np.array(halfcycles(qd[::2]))      # 2 s decimation for speed
    hc = hc[hc > 0]
    mc.append({'key': key, 'n_half': len(hc), 'depth_med_ah': np.median(hc) if len(hc) else np.nan, 'depth_p95_ah': np.percentile(hc, 95) if len(hc) else np.nan,
               'depth_max_ah': hc.max() if len(hc) else np.nan, 'sum_depth_ah': hc.sum(), 'dmg_k2': (hc ** 2).sum() / 2})
MC = pd.DataFrame(mc).merge(D[['key', 'day', 'season', 'km100', 'hours', 'ah']], on='key')
Y['microCycles'] = {'method': 'own zig-zag (hysteresis 0.05 Ah = 1 % of 5 Ah rated) on the cumulative charge; depth in Ah (percent of 5 Ah = x20); not the project rainflow',
                    **{s: {'halfCycles_per100km': fmt(ratio_ci(MC[MC['season'] == s], 'n_half', 'km100'), 1), 'halfCycles_perHour': fmt(ratio_ci(MC[MC['season'] == s], 'n_half', 'hours'), 1),
                           'depth_median_ah': fmt(day_boot_stat(MC[MC['season'] == s], 'depth_med_ah'), 3), 'depth_p95_ah_medianOverDrives': r(MC.loc[MC['season'] == s, 'depth_p95_ah'].median(), 3),
                           'depth_max_ah': r(MC.loc[MC['season'] == s, 'depth_max_ah'].max(), 2), 'k2DamageProxy_per100km': fmt(ratio_ci(MC[MC['season'] == s], 'dmg_k2', 'km100'), 3)} for s in SE}}
# what scales with what: per-drive log-log elasticities and a fixed per-start term
sc = {}
for s in SE:
    d_ = D[(D['season'] == s) & (D['km'] > 0.3) & (D['ah'] > 0)]
    X = np.column_stack([np.ones(len(d_)), d_['km'], d_['dur_h'] - d_['moving_s'] / 3600]); b = np.linalg.lstsq(X, d_['ah'].values, rcond=None)[0]
    pr = X @ b
    sc[s] = {'model': 'Ah = perStart + perKm*km + perStoppedHour*h_stopped', 'perStart_Ah': r(b[0], 3), 'perKm_Ah': r(b[1], 4), 'perStoppedHour_Ah': r(b[2], 2),
             'r2': r(1 - ((d_['ah'] - pr) ** 2).sum() / ((d_['ah'] - d_['ah'].mean()) ** 2).sum(), 3),
             'shareOfAh_fromPerStartTerm': r(b[0] * len(d_) / d_['ah'].sum(), 3), 'shareOfAh_fromStopped': r(b[2] * (d_['dur_h'] - d_['moving_s'] / 3600).sum() / d_['ah'].sum(), 3)}
Y['scaling'] = sc
Y['ahPerKm_byTripLength'] = D.groupby(['season', 'kmband'], observed=True).apply(lambda x: pd.Series({'n': len(x), 'ahPerKm': x['ah'].sum() / x['km'].sum(), 'engStartsPer100km': x['eng_starts'].sum() / x['km'].sum() * 100,
                                                                                                 'chg20_per100km': x['ep_chg_20'].sum() / x['km'].sum() * 100, 'ah': x['ah'].sum()})).round(3).reset_index().to_dict('records')
R['dynamics'] = Y

# ===================== 6. extra factors computed now ============================================================================
F = {}
F['packCalendarAge'] = {'registered': '2024-08-07', 'ageAtWindowEnd_days': int((pd.Timestamp('2026-11-09') - pd.Timestamp('2024-08-07')).days), 'windowDays': 183,
                        'windowShareOfAge': r(183 / (pd.Timestamp('2026-11-09') - pd.Timestamp('2024-08-07')).days, 3)}
F['probeGradient'] = {'meanSpread_C': fmt(day_boot_stat(D, 'probe_spread_mean', 'mean')), 'maxSpread_p95_C': r(D['probe_spread_max'].quantile(.95), 1), 'T1_minus_mean_C': r(D['T1_minus_Tm_mean'].mean(), 2),
                      'bySeason_meanSpread': {s: r(D.loc[D['season'] == s, 'probe_spread_mean'].mean(), 2) for s in SE}}
R25 = TP['R_T']['T_soc_cadence']['R25_mohm']; EaR = TP['R_T']['T_soc_cadence']['EaR_kJmol']
g['heatW'] = (g['I'].fillna(0) ** 2) * R25 / 1000 * th.fR(g['Tmf'].fillna(25), EaR)
F['i2rHeat'] = {'label': 'reconstructed ohmic heat I^2 R(T) with the own pulse-resistance proxy (model-derived)', 'kWh_total': r(g['heatW'].sum() / 3.6e6, 2), 'meanW_driving': r(g['heatW'].mean(), 1),
                'kWhPer100km': {s: r(g.loc[g['season'] == s, 'heatW'].sum() / 3.6e6 / D.loc[D['season'] == s, 'km'].sum() * 100, 4) for s in SE},
                'shareOfThroughputEnergy': r(g['heatW'].sum() / 3.6e6 / D['kwh'].sum(), 4)}
st = g[(g['spd'] < 1) & g['I'].notna()]
F['standstill'] = {s: {'hours': r((st['season'] == s).sum() / 3600, 1), 'meanCurrent_A_chargePositive': r(st.loc[st['season'] == s, 'I'].mean(), 2), 'meanAbsCurrent_A': r(st.loc[st['season'] == s, 'I'].abs().mean(), 2),
                       'shareOfAh': r(st.loc[st['season'] == s, 'ah'].sum() / g.loc[g['season'] == s, 'ah'].sum(), 3), 'engineOnShare': r(st.loc[st['season'] == s, 'on'].mean(), 3)} for s in SE}
F['channels'] = {'drivesWithGpsAltitude': int((D['alt_range'].notna()).sum()), 'drivesWithChargeLimit': int(D['pin_med'].notna().sum()), 'drivesWithHvCoolant': int(D['Thvc_start'].notna().sum()),
                 'drivesWithBatteryIntakeAir': int(D['Tbin_start'].notna().sum()), 'drivesWithEngineIAT': int(D['iat_start'].notna().sum()),
                 'altRange_median_m': r(D['alt_range'].median(), 0)}
F['hvCoolantVsPack'] = {'corr_Thvc_start_vs_Tstart': r(D[['Thvc_start', 'T_start']].corr().iloc[0, 1], 3), 'mean_Thvc_start_minus_Tstart': r((D['Thvc_start'] - D['T_start']).mean(), 2)}
D['style'] = D['a_rms']
F['driverStyle'] = {'corr_aRms_vs_ahPerKm': r(D.loc[D['km'] > 1, ['a_rms']].assign(x=D['ah'] / D['km']).corr().iloc[0, 1], 3), 'corr_pke_vs_ahPerKm': r(D.loc[D['km'] > 1, ['pke_m_s2']].assign(x=D['ah'] / D['km']).corr().iloc[0, 1], 3)}
F['cellSpreadVsT'] = {'corr_loadedP95Spread_vs_Tmean': r(D[['cell_spread_loaded_p95_mv', 'T_mean']].corr().iloc[0, 1], 3), 'corr_loadedP95Spread_vs_pulseR': None}
R['extraFactors'] = F
jdump(R, 'descriptives.json')
print('ok')
