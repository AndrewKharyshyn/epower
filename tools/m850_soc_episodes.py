#!/usr/bin/env python3
"""M850 (analyses/M850_spec.md Rev 3, frozen): additive payload key `socEpisodes` = continuous SoC episodes across adjacent OBD drives.

Pair rule (spec 9, R1): step = soc_start(i+1) - soc_end(i); expect(gap_h) = -(jump + slope * gap_h) from a leave-one-ARRIVAL-DAY-out Sen refit on the M850-eligible pairs (R3);
residual = step - expect. broken-rise iff step > +0.5 pp; broken-drop iff residual < -L (L = 2.0 primary, 1.0 / 3.0 sensitivities); otherwise linked.
Eligible pair = both drives canonical-clean with SoC and time, gap > 0, odometer step <= 0.2 km, engine off (the unified rule of tools/engine_on_rule.py) in the last 10 s of i and the first 10 s of i+1.
Null (R5): the successor is replaced by a drive of another calendar day, same thermal class, within +-30 days, engine-off head, at the original pair's gap; day-clustered bootstrap (successor day) of observed minus null pass share, null redrawn inside every replicate; informative iff the 2.5th percentile > 0.
Episodes: maximal chains of linked pairs; E = episode swing - max constituent per-drive swing (R6), real versus null (pair level).
Modes: --extract (per-drive boundary tallies to $TEMP) | --build (writes analyses/M850_soc_episodes.json) | --splice (writes ONLY /socEpisodes and its stamp into summary_arrays.json, deep-diff asserted).
Usage: PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw python tools/m850_soc_episodes.py --extract|--build|--splice"""
import copy, datetime, hashlib, json, os, pickle, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd

TMP = os.environ.get("TEMP") or "/tmp"
TALLY = os.path.join(TMP, "m850_tallies.pkl")
OUT = os.path.join(ROOT, "analyses", "M850_soc_episodes.json")
ARR = os.path.join(ROOT, "summary_arrays.json")
SPEC = os.path.join(ROOT, "analyses", "M850_spec.md")
KEY = "socEpisodes"

# fixed in the frozen spec before any result
L_PRIMARY, L_GRID = 2.0, (1.0, 3.0)
RISE_PP = 0.5
ODO_TOL_KM = 0.2
HEAD_S = 10
GAP_EDGES_H = (0.0, 0.5, 12.0, 24.0, 72.0, np.inf)
GAP_LABELS = ["<= 0.5 h", "0.5-12 h", "12-24 h", "1-3 d", "> 3 d"]
NULL_DAYS, NULL_MIN = 30, 20
FLOOR_PAIRS, FLOOR_DAYS = 10, 5
NB, SEED = 4000, 42
BIG_DROP_PP = 5.0
SHARE_DAY, SHARE_CLASS = 0.50, 0.80


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def strat(gap_h):
    g = np.asarray(gap_h, float)
    return np.clip(np.searchsorted(np.array(GAP_EDGES_H[1:-1]), g, side="left"), 0, len(GAP_LABELS) - 1)


def extract():
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    import engine_on_rule as R
    fl = drc.make_frame_loader()
    cmap = {'[BMS] HV State of charge (%)': 'soc', '[VCM] Vehicle Speed (km/h)': 'speed', 'Оберти двигуна (rpm)': 'rpm'}
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    rows = {}
    for fn in dm["file"]:
        try:
            fr = fl(fn)
            if fr is None:
                rows[fn] = {"skipped": "no frame"}; continue
            df, _ = C._apply_speed_priority(fr)
            if "time" not in df.columns:
                rows[fn] = {"skipped": "no time column"}; continue
            d2 = df.rename(columns=cmap)
            g = d2.set_index(C._ft(d2["time"]))
            cols = [c for c in ("soc", "speed", "rpm") if c in g.columns]
            x = g[cols].apply(pd.to_numeric, errors="coerce").resample("1s").mean()
            if len(x) < 2 * HEAD_S:
                rows[fn] = {"skipped": "fewer than 20 s"}; continue
            def eon(seg):
                if "rpm" not in seg or seg["rpm"].notna().sum() == 0:
                    return None                                   # engine state unknown: the pair is excluded and counted
                return bool(R.engine_on(seg["rpm"].to_numpy()).any())
            head, tail = x.iloc[:HEAD_S], x.iloc[-HEAD_S:]
            soc = x["soc"].ffill(limit=3) if "soc" in x else None
            tp = float(np.nansum(np.abs(np.diff(soc.dropna().to_numpy())))) if soc is not None and soc.notna().sum() > 1 else None
            sp = lambda s: None if "speed" not in s or s["speed"].notna().sum() == 0 else float(s["speed"].dropna().iloc[0 if s is head else -1])
            rows[fn] = {"eonHead": eon(head), "eonTail": eon(tail), "speedHead": sp(head), "speedTail": sp(tail), "throughputPp": tp, "loggedS": int(len(x))}
        except Exception as e:
            rows[fn] = {"error": repr(e)[:120]}
    pickle.dump(rows, open(TALLY, "wb"))
    print("extracted", sum(1 for v in rows.values() if "eonHead" in v), "skipped", sum(1 for v in rows.values() if "skipped" in v), "errors", sum(1 for v in rows.values() if "error" in v))


def sen(x, y):
    import compute_summary_arrays as C
    return C._sen_slope(x, y)


def fit(x, y):
    s = float(sen(x, y))
    return float(np.median(y - s * x)), s            # jump (pp per key cycle), slope (pp per h)


def load_drives():
    import compute_summary_arrays as C
    import m646_cohort_contrast as M
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    d = C._full_datetimes(dm)
    c = M.load()[["file", "canon", "thermal_regime_raw"]].rename(columns={"thermal_regime_raw": "tclass"})
    d = d.merge(c, on="file", how="left")
    d["canon"] = d["canon"].fillna(False).astype(bool)
    T = pickle.load(open(TALLY, "rb"))
    for k in ("eonHead", "eonTail", "speedHead", "speedTail", "throughputPp", "loggedS"):
        d[k] = [T.get(f, {}).get(k) for f in d["file"]]
    d["hasTally"] = [("eonHead" in T.get(f, {})) for f in d["file"]]
    d = d.sort_values("ts_full").reset_index(drop=True)
    d["day"] = d["ts_full"].dt.strftime("%Y-%m-%d")
    d["incl"] = d["canon"] & d[["soc_start", "soc_end", "soc_min", "soc_max", "ts_full", "te_full"]].notna().all(axis=1) & d["hasTally"]
    return d


def pairs(d):
    """All consecutive pairs of the chronological master; outcome + eligible flag. Excluded drives break chains (R4)."""
    n = len(d)
    P = pd.DataFrame({"i": np.arange(n - 1), "j": np.arange(1, n)})
    I, J = d.iloc[P["i"]].reset_index(drop=True), d.iloc[P["j"]].reset_index(drop=True)
    P["gap_h"] = (J["ts_full"].to_numpy() - I["te_full"].to_numpy()) / np.timedelta64(1, "h")
    P["step"] = J["soc_start"].to_numpy() - I["soc_end"].to_numpy()
    P["odo"] = J["odo_start"].to_numpy() - I["odo_end"].to_numpy()
    out = []
    for k in range(len(P)):
        a, b = I.iloc[k], J.iloc[k]
        if not (a["incl"] and b["incl"]):
            out.append("excludedDrive")
        elif not P["gap_h"][k] > 0:
            out.append("nonPositiveGap")
        elif not abs(P["odo"][k]) <= ODO_TOL_KM:
            out.append("odometerDiscontinuity")
        elif a["eonTail"] is None or b["eonHead"] is None or pd.isna(a["eonTail"]) or pd.isna(b["eonHead"]):
            out.append("engineStateUnknown")
        elif bool(a["eonTail"]) or bool(b["eonHead"]):
            out.append("engineOnBoundary")
        else:
            out.append("eligible")
    P["outcome"] = out
    P["arr"] = J["day"].to_numpy(); P["dep"] = I["day"].to_numpy(); P["tclass"] = J["tclass"].to_numpy()
    P["str"] = strat(np.where(P["gap_h"] > 0, P["gap_h"], 0.0))
    return P


def expectations(E, mode):
    """mode: 'outOfDay' (arrival), 'outOfDeparture' or 'inSample'. Returns expect array (negative drop) and the fit table."""
    x, y = E["gap_h"].to_numpy(float), -E["step"].to_numpy(float)
    if mode == "inSample":
        j, s = fit(x, y)
        return -(j + s * x), {"jump": j, "slope": s}
    key = E["arr"].to_numpy() if mode == "outOfDay" else E["dep"].to_numpy()
    exp = np.empty(len(E)); js = []
    for dday in np.unique(key):
        m = key == dday
        j, s = fit(x[~m], y[~m]); js.append((j, s))
        exp[m] = -(j + s * x[m])
    js = np.array(js)
    return exp, {"jumpMin": float(js[:, 0].min()), "jumpMax": float(js[:, 0].max()), "slopeMin": float(js[:, 1].min()), "slopeMax": float(js[:, 1].max()), "nLeftOutDays": int(len(js))}


def link_mask(step, resid, L):
    return (step <= RISE_PP) & (resid >= -L)


def day_boot(vals_by_day_num, vals_by_day_den, idx):
    n = vals_by_day_num[idx].sum(1); dn = vals_by_day_den[idx].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(dn > 0, n / dn, np.nan)


def null_block(d, E, expect, L, rng_seed=SEED, nb=NB):
    """Pass share (observed vs random successor) by gap stratum, day-clustered, null redrawn inside every replicate (R5)."""
    jidx = E["j"].to_numpy(); iidx = E["i"].to_numpy()
    step = E["step"].to_numpy(float); resid = step - expect
    obs = link_mask(step, resid, L)
    soc_start = d["soc_start"].to_numpy(float); soc_end = d["soc_end"].to_numpy(float); day = d["day"].to_numpy()
    tcl = d["tclass"].to_numpy(); ts = d["ts_full"].to_numpy(); ok = (d["incl"] & (d["eonHead"] == False)).to_numpy()
    cand = []
    for k in range(len(E)):
        j = jidx[k]
        m = ok & (tcl == tcl[j]) & (day != day[j]) & (np.abs((ts - ts[j]) / np.timedelta64(1, "D")) <= NULL_DAYS)
        m[[j, iidx[k]]] = False
        cand.append(np.flatnonzero(m))
    use = np.array([len(c) >= NULL_MIN for c in cand])
    days = np.unique(E["arr"].to_numpy()[use]); dpos = {dd: n for n, dd in enumerate(days)}
    pdays = np.array([dpos.get(a, -1) for a in E["arr"].to_numpy()])
    rng = np.random.default_rng(rng_seed)
    ndays = len(days); S = len(GAP_LABELS)
    # per-draw null pass per pair
    npair = len(E)
    nullpass = np.zeros((nb, npair), bool)
    nullE = np.full((nb, npair), np.nan)
    exp_ = expect
    for k in range(npair):
        if not use[k]:
            continue
        c = cand[k]
        r = c[rng.integers(0, len(c), size=nb)]
        st2 = soc_start[r] - soc_end[iidx[k]]
        nullpass[:, k] = link_mask(st2, st2 - exp_[k], L)
    # aggregate per day and stratum
    num_o = np.zeros((ndays, S)); den = np.zeros((ndays, S)); num_n = np.zeros((nb, ndays, S))
    sidx = E["str"].to_numpy()
    for k in range(npair):
        if not use[k]:
            continue
        a, s = pdays[k], sidx[k]
        den[a, s] += 1; num_o[a, s] += obs[k]
        num_n[:, a, s] += nullpass[:, k]
    res = {}
    idx = rng.integers(0, ndays, size=(nb, ndays))
    cnt = np.stack([np.bincount(r, minlength=ndays) for r in idx])          # replicate weights per day
    for s in list(range(S)) + [None]:
        dsel = den[:, s] if s is not None else den.sum(1)
        oo = num_o[:, s] if s is not None else num_o.sum(1)
        nn = num_n[:, :, s] if s is not None else num_n.sum(2)
        tot = dsel.sum()
        npairs_s = int(tot); ndays_s = int((dsel > 0).sum())
        lab = GAP_LABELS[s] if s is not None else "all gaps"
        if tot == 0:
            res[lab] = {"nPairs": 0, "nDays": 0, "status": "not testable"}; continue
        obs_sh = oo.sum() / tot; null_sh = nn.sum(1).mean() / tot
        w = cnt.astype(float)
        den_b = (w * dsel[None, :]).sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            ob = (w * oo[None, :]).sum(1) / den_b
            nb_ = (w * nn).sum(1) / den_b
        diff = ob - nb_
        lo, hi = np.nanpercentile(diff, [2.5, 97.5])
        status = "not testable" if (npairs_s < FLOOR_PAIRS or ndays_s < FLOOR_DAYS) else ("informative" if lo > 0 else "not distinguishable from chance")
        res[lab] = {"nPairs": npairs_s, "nDays": ndays_s, "observedShare": float(obs_sh), "nullShare": float(null_sh), "diffCi95": [float(lo), float(hi)], "status": status,
                    "observedCi95": [float(v) for v in np.nanpercentile(ob, [2.5, 97.5])], "nullCi95": [float(v) for v in np.nanpercentile(nb_, [2.5, 97.5])]}
    res["_meta"] = {"nPairsUsed": int(use.sum()), "nPairsSkippedFewCandidates": int((~use).sum()), "draws": nb, "seed": rng_seed}
    return res, obs, resid, cand, use, nullpass


def episodes(d, P, linked):
    """Maximal chains of consecutive drives joined by linked pairs; every included drive belongs to exactly one episode."""
    n = len(d); nxt = {}
    for k in np.flatnonzero(linked):
        nxt[int(P["i"][k])] = int(P["j"][k])
    prev = {v: u for u, v in nxt.items()}
    eps = []
    for s in range(n):
        if not d["incl"].iat[s] or s in prev:
            continue
        ch = [s]
        while ch[-1] in nxt:
            ch.append(nxt[ch[-1]])
        eps.append(ch)
    return eps


def episode_stats(d, eps, P=None):
    rows = []
    gapmap = {} if P is None else {(int(a), int(b)): float(g) for a, b, g in zip(P["i"], P["j"], P["gap_h"])}
    soc_min, soc_max = d["soc_min"].to_numpy(float), d["soc_max"].to_numpy(float)
    for ch in eps:
        sw = soc_max[ch] - soc_min[ch]
        rows.append({"k": len(ch), "day": d["day"].iat[ch[0]], "swing": float(soc_max[ch].max() - soc_min[ch].min()), "maxConstSwing": float(sw.max()), "meanConstSwing": float(sw.mean()),
                     "net": float(d["soc_end"].iat[ch[-1]] - d["soc_start"].iat[ch[0]]),
                     "throughput": float(np.nansum([d["throughputPp"].iat[c] if d["throughputPp"].iat[c] is not None else np.nan for c in ch])),
                     "loggedH": float(np.nansum([d["loggedS"].iat[c] for c in ch]) / 3600.0),
                     "spanH": float((d["te_full"].iat[ch[-1]] - d["ts_full"].iat[ch[0]]) / np.timedelta64(1, "h")), "multiDay": bool(d["day"].iat[ch[0]] != d["day"].iat[ch[-1]]), "sumConstSwing": float(sw.sum()),
                     "maxLinkGapH": float(max([gapmap.get((a, b), 0.0) for a, b in zip(ch[:-1], ch[1:])] or [0.0]))})
    return pd.DataFrame(rows)


def clustered_mean(vals, days, nb=NB, seed=SEED):
    v = np.asarray(vals, float); ok = np.isfinite(v); v, dy = v[ok], np.asarray(days)[ok]
    ud = np.unique(dy)
    if len(v) == 0:
        return None
    s = np.array([v[dy == u].sum() for u in ud]); c = np.array([(dy == u).sum() for u in ud], float)
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(ud), size=(nb, len(ud)))
    m = s[idx].sum(1) / c[idx].sum(1)
    return {"mean": float(v.mean()), "ci95": [float(x) for x in np.percentile(m, [2.5, 97.5])], "n": int(len(v)), "nDays": int(len(ud))}


def episode_summary(ES):
    out = {}
    if len(ES[ES["k"] >= 2]):
        L = ES[ES["k"] >= 2].sort_values("spanH", ascending=False).iloc[0]
        out["_longest"] = {"drives": int(L["k"]), "spanH": float(L["spanH"]), "swing": float(L["swing"]), "maxLinkGapH": float(L["maxLinkGapH"]), "label": "longest linked episode by wall-clock span (episodes can contain long parked gaps); no cap is applied"}
        out["_maxLinkGapH"] = float(ES[ES["k"] >= 2]["maxLinkGapH"].max())
    cells = {"2": ES[ES["k"] == 2], "3": ES[ES["k"] == 3], "4+": ES[ES["k"] >= 4], "all linked (2+)": ES[ES["k"] >= 2]}
    for lab, e in cells.items():
        nd = int(e["day"].nunique()) if len(e) else 0
        st = "not shown" if len(e) < 5 else ("exploratory" if (len(e) < FLOOR_PAIRS or nd < FLOOR_DAYS) else "supported")
        o = {"nEpisodes": int(len(e)), "nDrives": int(e["k"].sum()) if len(e) else 0, "nDays": nd, "status": st, "nMultiDay": int(e["multiDay"].sum()) if len(e) else 0}
        if len(e) >= 5:
            for f in ("swing", "net", "throughput", "loggedH", "spanH"):
                o[f] = clustered_mean(e[f].to_numpy(), e["day"].to_numpy())
            o["perDriveSiblingMeanSwing"] = clustered_mean(e["meanConstSwing"].to_numpy(), e["day"].to_numpy())
            o["maxConstituentSwing"] = clustered_mean(e["maxConstSwing"].to_numpy(), e["day"].to_numpy())
            o["E"] = clustered_mean((e["swing"] - e["maxConstSwing"]).to_numpy(), e["day"].to_numpy())
        out[lab] = o
    return out


def build():
    d = load_drives()
    P = pairs(d)
    counts = P["outcome"].value_counts().to_dict()
    E = P[P["outcome"] == "eligible"].copy()
    res = {"milestone": "M850", "spec": "analyses/M850_spec.md Rev 3 (frozen)", "specSha256": sha(SPEC), "masterMd5": md5("drive_master.csv"), "nDrives": int(len(d)), "nIncluded": int(d["incl"].sum()),
           "pairOutcomes": {k: int(v) for k, v in counts.items()}, "nPairsTotal": int(len(P)), "gapStrata": GAP_LABELS}
    # DST flag (Europe/Kyiv 2026-10-25 03:00): gaps that contain the change are counted, not excluded
    dst = pd.Timestamp("2026-10-25 03:00")
    gs = d["te_full"].iloc[E["i"]].to_numpy(); ge = d["ts_full"].iloc[E["j"]].to_numpy()
    res["dstGapsInEligible"] = int(((gs < np.datetime64(dst)) & (ge > np.datetime64(dst))).sum())
    cfg = {}
    allfits = {}
    for mode, L in [("outOfDay", L_PRIMARY), ("outOfDay", L_GRID[0]), ("outOfDay", L_GRID[1]), ("inSample", L_PRIMARY), ("outOfDeparture", L_PRIMARY)]:
        name = "%s_L%.1f" % (mode, L)
        exp, ft = expectations(E, mode)
        allfits[mode] = ft
        nb, obs, resid, cand, use, nullpass = null_block(d, E, exp, L)
        # linked mask on ALL pairs (ineligible pairs are never linked)
        linked = np.zeros(len(P), bool); linked[E.index.to_numpy()] = obs
        # informative-only linking: keep a pair only if its gap stratum is informative
        inf_strata = {s for s, lab in enumerate(GAP_LABELS) if nb.get(lab, {}).get("status") == "informative"}
        linked_inf = linked.copy()
        for k in E.index:
            if int(P["str"][k]) not in inf_strata:
                linked_inf[k] = False
        cfg[name] = {"mode": mode, "L": L, "fit": ft, "nullTable": nb,
                     "outcomes": {"linked": int(obs.sum()), "brokenRise": int((E["step"].to_numpy(float) > RISE_PP).sum()), "brokenDrop": int(((E["step"].to_numpy(float) <= RISE_PP) & (resid < -L)).sum()), "nEligible": int(len(E))},
                     "episodesAllStrata": episode_summary(episode_stats(d, episodes(d, P, linked), P)),
                     "episodesInformativeStrataOnly": episode_summary(episode_stats(d, episodes(d, P, linked_inf), P)),
                     "informativeStrata": [GAP_LABELS[s] for s in sorted(inf_strata)]}
        if name == "outOfDay_L2.0":
            prim = dict(E=E, exp=exp, obs=obs, resid=resid, cand=cand, use=use, nullpass=nullpass, linked=linked, linked_inf=linked_inf)
            insample_exp, _ = expectations(E, "inSample")
            lm_in = link_mask(E["step"].to_numpy(float), E["step"].to_numpy(float) - insample_exp, L_PRIMARY)
            cfg[name]["decisionDiffersFromInSample"] = {"nPairs": int((lm_in != obs).sum()), "share": float((lm_in != obs).mean())}
            cfg[name]["residualAbsMedian"] = {"outOfDay": float(np.median(np.abs(resid))), "inSample": float(np.median(np.abs(E["step"].to_numpy(float) - insample_exp)))}
    res["configs"] = cfg
    res["fitPopulation"] = {"label": "M850-eligible pairs (odometer-continuous, engine off at both boundaries, canonical-clean); differs from the released S.carOffStandby by construction", "nPairs": int(len(E)),
                            "inSample": allfits["inSample"], "releasedCarOffStandby": {k: json.load(open(ARR, encoding="utf-8"))["carOffStandby"][k] for k in ("jump_pp_per_keycycle", "slope_pp_per_h", "n_gaps")}}
    # median |residual| observed vs null (optional, adopted)
    exp, obs, resid, cand, use, nullpass = prim["exp"], prim["obs"], prim["resid"], prim["cand"], prim["use"], prim["nullpass"]
    # E real versus null at pair level (R6; pair level = the shortest chain, deviation recorded)
    socmax, socmin = d["soc_max"].to_numpy(float), d["soc_min"].to_numpy(float)
    ii, jj = E["i"].to_numpy(), E["j"].to_numpy()
    def Epair(a, b):
        return np.maximum(socmax[a], socmax[b]) - np.minimum(socmin[a], socmin[b]) - np.maximum(socmax[a] - socmin[a], socmax[b] - socmin[b])
    realE = Epair(ii, jj)
    rng = np.random.default_rng(SEED + 1)
    arrdays = E["arr"].to_numpy(); ud = np.unique(arrdays[use & obs]); pos = {u: n for n, u in enumerate(ud)}
    sR = np.zeros(len(ud)); cR = np.zeros(len(ud)); sN = np.zeros((NB, len(ud))); cN = np.zeros((NB, len(ud)))
    for k in np.flatnonzero(use):
        a = pos.get(arrdays[k], None)
        c = cand[k]; r = c[rng.integers(0, len(c), size=NB)]
        st2 = d["soc_start"].to_numpy(float)[r] - d["soc_end"].to_numpy(float)[ii[k]]
        passn = link_mask(st2, st2 - exp[k], L_PRIMARY)
        en = Epair(np.full(NB, ii[k]), r)
        if a is not None:
            if obs[k]:
                sR[a] += realE[k]; cR[a] += 1
            sN[:, a] += np.where(passn, en, 0.0); cN[:, a] += passn
    nd = len(ud)
    if nd:
        idx = rng.integers(0, nd, size=(NB, nd)); w = np.stack([np.bincount(r, minlength=nd) for r in idx]).astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            mr = (w * sR).sum(1) / (w * cR).sum(1); mn = (w * sN).sum(1) / (w * cN).sum(1)
        diff = mr - mn
        lo, hi = np.nanpercentile(diff, [2.5, 97.5])
        res["EContrast"] = {"level": "pair (k = 2); chains longer than two drives are not compared (recorded deviation)", "nRealLinkedPairs": int(cR.sum()), "nDays": int(nd), "realMeanE": float(sR.sum() / cR.sum()), "nullMeanE": float(np.nanmean(sN.sum(1) / cN.sum(1))),
                            "diffCi95": [float(lo), float(hi)], "falsified": bool(lo <= 0 <= hi)}
    # large-drop stratum (R7): observed step <= -5 pp among eligible pairs
    big = E[E["step"].to_numpy(float) <= -BIG_DROP_PP]
    if len(big):
        res["largeDropStratum"] = {"nPairs": int(len(big)), "medianStepPp": float(big["step"].median()),
                                   "byGap": {GAP_LABELS[s]: int((big["str"] == s).sum()) for s in range(len(GAP_LABELS))},
                                   "maxDayShare": float(big["arr"].value_counts().iloc[0] / len(big)), "maxClassShare": float(big["tclass"].value_counts(dropna=False).iloc[0] / len(big)),
                                   "byClass": {str(k): int(v) for k, v in big["tclass"].value_counts(dropna=False).items()}, "nDays": int(big["arr"].nunique()),
                                   "notAttributableToContinuityRule": bool(big["arr"].value_counts().iloc[0] / len(big) > SHARE_DAY or big["tclass"].value_counts(dropna=False).iloc[0] / len(big) > SHARE_CLASS)}
    # boundary diagnostic (speed at the logged boundaries of eligible pairs, by link outcome)
    sp_t = d["speedTail"].iloc[ii].astype(float).to_numpy(); sp_h = d["speedHead"].iloc[jj].astype(float).to_numpy()
    res["boundaryDiagnostic"] = {"label": "speed (km/h) at the last logged sample of i and the first of i+1 among eligible pairs; pack current not extracted (recorded deviation)",
                                 "linked": {"tailMedian": float(np.nanmedian(sp_t[obs])) if obs.any() else None, "headMedian": float(np.nanmedian(sp_h[obs])) if obs.any() else None, "n": int(obs.sum())},
                                 "notLinked": {"tailMedian": float(np.nanmedian(sp_t[~obs])) if (~obs).any() else None, "headMedian": float(np.nanmedian(sp_h[~obs])) if (~obs).any() else None, "n": int((~obs).sum())}}
    # known-answer control: every included drive sits in exactly one episode; per-drive swings reproduce the master
    ES = episode_stats(d, episodes(d, P, prim["linked"]))
    inc = d[d["incl"]]
    res["control"] = {"nDrivesInEpisodes": int(ES["k"].sum()), "nIncluded": int(len(inc)), "everyDriveOnce": bool(int(ES["k"].sum()) == len(inc)),
                      "sumConstituentSwings": float(ES["sumConstSwing"].sum()), "sumMasterSwings": float((inc["soc_max"] - inc["soc_min"]).sum()),
                      "reproducesMaster": bool(abs(ES["sumConstSwing"].sum() - (inc["soc_max"] - inc["soc_min"]).sum()) < 1e-6)}
    res["perDriveReference"] = {"allIncluded": clustered_mean((inc["soc_max"] - inc["soc_min"]).to_numpy(), inc["day"].to_numpy())}
    res["deviations"] = ["MyNISSAN speed-supported movement outside the logs is not applied (odometer continuity <= 0.2 km only); recorded, not silently dropped",
                         "pack current not extracted: the boundary diagnostic reports speed only",
                         "E real-versus-null compared at pair level (k = 2) only",
                         "pairs are formed over the chronological master (excluded drives break chains); engine state at a boundary comes from the cached 1 s frames (the unified engine-on rule in the first / last 10 s); engine state unknown is checked before engine on (a precedence the spec left open; an independent read moves 1-3 pairs between these two classes, no change in sign or status)"]
    res["method"] = "day-clustered percentile bootstrap (seed 42, 4000 draws); pair cluster = successor day, episode cluster = day of the first drive; null redrawn inside every replicate; calendar-day unit; informative iff the 2.5th percentile of observed minus null pass share > 0"
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({"pairOutcomes": res["pairOutcomes"], "control": res["control"], "informative": {k: v["informativeStrata"] for k, v in cfg.items()}}, default=float))


def splice():
    R = json.load(open(OUT, encoding="utf-8"))
    A = json.load(open(ARR, encoding="utf-8"))
    old = copy.deepcopy(A)
    keep = (A.get(KEY) or {}).get("decimationBracket")                       # M877: the one-shot bracket leaf survives a refresh of the block (carried, keyed to its own master MD5 and spec sha)
    A[KEY] = {"_provenance": "GENERATED by tools/m850_soc_episodes.py (M850). Do not hand-edit.", **{k: v for k, v in R.items() if k != "milestone"}}
    st = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
    st.update(corpusHash=md5("drive_master.csv"), generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M850: computed by tools/m850_soc_episodes.py from the master and per-drive boundary tallies; recomputed at every ingestion by the stage m850_refresh (tools/m850_refresh.py, M857-pre)")
    st["includedInReleaseAt"] = st["generatedAt"]; st["computedAt"] = st["generatedAt"]
    if keep:
        A[KEY]["decimationBracket"] = keep
    A["_artifactStamps"][KEY] = st
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert set(changed) <= {KEY, "_artifactStamps"}, changed
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed)


if __name__ == "__main__":
    a = sys.argv[1:]
    {"--extract": extract, "--build": build, "--splice": splice}[a[0]]() if a else print(__doc__)
