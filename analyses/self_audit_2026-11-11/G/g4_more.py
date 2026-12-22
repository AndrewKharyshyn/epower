import pickle, json, re, numpy as np, pandas as pd
from scipy.optimize import least_squares, minimize
G = 'analyses/self_audit_2026-11-11/G/'
D = pd.read_pickle(G + 'g2_D.pkl'); r3 = pickle.load(open(G + 'g3_scan2.pkl', 'rb'))
R3 = pd.DataFrame([{k: v for k, v in r.items() if k != 'ev'} for r in r3]); R3['key'] = R3.raw.str.replace(r'\D', '', regex=True).str[:14]
D['key'] = D.file.str.replace(r'\D', '', regex=True).str[:14]
D = D.merge(R3.drop(columns=['raw']), on='key', how='left')
sm = pd.read_csv('seasonal_drive_master.csv', low_memory=False)
D = D.merge(sm[['file', 'local_iso', 'thermal_regime', 'thermal_regime_raw', 'ambient_start_c', 'ambient_end_c', 'ambient_time_mean_c', 'pack_temp_time_mean_c', 'pack_temp_max_c', 'pack_temp_start_c']], on='file', how='left')
dm = pd.read_csv('drive_master.csv', low_memory=False, usecols=['file', 'rf_efc', 'rf_efc_f05', 'rf_damage_k2', 'cell_spread_loaded_p95_mv', 'vreg_R_pack_mohm', 'n_vreg_samples'])
D = D.merge(dm, on='file', how='left')
O = {}; rng = np.random.default_rng(42)
# corpus (fix: sha by digits key; manifest raw_name uses underscore)
man = json.load(open('raw_manifest.json', encoding='utf-8')); mf = pd.DataFrame(man['files']); mf['key'] = mf.raw_name.str.replace(r'\D', '', regex=True).str[:14]
r1 = pickle.load(open(G + 'g1_scan.pkl', 'rb')); R1 = pd.DataFrame([{k: r.get(k) for k in ('raw', 'sha256', 'rows', 'nI', 'nV', 'backwards', 't0', 't1')} for r in r1]); R1['key'] = R1.raw.str.replace(r'\D', '', regex=True).str[:14]
x = R1.merge(mf[mf.role == 'canonical'][['key', 'sha256', 'rows', 'raw_name']], on='key', suffixes=('', '_man'))
O['corpus'] = dict(canonical=len(x), shaMatch=int((x.sha256 == x.sha256_man).sum()), rowsDataframe=int(x.rows.sum()), rowsManifest=int(x.rows_man.sum()), filesIge2=int((x.nI >= 2).sum()), filesVge2=int((x.nV >= 2).sum()),
                   backwards=int(x.backwards.sum()), rawCsvOnDisk=676, manifestRecords=len(mf), roles=mf.role.value_counts().to_dict(),
                   nonCanonScanned=sorted(set(R1.raw) - set(x.raw)), ownPrimaryNull=int(D['p2.5_3.5_dis'].isna().sum()), ownPrimaryZeroH=int((D['p2.5_3.5_h'].fillna(0) == 0).sum()), masterEnergyNull=int((~D.hasE).sum()))
D['t0dt'] = pd.to_datetime(D.local_iso.str.slice(0, 19)); D = D.sort_values('t0dt').reset_index(drop=True); D['t1dt'] = D.t0dt + pd.to_timedelta(D.duration_s, unit='s')
D['gap_h'] = (D.t0dt - D.t1dt.shift(1)).dt.total_seconds() / 3600
O['overlaps'] = int((D.gap_h < 0).sum())
g = D.gap_h.dropna()
O['gaps'] = dict(n=len(g), lt1h=int((g < 1).sum()), shareHoursLt1h=round(g[g < 1].sum() / g.sum(), 4), shareHoursGe24=round(g[g >= 24].sum() / g.sum(), 4), maxH=round(g.max(), 1), n_ge24=int((g >= 24).sum()),
                 loggedShareElapsed=round(D.duration_s.sum() / 3600 / ((D.t1dt.max() - D.t0dt.min()).total_seconds() / 3600), 4))
O['trips'] = dict(medKm=round(D.distance_km.median(), 2), medMin=round(D.duration_s.median() / 60, 2), lt3=int((D.distance_km < 3).sum()), lt5=int((D.distance_km < 5).sum()), drivesPer20k=round(665 * 20000 / D.distance_km.sum()), hPer20k=round(D.duration_s.sum() / 3600 * 20000 / D.distance_km.sum()),
                  medDrivesPerDay=float(D.groupby('date').size().median()), km_ge80_share=round(D.km_ge80.sum() / D.km_all.sum(), 4))
# rate bootstrap
E = D[D.hasE & (D.distance_km > 0)].copy(); E['own'] = E['p2.5_3.5_dis'] + E['p2.5_3.5_chg']
def boot(z, by, f, B=2000):
    gp = {k: v for k, v in z.groupby(by)}; ks = list(gp); out = []
    for _ in range(B):
        s = pd.concat([gp[ks[i]] for i in rng.integers(0, len(ks), len(ks))]); out.append(f(s))
    return [round(float(np.percentile(out, 2.5)), 2), round(float(np.percentile(out, 97.5)), 2)]
fr = lambda s: 100 * s.own.sum() / s.distance_km.sum()
O['rate'] = dict(point=round(fr(E), 2), week=boot(E, 'wk', fr), day=boot(E, 'date', fr))
# cohorts
co = {}
for c, z in E.groupby('thermal_regime'):
    co[c] = dict(n=len(z), km=round(z.distance_km.sum(), 1), own=round(fr(z), 2), pub=round(100 * z.gross_throughput_kwh.sum() / z.distance_km.sum(), 2), largestShare=round(z.distance_km.max() / z.distance_km.sum(), 3),
                 effDays=round(1 / ((z.groupby('date').distance_km.sum() / z.distance_km.sum()) ** 2).sum(), 2))
    u = z[(z.drive_type == 'urban') & (z.distance_km < 3)]; co[c]['urbanLt3'] = dict(n=len(u), own=round(fr(u), 2) if len(u) else None, pub=round(100 * u.gross_throughput_kwh.sum() / u.distance_km.sum(), 2) if len(u) else None)
    uu = z[(z.drive_type == 'urban')]; co[c]['urban3_10'] = [int(((uu.distance_km >= 3) & (uu.distance_km < 10)).sum()), int(uu[(uu.distance_km >= 3) & (uu.distance_km < 10)].date.nunique())]; co[c]['urbanGe10'] = [int((uu.distance_km >= 10).sum()), int(uu[uu.distance_km >= 10].date.nunique())]
O['cohorts'] = co
Dc = D[D.thermal_regime == 'cold']
O['coldAllDrives'] = dict(n=len(Dc), days=int(Dc.date.nunique()), largestShare=round(Dc.distance_km.max() / Dc.distance_km.sum(), 3), effDays=round(1 / ((Dc.groupby('date').distance_km.sum() / Dc.distance_km.sum()) ** 2).sum(), 2),
                          T1startAfterLt1h=[int((Dc.gap_h < 1).sum()), round(Dc[Dc.gap_h < 1].pack_temp_start_c.median(), 1)], T1startAfterGe12h=[int((Dc.gap_h >= 12).sum()), round(Dc[Dc.gap_h >= 12].pack_temp_start_c.median(), 1)])
# gap table
D['prevEnd'] = D.T_last.shift(1); D['prevMax'] = D.pack_temp_max_c.shift(1); D['prevAmbEnd'] = D.ambient_end_c.shift(1); D['prevType'] = D.drive_type.shift(1)
gt = {}
for nm, lo, hi in (('<15m', 0, .25), ('15m-1h', .25, 1), ('1-4h', 1, 4), ('4-12h', 4, 12), ('12-24h', 12, 24), ('>=24h', 24, 1e9)):
    z = D[(D.gap_h >= lo) & (D.gap_h < hi)]; gt[nm] = dict(n=len(z), medDrop=round((z.prevEnd - z.T_first).median(), 2), nextAboveAmb=round((z.pack_temp_start_c - z.ambient_start_c).median(), 2))
O['gapTable'] = gt
u = D[(D.drive_type == 'urban') & (D.gap_h < 1)]
O['urbanAfter'] = {k: [len(z), round((z.pack_temp_start_c - z.ambient_start_c).median(), 2)] for k, z in (('afterHighwayClass', u[u.prevType.isin(['highway', 'mixed_highway'])]), ('afterUrban', u[u.prevType == 'urban']))}
# cool-down fits
P = D[(D.gap_h >= 0.02) & (D.gap_h <= 36)].copy(); P['amb'] = (P.prevAmbEnd + P.ambient_start_c) / 2
def fitset(P, endcol, startcol, loss, minexc=None, resid=None):
    p = P.dropna(subset=[endcol, startcol, 'amb']).copy(); p['e0'] = p[endcol] - p.amb; p['e1'] = p[startcol] - p.amb
    if minexc is not None: p = p[p.e0 > minexc]
    if resid is not None: p = p[p.e1 > resid]
    if loss == 'loglin':
        from scipy.stats import theilslopes
        y = np.log(p.e1 / p.e0); q = p[np.isfinite(y)]; y = y[np.isfinite(y)]
        sl = np.median(y / q.gap_h)  # through-origin Sen slope
        return dict(n=len(q), tau=round(-1 / sl, 2))
    f = (lambda th: np.abs(p.e0.values * np.exp(-p.gap_h.values / th[0]) - p.e1.values).sum()) if loss == 'l1' else (lambda th: ((p.e0.values * np.exp(-p.gap_h.values / th[0]) - p.e1.values) ** 2).sum())
    best = min((minimize(f, [x0], method='Nelder-Mead') for x0 in (3, 8, 15)), key=lambda m: m.fun)
    pred = p.amb + p.e0 * np.exp(-p.gap_h / best.x[0]); mae = float(np.abs(pred - p[startcol]).mean()); pers = float(np.abs(p[endcol] - p[startcol]).mean())
    return dict(n=len(p), tau=round(float(best.x[0]), 2), maeC=round(mae, 2), persistenceMaeC=round(pers, 2))
O['cooldown'] = dict(
    ext_like_L1_end_all=fitset(P, 'prevEnd', 'T_first', 'l1'), L2_end_all=fitset(P, 'prevEnd', 'T_first', 'l2'),
    L1_end_masterStart=fitset(P, 'prevEnd', 'pack_temp_start_c', 'l1'),
    L1_prevMax_all=fitset(P, 'prevMax', 'pack_temp_start_c', 'l1'), B_like_prevMax_gap025_exc4=fitset(P[P.gap_h > 0.25], 'prevMax', 'pack_temp_start_c', 'l1', minexc=4),
    L1_end_exc3=fitset(P, 'prevEnd', 'T_first', 'l1', minexc=3), L1_end_gap1plus=fitset(P[P.gap_h >= 1], 'prevEnd', 'T_first', 'l1'), L1_end_gap4plus=fitset(P[P.gap_h >= 4], 'prevEnd', 'T_first', 'l1'),
    project_like_loglin_exc3_resid05=fitset(P, 'prevEnd', 'T_first', 'loglin', minexc=3, resid=0.5), loglin_exc3_resid05_prevMax=fitset(P, 'prevMax', 'pack_temp_start_c', 'loglin', minexc=3, resid=0.5),
    L1_end_exc3_resid05=fitset(P, 'prevEnd', 'T_first', 'l1', minexc=3, resid=0.5))
# trends with covariates
D['Tm'] = D.T_sum / D.T_sup_s
def tfit(col, covs, flt=None, B=800):
    z = D.dropna(subset=[col, 'mo'] + covs); z = z if flt is None else z[flt(z)]
    def f(q):
        X = np.column_stack([np.ones(len(q)), q.mo] + [q[c] for c in covs]); return np.linalg.lstsq(X, q[col].values, rcond=None)[0][1]
    gp = {k: v for k, v in z.groupby('wk')}; ks = list(gp); b = [f(pd.concat([gp[ks[i]] for i in rng.integers(0, len(ks), len(ks))])) for _ in range(B)]
    return dict(n=len(z), days=int(z.date.nunique()), slope=round(float(f(z)), 3), ciWeek=[round(float(np.percentile(b, 2.5)), 2), round(float(np.percentile(b, 97.5)), 2)])
D['Tm2'] = D.Tm ** 2; D['invT'] = 1 / (D.Tm + 273.15)
O['trend'] = dict(
    cs_raw_T=tfit('cs_loaded_p95', ['Tm']), cs_raw_T_I=tfit('cs_loaded_p95', ['Tm', 'cs_loaded_absI']), cs_master_T=tfit('cell_spread_loaded_p95_mv', ['Tm']),
    cs_rest_T=tfit('cs_rest_med', ['Tm']),
    R_raw_T=tfit('R_med', ['Tm'], lambda z: z.R_n >= 3), R_raw_T_T2=tfit('R_med', ['Tm', 'Tm2'], lambda z: z.R_n >= 3), R_raw_arrh=tfit('R_med', ['invT'], lambda z: z.R_n >= 3),
    R_raw_T_20_37=tfit('R_med', ['Tm'], lambda z: (z.R_n >= 3) & (z.Tm >= 20) & (z.Tm <= 37)), R_raw_T_n10=tfit('R_med', ['Tm'], lambda z: z.R_n >= 10),
    R_master_T=tfit('vreg_R_pack_mohm', ['Tm']), R_master_T_T2=tfit('vreg_R_pack_mohm', ['Tm', 'Tm2']))
O['R_level'] = round(D[D.R_n >= 3].R_med.median(), 1)
# rainflow
cl = D[D.clean]
O['rainflow'] = {k: round(cl[k].sum(), 3) for k in ['rf1_raw', 'rf1_clean', 'rf05_raw', 'rf05_clean', 'rf0_raw', 'tv_raw', 'k1.5_raw', 'k2_raw', 'k2_clean', 'k3_raw', 'k1.5_clean', 'k3_clean']}
O['rainflow'].update(master_rf=round(cl.rf_efc.sum(), 3), master_f05=round(cl.rf_efc_f05.sum(), 3), master_k2=round(cl.rf_damage_k2.sum(), 3), all_rf1_raw=round(D.rf1_raw.sum(), 3), all_master=round(D.rf_efc.sum(), 3),
                     perDriveAgree=int((np.abs(D.rf1_raw - D.rf_efc) < 5e-5).sum()), perDriveN=int(D.rf_efc.notna().sum()))
# torque tight pairs
O['torqueTight'] = {('tol%s' % t): [int(D['tq_n_' + t].sum()), round(D['tq_m256_' + t].sum() / D['tq_n_' + t].sum(), 4)] for t in ('0.02', '0.05', '0.1')}
O['torqueTight']['absTarget>=20'] = [int(D.tq_n_big.sum()), round(D.tq_m256_big.sum() / D.tq_n_big.sum(), 4)]; O['torqueTight']['medPairDt'] = round(D.tq_dt_med.median(), 3)
# highway native
for fl in (30, 60, 120):
    H = D[D.hn_band >= fl]; O['hwNative_floor%d' % fl] = dict(n=len(H), joint=round(100 * H.hn_joint.sum() / H.hn_band.sum(), 2), cond=round(100 * H.hn_joint.sum() / H.hn_on.sum(), 2))
# regen variants
ev = pd.DataFrame([(re.sub(r'\D', '', r['raw'])[:14],) + tuple(e) for r in r3 for e in r.get('ev', [])], columns=['key', 'kekg', 'chg', 'v0', 'v1', 'dur']).merge(D[['key', 'date']], on='key')
ev['dec'] = (ev.v0 - ev.v1) / 3.6 / ev.dur
def rr(z, m=1950): return round(100 * z.chg.sum() / (z.kekg.sum() * m), 2)
V = {}
for nm, m in (('all_dv3', ev.dur > 0), ('dv10_v0ge30', (ev.v0 - ev.v1 >= 10) & (ev.v0 >= 30)), ('dv10_dec0.5-2.5', (ev.v0 - ev.v1 >= 10) & (ev.dec >= 0.5) & (ev.dec <= 2.5)), ('dv15_v0ge40_dec0.7-2', (ev.v0 - ev.v1 >= 15) & (ev.v0 >= 40) & (ev.dec >= 0.7) & (ev.dec <= 2)),
              ('dv20_dec>=1', (ev.v0 - ev.v1 >= 20) & (ev.dec >= 1)), ('dv10_dur>=5_dec>=0.8', (ev.v0 - ev.v1 >= 10) & (ev.dur >= 5) & (ev.dec >= 0.8))):
    z = ev[m]; V[nm] = dict(n=len(z), drives=int(z.key.nunique()), r1950=rr(z), r1800=rr(z, 1800), r2100=rr(z, 2100), over100=round(float((z.chg > z.kekg * 1950).mean()), 3))
O['regenVariants'] = V
json.dump(O, open(G + 'g4_more.json', 'w', encoding="utf-8"), indent=1, default=str); print(json.dumps(O, default=str).replace('}, "', '},\n"'))
