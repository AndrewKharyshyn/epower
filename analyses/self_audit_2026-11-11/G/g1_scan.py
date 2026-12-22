# G: independent raw scan for the reconciliation with the external M619 audit (read-only on raw/).
import os, sys, re, json, hashlib, pickle
import numpy as np, pandas as pd
from multiprocessing import Pool
RAW = 'raw'
OUT = 'analyses/self_audit_2026-11-11/G'
C = dict(I='[BMS] HV Battery Current (A)', V='[BMS] HV Battery voltage (V)', soc='[BMS] HV State of charge (%)',
         T1='[BMS] HV Battery Temperature Sensor 1 (℃)', T2='[BMS] HV Battery Temperature Sensor 2 (℃)',
         T3='[BMS] HV Battery Temperature Sensor 3 (℃)', T4='[BMS] HV Battery Temperature Sensor 4 (℃)',
         tqT='[VCM] Target Motor Torque (N⋅m)', tqA='[VCM] Motor Torque (N⋅m)', mrpm='[VCM] Motor RPM (rpm)',
         spdV='[VCM] Vehicle Speed (km/h)', spd='Швидкість автомобіля (km/h)', rpm='Оберти двигуна (rpm)',
         trip='Пройдений шлях (km)', vmax='[BMS] Max Cell Voltage (V)', vmin='[BMS] Min Cell Voltage (V)',
         ppInHp='[BMS] Input possible power (hp)', ppOutHp='[BMS] Output possible power (hp)',
         ppInKw='[BMS] Input possible power (kW)', ppOutKw='[BMS] Output possible power (kW)')
POL = [(1.6, 1.6), (2.5, 3.5), (3.5, 3.5), (5, 5), (10, 10), (30, 30), (1e9, 1e9)]

def tsec(s):
    p = s.astype(str).str.split(':', expand=True)
    t = p[0].astype(float) * 3600 + p[1].astype(float) * 60 + p[2].astype(float)
    t = t.values.copy(); d = np.diff(t, prepend=t[0]); nb = int(((d < 0) & (d > -43200)).sum())
    t += 86400 * np.cumsum(d < -43200); return t, nb

def ser(df, t, c, lo=None, hi=None):
    if c not in df.columns: return None
    v = pd.to_numeric(df[c], errors='coerce').values; m = np.isfinite(v) & np.isfinite(t)
    if lo is not None: m &= v >= lo
    if hi is not None: m &= v <= hi
    if m.sum() < 2: return None
    tt, vv = t[m], v[m]; o = np.argsort(tt, kind='stable'); tt, vv = tt[o], vv[o]
    k = np.concatenate([np.diff(tt) > 0, [True]]); return tt[k], vv[k]

def encl_gap(ts, x):
    j = np.searchsorted(ts, x, side='right').clip(1, len(ts) - 1); return ts[j] - ts[j - 1]

def hold(s, x, maxage):
    j = np.searchsorted(s[0], x, side='right') - 1; ok = j >= 0; j = j.clip(0)
    v = s[1][j].astype(float); v[~ok | ((x - s[0][j]) > maxage)] = np.nan; return v

def lin(s, x, maxgap):
    v = np.interp(x, s[0], s[1]); g = encl_gap(s[0], x); v[(g > maxgap) | (x < s[0][0]) | (x > s[0][-1])] = np.nan; return v

def one(fn):
    r = {'raw': fn}
    try:
        p = os.path.join(RAW, fn)
        with open(p, 'rb') as f: r['sha256'] = hashlib.sha256(f.read()).hexdigest()
        df = pd.read_csv(p, usecols=lambda c: c == 'time' or c in C.values(), low_memory=False)
        r['rows'] = len(df); t, nb = tsec(df['time']); r['backwards'] = nb; r['t0'] = float(t[0]); r['t1'] = float(t[-1])
        S = {k: ser(df, t, c) for k, c in C.items()}
        I = ser(df, t, C['I'], -900, 900); V = ser(df, t, C['V'], 200, 450)
        r['nI'] = 0 if I is None else len(I[0]); r['nV'] = 0 if V is None else len(V[0])
        for k in ('ppInHp', 'ppOutHp', 'ppInKw', 'ppOutKw'):
            s = S[k]; r['n_' + k] = 0 if s is None else len(s[0])
            if s is not None: r['med_' + k] = float(np.median(s[1])); r['max_' + k] = float(np.max(s[1]))
        soc = ser(df, t, C['soc'], -1, 101)
        if soc is not None:
            sv = soc[1]; z = np.where(sv <= 0.5)[0]; r['soc_zero_n'] = int(len(z))
            if len(z): r['soc_zero_nb'] = [float(sv[max(z[0] - 1, 0)]), float(sv[min(z[0] + 1, len(sv) - 1)])]
            # despike: isolated jump >=10 pp vs both neighbours
            bad = np.zeros(len(sv), bool); bad[1:-1] = (np.abs(sv[1:-1] - sv[:-2]) >= 10) & (np.abs(sv[1:-1] - sv[2:]) >= 10); bad |= sv <= 0.5
            soc = (soc[0][~bad], sv[~bad])
        sp = S['spdV'] if (S['spdV'] is not None and len(S['spdV'][0]) >= 20) else S['spd']
        rp = S['rpm']
        # ---- distance
        if S['trip'] is not None: r['trip_km'] = float(S['trip'][1][-1] - S['trip'][1][0]); r['trip_km_mm'] = float(S['trip'][1].max() - S['trip'][1].min())
        if S['spd'] is not None:
            d = np.diff(S['spd'][0]); r['spd_km'] = float(((S['spd'][1][:-1] + S['spd'][1][1:]) / 2 * d).sum() / 3600)
            r['spd_km_cap10'] = float(((S['spd'][1][:-1] + S['spd'][1][1:]) / 2 * np.clip(d, 0, 10)).sum() / 3600)
        # ---- energy
        if I is not None and V is not None:
            a, b = max(I[0][0], V[0][0]), min(I[0][-1], V[0][-1])
            T = np.unique(np.concatenate([I[0], V[0]])); T = T[(T >= a) & (T <= b)]
            if len(T) >= 2:
                Ii = np.interp(T, I[0], I[1]); Vi = np.interp(T, V[0], V[1]); mid = (T[:-1] + T[1:]) / 2
                gI = encl_gap(I[0], mid); gV = encl_gap(V[0], mid); dt = np.diff(T)
                I0, I1, V0, V1 = Ii[:-1], Ii[1:], Vi[:-1], Vi[1:]; dI = I1 - I0; dV = V1 - V0
                def F(s): return dt * (I0 * V0 * s + (I0 * dV + V0 * dI) * s * s / 2 + dI * dV * s ** 3 / 3)
                def G(s): return dt * (I0 * s + dI * s * s / 2)
                cross = (I0 * I1) < 0; sx = np.where(cross, I0 / np.where(dI == 0, 1, -dI), 1.0)
                e1 = F(sx); e2 = F(np.ones_like(sx)) - e1; q1 = G(sx); q2 = G(np.ones_like(sx)) - q1
                # raw I>0 = charge; energies in kWh
                chg = (np.maximum(e1, 0) + np.maximum(e2, 0)) / 3.6e6; dis = (np.maximum(-e1, 0) + np.maximum(-e2, 0)) / 3.6e6
                qc = (np.maximum(q1, 0) + np.maximum(q2, 0)) / 3600; qd = (np.maximum(-q1, 0) + np.maximum(-q2, 0)) / 3600
                for gi, gv in POL:
                    m = (gI <= gi) & (gV <= gv); k = 'p%g_%g' % (gi, gv)
                    r[k + '_dis'] = float(dis[m].sum()); r[k + '_chg'] = float(chg[m].sum()); r[k + '_h'] = float(dt[m].sum() / 3600)
                    r[k + '_ah'] = float((qc[m] + qd[m]).sum())
            # project-style emulation: I base, V nearest within 1.5 s, dt clipped at 5 s; decomposition by native dt
            ti, iv = I; j = np.searchsorted(V[0], ti).clip(1, len(V[0]) - 1)
            jn = np.where(np.abs(ti - V[0][j - 1]) <= np.abs(V[0][j] - ti), j - 1, j); ok = np.abs(V[0][jn] - ti) <= 1.5
            tk = ti[ok]; P = (-iv[ok] * V[1][jn][ok]) / 1000.0
            if len(tk) >= 2:
                d0 = np.diff(tk); dk = np.clip(d0, 0, 5) / 3600; p0, p1 = P[:-1], P[1:]
                same = (p0 * p1) >= 0; den = np.where((np.abs(p0) + np.abs(p1)) > 0, 2 * (np.abs(p0) + np.abs(p1)), 1)
                g = np.where(same, np.abs(p0 + p1) / 2 * dk, dk * (p0 ** 2 + p1 ** 2) / den)
                for lo, hi, nm in ((0, 2.5, 'le2p5'), (2.5, 3.5, '2p5_3p5'), (3.5, 5, '3p5_5'), (5, 1e12, 'gt5')):
                    m = (d0 > lo) & (d0 <= hi); r['prj_' + nm] = float(g[m].sum()); r['prj_h_' + nm] = float(d0[m].sum() / 3600)
                r['prj_total'] = float(g.sum()); r['prj_span_h'] = float((tk[-1] - tk[0]) / 3600)
                r['prj_gt5_capped_h'] = float(dk[d0 > 5].sum())
                ia = np.abs(iv); da = np.diff(ti)
                r['ah_pairs'] = float((np.abs(-iv[ok][:-1] - iv[ok][1:]) * 0 + (np.abs(iv[ok][:-1]) + np.abs(iv[ok][1:])) / 2 * dk).sum())
            # I-only Ah
            da = np.diff(ti); a0, a1 = iv[:-1], iv[1:]; cr = (a0 * a1) < 0
            qa = np.where(cr, (a0 ** 2 + a1 ** 2) / np.where(cr, 2 * (np.abs(a0) + np.abs(a1)), 1), np.abs(a0 + a1) / 2)
            for cap in (2.5, 5, 10, 1e9): r['ahI_drop%g' % cap] = float((qa * da)[da <= cap].sum() / 3600)
            r['ahI_cap5'] = float((qa * np.clip(da, 0, 5)).sum() / 3600); r['ahI_held'] = float((np.abs(a0) * da).sum() / 3600)
            r['n_absI_ge199'] = int((np.abs(iv) >= 199).sum())
            # stress screens on I pieces (gap<=2.5)
            m = da <= 2.5; tm = (ti[:-1] + ti[1:]) / 2; Im = (a0 + a1) / 2
            chgAh = np.where(cr, np.where(a1 > 0, a1 ** 2, a0 ** 2) / np.where(cr, 2 * (np.abs(a0) + np.abs(a1)), 1), np.maximum(Im, 0)) * da / 3600
            i2h = (a0 ** 2 + a0 * a1 + a1 ** 2) / 3 * da / 3600
            r['chgAh'] = float(chgAh[m].sum())
            if S['T1'] is not None:
                t1v = hold(S['T1'], tm, 45); sm = hold(soc, tm, 30) if soc is not None else np.full(len(tm), np.nan)
                f = m & np.isfinite(t1v)
                r['chgAh_T1ok'] = float(chgAh[f].sum()); r['i2h_T1ok'] = float(i2h[f].sum()); r['i2h_T1ge35'] = float(i2h[f & (t1v >= 35)].sum())
                r['c_lt10'] = float(chgAh[f & (t1v < 10)].sum()); r['c_lt10_25'] = float(chgAh[f & (t1v < 10) & (Im >= 25)].sum())
                r['c_lt10_25_s70'] = float(chgAh[f & (t1v < 10) & (Im >= 25) & (sm >= 70)].sum()); r['c_lt15_25'] = float(chgAh[f & (t1v < 15) & (Im >= 25)].sum())
                r['c_lt15'] = float(chgAh[f & (t1v < 15)].sum())
            # SoC legs (zigzag 1 pp), >=7 pp, dense current
            if soc is not None and len(soc[0]) > 5:
                ts, sv = soc; piv = [0]; d = 0
                ext = 0
                for k in range(1, len(sv)):
                    if d == 0:
                        if abs(sv[k] - sv[0]) >= 1: d = np.sign(sv[k] - sv[0]); ext = k
                    elif (sv[k] - sv[ext]) * d >= 0: ext = k
                    elif (sv[ext] - sv[k]) * d >= 1: piv.append(ext); d = -d; ext = k
                piv.append(ext); legs = []
                cq = np.concatenate([[0], np.cumsum((a0 + a1) / 2 * da) / 3600])
                for x, y in zip(piv[:-1], piv[1:]):
                    ds = sv[y] - sv[x]
                    if abs(ds) < 7: continue
                    ja, jb = np.searchsorted(ti, ts[x]), np.searchsorted(ti, ts[y])
                    if jb - ja < 5 or ja >= len(ti) or jb >= len(ti): continue
                    if da[ja:jb].max() > 5 or abs(ti[ja] - ts[x]) > 5 or abs(ti[jb] - ts[y]) > 5: continue
                    q = np.interp(ts[y], ti, cq) - np.interp(ts[x], ti, cq); legs.append((float(ds), float(q), float(ts[y] - ts[x])))
                r['legs'] = legs
            # cell spread
            if S['vmax'] is not None and S['vmin'] is not None:
                a_, b_ = S['vmax'], S['vmin']; j = np.searchsorted(b_[0], a_[0]).clip(1, len(b_[0]) - 1)
                jn = np.where(np.abs(a_[0] - b_[0][j - 1]) <= np.abs(b_[0][j] - a_[0]), j - 1, j); dtp = np.abs(b_[0][jn] - a_[0]); okp = dtp <= 0.25
                r['cs_pairs'] = int(okp.sum()); r['cs_same_ms'] = int((dtp <= 0.0005).sum())
                tp = a_[0][okp]; spr = (a_[1][okp] - b_[1][jn][okp]) * 1000; Ip = lin(I, tp, 2.5)
                ld = np.abs(Ip) >= 30
                if ld.sum() >= 10: r['cs_loaded_p95'] = float(np.percentile(spr[ld], 95)); r['cs_loaded_n'] = int(ld.sum()); r['cs_loaded_absI'] = float(np.abs(Ip[ld]).mean())
                if sp is not None:
                    vp = lin(sp, tp, 5); rs = (np.abs(Ip) < 3) & (vp < 0.5)
                    if rs.sum() >= 10: r['cs_rest_med'] = float(np.median(spr[rs])); r['cs_rest_n'] = int(rs.sum())
            # resistance from discharge steps
            j = np.searchsorted(V[0], ti).clip(1, len(V[0]) - 1)
            jn = np.where(np.abs(ti - V[0][j - 1]) <= np.abs(V[0][j] - ti), j - 1, j); ok2 = np.abs(V[0][jn] - ti) <= 0.25
            tq, iq, vq = ti[ok2], -iv[ok2], V[1][jn][ok2]
            if len(tq) > 3:
                dti = np.diff(tq); dId = np.diff(iq); dVv = np.diff(vq); st = (dti <= 2.0) & (dId >= 20) & (iq[1:] > 0)
                R = -dVv[st] / dId[st] * 1000; R = R[(R > 20) & (R < 500)]
                r['R_n'] = int(len(R))
                if len(R) >= 3: r['R_med'] = float(np.median(R))
        # ---- temperature occupancy, 2 s midpoint grid, >=3 of 4 fresh (<=45 s)
        pr = [S[k] for k in ('T1', 'T2', 'T3', 'T4') if S[k] is not None]
        if len(pr) >= 3:
            g = np.arange(t[0] + 1, t[-1], 2.0); M = np.vstack([hold(s, g, 45) for s in pr]); nf = np.isfinite(M).sum(0); okg = nf >= 3
            pm = np.nanmean(np.where(okg, M, np.nan), axis=0) if okg.any() else np.array([])
            r['T_sup_s'] = float(okg.sum() * 2)
            if okg.any():
                pmv = pm[okg]; r['T_ge35_s'] = float((pmv >= 35).sum() * 2); r['T_ge40_s'] = float((pmv >= 40).sum() * 2); r['T_ge30_s'] = float((pmv >= 30).sum() * 2); r['T_sum'] = float(pmv.sum() * 2)
                r['T_first'] = float(pmv[0]); r['T_last'] = float(pmv[-1]); r['T_max'] = float(pmv.max())
        # ---- torque decoder
        if S['tqT'] is not None and S['tqA'] is not None:
            a_, b_ = S['tqA'], S['tqT']; j = np.searchsorted(b_[0], a_[0]).clip(1, len(b_[0]) - 1)
            jn = np.where(np.abs(a_[0] - b_[0][j - 1]) <= np.abs(b_[0][j] - a_[0]), j - 1, j); okp = np.abs(b_[0][jn] - a_[0]) <= 0.25
            act = a_[1][okp]; tg = b_[1][jn][okp]; r['tq_pairs'] = int(okp.sum()); r['tq_same'] = int((np.abs(b_[0][jn] - a_[0]) <= 0.0005).sum())
            nz = np.abs(act) > 1e-9
            if nz.sum() >= 5: r['tq_ratio_med'] = float(np.median(tg[nz] / act[nz]))
            r['tq_m256'] = int((np.abs(tg - 256 * act) <= 3).sum()); r['tq_m1'] = int((np.abs(tg - act) <= 3).sum())
            r['tq_act_absmax'] = float(np.abs(act).max()) if len(act) else None; r['tq_tgt_absmax'] = float(np.abs(tg).max()) if len(tg) else None
            r['tq_act_frac'] = float(np.mean(np.abs(act * 256 - np.round(act * 256)) < 1e-6)) if len(act) else None
        r['has_tqA'] = S['tqA'] is not None; r['has_tqT'] = S['tqT'] is not None
        if S['mrpm'] is not None and sp is not None:
            vs = lin(sp, S['mrpm'][0], 5); m = vs > 20; r['mr_n20'] = int(m.sum()); r['mr_neg20'] = int((S['mrpm'][1][m] < 0).sum())
        # ---- engine rpm occupancy (native samples; dt to next <=5 s)
        if rp is not None:
            d = np.diff(rp[0]); v = rp[1][:-1]; w = np.where(d <= 5, d, 0.0)
            for nm, m in (('gt300', v > 300), ('fix', (v > 300) & (v >= 1850) & (v <= 2150)), ('gt400', v > 400), ('b44', (v > 400) & (v >= 4400) & (v <= 4600))):
                r['rpm_s_' + nm] = float(w[m].sum()); r['rpm_n_' + nm] = int(m.sum())
        # ---- 1 Hz grid: highway joint share, start rates, regen events
        if sp is not None and rp is not None and I is not None and V is not None:
            G = np.arange(np.ceil(max(t[0], I[0][0])), np.floor(min(t[-1], I[0][-1])) + 1.0)
            if len(G) > 5:
                vg = lin(sp, G, 5); rg = lin(rp, G, 5); Ig = lin(I, G, 5); Vg = lin(V, G, 5); Pg = -Ig * Vg / 1000.0
                band = (vg >= 80) & (vg <= 120) & np.isfinite(rg) & np.isfinite(Ig)
                r['hw_band'] = int(band.sum()); r['hw_on'] = int((band & (rg > 400)).sum()); r['hw_joint'] = int((band & (rg > 400) & (Ig < 0)).sum())
                if soc is not None:
                    sg = hold(soc, G, 30); off = rg <= 300; on = rg > 300
                    ons = np.zeros(len(G), bool); ons[:-1] = off[:-1] & on[1:]
                    for sb, (slo, shi) in (('s6575', (65, 75)), ('sall', (0, 101))):
                        ms = (sg >= slo) & (sg < shi)
                        for nm, lo, hi in (('lt5', -1, 5), ('5_20', 5, 20), ('20_40', 20, 40), ('40_60', 40, 60), ('ge60', 60, 999)):
                            mm = ms & (vg >= lo) & (vg < hi); r['st_off_%s_%s' % (sb, nm)] = int((mm & off).sum()); r['st_on_%s_%s' % (sb, nm)] = int((mm & ons).sum())
                # regen events: contiguous engine-off deceleration runs, P supported
                dec = np.zeros(len(G), bool); dec[:-1] = (vg[1:] < vg[:-1]) & (rg[:-1] <= 300) & (rg[1:] <= 300) & np.isfinite(Pg[:-1]) & np.isfinite(Pg[1:])
                ev = []; k = 0; n = len(G)
                pc = np.maximum(-(Pg[:-1] + Pg[1:]) / 2, 0) / 3.6  # Wh per 1 s step (charge)
                while k < n - 1:
                    if dec[k]:
                        e = k
                        while e < n - 1 and dec[e]: e += 1
                        v0, v1 = vg[k], vg[e]
                        if v0 >= 20 and (v0 - v1) >= 5 and (e - k) >= 3:
                            ev.append((float((v0 ** 2 - v1 ** 2) / 3.6 ** 2 / 2 / 3600.0), float(pc[k:e].sum()), float(v0)))  # Wh per kg, Wh
                        k = e
                    else: k += 1
                r['rg_ev'] = ev
    except Exception as ex:
        r['err'] = repr(ex)[:300]
    return r

if __name__ == '__main__':
    fs = sorted(f for f in os.listdir(RAW) if f.endswith('.csv') and f.startswith('2026'))
    with Pool(10) as p: res = p.map(one, fs, chunksize=4)
    pickle.dump(res, open(os.path.join(OUT, 'g1_scan.pkl'), 'wb'))
    print(len(res), sum('err' in x for x in res)); [print(x['raw'], x['err']) for x in res if 'err' in x][:10]
