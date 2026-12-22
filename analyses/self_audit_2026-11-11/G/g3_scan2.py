# G second pass: rainflow, >=80 km/h distance share, regen event variants, tight torque pairs, native-support highway share.
import os, re, pickle, numpy as np, pandas as pd, rainflow
from multiprocessing import Pool
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from g1_scan import C, tsec, ser, lin, hold, RAW, OUT

def one(fn):
    r = {'raw': fn}
    try:
        df = pd.read_csv(os.path.join(RAW, fn), usecols=lambda c: c == 'time' or c in C.values(), low_memory=False)
        t, _ = tsec(df['time'])
        I = ser(df, t, C['I'], -900, 900); V = ser(df, t, C['V'], 200, 450); soc = ser(df, t, C['soc'], -1, 101)
        spV = ser(df, t, C['spdV']); spO = ser(df, t, C['spd']); rp = ser(df, t, C['rpm'])
        sp = spV if (spV is not None and len(spV[0]) >= 20) else spO
        if soc is not None and len(soc[1]) >= 10:
            for tag, sv in (('raw', soc[1]), ('clean', soc[1][soc[1] > 0.5])):
                cyc = list(rainflow.extract_cycles(sv))
                rg = np.array([c[0] for c in cyc]); cn = np.array([c[2] for c in cyc])
                r['rf1_' + tag] = float((rg / 100 * cn)[rg >= 1].sum()); r['rf05_' + tag] = float((rg / 100 * cn)[rg >= 0.5].sum()); r['rf0_' + tag] = float((rg / 100 * cn).sum())
                for k in (1.5, 2, 3): r['k%g_%s' % (k, tag)] = float((((rg / 100) ** k) * cn)[rg >= 1].sum())
                r['tv_' + tag] = float(np.abs(np.diff(sv)).sum() / 200)
        if spO is not None:
            d = np.diff(spO[0]); vm = (spO[1][:-1] + spO[1][1:]) / 2; km = vm * d / 3600
            r['km_all'] = float(km.sum()); r['km_ge80'] = float(km[vm >= 80].sum())
        a_, b_ = ser(df, t, C['tqA']), ser(df, t, C['tqT'])
        if a_ is not None and b_ is not None:
            j = np.searchsorted(b_[0], a_[0]).clip(1, len(b_[0]) - 1)
            jn = np.where(np.abs(a_[0] - b_[0][j - 1]) <= np.abs(b_[0][j] - a_[0]), j - 1, j); dtp = np.abs(b_[0][jn] - a_[0])
            for tol in (0.02, 0.05, 0.1):
                m = dtp <= tol; r['tq_n_%g' % tol] = int(m.sum()); r['tq_m256_%g' % tol] = int((np.abs(b_[1][jn][m] - 256 * a_[1][m]) <= 3).sum())
            m = (dtp <= 0.25) & (np.abs(b_[1][jn]) >= 20); r['tq_n_big'] = int(m.sum()); r['tq_m256_big'] = int((np.abs(b_[1][jn][m] - 256 * a_[1][m]) <= 3).sum())
            r['tq_dt_med'] = float(np.median(dtp))
        if sp is not None and rp is not None and I is not None and V is not None:
            # native-support highway: weight each rpm sample by dt to next (<=2.5 s); speed and I interpolated
            tr = rp[0][:-1]; w = np.diff(rp[0]); ok = w <= 2.5; vs = lin(sp, tr, 2.5); Ii = lin(I, tr, 2.5)
            band = ok & (vs >= 80) & (vs <= 120) & np.isfinite(Ii); on = band & (rp[1][:-1] > 400)
            r['hn_band'] = float(w[band].sum()); r['hn_on'] = float(w[on].sum()); r['hn_joint'] = float(w[on & (Ii < 0)].sum())
            G = np.arange(np.ceil(max(t[0], I[0][0])), np.floor(min(t[-1], I[0][-1])) + 1.0)
            if len(G) > 5:
                vg = lin(sp, G, 3); rg_ = lin(rp, G, 3); Pg = -lin(I, G, 2.5) * lin(V, G, 3.5) / 1000.0
                dec = np.zeros(len(G), bool); dec[:-1] = (vg[1:] < vg[:-1]) & (rg_[:-1] <= 300) & (rg_[1:] <= 300) & np.isfinite(Pg[:-1]) & np.isfinite(Pg[1:])
                pc = np.maximum(-(Pg[:-1] + Pg[1:]) / 2, 0) / 3.6; ev = []; k = 0; n = len(G)
                while k < n - 1:
                    if dec[k]:
                        e = k
                        while e < n - 1 and dec[e]: e += 1
                        v0, v1 = vg[k], vg[e]
                        if (v0 - v1) >= 3 and (e - k) >= 2:
                            ev.append((float((v0 ** 2 - v1 ** 2) / 3.6 ** 2 / 2 / 3600.0), float(pc[k:e].sum()), float(v0), float(v1), int(e - k)))
                        k = e
                    else: k += 1
                r['ev'] = ev
    except Exception as ex:
        r['err'] = repr(ex)[:300]
    return r

if __name__ == '__main__':
    fs = sorted(f for f in os.listdir(RAW) if f.endswith('.csv') and f.startswith('2026'))
    with Pool(10) as p: res = p.map(one, fs, chunksize=4)
    pickle.dump(res, open(os.path.join(OUT, 'g3_scan2.pkl'), 'wb')); print(len(res), [(x['raw'], x['err']) for x in res if 'err' in x][:5])
