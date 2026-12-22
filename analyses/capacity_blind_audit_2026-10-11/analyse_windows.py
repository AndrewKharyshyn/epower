"""POST-HOC diagnostic C (see prereg addendum): forward vs reverse event regression with shrinking FE windows.
Usage: python analyse_windows.py <series.pkl> <out.json>"""
import sys, json, pickle, numpy as np
r = pickle.load(open(sys.argv[1], 'rb'))
print('nan_flag drives present:', sum(d['nan_flag'] for d in r.values()))
GAP = 10.0
evs = []  # (day, window-key arrays)
for f, d in r.items():
    tI, I = d['I']; tS, S = d['S']
    if len(I) < 50 or len(S) < 20: continue
    br = np.where(np.diff(tI) > GAP)[0]
    for a, b in zip(np.r_[0, br + 1], np.r_[br + 1, len(tI)]):
        if b - a <= 20: continue
        t, i = tI[a:b], I[a:b]
        Q = np.r_[0, np.cumsum(0.5 * (i[1:] + i[:-1]) * np.diff(t))] / 3600
        m = (tS >= t[0]) & (tS <= t[-1]); ts, s = tS[m], S[m]
        ds = np.diff(s); k = np.where(np.abs(np.abs(ds) - 0.5) < 1e-6)[0]
        if len(k) < 3: continue
        te = 0.5 * (ts[k] + ts[k + 1])
        evs.append((d['date'], te - t[0], 0.5 * (s[k] + s[k + 1]), np.interp(te, t, Q), d['nan_flag']))
days = sorted({e[0] for e in evs}); di = {d: n for n, d in enumerate(days)}
rng = np.random.default_rng(42); NB = 4000
Wt = rng.multinomial(len(days), np.ones(len(days)) / len(days), size=NB).astype(float)
out = {'post_hoc': True, 'n_days': len(days)}
for Wmin in (2, 5, 10, 20, 60, 1e9):
    S = np.zeros((len(days), 3, 3))  # sums of lev^2, Q^2, lev*Q, t terms
    acc = np.zeros((len(days), 6))   # sxx, syy, sxy, stt, sxt, syt
    nwin = 0
    for day, tt, lev, Q, _ in evs:
        w = np.floor(tt / (Wmin * 60)).astype(int)
        for u in np.unique(w):
            mm = w == u
            if mm.sum() < 3 or np.ptp(lev[mm]) == 0: continue
            x = lev[mm] - lev[mm].mean(); y = Q[mm] - Q[mm].mean(); th = (tt[mm] - tt[mm].mean()) / 3600
            acc[di[day]] += [x @ x, y @ y, x @ y, th @ th, x @ th, y @ th]; nwin += 1
    def slopes(a):
        sxx, syy, sxy, stt, sxt, syt = a
        # forward: y = C x + c t ; reverse: x = g y + k t  (both with drift term)
        C = np.linalg.solve([[sxx, sxt], [sxt, stt]], [sxy, syt])[0]
        g = np.linalg.solve([[syy, syt], [syt, stt]], [sxy, sxt])[0]
        return np.array([100 * C, 100 / g, 100 * np.sqrt(C / g)])
    pt = slopes(acc.sum(0)); bs = np.array([slopes(w @ acc) for w in Wt])
    ci = np.percentile(bs, [2.5, 97.5], axis=0)
    key = 'W_whole_segment' if Wmin > 1e8 else f'W_{Wmin}min'
    out[key] = {'n_windows': nwin, **{nm: [round(float(pt[j]), 4), [round(float(ci[0, j]), 4), round(float(ci[1, j]), 4)]]
                for j, nm in enumerate(('forward', 'reverse', 'geomean'))}}
json.dump(out, open(sys.argv[2], 'w', encoding="utf-8"), indent=1); print(json.dumps(out, indent=1))
