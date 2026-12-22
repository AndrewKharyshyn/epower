"""Fits of the sub-models used by the scenario model (all model-derived / reconstructed; day-clustered bootstrap, seed 42, 4000 draws).
Outputs results/thermal_params.json, results/pulse_R.csv."""
import os, json, numpy as np, pandas as pd
from scipy.optimize import least_squares
from common import *
import thermal as th

NB = NBOOT
D = pd.read_csv(os.path.join(OUT, 'drives.csv'), dtype={'key': str}, parse_dates=['start', 'end'])
Z = np.load(os.path.join(OUT, 'slices.npz'), allow_pickle=True)
assert list(Z['keys']) == list(D['key'])
res = {}
rng0 = np.random.default_rng(SEED)

# ---------- (1) own pulse-resistance proxy: slope of dV on dI between consecutive seconds with |dI| >= 20 A -------------
g = load_grid()
rows = []
for key, d in g.groupby('key', sort=False):
    I = d['I'].values.astype(float); V = d['V'].values.astype(float); nI = d['nI'].values
    dI = np.diff(I); dV = np.diff(V)
    ok = np.isfinite(dI) & np.isfinite(dV) & (np.abs(dI) >= 20) & (nI[1:] > 0) & (nI[:-1] > 0)
    if ok.sum() < 30:
        continue
    x = dI[ok]; y = dV[ok]
    R = float(np.sum(x * y) / np.sum(x * x)) * 1000.0
    Tm = d['Tm'].ffill().bfill().values[1:][ok]; soc = d['soc'].ffill().bfill().values[1:][ok]
    # charge-step vs discharge-step split (direction of the step)
    up = x > 0
    Rc = float(np.sum(x[up] * y[up]) / np.sum(x[up] ** 2)) * 1000 if up.sum() >= 15 else np.nan
    Rd = float(np.sum(x[~up] * y[~up]) / np.sum(x[~up] ** 2)) * 1000 if (~up).sum() >= 15 else np.nan
    rows.append({'key': key, 'R_pulse_mohm': R, 'R_up_mohm': Rc, 'R_down_mohm': Rd, 'n_pairs': int(ok.sum()),
                 'T_pulse': float(np.nanmean(Tm)), 'soc_pulse': float(np.nanmean(soc)), 'dI_med': float(np.median(np.abs(x)))})
PR = pd.DataFrame(rows).merge(D[['key', 'day', 'regime', 'start', 'vreg_R_pack_mohm', 'ens_outlier_v2', 'month']], on='key')
PR = PR[(PR['R_pulse_mohm'] > 20) & (PR['R_pulse_mohm'] < 600) & PR['T_pulse'].notna()]
PR['t_days'] = (PR['start'] - pd.Timestamp('2026-05-11')).dt.total_seconds() / 86400
PR['slow'] = (PR['regime'] == 'slow').astype(float); PR['post'] = (PR['start'] >= pd.Timestamp('2026-09-30')).astype(float)
PR.to_csv(os.path.join(OUT, 'pulse_R.csv'), index=False)


def fit_R(df, cols):
    X = np.column_stack([np.ones(len(df))] + [df[c].values for c in cols])
    y = np.log(df['R_pulse_mohm'].values)
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b


PR['invT'] = 1 / (PR['T_pulse'] + 273.15) - 1 / 298.15
PR['soc_c'] = PR['soc_pulse'] - 60
days = PR['day'].unique(); gi = {d_: np.flatnonzero(PR['day'].values == d_) for d_ in days}
specs = {'T_soc_cadence': ['invT', 'soc_c', 'slow'], 'T_soc_cadence_time_step': ['invT', 'soc_c', 'slow', 't_days', 'post'], 'T_only': ['invT']}
res['R_T'] = {'n': len(PR), 'nDays': len(days), 'label': 'own 1 s pulse-resistance proxy (dV/dI slope, |dI|>=20 A), reconstructed, not a DCIR measurement'}
for nm, cols in specs.items():
    b = fit_R(PR, cols)
    bs = np.empty((NB, len(b)))
    rng = np.random.default_rng(SEED)
    for i in range(NB):
        ix = np.concatenate([gi[days[j]] for j in rng.integers(0, len(days), len(days))])
        bs[i] = fit_R(PR.iloc[ix], cols)
    Ea = b[1] * RGAS / 1000; Eab = bs[:, 1] * RGAS / 1000
    def ratio(Tc, bb):
        return np.exp(bb * (1 / (Tc + 273.15) - 1 / 298.15))
    o = {'EaR_kJmol': r(Ea, 2), 'EaR_ci': [r(np.percentile(Eab, 2.5), 2), r(np.percentile(Eab, 97.5), 2)],
         'R25_mohm': r(np.exp(b[0]), 1), 'R25_ci': [r(np.exp(np.percentile(bs[:, 0], 2.5)), 1), r(np.exp(np.percentile(bs[:, 0], 97.5)), 1)]}
    for Tc in (10, 0, -10, -20, 40):
        rr = ratio(Tc, bs[:, 1])
        o[f'ratio_R_{Tc}C_vs_25C'] = [r(ratio(Tc, b[1]), 3), r(np.percentile(rr, 2.5), 3), r(np.percentile(rr, 97.5), 3)]
    for j, c in enumerate(cols[1:], start=2):
        o[f'coef_{c}'] = [r(b[j], 5), r(np.percentile(bs[:, j], 2.5), 5), r(np.percentile(bs[:, j], 97.5), 5)]
    res['R_T'][nm] = o
# local slope at 25 C in mOhm/C for comparison with the project's vreg proxy
b = fit_R(PR, specs['T_soc_cadence'])
res['R_T']['localSlope_mohm_perC_at25C'] = r(-np.exp(b[0]) * b[1] / 298.15 ** 2, 3)
res['R_T']['T_range_C'] = [r(PR['T_pulse'].min(), 1), r(PR['T_pulse'].max(), 1)]
res['R_T']['corr_with_vreg_proxy'] = r(PR[['R_pulse_mohm', 'vreg_R_pack_mohm']].corr().iloc[0, 1], 3)
res['R_T']['extrapolationNote'] = 'below the lowest observed pulse temperature the ratio is an Arrhenius EXTRAPOLATION (assumption: one activation energy over the whole range)'
EaR = res['R_T']['T_soc_cadence']['EaR_kJmol']

# ---------- (3) diurnal ambient from the vehicle-sensor readings at drive start / end -------------------------------------
amb = json.load(open(os.path.join(REPO, 'ambient_samples.json'), encoding='utf-8'))
ar = []
for f, v in amb.items():
    for s in v.get('samples', []):
        ts = pd.Timestamp(s['timestampLocal'][:19])
        ar.append({'day': str(ts.date()), 'h': ts.hour + ts.minute / 60, 'A': s['temperatureC'], 'month': ts.month})
AR = pd.DataFrame(ar).dropna()
AR['season'] = np.where(AR['month'] <= 8, 'summer', 'autumn')
AR['c'] = np.cos(th.W * AR['h']); AR['s'] = np.sin(th.W * AR['h'])


def fit_diur(df):
    x = df[['c', 's']] - df.groupby('day')[['c', 's']].transform('mean'); y = df['A'] - df.groupby('day')['A'].transform('mean')
    b, *_ = np.linalg.lstsq(x.values, y.values, rcond=None)
    amp = float(np.hypot(*b)); hpk = float((np.arctan2(b[1], b[0]) / th.W) % 24)
    return amp, hpk


res['diurnal'] = {'label': 'A = day mean + amp cos(w (h - hpk)); vehicle ambient sensor at drive start/end, day fixed effects (sensor uncalibrated; heat-soak bias possible)'}
for sname, df in list(AR.groupby('season')) + [('all', AR)]:
    amp, hpk = fit_diur(df)
    dl = df['day'].unique(); gg = {d_: df[df['day'] == d_] for d_ in dl}
    rng = np.random.default_rng(SEED); bb = []
    for i in range(400):       # 400 draws here (cost); interval only illustrative for a nuisance parameter
        bb.append(fit_diur(pd.concat([gg[dl[j]].assign(day=f'{k_}') for k_, j in enumerate(rng.integers(0, len(dl), len(dl)))])))
    bb = np.array(bb)
    res['diurnal'][sname] = {'amp': r(amp, 2), 'amp_ci': [r(np.percentile(bb[:, 0], 2.5), 2), r(np.percentile(bb[:, 0], 97.5), 2)], 'hpk': r(hpk, 2),
                             'nSamples': len(df), 'nDays': len(dl), 'bootDraws': 400}
DI = res['diurnal']
D['amp'] = np.where(D['season'] == 'summer', DI['summer']['amp'], DI['autumn']['amp'])
D['hpk'] = np.where(D['season'] == 'summer', DI['summer']['hpk'], DI['autumn']['hpk'])
D['h0'] = D['start'].dt.hour + D['start'].dt.minute / 60 + D['start'].dt.second / 3600
D['h1'] = D['h0'] + D['dur_h']
D['Abar_s'] = D['ambient_start_c'] - D['amp'] * np.cos(th.W * (D['h0'] - D['hpk']))
D['Abar_e'] = D['ambient_end_c'] - D['amp'] * np.cos(th.W * (D['h1'] - D['hpk']))
dayA = D.groupby('day').apply(lambda x: np.mean(np.r_[x['Abar_s'].values, x['Abar_e'].values]))
D['Abar_day'] = D['day'].map(dayA)
mon = D.groupby('month')['Abar_day'].apply(lambda x: x.groupby(D.loc[x.index, 'day']).first().mean())
kyiv = json.load(open(os.path.join(REPO, 'summary_arrays.json'), encoding='utf-8'))['seasonalLife']['assumptions']['monthlyTempC']
res['ambientVsNormal'] = {'label': 'reconstructed daily-mean ambient of logged days (vehicle sensor, diurnal term removed) vs the repo climate normal (Kyiv, user-supplied, external, not measured by this study)',
                          'rows': [{'month': int(m_), 'reconstructedDailyMeanC': r(v, 2), 'repoNormalC': kyiv[int(m_) - 1], 'diffC': r(v - kyiv[int(m_) - 1], 2),
                                    'nDays': int(D[D['month'] == m_]['day'].nunique())} for m_, v in mon.items()]}

# ---------- (4) park (cool-down) model -----------------------------------------------------------------------------------
P = D.copy()
for c in ['T_end', 'Abar_e', 'h1', 'end', 'season', 'amp', 'hpk', 'day']:
    P['p_' + c] = P[c].shift(1)
P = P.dropna(subset=['p_T_end', 'T_start', 'gap_before_h', 'Abar_s', 'p_Abar_e'])
P = P[(P['gap_before_h'] >= 0.05) & (P['gap_before_h'] <= 400)].copy()
P['slope'] = (P['Abar_s'] - P['p_Abar_e']) / P['gap_before_h']
P['sum'] = (P['p_season'] == 'summer').astype(float)


def park_pred(df, tau, off_s, off_a):
    off = np.where(df['sum'].values > 0, off_s, off_a)
    return th.park_T(df['p_T_end'].values, df['gap_before_h'].values, df['p_h1'].values % 24, df['p_Abar_e'].values, df['slope'].values,
                     df['p_amp'].values, df['p_hpk'].values, tau, off)


def fit_park(df, x0=(8.0, 3.0, 1.0)):
    f = lambda x: park_pred(df, x[0], x[1], x[2]) - df['T_start'].values
    return least_squares(f, x0, loss='soft_l1', f_scale=2.0, bounds=([1, -15, -15], [40, 20, 20])).x


Pf = P[P['gap_before_h'] >= 0.5]
xp = fit_park(Pf)
dl = Pf['day'].unique(); gi = {d_: np.flatnonzero(Pf['day'].values == d_) for d_ in dl}
rng = np.random.default_rng(SEED); bs = np.empty((NB, 3))
for i in range(NB):
    ix = np.concatenate([gi[dl[j]] for j in rng.integers(0, len(dl), len(dl))])
    bs[i] = fit_park(Pf.iloc[ix], xp)
e = park_pred(P, *xp) - P['T_start'].values
res['park'] = {'label': 'cool-down fit T_start(next) from T_end(prev), gap, reconstructed ambient with diurnal term; soft-L1; gaps >= 0.5 h',
               'tau_h': r(xp[0], 2), 'tau_ci': [r(np.percentile(bs[:, 0], 2.5), 2), r(np.percentile(bs[:, 0], 97.5), 2)],
               'offset_summer_C': r(xp[1], 2), 'offset_summer_ci': [r(np.percentile(bs[:, 1], 2.5), 2), r(np.percentile(bs[:, 1], 97.5), 2)],
               'offset_autumn_C': r(xp[2], 2), 'offset_autumn_ci': [r(np.percentile(bs[:, 2], 2.5), 2), r(np.percentile(bs[:, 2], 97.5), 2)],
               'n': len(Pf), 'nDays': len(dl), 'mae_C': r(np.abs(e).mean(), 2), 'bias_C': r(e.mean(), 2),
               'byGap': []}
for lo, hi in [(0.05, 0.5), (0.5, 2), (2, 6), (6, 12), (12, 24), (24, 400)]:
    q = (P['gap_before_h'] >= lo) & (P['gap_before_h'] < hi)
    res['park']['byGap'].append({'gapH': [lo, hi], 'n': int(q.sum()), 'mae': r(np.abs(e[q]).mean(), 2), 'bias': r(e[q].mean(), 2),
                                 'obsDeltaT': r((P['T_start'] - P['p_T_end'])[q].mean(), 2),
                                 'maePersistence': r((P['T_start'] - P['p_T_end'])[q].abs().mean(), 2)})
# hold-out by season: fit summer only -> predict autumn gaps
xs = fit_park(Pf[Pf['sum'] > 0]); qa = P['sum'] == 0
ea = park_pred(P[qa], xs[0], xs[1], xs[1]) - P[qa]['T_start'].values       # the autumn offset is unknown to a summer-only fit
res['park']['holdout_fitSummer_predictAutumn'] = {'tau_h': r(xs[0], 2), 'offset_C': r(xs[1], 2), 'n': int(qa.sum()), 'mae_C': r(np.abs(ea).mean(), 2), 'bias_C': r(ea.mean(), 2),
                                                 'gaps>=6h': {'n': int((P[qa]['gap_before_h'] >= 6).sum()), 'mae': r(np.abs(ea[P[qa]['gap_before_h'].values >= 6]).mean(), 2),
                                                              'bias': r(ea[P[qa]['gap_before_h'].values >= 6].mean(), 2)}}

# ---------- (5) drive thermal model --------------------------------------------------------------------------------------
i2 = Z['i2']; Tobs = Z['Tobs']; K = int(Z['K'])
ok = D['T_start'].notna().values & (Z['icov'] > 0.8) & np.isfinite(Tobs).all(axis=1) & D['ambient_start_c'].notna().values
dt_h = (D['dur_h'] / K).values; A_dr = ((D['ambient_start_c'] + D['ambient_end_c']) / 2).values
T0 = D['T_start'].values


def drive_res(x, ix):
    p = {'alpha': x[0], 'tau_d': x[1], 'c0': x[2], 'c1': x[3], 'EaR': EaR}
    path, Te = th.drive_path(T0[ix], i2[ix], dt_h[ix], A_dr[ix], p)
    return np.r_[(path - Tobs[ix]).ravel() / np.sqrt(K), Te - D['T_end'].values[ix]]


def fit_drive(ix, x0=(0.002, 1.0, 25.0, 0.3)):
    return least_squares(drive_res, x0, args=(ix,), loss='soft_l1', f_scale=1.5, bounds=([0, 0.05, -20, -1], [0.1, 20, 60, 2]), x_scale=[1e-3, 1, 10, 0.3]).x


ix_all = np.flatnonzero(ok)
xd = fit_drive(ix_all)
dd = D['day'].values[ix_all]; dl = np.unique(dd); gi = {d_: ix_all[dd == d_] for d_ in dl}
rng = np.random.default_rng(SEED); NBd = 1000; bsd = np.empty((NBd, 4))
for i in range(NBd):
    ix = np.concatenate([gi[dl[j]] for j in rng.integers(0, len(dl), len(dl))])
    bsd[i] = fit_drive(ix, xd)
pfit = {'alpha': xd[0], 'tau_d': xd[1], 'c0': xd[2], 'c1': xd[3], 'EaR': EaR}
path, Te = th.drive_path(T0[ix_all], i2[ix_all], dt_h[ix_all], A_dr[ix_all], pfit)
ee = Te - D['T_end'].values[ix_all]
nm = ['alpha_C_per_A2h', 'tau_d_h', 'c0_C', 'c1']
res['drive'] = {'label': 'in-drive pack thermal model per slice: I^2 heating x fR(T) plus relaxation to Tc = c0 + c1*ambient (cabin-air side, not logged: effective parameter)',
                'n': int(len(ix_all)), 'nDays': int(len(dl)), 'bootDraws': NBd,
                **{n_: [r(xd[j], 5), r(np.percentile(bsd[:, j], 2.5), 5), r(np.percentile(bsd[:, j], 97.5), 5)] for j, n_ in enumerate(nm)},
                'mae_Tend_C': r(np.abs(ee).mean(), 2), 'bias_Tend_C': r(ee.mean(), 2), 'mae_persistence_C': r(np.abs(D['T_end'].values[ix_all] - T0[ix_all]).mean(), 2),
                'heat_at_Irms50A_C_per_h': r(xd[0] * 2500, 2)}
# hold-out: fit summer drives, predict autumn drives
sm = D['season'].values[ix_all] == 'summer'
xs_d = fit_drive(ix_all[sm], xd)
ps = {'alpha': xs_d[0], 'tau_d': xs_d[1], 'c0': xs_d[2], 'c1': xs_d[3], 'EaR': EaR}
_, Tea = th.drive_path(T0[ix_all[~sm]], i2[ix_all[~sm]], dt_h[ix_all[~sm]], A_dr[ix_all[~sm]], ps)
ea = Tea - D['T_end'].values[ix_all[~sm]]
res['drive']['holdout_fitSummer_predictAutumn'] = {'params': [r(v, 5) for v in xs_d], 'n': int((~sm).sum()), 'mae_C': r(np.abs(ea).mean(), 2), 'bias_C': r(ea.mean(), 2),
                                                  'mae_persistence_C': r(np.abs(D['T_end'].values[ix_all[~sm]] - T0[ix_all[~sm]]).mean(), 2)}
# cold-start subset (T_start < 15)
cs = T0[ix_all] < 15
res['drive']['coldStartSubset_Tstart_lt15'] = {'n': int(cs.sum()), 'mae_C': r(np.abs(ee[cs]).mean(), 2), 'bias_C': r(ee[cs].mean(), 2)}

# ---------- (6) free-running sequence validation (state carried through drive + park; inputs: ambient, I^2, clock) ---------
def free_run(Dx, pd_, pp, reanchor_h=None):
    n = len(Dx); Ts = np.full(n, np.nan); Tend = np.full(n, np.nan); binsAh = np.zeros(len(TLAB)); binsAhObs = np.zeros(len(TLAB))
    T = Dx['T_start'].iloc[0]
    keys = Dx.index.values
    for a, i in enumerate(keys):
        if a > 0:
            j = keys[a - 1]
            gap = Dx.at[i, 'gap_before_h']
            off = pp[1] if Dx.at[j, 'season'] == 'summer' else pp[2]
            if np.isfinite(T) and np.isfinite(Dx.at[j, 'Abar_e']) and np.isfinite(Dx.at[i, 'Abar_s']) and gap > 0:
                sl = (Dx.at[i, 'Abar_s'] - Dx.at[j, 'Abar_e']) / gap
                T = float(th.park_T(T, gap, Dx.at[j, 'h1'] % 24, Dx.at[j, 'Abar_e'], sl, Dx.at[j, 'amp'], Dx.at[j, 'hpk'], pp[0], off))
        if not np.isfinite(T):
            T = Dx.at[i, 'T_start']
        Ts[a] = T
        pth, Te = th.drive_path(np.array([T]), i2[i:i + 1], dt_h[i:i + 1], A_dr[i:i + 1], pd_)
        ah = np.nan_to_num(Z['ahc'][i]) + np.nan_to_num(Z['ahd'][i])
        if np.isfinite(pth).all():
            np.add.at(binsAh, np.digitize(pth[0], TBINS[1:-1]), ah)
        if np.isfinite(Tobs[i]).all():
            np.add.at(binsAhObs, np.digitize(Tobs[i], TBINS[1:-1]), ah)
        T = float(Te[0]) if np.isfinite(Te[0]) else np.nan
        Tend[a] = T
    return Ts, Tend, binsAh, binsAhObs


Ts, Tend, bA, bO = free_run(D, pfit, xp)
e1 = Ts - D['T_start'].values; e2 = Tend - D['T_end'].values
res['freeRun'] = {'label': 'free-running simulation over all 665 drives from the first observed start temperature; no re-anchoring (inputs: ambient at drives, I^2 slices, clock)',
                  'mae_Tstart': r(np.nanmean(np.abs(e1)), 2), 'bias_Tstart': r(np.nanmean(e1), 2), 'mae_Tend': r(np.nanmean(np.abs(e2)), 2), 'bias_Tend': r(np.nanmean(e2), 2),
                  'ahShareByTbin_sim': dict(zip(TLAB, np.round(bA / bA.sum(), 4))), 'ahShareByTbin_obs': dict(zip(TLAB, np.round(bO / bO.sum(), 4))),
                  'ahShare_ge35_sim': r(bA[8:].sum() / bA.sum(), 4), 'ahShare_ge35_obs': r(bO[8:].sum() / bO.sum(), 4),
                  'ahShare_lt15_sim': r(bA[:4].sum() / bA.sum(), 4), 'ahShare_lt15_obs': r(bO[:4].sum() / bO.sum(), 4)}
for sname in ('summer', 'autumn'):
    q = (D['season'] == sname).values
    res['freeRun'][sname] = {'mae_Tstart': r(np.nanmean(np.abs(e1[q])), 2), 'bias_Tstart': r(np.nanmean(e1[q]), 2), 'mae_Tend': r(np.nanmean(np.abs(e2[q])), 2), 'bias_Tend': r(np.nanmean(e2[q]), 2)}
# full hold-out: all sub-models fitted on summer only, free-run through autumn (the test the winter will repeat)
Da = D[D['season'] == 'autumn']
Ts_a, Tend_a, bA2, bO2 = free_run(Da, ps, [xs[0], xs[1], xs[1]])
e1 = Ts_a - Da['T_start'].values; e2 = Tend_a - Da['T_end'].values
res['freeRun']['holdout_summerFit_autumnFreeRun'] = {'n': len(Da), 'mae_Tstart': r(np.nanmean(np.abs(e1)), 2), 'bias_Tstart': r(np.nanmean(e1), 2),
                                                    'mae_Tend': r(np.nanmean(np.abs(e2)), 2), 'bias_Tend': r(np.nanmean(e2), 2),
                                                    'ahShare_lt15_sim': r(bA2[:4].sum() / bA2.sum(), 4), 'ahShare_lt15_obs': r(bO2[:4].sum() / bO2.sum(), 4),
                                                    'ahShare_ge35_sim': r(bA2[8:].sum() / bA2.sum(), 4), 'ahShare_ge35_obs': r(bO2[8:].sum() / bO2.sum(), 4)}

# ---------- (7) throughput and engine-on vs ambient (per drive, log-linear, controls: ln km, mean speed) -------------------
Q = D[(D['km'] > 0.5) & (D['ah'] > 0) & D['ambient_start_c'].notna() & (D['spd_s'] > 60)].copy()
Q['A'] = (Q['ambient_start_c'] + Q['ambient_end_c']) / 2
Q['lnahkm'] = np.log(Q['ah'] / Q['km']); Q['lnkm'] = np.log(Q['km']); Q['vmean'] = Q['km'] / Q['dur_h']
Q['eng'] = Q['eng_on_s'] / Q['rpm_s'].clip(lower=1); Q['lnstarts'] = np.log((Q['eng_starts'] + 0.5) / Q['km'])


def ols_boot(df, ycol, xcols, nb=NB):
    X = np.column_stack([np.ones(len(df))] + [df[c].values for c in xcols]); y = df[ycol].values
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    dl = df['day'].unique(); gi = {d_: np.flatnonzero(df['day'].values == d_) for d_ in dl}
    rng = np.random.default_rng(SEED); bs = np.empty((nb, len(b)))
    for i in range(nb):
        ix = np.concatenate([gi[dl[j]] for j in rng.integers(0, len(dl), len(dl))])
        bs[i] = np.linalg.lstsq(X[ix], y[ix], rcond=None)[0]
    return b, bs, len(dl)


res['ambientEffects'] = {'label': 'per-drive regressions on the vehicle ambient reading with trip-length and mean-speed controls; associations (season, route and period move together), not temperature effects'}
for nm_, sub in (('all', Q), ('autumn_SepNov', Q[Q['season'] == 'autumn']), ('ambient_lt20', Q[Q['A'] < 20])):
    o = {}
    for y in ('lnahkm', 'eng', 'lnstarts'):
        b, bs, nd = ols_boot(sub, y, ['A', 'lnkm', 'vmean'])
        o[y] = {'slopePerC': r(b[1], 5), 'ci': [r(np.percentile(bs[:, 1], 2.5), 5), r(np.percentile(bs[:, 1], 97.5), 5)], 'n': len(sub), 'nDays': nd}
    o['ambientRangeC'] = [r(sub['A'].min(), 1), r(sub['A'].max(), 1)]
    res['ambientEffects'][nm_] = o

# ---------- (8) BMS charge-limit ("input possible power") vs coldest probe and SoC ----------------------------------------
gp = g[g['Pin'].notna() & g['Tmin'].notna()][['key', 'Pin', 'Pout', 'Tmin', 'Tm', 'soc', 'V']].copy()
gp['day'] = gp['key'].str[:8]
gp['tb'] = pd.cut(gp['Tmin'], [-5, 2.5, 5, 7.5, 10, 12.5, 15, 20, 25, 30, 35, 40, 50], right=False)
tab = gp.groupby('tb', observed=True).agg(n_s=('Pin', 'size'), nDrives=('key', 'nunique'), nDays=('day', 'nunique'), pin_p05=('Pin', lambda x: x.quantile(.05)),
                                         pin_med=('Pin', 'median'), pin_p95=('Pin', lambda x: x.quantile(.95)), pout_med=('Pout', 'median'), soc=('soc', 'mean'), V=('V', 'median')).reset_index()
tab['tb'] = tab['tb'].astype(str)
tab['pin_med_Crate_5Ah'] = tab['pin_med'] * 1000 / tab['V'] / CAP_AH_RATED
res['bmsChargeLimit'] = {'label': 'logged BMS "Input possible power" (kW; hp x 0.7457 before the 2026-09-30 logger change) by coldest-probe temperature; app-reported limit, 120 s hold',
                         'rows': tab.round(2).to_dict('records')}
# linear fit of Pin vs Tmin below 20 C with SoC control (seconds, day-cluster bootstrap on per-day sufficient statistics)
c_ = gp[(gp['Tmin'] < 20)].dropna(subset=['soc'])
X = np.column_stack([np.ones(len(c_)), c_['Tmin'].values, c_['soc'].values - 60]); y = c_['Pin'].values
b = np.linalg.lstsq(X, y, rcond=None)[0]
dl = c_['day'].unique(); XtX = {}; Xty = {}
for d_ in dl:
    q = (c_['day'] == d_).values; XtX[d_] = X[q].T @ X[q]; Xty[d_] = X[q].T @ y[q]
rng = np.random.default_rng(SEED); bs = np.empty((NB, 3))
for i in range(NB):
    sel = dl[rng.integers(0, len(dl), len(dl))]
    bs[i] = np.linalg.lstsq(sum(XtX[d_] for d_ in sel), sum(Xty[d_] for d_ in sel), rcond=None)[0]
res['bmsChargeLimit']['fit_lt20C'] = {'pin_at_0C_soc60_kW': [r(b[0], 2), r(np.percentile(bs[:, 0], 2.5), 2), r(np.percentile(bs[:, 0], 97.5), 2)],
                                      'slope_kW_perC': [r(b[1], 3), r(np.percentile(bs[:, 1], 2.5), 3), r(np.percentile(bs[:, 1], 97.5), 3)],
                                      'slope_kW_perSocPt': [r(b[2], 3), r(np.percentile(bs[:, 2], 2.5), 3), r(np.percentile(bs[:, 2], 97.5), 3)],
                                      'n_s': len(c_), 'nDays': len(dl), 'TminRange': [r(c_['Tmin'].min(), 1), r(c_['Tmin'].max(), 1)],
                                      'zeroCrossing_C_soc60': r(-b[0] / b[1], 1)}
res['params_for_scenarios'] = {'EaR': EaR, 'park': {'tau': xp[0], 'off_s': xp[1], 'off_a': xp[2]}, 'drive': {'alpha': xd[0], 'tau_d': xd[1], 'c0': xd[2], 'c1': xd[3]},
                               'park_boot_sd': bs.std(axis=0).tolist() and [float(v) for v in np.std(np.array([[0]]), axis=0)],
                               'diurnal': {'summer': [DI['summer']['amp'], DI['summer']['hpk']], 'autumn': [DI['autumn']['amp'], DI['autumn']['hpk']]},
                               'pin': {'b0': b[0], 'bT': b[1], 'bS': b[2]}}
D[['key', 'Abar_s', 'Abar_e', 'Abar_day', 'amp', 'hpk', 'h0', 'h1']].to_csv(os.path.join(OUT, 'drive_ambient_recon.csv'), index=False)
jdump(res, 'thermal_params.json')
print(json.dumps({k: res[k] for k in ['R_T', 'diurnal', 'park', 'drive', 'freeRun', 'ambientEffects', 'ambientVsNormal']}, indent=1, default=str)[:9000])
print(tab.round(2).to_string())
print(res['bmsChargeLimit']['fit_lt20C'])
