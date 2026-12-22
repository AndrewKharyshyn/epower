"""Global sensitivity of the prototype scenario model (S2 primary) to its ASSUMPTIONS: one-at-a-time tornado and Sobol indices
(Saltelli sampling, own implementation). Common random numbers: one fixed synthetic day sequence for every parameter sample, so the
outputs are deterministic functions of the assumptions (sampling variability is reported separately by the bootstrap)."""
import os, json, numpy as np, pandas as pd
import scenario_model as sm
from common import *

RANGES = {      # ASSUMPTION ranges (lo, default, hi)
    'Ea_age': (40.0, 50.0, 60.0, 'Arrhenius activation energy of the ageing dose, kJ/mol (literature range, not identified here)'),
    'winter_shift': (-12.0, 0.0, 4.0, 'Dec-Feb ambient shift vs the repo normal, C (Nov and Mar half): severe to mild winter'),
    'off_w': (0.0, sm.DEF['off_w'], 6.0, 'parked pack asymptote above ambient in winter, C (autumn fit 3.4; summer fit 1.2)'),
    'tau_p': (5.0, sm.DEF['tau_p'], 11.0, 'parked cool-down time constant, h (fit CI 6.9-8.3; wider for wind / snow)'),
    'w_off': (0.0, 0.0, 0.3, 'share of summer-pattern (long-trip) days in Oct-Apr: gap / trip-pattern assumption'),
    'EaR': (12.0, sm.DEF['EaR'], 30.0, 'activation energy of the resistance proxy used for I^2R heat below the observed range, kJ/mol (fit 17.6)'),
    'der': (0.5, 1.0, 3.0, 'multiplier on the linearly extrapolated BMS charge limit below 20 C (3 = effectively no derating)'),
    'kappa': (-0.005, 0.0, 0.016, 'Ah-throughput increase per C of cooling below 15 C (data: not distinguishable from 0; M28: 0.006-0.016)'),
    'c1': (0.10, sm.DEF['c1'], 0.50, 'slope of the in-drive coolant-air temperature on ambient (fit 0.22 [0.17, 0.28])'),
    'f_a': (1.0, sm.DEF['f_a'], 1.25, 'unlogged-distance factor of autumn-pattern days (odometer / logged)'),
    'amp_w_scale': (0.4, 0.7, 1.0, 'winter diurnal ambient amplitude relative to autumn'),
    'gamma': (0.0, 1.0, 2.0, 'SoC stress exponent of the parked calendar term exp(gamma (SoC-50)/100)'),
}
NAMES = list(RANGES)
OUTS = ['gtc_5Ah_rated', 'calendarDose_hEq', 'calendarDose_SoCweighted_hEq', 'cycleDose_AhEq', 'coldChargeStress_AhxC_lt10', 'coldCharge_ah_lt0', 'ahShare_T_lt10', 'ahShare_T_ge35', 'warmups_Tstart_lt15']


def run(X, seed=SEED):
    """X [n, k] parameter samples -> dict of outputs [n]."""
    n = X.shape[0]; g = {nm: X[:, i] for i, nm in enumerate(NAMES)}
    rng = np.random.default_rng(seed)
    tilt = sm.solve_tilt(sm.ODO_KM, sm.W_SUM_BAL, sm.DEF['f_s'], sm.DEF['f_a'])
    mo = sm.month_of_doy(); u1 = rng.random(365); u2 = rng.random(365)
    src = np.zeros((n, 365), int); iss = np.zeros((n, 365), bool)
    cdf = {}
    for nm in ('summer', 'autumn'):
        pl = sm.POOL[nm]; w = np.exp(tilt * sm.DAYKM[pl] / 100.0); cdf[nm] = (np.cumsum(w) / w.sum(), pl)
    for d in range(365):
        ws = np.where(sm.W_SUM_BAL[mo[d]] > 0, sm.W_SUM_BAL[mo[d]], g['w_off'])
        ps = u1[d] < ws
        for nm, flag in (('summer', True), ('autumn', False)):
            c_, pl = cdf[nm]; k_ = min(int((u2[d] > c_).sum()), len(pl) - 1)
            src[ps == flag, d] = pl[k_]; iss[ps == flag, d] = flag
    sh = np.zeros((n, 365))
    for m, f in ((11, 1.0), (0, 1.0), (1, 1.0), (10, 0.5), (2, 0.5)):
        sh[:, mo == m] = (g['winter_shift'] * f)[:, None]
    par = dict(sm.DEF)
    for nm in ('off_w', 'tau_p', 'EaR', 'der', 'kappa', 'c1', 'f_a', 'amp_w_scale', 'gamma'):
        par[nm] = g[nm]
    acc = sm.simulate(src, sh, par, iss)
    o = sm.summarise(acc)

    def at_ea(k40, k50, k60):       # log-quadratic interpolation of a dose in Ea
        l = np.log(np.c_[k40, k50, k60]); x = (g['Ea_age'] - 50.0) / 10.0
        a = l[:, 1]; b = (l[:, 2] - l[:, 0]) / 2; c = (l[:, 2] + l[:, 0]) / 2 - l[:, 1]
        return np.exp(a + b * x + c * x * x)
    cal = lambda e: o[f'arrCalendar_driveHoursEq_Ea{e}'] + o[f'arrCalendar_parkedHoursEq_Ea{e}']
    Y = {'gtc_5Ah_rated': o['gtc_5Ah_rated'], 'calendarDose_hEq': at_ea(cal(40), cal(50), cal(60)),
         'cycleDose_AhEq': at_ea(o['arrCycleDose_AhEq_Ea40'], o['arrCycleDose_AhEq_Ea50'], o['arrCycleDose_AhEq_Ea60']),
         'calendarDose_SoCweighted_hEq': o['arrCalendar_parked_SoCweighted_hoursEq_Ea50'] * at_ea(cal(40), cal(50), cal(60)) / cal(50)}
    for k in OUTS:
        if k not in Y:
            Y[k] = o[k]
    return Y


if __name__ == '__main__':
    k = len(NAMES); lo = np.array([RANGES[n][0] for n in NAMES]); df = np.array([RANGES[n][1] for n in NAMES]); hi = np.array([RANGES[n][2] for n in NAMES])
    res = {'label': 'sensitivity of the S2 primary scenario to assumptions; ranges are ASSUMPTIONS (uniform), outputs deterministic given one fixed day sequence',
           'ranges': {n: {'lo': RANGES[n][0], 'default': r(RANGES[n][1], 4), 'hi': RANGES[n][2], 'meaning': RANGES[n][3]} for n in NAMES}}
    # ---- tornado (one at a time)
    X = np.tile(df, (2 * k + 1, 1))
    for i in range(k):
        X[1 + 2 * i, i] = lo[i]; X[2 + 2 * i, i] = hi[i]
    Y = run(X)
    tor = {}
    for y in OUTS:
        base = Y[y][0]
        tor[y] = {'base': r(base, 4), 'bars': sorted([{'param': NAMES[i], 'atLo': r(Y[y][1 + 2 * i], 4), 'atHi': r(Y[y][2 + 2 * i], 4),
                                                       'relLo': r(Y[y][1 + 2 * i] / base - 1, 4) if base else None, 'relHi': r(Y[y][2 + 2 * i] / base - 1, 4) if base else None,
                                                       'span': r(abs(Y[y][2 + 2 * i] - Y[y][1 + 2 * i]), 4)} for i in range(k)], key=lambda b: -b['span'])}
    res['tornado'] = tor
    # ---- Sobol (Saltelli 2010 first-order, Jansen total-order)
    N = 384; rng = np.random.default_rng(SEED)
    A = lo + (hi - lo) * rng.random((N, k)); Bm = lo + (hi - lo) * rng.random((N, k))
    Xs = [A, Bm]
    for i in range(k):
        AB = A.copy(); AB[:, i] = Bm[:, i]; Xs.append(AB)
    Ys = run(np.vstack(Xs))
    sob = {}
    for y in OUTS:
        v = Ys[y]; fA = v[:N]; fB = v[N:2 * N]; var = np.var(np.r_[fA, fB])
        rows = []
        for i in range(k):
            fAB = v[(2 + i) * N:(3 + i) * N]
            S1 = np.mean(fB * (fAB - fA)) / var if var > 0 else np.nan; ST = 0.5 * np.mean((fA - fAB) ** 2) / var if var > 0 else np.nan
            rows.append({'param': NAMES[i], 'S1': r(S1, 3), 'ST': r(ST, 3)})
        sob[y] = {'mean': r(np.mean(np.r_[fA, fB]), 4), 'p2.5': r(np.percentile(np.r_[fA, fB], 2.5), 4), 'p97.5': r(np.percentile(np.r_[fA, fB], 97.5), 4),
                  'cv': r(np.sqrt(var) / np.mean(np.r_[fA, fB]), 4) if np.mean(np.r_[fA, fB]) else None, 'indices': sorted(rows, key=lambda b: -(b['ST'] if b['ST'] is not None else 0))}
    res['sobol'] = {'N': N, 'evaluations': N * (k + 2), 'estimators': 'first order Saltelli 2010, total order Jansen', 'outputs': sob}
    jdump(res, 'sensitivity.json')
    for y in OUTS:
        print(y, sob[y]['mean'], [sob[y]['p2.5'], sob[y]['p97.5']], [(b['param'], b['ST']) for b in sob[y]['indices'][:4]])
