import pickle, json, re, numpy as np, pandas as pd, collections
from scipy.stats import theilslopes
G = 'analyses/self_audit_2026-11-11/G/'
res = pickle.load(open(G + 'g1_scan.pkl', 'rb'))
R = pd.DataFrame([{k: v for k, v in r.items() if k not in ('legs', 'rg_ev', 'soc_zero_nb')} for r in res])
R['key'] = R.raw.str.replace(r'\D', '', regex=True).str[:14]
legs = {re.sub(r'\D', '', r['raw'])[:14]: r.get('legs', []) for r in res}
rgev = {re.sub(r'\D', '', r['raw'])[:14]: r.get('rg_ev', []) for r in res}
dm = pd.read_csv('drive_master.csv', low_memory=False); dm['key'] = dm.file.str.replace(r'\D', '', regex=True).str[:14]
man = json.load(open('raw_manifest.json', encoding='utf-8'))
mf = pd.DataFrame(man['files']); print('manifest records', len(mf), mf.role.value_counts().to_dict(), 'typedExcl', len(man.get('typedExclusions', [])))
O = {}
can = mf[mf.role == 'canonical']
x = R.merge(can[['raw_name', 'sha256', 'rows']], left_on='raw', right_on='raw_name', how='inner', suffixes=('', '_man'))
O['corpus'] = dict(rawFilesScanned=len(R), canonicalMatched=len(x), shaMatch=int((x.sha256 == x.sha256_man).sum()), rowsCanonical=int(x.rows.sum()), rowsManifest=int(x.rows_man.sum()),
                   backwards=int(x.backwards.sum()), nI_ge2=int((x.nI >= 2).sum()))
D = dm.merge(R, on='key', how='left'); print('master join', len(D), D.rows.notna().sum())
D['date'] = pd.to_datetime(D.date); D['clean'] = D.ens_outlier_v2.astype(str).str.lower().isin(['false', '0', '0.0'])
D['hasE'] = D.gross_throughput_kwh.notna()
O['corpus'].update(masterRows=len(D), masterEnergyNonNull=int(D.hasE.sum()), clean=int(D.clean.sum()), cleanAndE=int((D.clean & D.hasE).sum()),
                   noOwnEnergy=int(D['p2.5_3.5_dis'].isna().sum()), noOwnEnergy_wide=int(D['p1e+09_1e+09_dis'].isna().sum()), days=int(D.date.nunique()), hours=float(D.duration_s.sum() / 3600))
E = D[D.hasE]
pol = {}
for c in [c for c in D.columns if c.endswith('_dis') and c.startswith('p')]:
    k = c[:-4]; tot = E[k + '_dis'].sum() + E[k + '_chg'].sum()
    pol[k] = dict(dis=round(E[k + '_dis'].sum(), 2), chg=round(E[k + '_chg'].sum(), 2), tot=round(tot, 2), h=round(E[k + '_h'].sum(), 2), ah=round(E[k + '_ah'].sum(), 2),
                  pct_vs_pub=round(100 * (tot / E.gross_throughput_kwh.sum() - 1), 3))
O['energyPolicies'] = pol
O['published'] = dict(dis=round(E.gross_discharge_kwh.sum(), 2), chg=round(E.gross_charge_kwh.sum(), 2), tot=round(E.gross_throughput_kwh.sum(), 2), n=len(E), km=round(E.distance_km.sum(), 1), durH=round(E.duration_s.sum() / 3600, 2))
O['projectEmulation'] = {k: round(E[k].sum(), 2) for k in ['prj_total', 'prj_le2p5', 'prj_2p5_3p5', 'prj_3p5_5', 'prj_gt5', 'prj_h_le2p5', 'prj_h_2p5_3p5', 'prj_h_3p5_5', 'prj_h_gt5', 'prj_gt5_capped_h', 'prj_span_h']}
dd = (E['p2.5_3.5_dis'] + E['p2.5_3.5_chg'] - E.gross_throughput_kwh) * 1000
O['perDriveDiffWh_primary'] = dict(medAbs=round(dd.abs().median(), 2), p95=round(dd.abs().quantile(.95), 1), p99=round(dd.abs().quantile(.99), 1))
w = E.loc[dd.abs().idxmax()]; O['worstDrive'] = dict(file=w.file, own=round(w['p2.5_3.5_dis'] + w['p2.5_3.5_chg'], 2), pub=round(w.gross_throughput_kwh, 2), support=round(w['p2.5_3.5_h'] * 3600 / w.duration_s, 3))
O['ah'] = {k: round(E[k].sum(), 2) for k in ['ahI_drop2.5', 'ahI_drop5', 'ahI_drop10', 'ahI_drop1e+09', 'ahI_cap5', 'ahI_held', 'ah_pairs']}
O['ah']['n_absI_ge199'] = int(D.n_absI_ge199.sum()); O['ah']['drives_ge199'] = int((D.n_absI_ge199 > 0).sum())
O['rate_kwh100_primary'] = round(100 * (E['p2.5_3.5_dis'] + E['p2.5_3.5_chg']).sum() / E.distance_km.sum(), 2)
rng = np.random.default_rng(42)
# capacity legs
L = [(k,) + tuple(l) for k in D[D.clean].key for l in legs.get(k, [])]
Lg = pd.DataFrame(L, columns=['key', 'ds', 'q', 'dur']).merge(D[['key', 'date']], on='key')
nall = len(Lg); Lg = Lg[np.sign(Lg.ds) == np.sign(Lg.q)]
def capest(z): return 100 * z.q.abs().sum() / z.ds.abs().sum()
days = Lg.date.unique(); gp = {d: g for d, g in Lg.groupby('date')}
bs = [capest(pd.concat([gp[d] for d in rng.choice(days, len(days))])) for _ in range(1000)]
O['capacity'] = dict(legsAll=nall, legs=len(Lg), drives=int(Lg.key.nunique()), days=len(days), ratioOfSums=round(capest(Lg), 3), ci=[round(np.percentile(bs, 2.5), 3), round(np.percentile(bs, 97.5), 3)],
                     medianLeg=round((100 * Lg.q.abs() / Lg.ds.abs()).median(), 3), charge=round(capest(Lg[Lg.ds > 0]), 3), discharge=round(capest(Lg[Lg.ds < 0]), 3),
                     olsOrigin=round(100 * (Lg.q.abs() * Lg.ds.abs()).sum() / (Lg.ds ** 2).sum(), 3), olsSlopeIntercept=[round(v, 4) for v in np.polyfit(Lg.ds.abs(), Lg.q.abs(), 1)],
                     medDurS=round(Lg.dur.median(), 1))
O['hotTail'] = dict(supH=round(D.T_sup_s.sum() / 3600, 1), ge35=round(D.T_ge35_s.sum() / D.T_sup_s.sum(), 4), ge40=round(D.T_ge40_s.sum() / D.T_sup_s.sum(), 4), ge30=round(D.T_ge30_s.sum() / D.T_sup_s.sum(), 4), meanC=round(D.T_sum.sum() / D.T_sup_s.sum(), 2))
Cn = D[D.clean]
O['i2h'] = dict(shareT1ge35=round(Cn.i2h_T1ge35.sum() / Cn.i2h_T1ok.sum(), 4))
O['coldCharge'] = dict(cleanChargeAh=round(Cn.chgAh.sum(), 2), cleanChargeAh_T1ok=round(Cn.chgAh_T1ok.sum(), 2), lt10=round(Cn.c_lt10.sum(), 2), lt10_ge25=round(Cn.c_lt10_25.sum(), 2), daysLt10_25=int(Cn[Cn.c_lt10_25 > 0].date.nunique()),
                       lt10_ge25_soc70=round(Cn.c_lt10_25_s70.sum(), 3), lt15_ge25=round(Cn.c_lt15_25.sum(), 2), lt15=round(Cn.c_lt15.sum(), 2), daysLt10=int(Cn[Cn.c_lt10 > 0].date.nunique()))
T = D[D.tq_pairs > 0]
O['torque'] = dict(filesWithActual=int(D.has_tqA.fillna(False).astype(bool).sum()), filesWithTarget=int(D.has_tqT.fillna(False).astype(bool).sum()), pairs=int(T.tq_pairs.sum()), sameRow=int(T.tq_same.sum()), medOfDriveRatio=round(T.tq_ratio_med.median(), 1),
                   ratioIQR=[round(T.tq_ratio_med.quantile(.25), 1), round(T.tq_ratio_med.quantile(.75), 1)], match256=round(T.tq_m256.sum() / T.tq_pairs.sum(), 4), match1=round(T.tq_m1.sum() / T.tq_pairs.sum(), 4),
                   actAbsMaxMed=round(T.tq_act_absmax.median(), 3), actAbsMaxMax=round(T.tq_act_absmax.max(), 3), tgtAbsMaxMed=round(T.tq_tgt_absmax.median(), 1), actIsMultipleOf1over256=round(T.tq_act_frac.mean(), 3))
O['motorRpmNeg'] = dict(n=int(D.mr_n20.sum()), neg=round(D.mr_neg20.sum() / D.mr_n20.sum(), 4), drivesWithAnyNeg=int((D.mr_neg20 > 0).sum()), drivesMostlyNeg=int((D.mr_neg20 / D.mr_n20 > 0.5).sum()))
pp = {}
for k in ['ppInHp', 'ppOutHp', 'ppInKw', 'ppOutKw']: pp[k] = dict(files=int((D['n_' + k] > 0).sum()), medOfMed=round(D['med_' + k].median(), 2), maxMax=round(D['max_' + k].max(), 2))
bh = (D.n_ppInHp > 0) & (D.n_ppOutHp > 0); bk = (D.n_ppInKw > 0) & (D.n_ppOutKw > 0)
pp['bothHp'] = int(bh.sum()); pp['bothKw'] = int(bk.sum()); pp['anyBoth'] = int((bh | bk).sum()); pp['hpAndKwSameFile'] = int(((D.n_ppInHp > 0) & (D.n_ppInKw > 0)).sum())
pp['hpDates'] = [str(D[D.n_ppInHp > 0].date.min())[:10], str(D[D.n_ppInHp > 0].date.max())[:10]]; pp['kwDates'] = [str(D[D.n_ppInKw > 0].date.min())[:10], str(D[D.n_ppInKw > 0].date.max())[:10]]
O['possiblePower'] = pp
O['rpmOcc'] = dict(fix_time=round(D.rpm_s_fix.sum() / D.rpm_s_gt300.sum(), 4), fix_samples=round(D.rpm_n_fix.sum() / D.rpm_n_gt300.sum(), 4), b44_time=round(D.rpm_s_b44.sum() / D.rpm_s_gt400.sum(), 5), b44_samples=round(D.rpm_n_b44.sum() / D.rpm_n_gt400.sum(), 5))
def hw(z): return dict(n=len(z), days=int(z.date.nunique()), joint=round(100 * z.hw_joint.sum() / z.hw_band.sum(), 2), cond=round(100 * z.hw_joint.sum() / z.hw_on.sum(), 2), perDriveJoint=round(100 * (z.hw_joint / z.hw_band).mean(), 2))
H = D[D.hw_band >= 30]
O['highway80_120'] = dict(floor30=hw(H), floor30_on30=hw(H[H.hw_on >= 30]), floor1=hw(D[D.hw_band >= 1]), clean30=hw(H[H.clean]))
st = {}
for sb in ('s6575', 'sall'):
    for nm in ('lt5', '5_20', '20_40', '40_60', 'ge60'):
        off = D['st_off_%s_%s' % (sb, nm)].sum(); on = D['st_on_%s_%s' % (sb, nm)].sum(); st[sb + '_' + nm] = dict(offH=round(off / 3600, 2), onsets=int(on), perH=round(on / (off / 3600), 1) if off else None)
O['startRates'] = st
ev = pd.DataFrame([(k,) + tuple(e) for k in D.key for e in rgev.get(k, [])], columns=['key', 'kekg', 'chg', 'v0']).merge(D[['key', 'date']], on='key')
def rr(z, m): return 100 * z.chg.sum() / (z.kekg.sum() * m)
gp = {d: g for d, g in ev.groupby('date')}; days = list(gp); bs = [rr(pd.concat([gp[days[i]] for i in rng.integers(0, len(days), len(days))]), 1950) for _ in range(1000)]
O['regen'] = dict(events=len(ev), drives=int(ev.key.nunique()), r1950=round(rr(ev, 1950), 2), ci=[round(np.percentile(bs, 2.5), 2), round(np.percentile(bs, 97.5), 2)], r1800=round(rr(ev, 1800), 2), r2100=round(rr(ev, 2100), 2),
                  shareOver100=round(float((ev.chg > ev.kekg * 1950).mean()), 4), v0ge40=round(rr(ev[ev.v0 >= 40], 1950), 2), meanOfEventRatios=round(float((100 * ev.chg / (ev.kekg * 1950)).mean()), 2))
O['distance'] = dict(tripEndpoints=round(D.trip_km.sum(), 2), tripMaxMin=round(D.trip_km_mm.sum(), 2), speedInt=round(D.spd_km.sum(), 2), speedIntCap10=round(D.spd_km_cap10.sum(), 2), master=round(D.distance_km.sum(), 2), tripEndpoints_E=round(E.trip_km.sum(), 1))
D['mo'] = (D.date - D.date.min()).dt.days / 30.4375; D['wk'] = D.date.dt.strftime('%G-%V')
def trend(col, extra=None):
    z = D[D[col].notna()].copy()
    if extra is not None: z = z[extra(z)]
    def fit(q): return np.polyfit(q.mo, q[col], 1)[0]
    def daybal(q):
        g = q.groupby('date').agg(mo=('mo', 'first'), y=(col, 'median')); return theilslopes(g.y.values, g.mo.values)[0]
    gp = {w: g for w, g in z.groupby('wk')}; ws = list(gp); b1 = []; b2 = []
    for _ in range(500):
        s = pd.concat([gp[ws[i]] for i in rng.integers(0, len(ws), len(ws))]); b1.append(fit(s)); b2.append(daybal(s))
    return dict(n=len(z), days=int(z.date.nunique()), olsNoCov=round(fit(z), 3), olsCiWeek=[round(np.percentile(b1, 2.5), 2), round(np.percentile(b1, 97.5), 2)], dayTheilSen=round(daybal(z), 3),
                tsCiWeek=[round(np.percentile(b2, 2.5), 2), round(np.percentile(b2, 97.5), 2)], level=round(z[col].median(), 1))
O['cellSpreadLoaded'] = trend('cs_loaded_p95'); O['cellSpreadRest'] = trend('cs_rest_med'); O['resistanceSteps'] = trend('R_med', extra=lambda z: z.R_n >= 3)
O['cellPairs'] = dict(pairs250ms=int(D.cs_pairs.sum()), sameMs=int(D.cs_same_ms.sum()))
O['socZero'] = [(r['raw'], r['soc_zero_n'], r.get('soc_zero_nb')) for r in res if r.get('soc_zero_n', 0) > 0]
E = E.copy(); E['own'] = E['p2.5_3.5_dis'] + E['p2.5_3.5_chg']
Ep = E[E.distance_km > 0]
rt = {}
for src in ('own', 'gross_throughput_kwh'):
    g = Ep.groupby('drive_type').agg(k=(src, 'sum'), km=('distance_km', 'sum'))
    rt[src] = {t: round(100 * g.k[t] / g.km[t], 2) for t in g.index}
    hw_ = 100 * (g.k.get('highway', 0) + g.k.get('mixed_highway', 0)) / (g.km.get('highway', 0) + g.km.get('mixed_highway', 0)); rt[src]['highway_class'] = round(hw_, 2)
    sc = {}
    for nm, (c, m, h) in dict(highwayHeavy=(.2, .3, .5), logged=(.32, .08, .60), selected=(.4, .1, .5), cityHeavy=(.7, .2, .1)).items():
        kwh = 200 * (c * rt[src]['urban'] + m * rt[src]['mixed'] + h * hw_); sc[nm] = dict(kwh=round(kwh), gtcLegacy=round(kwh / 2.1), gtcRatedApprox=round(kwh / 2.1 * 1029.6 / 889.0), gtc21132=round(kwh / 2.1 * 21132 / 20000))
    rt[src + '_scen20k'] = sc
kmt = Ep.groupby('drive_type').distance_km.sum(); rt['kmShare'] = {t: round(v / kmt.sum(), 3) for t, v in kmt.items()}
rt['overall_own'] = round(100 * Ep.own.sum() / Ep.distance_km.sum(), 2); rt['overall_pub'] = round(100 * Ep.gross_throughput_kwh.sum() / Ep.distance_km.sum(), 2)
O['rates'] = rt
json.dump(O, open(G + 'g2_agg.json', 'w', encoding="utf-8"), indent=1, default=str); print(json.dumps(O, default=str))
keep = [c for c in D.columns if c in R.columns or c in ('file', 'date', 'drive_type', 'distance_km', 'duration_s', 'clean', 'hasE', 'gross_throughput_kwh', 'mo', 'wk', 'time_start', 'time_end')]
D[keep].to_pickle(G + 'g2_D.pkl')
