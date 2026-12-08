import pandas as pd, numpy as np, json
E = pd.read_csv("analyses/M862_audit/events_audit.csv", encoding="utf-8")
for c in ["pre_ok", "post_ok", "inrev", "no_native", "resolved"]:
    E[c] = E[c].astype(str) == "True"
dm_ = pd.read_csv("drive_master.csv", encoding="utf-8", usecols=["file", "date"])
dmap = dict(zip(dm_.file, pd.to_datetime(dm_.date).dt.strftime("%Y-%m-%d")))
E["date"] = E.file.map(dmap)
sod = E.abs_t - (pd.Timestamp.now().normalize().value / 1e9)
E["abs_t"] = pd.to_datetime(E.date).astype("int64") / 1e9 * 0 + (pd.to_datetime(E.date) - pd.Timestamp("1970-01-01")).dt.total_seconds() + sod.mod(86400 * 2)
n = E[~E.no_native].copy()
n["gate"] = n.groupby("file").dt_win_med.transform("median") <= 1.5
B = n[(n.k >= 60) & ~n.inrev & n.gate & ~(n.load_max < 12) & np.isfinite(n.speed) & np.isfinite(n.soc) & n.pre_ok & n.post_ok].copy()
B["cool_c"] = np.where(B.cool >= 60, "hot", np.where(B.cool < 60, "cold", "na"))
print("eligible", len(B), B.cad.value_counts().to_dict())

def match(B, stratum="fast", thr=1.0, col="a3", sband="abs", same_day_only=False, hd_extra=None):
    S = B[(B.cad == stratum) & (B.cool_c != "na")].sort_values("abs_t").reset_index(drop=True)
    hd = S[(S[col] >= thr) & (S.speed >= 5)]
    cmpn = S[(S[col] < thr)]
    used = set(); pairs = []
    nhd = len(hd)
    for i, h in hd.iterrows():
        c = cmpn[(~cmpn.index.isin(used)) & (cmpn.cls == h.cls) & (cmpn.cool_c == h.cool_c) & ((cmpn.soc - h.soc).abs() <= 2)]
        c = c[((c.speed - h.speed).abs() <= 10)] if sband == "abs" else c[np.floor(c.speed / 10) == np.floor(h.speed / 10)]
        if len(c) == 0: continue
        sd = c[c.date == h.date]
        if len(sd): c = sd
        elif same_day_only: continue
        j = (c.abs_t - h.abs_t).abs().idxmin()
        used.add(j); pairs.append((i, j))
    P = pd.DataFrame({"hd": [S.loc[a, "R1"] for a, b in pairs], "cmp": [S.loc[b, "R1"] for a, b in pairs],
                      "date": [S.loc[a, "date"] for a, b in pairs], "hd_file": [S.loc[a, "file"] for a, b in pairs],
                      "hd_res": [S.loc[a, "resolved"] for a, b in pairs], "cmp_res": [S.loc[b, "resolved"] for a, b in pairs],
                      "hd_bin": [S.loc[a, "plat_bin"] for a, b in pairs], "cmp_bin": [S.loc[b, "plat_bin"] for a, b in pairs]})
    P["d"] = P.hd - P.cmp
    return S, hd, cmpn, P, nhd

def boot(P, seed=42, nb=4000):
    rng = np.random.default_rng(seed)
    days = P.groupby("date").d.apply(np.array); g = list(days.values); k = len(g)
    meds = np.empty(nb)
    for b in range(nb):
        idx = rng.integers(0, k, k)
        meds[b] = np.median(np.concatenate([g[i] for i in idx]))
    return np.percentile(meds, [2.5, 97.5])

def summarize(P, nhd, S, hd, cmpn, label):
    from scipy.stats import binomtest
    dm = P.groupby("date").d.median()
    pos, neg = int((dm > 0).sum()), int((dm < 0).sum())
    out = dict(label=label, n_hd=int(nhd), pairs=len(P), unmatched=1 - len(P) / max(nhd, 1), days=int(P.date.nunique()), drives=int(P.hd_file.nunique()),
               med=float(P.d.median()), ci=[float(x) for x in boot(P)], pos_days=pos, neg_days=neg,
               sign_p=float(binomtest(pos, pos + neg).pvalue) if pos + neg else None,
               resolved_share_hd=float(P.hd_res.mean()), resolved_pairs_both=float((P.hd_res & P.cmp_res).mean()),
               raw_unmatched_med=float(hd.R1.median() - cmpn.R1.median()))
    pc = P[(P.hd_bin == P.cmp_bin) & P.hd_bin.notna()]
    out["plateau_pairs"] = len(pc); out["plateau_med"] = float(pc.d.median()) if len(pc) else None
    out["plateau_ci"] = [float(x) for x in boot(pc)] if pc.date.nunique() >= 7 else None
    return out
if __name__ == "__main__":
    res = {}
    for lab, kw in [("primary_bin10", dict(sband="bin")), ("abs10", {}), ("slow", dict(stratum="slow")),
                    ("sens_a0.7", dict(thr=0.7, sband="bin")), ("sens_a1.5", dict(thr=1.5, sband="bin")), ("sens_w2", dict(col="a2", sband="bin")), ("sens_w5", dict(col="a5", sband="bin")),
                    ("sens_sameday", dict(same_day_only=True, sband="bin")), ("sens_pre3", dict(col="apre3", sband="bin"))]:
        S, hd, cmpn, P, nhd = match(B, **kw)
        res[lab] = summarize(P, nhd, S, hd, cmpn, lab)
        print(json.dumps(res[lab]))
    json.dump(res, open("analyses/M862_audit/audit_results.json", "w", encoding="utf-8"), indent=1)
