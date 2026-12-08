import pickle, json, numpy as np
import pathlib
rows = pickle.loads(pathlib.Path('analyses/M864_audit/rows.pkl').read_bytes())
WS = [5, 10, 30, 60, 120]; Q = [50, 90, 95, 99]
stored = json.load(open('summary_arrays.json', encoding='utf-8'))['powerDuration']['strata']
def vec(rs, v, W, d):
    return np.array([r[v].get(W, (np.nan, np.nan))[d] for r in rs])
out = {}
for reg, fs in (('fast', (2, 3)), ('slow', (2,))):
    rs = [r for r in rows if r['reg'] == reg]
    print(reg, 'drives', len(rs), 'days', len({r['date'] for r in rs}))
    for W in WS:
        sup = [r for r in rs if W in r[(1, 0)]]
        for d, dn in ((0, 'discharge'), (1, 'charge')):
            nat = np.array([r[(1, 0)][W][d] for r in sup])
            pn = np.percentile(nat, Q)
            ref = stored[reg]['byW'][str(W)][dn]['exact']
            sdiff = max(abs(pn[i] - ref['p%d' % q]['value']) for i, q in enumerate(Q))
            b = np.zeros(4)
            for f in fs:
                ph = []
                for p in range(f):
                    dec = np.array([r[(f, p)].get(W, (0, 0))[d] for r in sup])
                    ph.append(np.abs(pn - np.percentile(dec, Q)))
                b = np.maximum(b, np.mean(ph, axis=0))
            ci = ref['p95']['ci95']
            hw = (ci[1] - ci[0]) / 2 if ci else None
            out[f'{reg}|{dn}|{W}'] = dict(n=len(sup), days=len({r['date'] for r in sup}), b95=round(b[2], 3), b=[round(x, 3) for x in b], nat_vs_stored=round(sdiff, 5), hw95=hw)
            print(reg, dn, W, 'n', len(sup), 'b95', round(b[2], 3), 'stored diff', round(sdiff, 5), 'hw', hw)
json.dump(out, open('analyses/M864_audit/result.json', 'w', encoding="utf-8"), encoding='utf-8') if False else json.dump(out, open('analyses/M864_audit/result.json', 'w', encoding='utf-8'), indent=1)
# identity: (1,0) recomputed is the native itself by construction -> check separately
