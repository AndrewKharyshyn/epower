"""Blind capacity audit: estimators A (segment coulomb count + offset) and B (SoC-transition events).
Usage: python analyse.py <series.pkl> <out.json>"""
import sys, json, pickle, numpy as np
r = pickle.load(open(sys.argv[1], 'rb'))
GAP = 10.0  # s
rng = np.random.default_rng(42)
NB = 4000

def segments(tI):
    br = np.where(np.diff(tI) > GAP)[0]
    st = np.r_[0, br + 1]; en = np.r_[br + 1, len(tI)]
    return [(a, b) for a, b in zip(st, en) if b - a > 20]

def cumint(t, y):
    return np.r_[0, np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(t))] / 3600.0

# --- internal resistance: V on I (interpolated to V times), drive FE, high-pass (deviation from 60 s rolling mean)
def hp(t, x, w=60):
    c = np.r_[0, np.cumsum(x)]; lo = np.searchsorted(t, t - w / 2); hi = np.searchsorted(t, t + w / 2)
    return x - (c[hi] - c[lo]) / np.maximum(hi - lo, 1)
num = den = 0.0
for d in r.values():
    tI, I = d['I']; tV, V = d['V']
    if len(I) < 100 or len(V) < 100: continue
    Iv = np.interp(tV, tI, I); ok = (tV > tI[0]) & (tV < tI[-1])
    # use only V samples with a current sample within 0.3 s (near-simultaneous pairing)
    j = np.clip(np.searchsorted(tI, tV), 1, len(tI) - 1)
    near = np.minimum(np.abs(tI[j] - tV), np.abs(tI[j - 1] - tV)) < 0.3
    a, b = hp(tV, Iv)[ok & near], hp(tV, V)[ok & near]
    num += a @ b; den += a @ a
R_INT = num / den  # ohm (V rises with charge current)

rows = []  # per segment records
for f, d in r.items():
    tI, I = d['I']; tS, S = d['S']; tV, V = d['V']
    if len(I) < 50 or len(S) < 20: continue
    Vi = np.interp(tI, tV, V) if len(V) > 10 else np.full_like(I, np.nan)
    for a, b in segments(tI):
        t = tI[a:b]; i = I[a:b]; v = Vi[a:b]
        Q = cumint(t, i); E = cumint(t, i * v) / 1000; Eo = cumint(t, i * (v - R_INT * i)) / 1000
        Qc = cumint(t, np.clip(i, 0, None)); Qd = cumint(t, np.clip(i, None, 0))
        m = (tS >= t[0]) & (tS <= t[-1]); ts, s = tS[m], S[m]
        if len(s) < 10: continue
        T = (t[-1] - t[0]) / 3600
        rec = dict(f=f, day=d['date'], nan_flag=d['nan_flag'], T=T, dS=float(np.median(s[-5:]) - np.median(s[:5])),
                   dQ=float(Q[-1]), dE=float(E[-1]), Vmed=float(np.median(v)), Smin=float(s.min()), Smax=float(s.max()))
        ds = np.diff(s); k = np.where(np.abs(np.abs(ds) - 0.5) < 1e-6)[0]
        if len(k) >= 3:
            te = 0.5 * (ts[k] + ts[k + 1]); lev = 0.5 * (s[k] + s[k + 1]); up = ds[k] > 0
            X = {'lev': lev, 'Q': np.interp(te, t, Q), 'E': np.interp(te, t, E), 'Eo': np.interp(te, t, Eo),
                 'Qc': np.interp(te, t, Qc), 'Qd': np.interp(te, t, Qd), 'th': (te - t[0]) / 3600, 'up': up.astype(float)}
            rec['ev'] = {kk: vv - vv.mean() for kk, vv in X.items() if kk != 'up'}  # segment fixed effects
            rec['ev']['up'] = X['up']; rec['ev']['levup'] = (X['lev'] * X['up']) - (X['lev'] * X['up']).mean()
            rec['nev'] = len(k)
        rows.append(rec)

days = sorted({x['day'] for x in rows}); di = {d: n for n, d in enumerate(days)}

def gram(recs, ycol, xcols, evlevel=True):
    """per-day X'X and X'y accumulators"""
    p = len(xcols); XX = np.zeros((len(days), p, p)); Xy = np.zeros((len(days), p))
    for x in recs:
        if evlevel:
            if 'ev' not in x: continue
            e = x['ev']; Xm = np.column_stack([e[c] for c in xcols]); y = e[ycol]
        else:
            Xm = np.array([[x[c] for c in xcols]]); y = np.array([x[ycol]])
        XX[di[x['day']]] += Xm.T @ Xm; Xy[di[x['day']]] += Xm.T @ y
    return XX, Xy

W = rng.multinomial(len(days), np.ones(len(days)) / len(days), size=NB).astype(float)  # day-cluster bootstrap weights
def fit(XX, Xy, tr=lambda b: b[0]):
    pt = tr(np.linalg.solve(XX.sum(0), Xy.sum(0)))
    bs = np.array([tr(np.linalg.solve(np.tensordot(w, XX, 1), np.tensordot(w, Xy, 1))) for w in W])
    lo, hi = np.percentile(bs, [2.5, 97.5]); return [round(float(pt), 4), [round(float(lo), 4), round(float(hi), 4)]]

out = {'R_int_ohm': R_INT, 'n_segments': len(rows), 'n_drives': len({x['f'] for x in rows}), 'n_days': len(days),
       'n_events': int(sum(x.get('nev', 0) for x in rows))}
ev = [x for x in rows if 'ev' in x]
out['B_n_drives'] = len({x['f'] for x in ev}); out['B_n_days'] = len({x['day'] for x in ev})
h = lambda b: 100 * b[0]
# B primary: Q = C*lev + c*t  (FE)
out['B_Ah100_offset'] = fit(*gram(rows, 'Q', ['lev', 'th']), h)
out['B_offset_A'] = fit(*gram(rows, 'Q', ['lev', 'th']), lambda b: b[1])
out['B_Ah100_nooffset'] = fit(*gram(rows, 'Q', ['lev']), h)
# reverse regression lev = Q/C + k*t  -> Ah100 = 100/slope (attenuated by Q noise -> upper bracket)
out['B_rev_Ah100'] = fit(*gram(rows, 'lev', ['Q', 'th']), lambda b: 100 / b[0])
# asymmetry: lev = Qc/Cc + Qd/Cd + k t
out['B_asym_Ah100_charge'] = fit(*gram(rows, 'lev', ['Qc', 'Qd', 'th']), lambda b: 100 / b[0])
out['B_asym_Ah100_discharge'] = fit(*gram(rows, 'lev', ['Qc', 'Qd', 'th']), lambda b: 100 / b[1])
# hysteresis of event boundary: up vs down events offset (shift in Q at same level), Q = C lev + c t + h*up
out['B_up_shift_Ah'] = fit(*gram(rows, 'Q', ['lev', 'th', 'up']), lambda b: b[2])
# energy
out['B_kWh100_terminal'] = fit(*gram(rows, 'E', ['lev', 'th']), h)
out['B_kWh100_ocv'] = fit(*gram(rows, 'Eo', ['lev', 'th']), h)
# sensitivity: drop nan-flag drives
r2 = [x for x in rows if not x['nan_flag']]
out['B_Ah100_offset_dropNaNflag'] = fit(*gram(r2, 'Q', ['lev', 'th']), h)
# sensitivity: SoC sub-ranges
for lo_, hi_ in ((0, 55), (55, 65), (65, 101)):
    rr = [x for x in rows if 'ev' in x and lo_ <= (x['Smin'] + x['Smax']) / 2 < hi_]
    out[f'B_Ah100_midSoC_{lo_}_{hi_}'] = fit(*gram(rr, 'Q', ['lev', 'th']), h) + [len(rr)]
# A: segment level, >= 10 min
A = [x for x in rows if x['T'] >= 1 / 6]
out['A_n_segments'] = len(A); out['A_n_drives'] = len({x['f'] for x in A}); out['A_n_days'] = len({x['day'] for x in A})
out['A_Ah100_offset'] = fit(*gram(A, 'dQ', ['dS', 'T'], False), h)
out['A_offset_A'] = fit(*gram(A, 'dQ', ['dS', 'T'], False), lambda b: b[1])
out['A_Ah100_nooffset'] = fit(*gram(A, 'dQ', ['dS'], False), h)
out['A_rev_Ah100'] = fit(*gram(A, 'dS', ['dQ', 'T'], False), lambda b: 100 / b[0])
out['A_kWh100_terminal'] = fit(*gram(A, 'dE', ['dS', 'T'], False), h)
# context
out['Vpack_median_V'] = float(np.median([x['Vmed'] for x in rows]))
out['SoC_range_obs'] = [float(np.percentile([x['Smin'] for x in rows], 1)), float(np.percentile([x['Smax'] for x in rows], 99))]
json.dump(out, open(sys.argv[2], 'w', encoding="utf-8"), indent=1)
print(json.dumps(out, indent=1))
