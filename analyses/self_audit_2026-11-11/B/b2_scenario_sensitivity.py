"""Workstream B, script 2: (A) out-of-sample check of the M28 seasonal assumptions on Oct-Nov drives,
(B) one-year exposure simulation by temperature-analogue day resampling + one-at-a-time sensitivity,
(C) identifiability of the degradation trends (collinearity, T-model form, SE projection).
Read-only on inputs. Output: b2_scenario_sensitivity.json. Seed 42. Climatology and all 'ASSUMPTION' items are assumptions."""
import json, os, warnings
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
warnings.filterwarnings('ignore')
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b1_usage_distribution import load, ROOT, HERE, CAP_AH
KB = 8.617333e-5
CFG = json.load(open(os.path.join(ROOT, 'summary_config.json'), encoding='utf-8'))['seasonalAssumptions']
CLIM = np.array([float(x) for x in CFG['monthlyTempC']])  # user-supplied Kyiv monthly means (ASSUMPTION, external)
DIM = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
RNG = np.random.default_rng(42)


def af(tc, ea=0.5, ref=25.0):
    return np.exp(-ea / KB * (1.0 / (np.asarray(tc, float) + 273.15) - 1.0 / (ref + 273.15)))


def cboot(df, fn, n=1000, seed=42):
    rng = np.random.default_rng(seed)
    grp = [g for _, g in df.groupby('date')]
    est = []
    for _ in range(n):
        s = pd.concat([grp[i] for i in rng.integers(0, len(grp), len(grp))])
        try:
            est.append(fn(s))
        except Exception:
            pass
    est = np.array(est, float)
    return [round(float(x), 5) for x in np.nanpercentile(est, [2.5, 97.5], axis=0).T.ravel()]


def part_a(c):
    out = {}
    c = c[(c.distance_km > 0.5) & c.ah_throughput.notna() & c.ambient_time_mean_c.notna() & c.pack_temp_time_mean_c.notna()].copy()
    c['cold'] = np.clip(15.0 - c.ambient_time_mean_c, 0, None)
    c['lahkm'] = np.log(c.ah_throughput / c.distance_km)
    c['ld'] = np.log(c.distance_km)
    c['ldur'] = np.log(c.duration_s / 60)
    c['rise'] = c.pack_temp_time_mean_c - c.ambient_time_mean_c
    f1 = lambda s: smf.ols('lahkm ~ C(dclass) + cold', s).fit().params['cold']
    f2 = lambda s: smf.ols('lahkm ~ C(dclass) + ld + cold', s).fit().params['cold']
    out['throughputColdSlope'] = {
        'definition': 'd ln(Ah/km) per degC below 15 C drive-time ambient (M28 assumes 0.006 / 0.010 / 0.016 linear)',
        'classOnly': {'slope': round(float(f1(c)), 5), 'ci95': cboot(c, f1)}, 'classPlusLogDistance': {'slope': round(float(f2(c)), 5), 'ci95': cboot(c, f2)},
        'n': int(len(c)), 'days': int(c.date.nunique()), 'nColdBelow15': int((c.cold > 0).sum()), 'nBelow5C': int((c.ambient_time_mean_c < 5).sum()),
        'minAmbientC': float(c.ambient_time_mean_c.min())}
    # urban only, month ratios vs May-Sep
    u = c[c.dclass == 'urban']
    base = u[u.month <= 9]
    rows = {}
    for m in (10, 11):
        x = u[u.month == m]
        fr = lambda s: (s[s.month == m].ah_throughput.sum() / s[s.month == m].distance_km.sum()) / (s[s.month <= 9].ah_throughput.sum() / s[s.month <= 9].distance_km.sum())
        amb = float(np.average(x.ambient_time_mean_c, weights=x.duration_s))
        rows[m] = {'nDrives': int(len(x)), 'days': int(x.date.nunique()), 'ambientTwC': round(amb, 1),
                   'observedAhPerKmRatioVsMaySep': round(float(fr(u)), 3), 'ci95': cboot(u, fr, 800),
                   'm28MultAtObservedAmbient_lo_mid_hi': [round(1 + CFG['consumptionSlopePerC'][k] * max(0, 15 - amb), 3) for k in ('lo', 'mid', 'hi')],
                   'observedRiseTwC': round(float(np.average(x.rise, weights=x.duration_s)), 1),
                   'observedPackTwC': round(float(np.average(x.pack_temp_time_mean_c, weights=x.duration_s)), 1)}
    rise_warm = float(np.average(base.rise, weights=base.duration_s))
    out['urbanMonthCheck'] = {'riseMaySepTwC': round(rise_warm, 1), 'm28ColdSoakRetention': CFG['coldSoakRetention'], 'months': rows,
                              'medianUrbanDistKm': {'MaySep': float(base.distance_km.median()), 'Oct': float(u[u.month == 10].distance_km.median()), 'Nov': float(u[u.month == 11].distance_km.median())}}
    f3 = lambda s: smf.ols('pack_temp_time_mean_c ~ C(dclass) + ldur + ambient_time_mean_c', s).fit().params['ambient_time_mean_c']
    f4 = lambda s: smf.ols('rise ~ C(dclass) + ldur + cold', s).fit().params['cold']
    f5 = lambda s: smf.ols('pack_temp_start_c ~ ambient_start_c', s.dropna(subset=['pack_temp_start_c'])).fit().params['ambient_start_c']
    out['packAmbientCoupling'] = {
        'definition': 'd(pack time-mean T)/d(ambient), class and log-duration controlled (M28 assumes 1.0 for highway and a shrunk rise for cold city drives)',
        'beta': round(float(f3(c)), 3), 'ci95': cboot(c, f3, 800),
        'riseChangePerDegBelow15': round(float(f4(c)), 3), 'riseChangeCi95': cboot(c, f4, 800),
        'packStartVsAmbientStartSlope': round(float(f5(c)), 3), 'packStartSlopeCi95': cboot(c, f5, 800)}
    return out, {'gamma': f2(c), 'gammaCi': out['throughputColdSlope']['classPlusLogDistance']['ci95'], 'beta': f3(c), 'betaCi': out['packAmbientCoupling']['ci95']}


class Sim:
    def __init__(self, c, tau):
        c = c[c.ah_throughput.notna() & c.pack_temp_time_mean_c.notna() & c.ambient_time_mean_c.notna()].copy()
        c['gapn'] = c.gap_h.shift(-1).clip(0, 18).fillna(12)
        self.c = c.reset_index(drop=True)
        self.days = []
        for dt, g in self.c.groupby('date'):
            km = g.distance_km.sum()
            self.days.append({'idx': g.index.values, 'amb': float(np.average(g.ambient_time_mean_c, weights=g.duration_s)),
                              'hwyShare': float(g.loc[g.dclass == 'highway', 'distance_km'].sum() / km) if km > 0 else 0.0, 'month': int(g.month.iloc[0])})
        self.damb = np.array([d['amb'] for d in self.days])
        self.dhwy = np.array([d['hwyShare'] for d in self.days])
        a = self.c
        self.dur = a.duration_s.values / 3600
        self.km = a.distance_km.values
        self.ah = a.ah_throughput.values
        self.tp = a.pack_temp_time_mean_c.values
        self.tmax = a.pack_temp_max_c.fillna(a.pack_temp_time_mean_c).values
        self.amb = a.ambient_time_mean_c.values
        self.gapn = a.gapn.values
        self.crc = (a.peak_I_charge.abs() / CAP_AH).values
        self.rfk2 = a.rf_damage_k2.fillna(0).values
        self.tau0 = tau

    def year(self, rng, shift=0.0, sd=4.5, gamma=0.0, beta=1.0, tau=None, ea=0.5, bias=2.0, pdrive=0.71, park=0.0, diurnal=4.0, pool='all', h=3.0,
             cold_w=2.0, cold_thr=10.0):
        tau = tau or self.tau0
        tday = np.concatenate([rng.normal(CLIM[m] + shift, sd, DIM[m]) for m in range(12)])
        mon = np.repeat(np.arange(12), DIM)
        drive = rng.random(365) < pdrive
        hrs = np.arange(24)
        dd = diurnal * np.sin(2 * np.pi * (hrs - 9) / 24)
        cal_h = 0.0
        ii, dT, tpark_d = [], [], []
        for k in np.where(drive)[0]:
            td = tday[k] + bias
            w = np.exp(-0.5 * ((self.damb - td) / h) ** 2)
            if pool == 'urbanWinter' and CLIM[mon[k]] < 12:
                w = w * (self.dhwy < 0.1)
            if pool == 'highwayWinter' and CLIM[mon[k]] < 12:
                w = w * (self.dhwy > 0.3)
            if w.sum() <= 1e-12:
                w = np.exp(-0.5 * ((self.damb - td) / (3 * h)) ** 2) * (w > -1)
                j = int(np.argmin(np.abs(self.damb - td))) if w.sum() <= 1e-12 else rng.choice(len(w), p=w / w.sum())
            else:
                j = rng.choice(len(w), p=w / w.sum())
            idx = self.days[j]['idx']
            ii.append(idx)
            dT.append(np.full(len(idx), td - self.damb[j]))
            tpark_d.append(np.full(len(idx), tday[k] + park))
        # non-driving days: 24 h at parked ambient with diurnal swing
        for k in np.where(~drive)[0]:
            cal_h += af(tday[k] + park + dd, ea).sum()
        ii = np.concatenate(ii); dT = np.concatenate(dT); tpk = np.concatenate(tpark_d)
        amb = self.amb[ii] + dT
        tp = self.tp[ii] + beta * dT
        tmax = self.tmax[ii] + beta * dT
        ah = self.ah[ii] * np.exp(gamma * (np.clip(15 - amb, 0, None) - np.clip(15 - self.amb[ii], 0, None)))
        dur = self.dur[ii]; gap = self.gapn[ii]
        # calendar: drive hours + cool-down windows + remainder at parked ambient
        cal_h += (af(tp, ea) * dur).sum()
        e0 = np.clip(tmax - tpk, -40, 60)
        s = (np.arange(8) + 0.5) / 8
        cool = sum(af(tpk + e0 * np.exp(-(x * gap) / tau), ea) for x in s) / 8 * gap
        nd = int(drive.sum())
        rem = max(0.0, 24.0 * nd - dur.sum() - gap.sum())
        cal_h += cool.sum() + rem * float(np.mean(af(np.repeat(tpk[:1], 1) * 0 + np.mean(tpk) + dd, ea)))
        tot_h = 24.0 * (365 - nd) + dur.sum() + gap.sum() + rem
        A = ah.sum()
        afc = af(tp, ea)
        stress = ah * np.where(tp < cold_thr, cold_w, np.where(tp > 25, afc, 1.0))
        return {'km': self.km[ii].sum(), 'ah': A, 'fce': A / (2 * CAP_AH), 'fcePer100km': A / (2 * CAP_AH) / self.km[ii].sum() * 100,
                'calAF': cal_h / tot_h, 'cycAF': float((ah * afc).sum() / A), 'ahSharePackLt10': float(ah[tp < 10].sum() / A),
                'ahSharePackLt0': float(ah[tp < 0].sum() / A), 'ahSharePackGe35': float(ah[tp >= 35].sum() / A),
                'driveHSharePackLt10': float(dur[tp < 10].sum() / dur.sum()), 'stressIndexPerKm': float(stress.sum() / self.km[ii].sum()),
                'drivesStartCold_packLt5': float((tp - 0 < 5).mean()), 'driveHours': float(dur.sum()), 'extrapShare_absDTgt3': float((np.abs(dT) > 3).mean()),
                'coldHighCrateShare': float(((tp < 10) & (self.crc[ii] > 15)).mean()), 'rfK2Per100km': float(self.rfk2[ii].sum() / self.km[ii].sum() * 100)}

    def run(self, n=120, seed=42, **kw):
        rng = np.random.default_rng(seed)
        r = pd.DataFrame([self.year(rng, **kw) for _ in range(n)])
        return {k: [round(float(r[k].mean()), 4), round(float(r[k].quantile(.025)), 4), round(float(r[k].quantile(.975)), 4)] for k in r}


def part_b(c, fit, tau):
    S = Sim(c, tau)
    g, b = float(fit['gamma']), float(fit['beta'])
    base = dict(gamma=g, beta=b)
    out = {'assumptions': {
        'climatologyMonthlyMeanC': CLIM.tolist(), 'climatologySource': 'summary_config.json seasonalAssumptions.monthlyTempC (user-supplied, external; ASSUMPTION)',
        'dailySdC': 4.5, 'daytimeBiasC': 2.0, 'diurnalAmplitudeParkedC': 4.0, 'kernelBandwidthC': 3.0, 'pDrivingDay': 0.71, 'tauCooldownH': tau, 'EaEv': 0.5, 'refC': 25,
        'gammaFitted': round(g, 5), 'betaFitted': round(b, 3), 'coldWeight': 2.0, 'coldThrC': 10.0,
        'method': 'each simulated day draws a daily mean T ~ N(climatology, sd); a logged day is drawn with Gaussian kernel weight on its drive-time ambient and keeps its whole drive pattern; pack T shifted by beta*dT and Ah by exp(gamma*d cold degrees); parked pack relaxes to ambient with tau; 120 simulated years per row (mean, 2.5 %, 97.5 % over simulated years = weather + day-resampling spread, NOT a confidence interval for the vehicle)',
        'observedPoolAmbientRangeC': [round(float(S.damb.min()), 1), round(float(S.damb.max()), 1)], 'poolDays': len(S.days)}}
    # observed window as is (no climate model)
    cc = S.c
    A = cc.ah_throughput.sum()
    out['observedWindow'] = {'fcePer100km': round(float(A / (2 * CAP_AH) / cc.distance_km.sum() * 100), 3), 'cycAF': round(float((cc.ah_throughput * af(cc.pack_temp_time_mean_c)).sum() / A), 3),
                             'ahSharePackLt10': round(float(cc.ah_throughput[cc.pack_temp_time_mean_c < 10].sum() / A), 4), 'ahSharePackGe35': round(float(cc.ah_throughput[cc.pack_temp_time_mean_c >= 35].sum() / A), 3)}
    sc = {'base': {}, 'climate -3 C (cold year)': dict(shift=-3), 'climate +3 C (warm year)': dict(shift=3), 'daily sd 3 C': dict(sd=3), 'daily sd 6 C': dict(sd=6),
          'gamma 0 (no cold throughput penalty)': dict(gamma=0), 'gamma CI lo': dict(gamma=fit['gammaCi'][0]), 'gamma CI hi': dict(gamma=fit['gammaCi'][1]), 'gamma M28 hi 0.016': dict(gamma=0.016),
          'beta CI lo': dict(beta=fit['betaCi'][0]), 'beta CI hi': dict(beta=fit['betaCi'][1]), 'beta 1.0 (M28: pack follows ambient)': dict(beta=1.0),
          'winter pool urban-only days': dict(pool='urbanWinter'), 'winter pool highway days': dict(pool='highwayWinter'),
          'tau x0.5': dict(tau=tau / 2), 'tau x2': dict(tau=tau * 2), 'Ea 0.3 eV': dict(ea=0.3), 'Ea 0.7 eV': dict(ea=0.7),
          'parked +5 C (garage / sun load)': dict(park=5), 'parked -3 C (night-biased parking)': dict(park=-3), 'daytime bias 0 C': dict(bias=0), 'daytime bias 4 C': dict(bias=4),
          'drive every day (p=1.0)': dict(pdrive=1.0), 'cold weight 1.5': dict(cold_w=1.5), 'cold weight 2.5': dict(cold_w=2.5), 'cold threshold 15 C': dict(cold_thr=15.0),
          'cold threshold 5 C': dict(cold_thr=5.0), 'kernel bandwidth 1.5 C': dict(h=1.5), 'kernel bandwidth 6 C': dict(h=6.0)}
    res = {}
    for k, kw in sc.items():
        p = dict(base); p.update(kw)
        res[k] = S.run(**p)
    out['scenarios'] = res
    keys = ['fcePer100km', 'calAF', 'cycAF', 'ahSharePackLt10', 'ahSharePackGe35', 'stressIndexPerKm']
    b0 = res['base']
    out['tornadoPctVsBase'] = {m: sorted([[k, round(100 * (res[k][m][0] / b0[m][0] - 1), 1)] for k in res if k != 'base' and b0[m][0] != 0], key=lambda x: -abs(x[1]))[:8] for m in keys}
    # month-by-month base profile
    rng = np.random.default_rng(7)
    out['m28Comparison'] = {'m28CalendarAnnualFactor_ambientOnly': float(np.mean(af(CLIM))), 'simCalAF_base': b0['calAF'],
                            'note': 'M28 calendar factor uses monthly-mean ambient only (no drive heat, no cool-down, no diurnal/daily variance)'}
    # reference scalings (no simulation needed)
    out['referenceScalings'] = {'capacityReferenceAh': {'rated5.0': 1.0, 'apparentSoCScale4.895': round(5 / 4.8952, 4), 'legacy2.1kWh(5.714Ah eq.)': round(5 / 5.7142, 4)},
                                'thresholdGtc_10k_to_30k_relTo20k': [0.5, 1.5],
                                'annualKm': {'lifetimeOdometerAverage': 21132, 'note': 'exposure per year scales linearly with annual km'}}
    return out, S


def part_c(d, S, fit):
    out = {}
    c = d[d.clean].copy()
    c['months'] = (c.date - c.date.min()).dt.days / 30.4375
    r = c.dropna(subset=['vreg_R_pack_mohm', 'T_pack_mean_avg', 'vreg_I_p95_A']).copy()
    s = c.dropna(subset=['cell_spread_loaded_p95_mv', 'T_pack_mean_avg', 'peak_I_discharge']).copy()
    for nm, x, y, I in (('resistanceVreg', r, 'vreg_R_pack_mohm', 'vreg_I_p95_A'), ('cellSpread', s, 'cell_spread_loaded_p95_mv', 'peak_I_discharge')):
        aux = smf.ols(f'months ~ T_pack_mean_avg + {I}', x).fit()
        m = smf.ols(f'{y} ~ months + T_pack_mean_avg + {I}', x).fit(cov_type='cluster', cov_kwds={'groups': x.date.dt.strftime('%Y%m%d').astype(int)})
        x['kinv'] = 1.0 / (KB * (x.T_pack_mean_avg + 273.15)) - 1.0 / (KB * 298.15)
        x['ly'] = np.log(x[y])
        # day-blocked 10-fold CV, linear-T vs Arrhenius-T (both predict y in native units)
        days = np.array(sorted(x.date.unique())); rng = np.random.default_rng(42); fold = dict(zip(days, rng.integers(0, 10, len(days)))); x['fold'] = x.date.map(fold)
        e_lin, e_arr = [], []
        for k in range(10):
            tr, te = x[x.fold != k], x[x.fold == k]
            if not len(te):
                continue
            e_lin.append((te[y] - smf.ols(f'{y} ~ months + T_pack_mean_avg + {I}', tr).fit().predict(te)) ** 2)
            ma = smf.ols(f'ly ~ months + kinv + {I}', tr).fit()
            e_arr.append((te[y] - np.exp(ma.predict(te) + ma.scale / 2)) ** 2)
        ma = smf.ols(f'ly ~ months + kinv + {I}', x).fit(cov_type='cluster', cov_kwds={'groups': x.date.dt.strftime('%Y%m%d').astype(int)})
        ml = smf.ols(f'{y} ~ months + T_pack_mean_avg + {I}', x).fit()
        ref = pd.DataFrame({'months': [3.0] * 4, 'T_pack_mean_avg': [25.0, 10.0, 0.0, -10.0], I: [float(x[I].median())] * 4})
        ref['kinv'] = 1.0 / (KB * (ref.T_pack_mean_avg + 273.15)) - 1.0 / (KB * 298.15)
        post = x[x.date >= '2026-10-01']; pre = x[x.date < '2026-10-01']
        lo, hi = np.percentile(pre.T_pack_mean_avg, [5, 95])
        out[nm] = {'n': int(len(x)), 'days': int(x.date.nunique()), 'corrMonthsPackT': round(float(x[['months', 'T_pack_mean_avg']].corr().iloc[0, 1]), 3),
                   'vifMonths': round(float(1 / (1 - aux.rsquared)), 2), 'slopeLinearT': round(float(m.params['months']), 4), 'seLinearT': round(float(m.bse['months']), 4),
                   'slopeArrheniusPctPerMonth': round(float(100 * ma.params['months']), 3), 'slopeArrheniusCi95Pct': [round(float(100 * v), 3) for v in ma.conf_int().loc['months']],
                   'apparentEaEv': round(float(ma.params['kinv']), 3), 'apparentEaCi95': [round(float(v), 3) for v in ma.conf_int().loc['kinv']],
                   'cvRmseLinearT': round(float(np.sqrt(pd.concat(e_lin).mean())), 3), 'cvRmseArrheniusT': round(float(np.sqrt(pd.concat(e_arr).mean())), 3),
                   'predictedAt_25_10_0_m10C_linear': [round(float(v), 1) for v in ml.predict(ref)], 'predictedAt_25_10_0_m10C_arrhenius': [round(float(v), 1) for v in np.exp(ma.predict(ref))],
                   'packTRangeObserved': [float(x.T_pack_mean_avg.min()), float(x.T_pack_mean_avg.max())], 'nPackLt15': int((x.T_pack_mean_avg < 15).sum()), 'nPackLt10': int((x.T_pack_mean_avg < 10).sum()),
                   'tempOverlap_postOct1_insidePre5to95': {'pre5to95C': [round(float(lo), 1), round(float(hi), 1)], 'nPost': int(len(post)), 'shareInside': round(float(((post.T_pack_mean_avg >= lo) & (post.T_pack_mean_avg <= hi)).mean()), 3),
                                                           'prePackTMed': float(pre.T_pack_mean_avg.median()), 'postPackTMed': float(post.T_pack_mean_avg.median())}}
    # --- SE projection and misspecification bias for resistance when the window extends through winter ---
    x = r.copy()
    x['kinv'] = 1.0 / (KB * (x.T_pack_mean_avg + 273.15)) - 1.0 / (KB * 298.15); x['ly'] = np.log(x.vreg_R_pack_mohm)
    ma = smf.ols('ly ~ kinv + vreg_I_p95_A', x).fit()
    me = smf.mixedlm('ly ~ months + kinv + vreg_I_p95_A', x, groups=x.date.dt.strftime('%Y%m%d')).fit(reml=True)
    sd_day = float(np.sqrt(max(me.cov_re.iloc[0, 0], 1e-8))); sd_e = float(np.sqrt(me.scale))
    elig_rate = len(r) / len(c)
    med = float(x.vreg_R_pack_mohm.median())
    rng = np.random.default_rng(42)
    t_end0 = float(c.months.max()); proj = {}
    g, b = float(fit['gamma']), float(fit['beta'])
    def future(n_months):
        # simulate future drives month by month from the analogue pool (base climate assumptions), starting 10 Nov
        rows = []
        day0 = pd.Timestamp('2026-11-10')
        for k in range(int(n_months * 30.4375)):
            dt = day0 + pd.Timedelta(days=k)
            if rng.random() > 0.71:
                continue
            td = rng.normal(CLIM[dt.month - 1], 4.5) + 2.0
            w = np.exp(-0.5 * ((S.damb - td) / 3.0) ** 2); w = w / w.sum() if w.sum() > 1e-12 else None
            j = rng.choice(len(S.damb), p=w) if w is not None else int(np.argmin(np.abs(S.damb - td)))
            idx = S.days[j]['idx']
            sub = S.c.loc[idx]
            sub = sub[sub.vreg_R_pack_mohm.notna() & sub.vreg_I_p95_A.notna()]
            for _, q in sub.iterrows():
                rows.append((dt, t_end0 + (k + 1) / 30.4375, q.pack_temp_time_mean_c + b * (td - S.damb[j]), q.vreg_I_p95_A))
        return pd.DataFrame(rows, columns=['date', 'months', 'T_pack_mean_avg', 'vreg_I_p95_A'])
    obs = x[['date', 'months', 'T_pack_mean_avg', 'vreg_I_p95_A']]
    for add in (0, 3, 6, 12, 18):
        se_l, sl_l, sl_a, se_a = [], [], [], []
        for _ in range(40):
            f = pd.concat([obs, future(add)]) if add else obs.copy()
            f['kinv'] = 1.0 / (KB * (f.T_pack_mean_avg + 273.15)) - 1.0 / (KB * 298.15)
            u = dict(zip(f.date.unique(), rng.normal(0, sd_day, f.date.nunique())))
            # truth: Arrhenius temperature dependence fitted on the current data, ZERO ageing
            f['ly'] = ma.params['Intercept'] + ma.params['kinv'] * f.kinv + ma.params['vreg_I_p95_A'] * f.vreg_I_p95_A + f.date.map(u) + rng.normal(0, sd_e, len(f))
            f['y'] = np.exp(f.ly); grp = f.date.dt.strftime('%Y%m%d').astype(int)
            ml = smf.ols('y ~ months + T_pack_mean_avg + vreg_I_p95_A', f).fit(cov_type='cluster', cov_kwds={'groups': grp})
            mA = smf.ols('ly ~ months + kinv + vreg_I_p95_A', f).fit(cov_type='cluster', cov_kwds={'groups': grp})
            se_l.append(ml.bse['months']); sl_l.append(ml.params['months']); sl_a.append(mA.params['months'] * med); se_a.append(mA.bse['months'] * med)
        proj[f'+{add} months'] = {'windowMonths': round(t_end0 + add, 1), 'linearT_falseSlopeMeanMohmPerMo': round(float(np.mean(sl_l)), 3), 'linearT_seMohmPerMo': round(float(np.mean(se_l)), 3),
                                  'arrheniusT_slopeMeanMohmPerMo': round(float(np.mean(sl_a)), 3), 'arrheniusT_seMohmPerMo': round(float(np.mean(se_a)), 3),
                                  'nObsMean': int(len(f))}
    out['resistanceProjection'] = {'truth': 'zero ageing; ln R = a + Ea*(1/kT - 1/kT25) + c*I + day effect + noise, parameters fitted on the current 294 drives; Arrhenius form extrapolated below the observed pack-T range (ASSUMPTION)',
                                   'sdDayLog': round(sd_day, 4), 'sdResidLog': round(sd_e, 4), 'apparentEaEvNoTime': round(float(ma.params['kinv']), 3), 'tostBoundMohmPerMo': 0.5439, 'seMaxForEquivalence': 0.3278,
                                   'eligibleShareOfCleanDrives': round(elig_rate, 3), 'sims': 40, 'byHorizon': proj}
    return out


def main():
    d = load()
    c = d[d.clean].copy()
    b1 = json.load(open(os.path.join(HERE, 'b1_usage_distribution.json'), encoding="utf-8"))
    tau = b1['packCooldown']['tauH']
    out = {'inputs': b1['inputs']}
    out['A_m28_outOfSample'], fit = part_a(c)
    out['B_yearSimulation'], S = part_b(c, fit, tau)
    out['C_identifiability'] = part_c(d, S, fit)
    json.dump(out, open(os.path.join(HERE, 'b2_scenario_sensitivity.json'), 'w', encoding="utf-8"), indent=1, default=str)
    print(json.dumps(out, default=str))


if __name__ == '__main__':
    main()
