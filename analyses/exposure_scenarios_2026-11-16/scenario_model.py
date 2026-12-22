"""PROTOTYPE exposure scenario model (2026-11-16): whole-day block resampling by season + pack-temperature state model.

All outputs are MODEL-DERIVED exposure scenarios (estimated / reconstructed inputs; nothing here is measured, nothing is an
ageing or end-of-life estimate; M114 retraction stands). CAP 5 Ah (rated, verified:false) and 2.1 kWh (legacy, verified:false)
bases are both reported and labelled. Interval = day-block bootstrap (seed 42, 4000 draws): the pool days are resampled with
replacement (calendar day = cluster) and a synthetic 365-day year is drawn from the resampled pool, so the interval carries
estimation uncertainty AND one-year realisation variability; it carries NO structural / assumption uncertainty (see tornado, Sobol).

Usage: python scenario_model.py [--draws 4000] [--quick]
"""
import os, sys, json, numpy as np, pandas as pd
from common import *
import thermal as th

ARGS = sys.argv[1:]
B_MAIN = int(ARGS[ARGS.index('--draws') + 1]) if '--draws' in ARGS else NBOOT
V_NOM = 360.0            # pack voltage used to turn the BMS charge limit (kW) into a C-rate (median logged pack voltage)
EAS = (40.0, 50.0, 60.0)
COLD_THR = (10.0, 5.0, 0.0, -10.0)
DIM = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

# ------------------------------------------------------------------ inputs --------------------------------------------------
D = pd.read_csv(os.path.join(OUT, 'drives.csv'), dtype={'key': str}, parse_dates=['start', 'end'])
AR = pd.read_csv(os.path.join(OUT, 'drive_ambient_recon.csv'), dtype={'key': str})
D = D.merge(AR, on='key')
Z = np.load(os.path.join(OUT, 'slices.npz'), allow_pickle=True)
assert list(Z['keys']) == list(D['key'])
TP = json.load(open(os.path.join(OUT, 'thermal_params.json'), encoding='utf-8'))
PS = TP['params_for_scenarios']
KYIV = np.array(json.load(open(os.path.join(REPO, 'summary_arrays.json'), encoding='utf-8'))['seasonalLife']['assumptions']['monthlyTempC'])   # repo climate normal (external, user-supplied)
K = int(Z['K']); NCB = Z['ahc_cb'].shape[2]
MID_DOY = np.cumsum(DIM) - DIM / 2.0


def normal_at(doy):
    """Repo monthly normal interpolated to day of year (periodic)."""
    x = np.r_[MID_DOY[-1] - 365, MID_DOY, MID_DOY[0] + 365]; y = np.r_[KYIV[-1], KYIV, KYIV[0]]
    return np.interp(doy, x, y)


# ---- day pool (whole calendar days; empty days kept; days with unlogged-driving evidence or missing channels dropped) --------
cal = pd.DataFrame({'date': pd.date_range('2026-05-11', '2026-11-09')})
cal['day'] = cal['date'].dt.strftime('%Y-%m-%d'); cal['month'] = cal['date'].dt.month; cal['doy'] = cal['date'].dt.dayofyear
bad_drive = (Z['icov'] < 0.5) | D['T_start'].isna().values | D['ambient_start_c'].isna().values
bad_days = set(D.loc[bad_drive, 'day'])
AMBIG = set(pd.date_range('2026-05-19', '2026-06-08').strftime('%Y-%m-%d'))      # ASSUMPTION: logging not yet routine (18 of 21 days empty, no odometer evidence)
UNLOG = set(pd.date_range('2026-10-18', '2026-10-31').strftime('%Y-%m-%d'))      # odometer shows 467 km for 2026-10-17..11-03 vs 73.5 km logged: unlogged, not parked
cal['excl'] = np.where(cal['day'].isin(bad_days), 'missing channels', np.where(cal['day'].isin(AMBIG), 'ambiguous logging', np.where(cal['day'].isin(UNLOG), 'unlogged (odometer)', '')))
MAXD = int(D.groupby('day').size().max())
nd = len(cal)
P = {k: np.zeros((nd, MAXD)) for k in ['valid', 'dt', 'h0', 'dur', 'A', 'km', 'kwh_per_ah', 'soc_end', 'eng_starts', 'dAs', 'dAe']}
P |= {k: np.zeros((nd, MAXD, K)) for k in ['i2', 'ahc', 'ahd', 'soc', 'ep10c', 'ep20c', 'ep10d', 'ep20d']}
P['cb'] = np.zeros((nd, MAXD, K, NCB)); P['cbC'] = np.zeros((nd, MAXD, K, NCB))
P['ahS'] = np.zeros((nd, MAXD, len(SOCLAB)))
dayidx = {d: i for i, d in enumerate(cal['day'])}
D['slot'] = D.groupby('day').cumcount()
dayA = D.groupby('day')['Abar_day'].first()
cal['Abar'] = cal['day'].map(dayA)
cal['Abar'] = cal['Abar'].interpolate(limit_direction='both')
BIAS = float((cal['Abar'] - normal_at(cal['doy'])).mean())
cal['anom'] = cal['Abar'] - normal_at(cal['doy']) - BIAS        # day anomaly vs the repo normal, centred on the window
for i, rw in D.iterrows():
    a = dayidx[rw['day']]; j = rw['slot']
    P['valid'][a, j] = 1; P['dt'][a, j] = rw['dur_h'] / K; P['h0'][a, j] = rw['h0']; P['dur'][a, j] = rw['dur_h']
    P['A'][a, j] = (rw['ambient_start_c'] + rw['ambient_end_c']) / 2 if np.isfinite(rw['ambient_start_c']) else 15.0
    P['dAs'][a, j] = rw['Abar_s'] - cal['Abar'].values[a] if np.isfinite(rw['Abar_s']) else 0.0
    P['dAe'][a, j] = rw['Abar_e'] - cal['Abar'].values[a] if np.isfinite(rw['Abar_e']) else 0.0
    P['km'][a, j] = rw['km']; P['kwh_per_ah'][a, j] = rw['kwh'] / rw['ah'] if rw['ah'] > 0 else 0.36
    P['soc_end'][a, j] = rw['soc_end'] if np.isfinite(rw['soc_end']) else 60.0; P['eng_starts'][a, j] = rw['eng_starts']
    for k_ in ['i2', 'ahc', 'ahd', 'soc', 'ep10c', 'ep20c', 'ep10d', 'ep20d']:
        P[k_][a, j] = np.nan_to_num(Z[k_][i], nan=(60.0 if k_ == 'soc' else 0.0))
    P['cb'][a, j] = Z['ahc_cb'][i]; P['cbC'][a, j] = Z['ahcC_cb'][i]
    P['ahS'][a, j] = [rw[f'ah_S_{l}'] for l in SOCLAB]
with np.errstate(all='ignore'):
    P['cbrep'] = np.where(P['cb'] > 0, P['cbC'] / P['cb'], 0.0)      # representative C-rate of each charge bin
ok = (cal['excl'] == '').values
POOL = {'summer': np.flatnonzero(ok & (cal['month'] <= 8).values), 'autumn': np.flatnonzero(ok & (cal['month'] >= 9).values), 'all': np.flatnonzero(ok), 'window': np.arange(nd)}
DAYKM = P['km'].sum(axis=1)
SRC_SUMMER = (cal['month'] <= 8).values
# logged share of the odometer (results/odo_check.json): summer 2026-07-24..09-09, autumn 2026-09-09..11-09 without the unlogged block
OC = json.load(open(os.path.join(OUT, 'odo_check.json'), encoding='utf-8'))['rows']
_s = [x for x in OC if x['to'] <= '2026-09-09']; _a = [x for x in OC if x['from'] >= '2026-09-09' and x['from'] != '2026-10-17']
ODO_F = {'summer': sum(x['odoKm'] for x in _s) / sum(x['loggedKm_own'] for x in _s), 'autumn': sum(x['odoKm'] for x in _a) / sum(x['loggedKm_own'] for x in _a)}

DEF = dict(tau_p=PS['park']['tau'], off_s=PS['park']['off_s'], off_a=PS['park']['off_a'], off_w=PS['park']['off_a'],     # winter parking offset = autumn fit (ASSUMPTION)
           alpha=PS['drive']['alpha'], tau_d=PS['drive']['tau_d'], c0=PS['drive']['c0'], c1=PS['drive']['c1'], EaR=PS['EaR'],
           amp_s=PS['diurnal']['summer'][0], hpk_s=PS['diurnal']['summer'][1], amp_a=PS['diurnal']['autumn'][0], hpk_a=PS['diurnal']['autumn'][1], amp_w_scale=0.7,  # ASSUMPTION winter diurnal amplitude
           kappa=0.0,          # fractional Ah increase per C of cooling below 15 C: data slope not distinguishable from 0 (CI -0.19..+0.52 %/C); M28 assumes 0.6-1.6 %/C
           der=1.0,            # multiplier on the extrapolated BMS charge limit below 20 C (1 = linear extrapolation of the logged map; large = no derating)
           pin_b0=PS['pin']['b0'], pin_bT=PS['pin']['bT'], pin_bS=PS['pin']['bS'], tlo_off=1.5,       # coldest probe ~ pack mean - 1.5 C (data: mean probe spread 2.6-3.5 C)
           f_s=ODO_F['summer'], f_a=ODO_F['autumn'], gamma=1.0, w_off=0.0)


def month_of_doy():
    return np.repeat(np.arange(12), DIM)


def simulate(src, tgt_shift, par, src_is_summer_pool, use_transform=True):
    """src [B,365] source day index per synthetic day; tgt_shift [B,365] or [365] extra ambient shift (C); par dict of scalars or [B] arrays;
    src_is_summer_pool [B,365] bool (which odometer factor applies)."""
    Bn = src.shape[0]
    p = {k: (np.broadcast_to(np.asarray(v, float), (Bn,)).copy()) for k, v in par.items()}
    mo = month_of_doy(); doy = np.arange(365) + 1.0
    Nt = normal_at(doy)
    acc = {k: np.zeros(Bn) for k in ['km', 'n_drv', 'ahc', 'ahd', 'kwh', 'drive_h', 'park_h', 'eng_starts', 'ep10c', 'ep20c', 'ep10d', 'ep20d', 'capAh', 'ws15', 'ws10', 'ws0', 'ah_wu15',
                                     'park_soc_af', 'ccs10', 'ccs0', 'ccs10_nd', 'ccs0_nd', 'Tmin_year', 'park_lt0_h', 'park_Tsum']}
    acc['Tmin_year'] += 99
    NT = len(TLAB)
    acc['ahT'] = np.zeros((Bn, NT)); acc['ahcT'] = np.zeros((Bn, NT)); acc['hT'] = np.zeros((Bn, NT)); acc['pkT'] = np.zeros((Bn, NT)); acc['ahS'] = np.zeros((Bn, len(SOCLAB)))
    acc['arr_cyc'] = np.zeros((Bn, 3)); acc['arr_drv'] = np.zeros((Bn, 3)); acc['arr_pk'] = np.zeros((Bn, 3)); acc['coldAhc'] = np.zeros((Bn, len(COLD_THR)))
    edges = np.array(TBINS[1:-1])
    T = np.full(Bn, np.nan); t_prev = np.zeros(Bn); A_prev = np.zeros(Bn); soc_prev = np.full(Bn, 60.0); have = np.zeros(Bn, bool)
    amp_prev = np.zeros(Bn); hpk_prev = np.zeros(Bn); off_prev = np.zeros(Bn)
    ar = np.arange(Bn)
    shift = np.broadcast_to(np.asarray(tgt_shift, float), (Bn, 365))
    for d in range(365):
        s = src[:, d]
        m = mo[d]
        if use_transform:
            Aday = Nt[d] + shift[:, d] + cal['anom'].values[s]                 # target daily-mean ambient
            dA = Aday - cal['Abar'].values[s]                                  # shift applied to every ambient reading of the source day
        else:
            Aday = cal['Abar'].values[s]; dA = np.zeros(Bn)
        if use_transform:
            summ = (m >= 5) & (m <= 7)       # Jun-Aug target months use the summer diurnal/offset parameters
            wint = (m == 11) | (m <= 1)
            amp = p['amp_s'] if summ else p['amp_a'] * (p['amp_w_scale'] if wint else 1.0)
            hpk = p['hpk_s'] if summ else p['hpk_a']
            off = p['off_s'] if summ else (p['off_w'] if wint else p['off_a'])
        else:
            ss = SRC_SUMMER[s]
            amp = np.where(ss, p['amp_s'], p['amp_a']); hpk = np.where(ss, p['hpk_s'], p['hpk_a']); off = np.where(ss, p['off_s'], p['off_a'])
        fext = np.where(src_is_summer_pool[:, d], p['f_s'], p['f_a'])
        for j in range(MAXD):
            v = P['valid'][s, j] > 0
            if not v.any():
                break
            ix = ar[v]; sj = s[ix]
            t0 = d * 24.0 + P['h0'][sj, j]
            A_s = Aday[ix] + P['dAs'][sj, j]; A_e = Aday[ix] + P['dAe'][sj, j]
            # ---- park from the previous key-off
            hv = have[ix]
            gap = np.where(hv, np.maximum(t0 - t_prev[ix], 1e-3), 0.0)
            if hv.any():
                i2_ = ix[hv]; g2 = gap[hv]
                slope = (A_s[hv] - A_prev[i2_]) / g2
                path, dtp = th.park_path(T[i2_], g2, t_prev[i2_] % 24, A_prev[i2_], slope, amp_prev[i2_], hpk_prev[i2_], p['tau_p'][i2_], off_prev[i2_], M=24)
                bi = np.digitize(path, edges)
                acc['pkT'] += np.bincount((i2_[:, None] * NT + bi).ravel(), weights=np.repeat(dtp, 24), minlength=Bn * NT).reshape(Bn, NT)
                for e_, ea in enumerate(EAS):
                    af = arrh(path, ea)
                    acc['arr_pk'][i2_, e_] += af.sum(axis=1) * dtp
                    if ea == 50.0:
                        acc['park_soc_af'][i2_] += af.sum(axis=1) * dtp * np.exp(p['gamma'][i2_] * (soc_prev[i2_] - 50.0) / 100.0)
                acc['park_h'][i2_] += g2; acc['park_lt0_h'][i2_] += (path < 0).sum(axis=1) * dtp; acc['park_Tsum'][i2_] += path.sum(axis=1) * dtp
                T[i2_] = th.park_T(T[i2_], g2, t_prev[i2_] % 24, A_prev[i2_], slope, amp_prev[i2_], hpk_prev[i2_], p['tau_p'][i2_], off_prev[i2_])
            nh = ix[~hv]
            if len(nh):
                T[nh] = A_s[~hv] + off[nh]
            Tst = T[ix]
            acc['Tmin_year'][ix] = np.minimum(acc['Tmin_year'][ix], Tst)
            # ---- drive
            A_dr = P['A'][sj, j] + dA[ix]
            cool = np.maximum(0.0, 15.0 - A_dr) - np.maximum(0.0, 15.0 - P['A'][sj, j])
            mult = np.exp(p['kappa'][ix] * cool)
            fx = fext[ix]
            Tc = p['c0'][ix] + p['c1'][ix] * A_dr
            dt = P['dt'][sj, j]; kk = 1 - np.exp(-dt / p['tau_d'][ix])
            Tcur = Tst.copy()
            acc['ws15'][ix] += (Tst < 15) * fx; acc['ws10'][ix] += (Tst < 10) * fx; acc['ws0'][ix] += (Tst < 0) * fx
            for k in range(K):
                q = P['i2'][sj, j, k] * mult ** 2
                dT = p['alpha'][ix] * th.fR(Tcur, p['EaR'][ix]) * q * dt + (Tc - Tcur) * kk
                Tm = Tcur + 0.5 * dT; Tcur = Tcur + dT
                ac = P['ahc'][sj, j, k] * mult * fx; ad = P['ahd'][sj, j, k] * mult * fx
                bi = np.digitize(Tm, edges); flat = ix * NT + bi
                acc['ahT'] += np.bincount(flat, weights=ac + ad, minlength=Bn * NT).reshape(Bn, NT)
                acc['ahcT'] += np.bincount(flat, weights=ac, minlength=Bn * NT).reshape(Bn, NT)
                acc['hT'] += np.bincount(flat, weights=dt * fx, minlength=Bn * NT).reshape(Bn, NT)
                for e_, ea in enumerate(EAS):
                    af = arrh(Tm, ea)
                    acc['arr_cyc'][ix, e_] += af * (ac + ad); acc['arr_drv'][ix, e_] += af * dt * fx
                for c_, thr in enumerate(COLD_THR):
                    acc['coldAhc'][ix, c_] += np.where(Tm < thr, ac, 0.0)
                acc['ah_wu15'][ix] += np.where(Tm < 15, ac + ad, 0.0)
                cold10 = Tm < 10
                if cold10.any():
                    # charge-rate cap from the extrapolated BMS limit (coldest probe = Tm - tlo_off); Ah above the cap is kept at the capped rate
                    capkw = np.clip(p['pin_b0'][ix] + p['pin_bT'][ix] * (Tm - p['tlo_off'][ix]) + p['pin_bS'][ix] * (P['soc'][sj, j, k] - 60.0), 0.5, 64.6) * p['der'][ix]
                    capC = capkw * 1000.0 / V_NOM / CAP_AH_RATED
                    cb = P['cb'][sj, j, k] * (mult * fx)[:, None]; rep = P['cbrep'][sj, j, k] * mult[:, None]
                    nd_ = (cb * rep).sum(axis=1); de_ = (cb * np.minimum(rep, capC[:, None])).sum(axis=1)
                    acc['ccs10'][ix] += np.where(cold10, de_, 0.0); acc['ccs10_nd'][ix] += np.where(cold10, nd_, 0.0)
                    acc['ccs0'][ix] += np.where(Tm < 0, de_, 0.0); acc['ccs0_nd'][ix] += np.where(Tm < 0, nd_, 0.0)
                    acc['capAh'][ix] += np.where(cold10, (cb * (rep > capC[:, None])).sum(axis=1), 0.0)
                for e in ('ep10c', 'ep20c', 'ep10d', 'ep20d'):
                    acc[e][ix] += P[e][sj, j, k] * fx
            ah_dr = (P['ahc'][sj, j].sum(axis=1) + P['ahd'][sj, j].sum(axis=1)) * mult * fx
            acc['ahc'][ix] += P['ahc'][sj, j].sum(axis=1) * mult * fx; acc['ahd'][ix] += P['ahd'][sj, j].sum(axis=1) * mult * fx
            acc['kwh'][ix] += ah_dr * P['kwh_per_ah'][sj, j]
            acc['ahS'][ix] += P['ahS'][sj, j] * (mult * fx)[:, None]
            acc['km'][ix] += P['km'][sj, j] * fx; acc['n_drv'][ix] += fx; acc['drive_h'][ix] += P['dur'][sj, j] * fx; acc['eng_starts'][ix] += P['eng_starts'][sj, j] * fx
            T[ix] = Tcur; t_prev[ix] = t0 + P['dur'][sj, j]; A_prev[ix] = A_e; soc_prev[ix] = P['soc_end'][sj, j]; have[ix] = True
            amp_prev[ix] = amp[ix]; hpk_prev[ix] = hpk[ix]; off_prev[ix] = off[ix]
    return acc


def summarise(acc, gamma_def=True):
    o = {}
    ah = acc['ahc'] + acc['ahd']
    o['annual_km'] = acc['km']; o['drives'] = acc['n_drv']; o['ah_throughput'] = ah; o['ah_charge'] = acc['ahc']
    o['gtc_5Ah_rated'] = ah / CAP_AH_RATED; o['fce_5Ah_rated'] = ah / CAP_AH_RATED / 2
    o['gtc_2p1kWh_legacy'] = acc['kwh'] / CAP_KWH_LEGACY; o['fce_2p1kWh_legacy'] = acc['kwh'] / CAP_KWH_LEGACY / 2
    o['gtc_5Ah_per_km'] = ah / CAP_AH_RATED / acc['km']
    for i, l in enumerate(TLAB):
        o[f'ah_T_{l}'] = acc['ahT'][:, i]
    for i, l in enumerate(SOCLAB):
        o[f'ah_SoC_{l}'] = acc['ahS'][:, i]
    o['ahShare_T_lt10'] = acc['ahT'][:, :3].sum(axis=1) / ah; o['ahShare_T_lt0'] = acc['ahT'][:, 0] / ah
    o['ahShare_T_ge35'] = acc['ahT'][:, 8:].sum(axis=1) / ah; o['ahShare_T_ge40'] = acc['ahT'][:, 9:].sum(axis=1) / ah
    o['hotTail_ah_ge35'] = acc['ahT'][:, 8:].sum(axis=1); o['hotTail_ah_ge40'] = acc['ahT'][:, 9:].sum(axis=1)
    for c_, thr in enumerate(COLD_THR):
        o[f'coldCharge_ah_lt{int(thr)}'] = acc['coldAhc'][:, c_]
    o['coldChargeStress_AhxC_lt10'] = acc['ccs10']; o['coldChargeStress_AhxC_lt0'] = acc['ccs0']
    o['coldChargeStress_AhxC_lt10_noDerating'] = acc['ccs10_nd']; o['coldChargeStress_AhxC_lt0_noDerating'] = acc['ccs0_nd']
    o['chargeAh_aboveExtrapolatedLimit_lt10'] = acc['capAh']
    o['warmups_Tstart_lt15'] = acc['ws15']; o['warmups_Tstart_lt10'] = acc['ws10']; o['starts_Tstart_lt0'] = acc['ws0']; o['ah_in_warmup_lt15'] = acc['ah_wu15']
    for e_, ea in enumerate(EAS):
        o[f'arrCycleDose_AhEq_Ea{int(ea)}'] = acc['arr_cyc'][:, e_]
        o[f'arrCycleAF_Ea{int(ea)}'] = acc['arr_cyc'][:, e_] / ah
        o[f'arrCalendar_driveHoursEq_Ea{int(ea)}'] = acc['arr_drv'][:, e_]
        o[f'arrCalendar_parkedHoursEq_Ea{int(ea)}'] = acc['arr_pk'][:, e_]
        o[f'arrCalendarAF_year_Ea{int(ea)}'] = (acc['arr_drv'][:, e_] + acc['arr_pk'][:, e_]) / (acc['drive_h'] + acc['park_h'])
        o[f'parkedShareOfCalendarDose_Ea{int(ea)}'] = acc['arr_pk'][:, e_] / (acc['arr_drv'][:, e_] + acc['arr_pk'][:, e_])
    o['arrCalendar_parked_SoCweighted_hoursEq_Ea50'] = acc['park_soc_af']
    o['parked_meanPackT'] = acc['park_Tsum'] / acc['park_h']; o['parked_hours_lt0'] = acc['park_lt0_h']
    o['parked_hours_ge30'] = acc['pkT'][:, 7:].sum(axis=1); o['parked_hours_lt10'] = acc['pkT'][:, :3].sum(axis=1)
    o['drive_hours'] = acc['drive_h']; o['engine_starts'] = acc['eng_starts']
    o['episodes_chg_gt10C'] = acc['ep10c']; o['episodes_chg_gt20C'] = acc['ep20c']; o['episodes_dis_gt10C'] = acc['ep10d']; o['episodes_dis_gt20C'] = acc['ep20d']
    o['coldest_start_T'] = acc['Tmin_year']
    return o


def ci(x):
    x = np.asarray(x, float)
    return [r(np.nanmean(x), 4), r(np.nanpercentile(x, 2.5), 4), r(np.nanpercentile(x, 97.5), 4)]


ODO_KM = 21132.0     # odometer lifetime mean km per year (repo cycleLife.annualKm: 47,673 km / 2.256 years)
W_SUM_BAL = np.array([0, 0, 0, 0, 0.5, 1, 1, 1, 0.5, 0, 0, 0], float)      # share of summer-pattern days by target month (owner: cold season ~ autumn pattern)


def draw_days(Bn, w_sum, rng, tilt=0.0, pools=('summer', 'autumn'), resample_pool=True, w_off=None):
    """Whole-day block draws. Returns src [B,365], is_summer_pool [B,365]."""
    mo = month_of_doy(); src = np.zeros((Bn, 365), int); iss = np.zeros((Bn, 365), bool)
    cdfs = {}
    for nm in pools:
        pl = POOL[nm]; n = len(pl)
        cnt = rng.multinomial(n, np.ones(n) / n, size=Bn).astype(float) if resample_pool else np.ones((Bn, n))
        w = cnt * np.exp(tilt * DAYKM[pl] / 100.0)[None, :]
        cdfs[nm] = (np.cumsum(w, axis=1) / w.sum(axis=1, keepdims=True), pl)
    u1 = rng.random((Bn, 365)); u2 = rng.random((Bn, 365))
    for d in range(365):
        ws = w_sum[mo[d]] if w_off is None else np.where(w_sum[mo[d]] > 0, w_sum[mo[d]], w_off)
        pick_s = (u1[:, d] < ws) if len(pools) > 1 else np.full(Bn, pools[0] == 'summer')
        for nm, flag in (('summer', True), ('autumn', False)) if len(pools) > 1 else ((pools[0], pools[0] == 'summer'),):
            cdf, pl = cdfs[nm]
            sel = np.flatnonzero(pick_s == flag) if len(pools) > 1 else np.arange(Bn)
            if len(sel):
                k_ = (u2[sel, d][:, None] > cdf[sel]).sum(axis=1)
                src[sel, d] = pl[np.minimum(k_, len(pl) - 1)]
                iss[sel, d] = (nm == 'summer') if nm in ('summer', 'autumn') else SRC_SUMMER[src[sel, d]]
    return src, iss


def expected_km(w_sum, tilt, f_s, f_a):
    tot = 0.0
    for m in range(12):
        for nm, wgt, f in (('summer', w_sum[m], f_s), ('autumn', 1 - w_sum[m], f_a)):
            pl = POOL[nm]; w = np.exp(tilt * DAYKM[pl] / 100.0)
            tot += DIM[m] * wgt * f * (w * DAYKM[pl]).sum() / w.sum()
    return tot


def solve_tilt(target, w_sum, f_s, f_a):
    lo, hi = -5.0, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if expected_km(w_sum, mid, f_s, f_a) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def month_shift(d):
    """dict month(1-12)->shift C  ->  [365]"""
    s = np.zeros(12)
    for k_, v in d.items():
        s[k_ - 1] = v
    return np.repeat(s, DIM)


SCEN = {
    'S0_window_annualised_asLogged': dict(note='naive annualisation of the logged May-Nov window: every month draws from ALL 183 window days (no exclusion), no temperature transform, no odometer calibration (this is what the current blocks extrapolate from)',
                                          pools=('window',), transform=False, par=dict(f_s=1.0, f_a=1.0)),
    'S1_autumn_like_year': dict(note='all months use the Sep-Nov day pool with the monthly normal ambient (untilted)', w_sum=np.zeros(12)),
    'S2_balanced_owner_expected': dict(note='PRIMARY: Jun-Aug summer-pattern days, May and Sep half/half, Oct-Apr autumn-pattern days (owner statement), repo monthly normals, unlogged-distance factor, day draw tilted so that the expected annual distance equals the odometer lifetime mean 21,132 km', w_sum=W_SUM_BAL, km=ODO_KM),
    'S2u_balanced_untilted': dict(note='as S2 without the tilt to the odometer lifetime mean (pool days drawn uniformly)', w_sum=W_SUM_BAL),
    'S2b_balanced_loggedBasis': dict(note='as S2u without the unlogged-distance factor (logged distance only)', w_sum=W_SUM_BAL, par=dict(f_s=1.0, f_a=1.0)),
    'S3a_mild_winter': dict(note='S2 with Dec-Feb +4 C (Nov, Mar +2 C): Jan mean about +1 C', w_sum=W_SUM_BAL, km=ODO_KM, shift={12: 4, 1: 4, 2: 4, 11: 2, 3: 2}),
    'S3b_cold_winter': dict(note='S2 with Dec-Feb -6 C (Nov, Mar -3 C): Jan mean about -9 C', w_sum=W_SUM_BAL, km=ODO_KM, shift={12: -6, 1: -6, 2: -6, 11: -3, 3: -3}),
    'S3c_severe_winter': dict(note='S2 with Dec-Feb -12 C (Nov, Mar -6 C): Jan mean about -15 C', w_sum=W_SUM_BAL, km=ODO_KM, shift={12: -12, 1: -12, 2: -12, 11: -6, 3: -6}),
    'S4_hot_summer_plus3': dict(note='S2 with Jun-Aug +3 C', w_sum=W_SUM_BAL, km=ODO_KM, shift={6: 3, 7: 3, 8: 3}),
    'S5_high_km_25k': dict(note='S2 with the day draw tilted towards long-distance days (exponential tilt on day km) to 25,000 km per year', w_sum=W_SUM_BAL, km=25000),
    'S6_low_km_12k': dict(note='S2 tilted towards short-distance days to 12,000 km per year', w_sum=W_SUM_BAL, km=12000),
    'S7_summer_like_year': dict(note='all months use the May-Aug day pool with the monthly normal ambient (contrast case)', w_sum=np.ones(12)),
}


def run_scenario(name, sc, Bn, seed=SEED):
    rng = np.random.default_rng(seed)
    par = dict(DEF); par.update(sc.get('par', {}))
    w_sum = sc.get('w_sum', W_SUM_BAL)
    tilt = solve_tilt(sc['km'], w_sum, par['f_s'], par['f_a']) if 'km' in sc else 0.0
    src, iss = draw_days(Bn, w_sum, rng, tilt=tilt, pools=sc.get('pools', ('summer', 'autumn')))
    acc = simulate(src, month_shift(sc.get('shift', {})), par, iss, use_transform=sc.get('transform', True))
    return summarise(acc), tilt


if __name__ == '__main__':
    res = {'meta': {'draws': B_MAIN, 'seed': SEED, 'cluster': 'calendar day (whole-day blocks)', 'pools': {k: int(len(v)) for k, v in POOL.items()},
                    'poolDrives': {k: int(P['valid'][v].sum()) for k, v in POOL.items()},
                    'excludedDays': cal[cal['excl'] != ''].groupby('excl').size().to_dict(), 'odoFactor': {k: r(v, 4) for k, v in ODO_F.items()},
                    'windowAmbientBiasVsNormalC': r(BIAS, 2), 'defaults': {k: r(v, 5) for k, v in DEF.items()},
                    'climateNormal': 'repo seasonalLife.assumptions.monthlyTempC (Kyiv, user-supplied external climatology; not measured by this study)',
                    'intervalMeaning': 'day-block bootstrap of the pool + one synthetic year: estimation and one-year realisation variability; assumptions are NOT in the interval',
                    'basis': {'gtc_5Ah_rated': 'Ah throughput / 5 Ah (Nissan Article-10 rated capacity, verified:false)', 'gtc_2p1kWh_legacy': 'kWh throughput / 2.1 kWh (legacy reference, verified:false)'},
                    'integration': 'own zero-order-hold 1 Hz Ah: about 4.4 % above the project linear sign-aware rule (5375 vs 5148 Ah on the window)'}}
    # ---- replay validation: the observed day sequence, no transform, state model free-running, compared with observed binned exposure
    if '--noreplay' not in ARGS:
        seq = np.flatnonzero(ok)[None, :]
        pad = np.zeros((1, 365), int); n_ = min(seq.shape[1], 365); pad[0, :n_] = seq[0, :n_]
        emp = int(np.flatnonzero((P['valid'].sum(axis=1) == 0) & ok)[0])
        pad[0, n_:] = emp
        acc = simulate(pad, 0.0, dict(DEF, f_s=1.0, f_a=1.0), SRC_SUMMER[pad], use_transform=False)
        o = summarise(acc)
        Dk = D[D['day'].isin(cal.loc[ok, 'day'])]
        obs_bins = np.array([Dk[f'ahc_T_{l}'].sum() + Dk[f'ahd_T_{l}'].sum() for l in TLAB])
        res['replayValidation'] = {'label': 'observed eligible day sequence replayed through the state model (pack temperature simulated, not read) vs the observed binned exposure',
                                   'nDays': int(n_), 'ah_sim': r(float(o['ah_throughput'][0]), 1), 'ah_obs': r(Dk['ah'].sum(), 1),
                                   'ahShareByT_sim': dict(zip(TLAB, np.round(acc['ahT'][0] / acc['ahT'][0].sum(), 4))), 'ahShareByT_obs': dict(zip(TLAB, np.round(obs_bins / obs_bins.sum(), 4))),
                                   'ahShare_ge35_sim_obs': [r(float(o['ahShare_T_ge35'][0]), 4), r(obs_bins[8:].sum() / obs_bins.sum(), 4)],
                                   'ahShare_lt15_sim_obs': [r(acc['ahT'][0, :4].sum() / acc['ahT'][0].sum(), 4), r(obs_bins[:4].sum() / obs_bins.sum(), 4)],
                                   'arrCycleAF_Ea50_sim_obs': [r(float(o['arrCycleAF_Ea50'][0]), 4), r(Dk['afah_50'].sum() / (Dk['ah'] - Dk['ah_noT']).sum(), 4)],
                                   'warmups_lt15_sim_obs': [r(float(o['warmups_Tstart_lt15'][0]), 1), int((Dk['T_start'] < 15).sum())],
                                   'coldChargeAh_lt10_sim_obs_packMean': [r(float(o['coldCharge_ah_lt10'][0]), 2), None]}
    # ---- scenario grid
    rows = []; draws = {}
    for nm, sc in SCEN.items():
        o, tilt = run_scenario(nm, sc, B_MAIN)
        res[nm] = {'note': sc['note'], 'tilt_per100km': r(tilt, 4), **{k: ci(v) for k, v in o.items()}}
        draws[nm] = {k: v for k, v in o.items() if k in ('annual_km', 'gtc_5Ah_rated', 'coldChargeStress_AhxC_lt10', 'arrCalendarAF_year_Ea50', 'hotTail_ah_ge35', 'coldCharge_ah_lt0')}
        for k, v in o.items():
            c_ = ci(v); rows.append({'scenario': nm, 'metric': k, 'mean': c_[0], 'lo95': c_[1], 'hi95': c_[2]})
        print(nm, 'km', res[nm]['annual_km'], 'gtc5', res[nm]['gtc_5Ah_rated'], 'ccs10', res[nm]['coldChargeStress_AhxC_lt10'], 'AFcal', res[nm]['arrCalendarAF_year_Ea50'], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, 'scenario_grid.csv'), index=False)
    jdump(res, 'scenario_results.json')
    np.savez_compressed(os.path.join(OUT, 'scenario_draws.npz'), **{f'{a}__{b}': v for a, d_ in draws.items() for b, v in d_.items()})
