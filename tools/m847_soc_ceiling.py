#!/usr/bin/env python3
"""M847 (analyses/M847_spec.md Rev 3, frozen): additive payload key `socCeilingView` = charge acceptance near the upper SoC limit.

Per SoC display band (owner decision (b) 2026-10-14: <40, 40-50, 50-55, 55-60, 60-63, 63-66, 66-69, 69-72, 72-100) x thermal class (thermal_regime_raw: warm / shoulder / cold) x BMS logger era:
  (a) share of BMS-reported input-possible-power time at or above the logged maximum flag (63.70 kW, tools/n06_bms_power_map.MAX_FLAG_KW, both eras);
  (c) motored seconds per engine-second (engine-on per the unified rule of tools/engine_on_rule.py) and per 100 km, primary definition (rpm > 2000, boost < -0.70, load < 8 %) and the boost-verified rpm > 1400 sidecar variant;
  contrast Cold / Shoulder minus Warm, raw and distance-weighted standardised over bands supported in BOTH classes (spec 8.5), bootstrap stratified by class with calendar days as clusters (seed 42, 4000 draws), not paired.
  (b) the regeneration envelope and its decel-tercile taper are ASSEMBLED unchanged from the released `highSocRegen` block.
Support: a cell is `supported` at >= 200 logged seconds in the band and >= 10 drives on >= 5 days, otherwise `exploratory` (>= 5 drives) or `not shown`.
Known-answer control: the unsplit totals of the primary motored seconds must reproduce `lowSpeedDissipation` (ensemble over all drives), reported in `control`.
Modes: --extract (per-drive tallies to $TEMP, ~minutes) | --build (reads tallies, writes analyses/M847_soc_ceiling.json) | --splice (writes ONLY /socCeilingView and its stamp into summary_arrays.json, deep-diff asserted).
Usage: PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw python tools/m847_soc_ceiling.py --extract|--build|--splice"""
import copy, datetime, hashlib, json, os, pickle, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import project_paths as PP

TMP = os.environ.get("TEMP") or "/tmp"
SHIFT = int(os.environ.get("XT_M847_EDGE_SHIFT", "0"))
TALLY = os.path.join(TMP, "m847_tallies%s.pkl" % ("" if SHIFT == 0 else "_s%+d" % SHIFT))
OUT = os.path.join(ROOT, "analyses", "M847_soc_ceiling.json")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "socCeilingView"
EDGES0 = [0, 40, 50, 55, 60, 63, 66, 69, 72, 100.0001]
EDGES = [EDGES0[0]] + [e + SHIFT for e in EDGES0[1:-1]] + [EDGES0[-1]]       # +-1 point sensitivity (spec section 4); the default is the owner display bands
LABELS = ["<40", "40-50", "50-55", "55-60", "60-63", "63-66", "66-69", "69-72", "72-100"]
RPM_MOT, BOOST_MOT, LOAD_MAX, RPM_SIDE = 2000.0, -0.70, 8.0, 1400.0
MAX_FLAG_KW = 63.70
HOLD_S = 15
FLOOR_S, FLOOR_DRIVES, FLOOR_DAYS, FEW_DRIVES = 200, 10, 5, 5
NB, SEED = 4000, 42
CLASSES = ["warm", "shoulder", "cold"]


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def extract():
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    import engine_on_rule as R
    fl = drc.make_frame_loader()
    cmap = {'[BMS] HV State of charge (%)': 'soc', '[VCM] Vehicle Speed (km/h)': 'speed', 'Оберти двигуна (rpm)': 'rpm',
            'Розрахункове значення навантаження на двигун (%)': 'load', 'Розрахунковий наддув (bar)': 'boost'}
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
            ppi, era = None, None
            rawp = PP.resolve_raw_any(fn)      # M917: resolve_raw misses the compact key form (367 of 878 master keys), which silently dropped the power channel and the era
            if rawp and os.path.exists(rawp):
                hd = pd.read_csv(rawp, nrows=0, encoding="utf-8").columns
                pc = [c for pair in C._HDRM_PP_COLS.values() for c in pair[:1] if c in hd]
                if pc:
                    rw = pd.read_csv(rawp, usecols=lambda c: c in pc or c == "time", low_memory=False, encoding="utf-8")
                    ppi, era = C._hdrm_pp_series(rw, 0)
                    ppt = C._ft(rw["time"])
            d2 = df.rename(columns=cmap)
            g = d2.set_index(C._ft(d2["time"]))
            cols = [c for c in ("soc", "speed", "rpm", "load", "boost") if c in g.columns]
            x = g[cols].apply(pd.to_numeric, errors="coerce")
            if ppi is not None:
                ps = pd.Series(ppi.values, index=ppt.values).dropna()
                ps = ps[~ps.index.duplicated()]
                ps.index = ps.index + (g.index[0].normalize() - ps.index[0].normalize())      # the raw time column is time-of-day only; the cached frame anchors it at 1900-01-01
                ps = ps.resample("1s").mean()
            x = x.resample("1s").mean()
            if ppi is not None:
                x["pp"] = ps.reindex(x.index)
            x[[c for c in cols]] = x[[c for c in cols]].ffill(limit=3)
            if "pp" in x:
                x["pp"] = x["pp"].ffill(limit=HOLD_S)
            if "soc" not in x:
                rows[fn] = {"skipped": "no SoC channel"}; continue
            x = x[x["soc"].notna()]
            if len(x) < 120:
                rows[fn] = {"skipped": "fewer than 120 s with SoC"}; continue
            b = pd.cut(x["soc"].clip(0, 100), EDGES, right=False, labels=False)
            rec = np.zeros((len(LABELS), 7))     # sec, km, engineOnS(classified), motPrimaryS, motSideS, ppS, ppAtMaxS
            sp = x["speed"].fillna(0).clip(lower=0) if "speed" in x else pd.Series(0.0, index=x.index)
            rp = x["rpm"] if "rpm" in x else pd.Series(np.nan, index=x.index)
            ld = x["load"] if "load" in x else pd.Series(np.nan, index=x.index)
            bo = x["boost"] if "boost" in x else pd.Series(np.nan, index=x.index)
            cls_ok = rp.notna() & ld.notna() & bo.notna()
            eon = R.engine_on(rp) & cls_ok
            mp = (rp > RPM_MOT) & (bo < BOOST_MOT) & (ld < LOAD_MAX) & cls_ok
            ms = (rp > RPM_SIDE) & (bo < BOOST_MOT) & (ld < LOAD_MAX) & cls_ok
            pp = x["pp"] if "pp" in x else pd.Series(np.nan, index=x.index)
            for k in range(len(LABELS)):
                m = (b == k).to_numpy()
                if not m.any():
                    continue
                rec[k] = [m.sum(), float(sp[m].sum() / 3600.0), float(eon[m].sum()), float(mp[m].sum()), float(ms[m].sum()),
                          float(pp[m].notna().sum()), float((pp[m] >= MAX_FLAG_KW).sum())]
            rows[fn] = {"rec": rec, "era": era, "rawFound": bool(rawp and os.path.exists(rawp))}
        except Exception as e:                                                  # a drive that cannot be read contributes nothing and is counted
            rows[fn] = {"error": repr(e)[:120]}
    pickle.dump(rows, open(TALLY, "wb"))
    print("extracted", sum(1 for v in rows.values() if "rec" in v), "skipped", sum(1 for v in rows.values() if "skipped" in v), "errors", sum(1 for v in rows.values() if "error" in v), "shift", SHIFT)


def load_frame():
    import m646_cohort_contrast as M
    d = M.load()
    d = d[d["canon"] & (d["distance_km"] > 0)][["file", "date", "cohort", "strat2"]]
    return d


def boot_ratio(Nmat, Dmat, rng_idx):
    """Nmat, Dmat: days x ...; rng_idx: draws x days resample indices. Returns draws x ... ratios of sums."""
    n = Nmat[rng_idx].sum(1)
    dd = Dmat[rng_idx].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(dd > 0, n / dd, np.nan)


def build():
    T = pickle.load(open(TALLY, "rb"))
    d = load_frame()
    d = d[d["file"].isin([f for f, v in T.items() if "rec" in v])]
    nb = len(LABELS)
    # metric definitions: (numerator index, denominator index or 'km'), per 100 km scaled by 100
    metrics = {"motPrimaryPerEngineS": (3, 2, 1.0), "motSidecarPerEngineS": (4, 2, 1.0), "motPrimaryPer100km": (3, 1, 100.0), "motSidecarPer100km": (4, 1, 100.0), "ppAtMaxShare": (6, 5, 1.0)}
    ref_km = np.zeros(nb)
    for f in d["file"]:
        ref_km += T[f]["rec"][:, 1]
    ref_s = np.zeros(nb)
    for f in d["file"]:
        ref_s += T[f]["rec"][:, 2]
    res = {"cells": {}, "contrast": {}, "support": {}, "cellsByEra": {}, "contrastByEra": {}}
    def make_per(dd, rng):
        per = {}
        for c in CLASSES:
            sub = dd[dd["cohort"] == c]
            days = sorted(sub["date"].unique())
            di = {x: i for i, x in enumerate(days)}
            S = np.zeros((len(days), nb, 7)); drv = np.zeros((len(days), nb))
            for r in sub.itertuples():
                S[di[r.date]] += T[r.file]["rec"]
                drv[di[r.date]] += (T[r.file]["rec"][:, 0] > 0)
            per[c] = {"days": days, "S": S, "drv": drv, "n": len(sub), "idx": rng.integers(0, max(len(days), 1), size=(NB, max(len(days), 1)))}
        return per

    def cells_of(per, mset):
        out = {}
        for c in CLASSES:
            P = per[c]
            for k, lab in enumerate(LABELS):
                sec = float(P["S"][:, k, 0].sum()); ndrv = int(P["drv"][:, k].sum()); ndays = int((P["S"][:, k, 0] > 0).sum())
                status = "supported" if (sec >= FLOOR_S and ndrv >= FLOOR_DRIVES and ndays >= FLOOR_DAYS) else ("exploratory" if ndrv >= FEW_DRIVES and sec > 0 else "not shown")
                cell = {"band": lab, "class": c, "seconds": sec, "nDrives": ndrv, "nDays": ndays, "status": status}
                for mk in mset:
                    ni, di_, sc = metrics[mk]
                    num, den = P["S"][:, k, ni], P["S"][:, k, di_]
                    if den.sum() > 0 and status != "not shown":
                        pt = sc * num.sum() / den.sum()
                        dr = sc * boot_ratio(num[:, None], den[:, None], P["idx"])[:, 0]
                        ok = np.isfinite(dr)
                        cell[mk] = {"est": round(float(pt), 6), "ci95": [round(float(np.percentile(dr[ok], 2.5)), 6), round(float(np.percentile(dr[ok], 97.5)), 6)] if ok.mean() >= 0.975 else None}
                out.setdefault(c, {})[lab] = cell
        return out

    def contrast_of(per, cells, mset, wrefs):
        out = {}
        for c in ("shoulder", "cold"):
            sup = [k for k in range(nb) if cells[c][LABELS[k]]["status"] == "supported" and cells["warm"][LABELS[k]]["status"] == "supported"]
            for mk in mset:
                ni, di_, sc = metrics[mk]
                wref = wrefs.get(di_)
                if wref is None or not sup:
                    continue
                w = wref[sup] / wref[sup].sum()
                covered = float(wref[sup].sum() / wref.sum())

                def draw(cn):
                    P = per[cn]
                    num, den = P["S"][:, sup, ni], P["S"][:, sup, di_]
                    return sc * (boot_ratio(num, den, P["idx"]) * w).sum(1), sc * float((num.sum(0) / np.where(den.sum(0) > 0, den.sum(0), np.nan) * w).sum())
                dc, pc = draw(c); dw, pw = draw("warm")
                diff = dc - dw; ok = np.isfinite(diff)
                out.setdefault(c, {})[mk] = {"basesBands": [LABELS[k] for k in sup], "referenceMassCovered": round(covered, 4), "est": {c: round(pc, 6), "warm": round(pw, 6)}, "diff": round(pc - pw, 6),
                                             "ci95": [round(float(np.percentile(diff[ok], 2.5)), 6), round(float(np.percentile(diff[ok], 97.5)), 6)] if ok.mean() >= 0.975 else None,
                                             "weights": "distance (per 100 km), engine-seconds (per engine-second) or channel seconds (maximum share), pooled canonical-clean reference", "exploratory": bool(len(per[c]["days"]) < 10 or c == "cold")}
        return out

    mot_m = [m for m in metrics if m != "ppAtMaxShare"]
    per = make_per(d, np.random.default_rng(SEED))  # pooled scope: first consumer of its own seed-42 stream (draws unchanged)
    res["cells"] = cells_of(per, mot_m)
    res["contrast"] = contrast_of(per, res["cells"], mot_m, {2: ref_s, 1: ref_km})
    for c in CLASSES:
        res["support"][c] = {"nDrives": per[c]["n"], "nDays": len(per[c]["days"])}
    for e in ("hp", "kW"):
        de = d[d["file"].map(lambda f: T[f].get("era")) == e]
        pe = make_per(de, np.random.default_rng(SEED))  # M915: each era scope has its own fresh seed-42 stream
        ref_pp = np.zeros(nb)
        for f in de["file"]:
            ref_pp += T[f]["rec"][:, 5]
        ce = cells_of(pe, ["ppAtMaxShare"])
        res["cellsByEra"][e] = ce
        res["contrastByEra"][e] = contrast_of(pe, ce, ["ppAtMaxShare"], {5: ref_pp})
        res["support"]["era_" + e] = {c: {"nDrives": pe[c]["n"], "nDays": len(pe[c]["days"])} for c in CLASSES}

    # ---- Director R3 / R5 / R6 additions ----
    def std_contrast(Tx, strat=False):
        """standardised cold/shoulder minus warm on motPrimaryPerEngineS over cells (band[, route stratum]) supported in both classes; engine-second weights."""
        dx = d[d["file"].isin([f for f, v in Tx.items() if "rec" in v])]
        strata = sorted(dx["strat2"].dropna().unique()) if strat else [None]
        ns = len(strata)
        perx = {}
        r2 = np.random.default_rng(SEED)
        for c in CLASSES:
            sub = dx[dx["cohort"] == c]
            days = sorted(sub["date"].unique()); di = {x: i for i, x in enumerate(days)}
            S = np.zeros((len(days), nb * ns, 7)); drv = np.zeros((len(days), nb * ns))
            for r in sub.itertuples():
                si = strata.index(r.strat2) if strat else 0
                for k in range(nb):
                    S[di[r.date], k * ns + si] += Tx[r.file]["rec"][k]
                    drv[di[r.date], k * ns + si] += (Tx[r.file]["rec"][k, 0] > 0)
            perx[c] = {"S": S, "drv": drv, "days": days, "idx": r2.integers(0, max(len(days), 1), size=(NB, max(len(days), 1)))}
        def ok(c):
            P = perx[c]; sec = P["S"][:, :, 0].sum(0); nd = P["drv"].sum(0); ndy = (P["S"][:, :, 0] > 0).sum(0)
            return (sec >= FLOOR_S) & (nd >= FLOOR_DRIVES) & (ndy >= FLOOR_DAYS)
        wall = sum(perx[c]["S"][:, :, 2].sum(0) for c in CLASSES)
        out = {}
        for c in ("shoulder", "cold"):
            sup = np.where(ok(c) & ok("warm"))[0]
            if not len(sup):
                out[c] = None; continue
            w = wall[sup] / wall[sup].sum()
            def dr(cn):
                P = perx[cn]; num, den = P["S"][:, sup, 3], P["S"][:, sup, 2]
                return (boot_ratio(num, den, P["idx"]) * w).sum(1), float((num.sum(0) / np.where(den.sum(0) > 0, den.sum(0), np.nan) * w).sum())
            a, pa = dr(c); b, pb = dr("warm"); df_ = a - b; okk = np.isfinite(df_)
            out[c] = {"diff": round(pa - pb, 6), "ci95": [round(float(np.percentile(df_[okk], 2.5)), 6), round(float(np.percentile(df_[okk], 97.5)), 6)] if okk.mean() >= 0.975 else None,
                      "nCellsUsed": int(len(sup)), "referenceMassCovered": round(float(wall[sup].sum() / wall.sum()), 4)}
        return out
    res["sensitivity"] = {"routeStratified": {"strata": "urban / non-urban (M646 collapse of drive_type)", "primaryPerEngineS": std_contrast(T, strat=True)}}
    for sh in (-1, 1):
        pth = os.path.join(TMP, "m847_tallies_s%+d.pkl" % sh)
        if os.path.exists(pth):
            res["sensitivity"]["edgeShift%+d" % sh] = {"edges": [e + sh for e in EDGES0[1:-1]], "primaryPerEngineS": std_contrast(pickle.load(open(pth, "rb")))}
        else:
            res["sensitivity"]["edgeShift%+d" % sh] = "not computed"
    # raw (unstandardised) in-band-pooled contrast and the share of the standardised difference contributed by each band
    raw, share = {}, {}
    for c in ("shoulder", "cold"):
        def pooled(cn):
            P = per[cn]; num, den = P["S"][:, :, 3].sum(1), P["S"][:, :, 2].sum(1)
            return boot_ratio(num[:, None], den[:, None], P["idx"])[:, 0], float(num.sum() / den.sum())
        a, pa = pooled(c); b, pb = pooled("warm"); df_ = a - b; okk = np.isfinite(df_)
        raw[c] = {"est": {c: round(pa, 6), "warm": round(pb, 6)}, "diff": round(pa - pb, 6), "ci95": [round(float(np.percentile(df_[okk], 2.5)), 6), round(float(np.percentile(df_[okk], 97.5)), 6)]}
        x = res["contrast"].get(c, {}).get("motPrimaryPerEngineS")
        if x:
            sup = [LABELS.index(b_) for b_ in x["basesBands"]]
            w = ref_s[sup] / ref_s[sup].sum()
            contrib = {}
            for wi, k in zip(w, sup):
                e1 = res["cells"][c][LABELS[k]].get("motPrimaryPerEngineS", {}).get("est"); e0 = res["cells"]["warm"][LABELS[k]].get("motPrimaryPerEngineS", {}).get("est")
                contrib[LABELS[k]] = None if e1 is None or e0 is None else round(float(wi * (e1 - e0)), 6)
            tot = sum(v for v in contrib.values() if v is not None)
            share[c] = {"contributionByBand": contrib, "total": round(tot, 6), "band72to100Share": round(contrib["72-100"] / tot, 4) if tot and contrib.get("72-100") is not None else None}
    res["rawContrast"] = {"definition": "unstandardised pooled ratio of sums over all bands, per class, day-clustered bootstrap (class-stratified)", "primaryPerEngineS": raw}
    res["bandContribution"] = {"definition": "weight x (class estimate minus warm estimate) per supported band, point estimates, primary per engine-second", "byClass": share}
    skipped = {f: v["skipped"] for f, v in T.items() if "skipped" in v}
    dmf = pd.read_csv("drive_master.csv", usecols=["file"], low_memory=False)["file"].tolist()
    res["coverage"] = {"nDrivesMaster": len(dmf), "nTallied": int(sum(1 for v in T.values() if "rec" in v)), "nSkipped": len(skipped), "skipped": skipped, "notInFrameStore": sorted(set(dmf) - set(T)),
                       "nRawUnresolved": int(sum(1 for v in T.values() if "rec" in v and v.get("rawFound") is False))}
    assert res["coverage"]["nRawUnresolved"] == 0, "M917: tallied drives whose raw file was not found: %s" % [f for f, v in T.items() if "rec" in v and v.get("rawFound") is False][:5]
    # known-answer control: unsplit primary motored seconds vs the released lowSpeedDissipation (classified-second basis differs: report both)
    A = json.load(open(ARR, encoding="utf-8"))
    tot = float(sum(T[f]["rec"][:, 3].sum() for f in d["file"]))
    all_tot = float(sum(v["rec"][:, 3].sum() for v in T.values() if "rec" in v))
    res["control"] = {"motoredSecondsAllDrives": all_tot, "motoredSecondsCanonicalClean": tot, "lowSpeedDissipationTotalMotoredS": A["lowSpeedDissipation"]["energy"]["totalMotoredS"],
                      "reproducesReleased": bool(round(all_tot) == A["lowSpeedDissipation"]["energy"]["totalMotoredS"]), "nDrivesWithTally": int(sum(1 for v in T.values() if "rec" in v)), "nDrivesError": int(sum(1 for v in T.values() if "error" in v))}
    # assembled regeneration block (unchanged)
    H = A["highSocRegen"]
    res["regenAssembled"] = {"source": "highSocRegen (released, unchanged)", "envelopeBySoc": H.get("envelopeBySoc"), "declineByStratum": H.get("declineByStratum") or H.get("conditionControlledQuantiles"), "thin": H.get("thin")}
    res["deviations"] = {
        "H1": "the pre-registered cell (warm class, kW era, SoC 72-100) has too few drives and days to estimate (not estimable at support); the shoulder kW-era 72-100 cell is an ordinary table cell, not a substitute headline",
        "H2": "regen P50 with an interval for 69-72 versus 72-100 was not computed in M847: the released highSocRegen envelope (point medians, no interval) is shown unchanged; no new interval is claimed",
        "hpConversion": "hp-era possible-power rows are not audited at the released hp conversion factor (the blind audit used 0.7457; the pipeline uses the metric factor)",
        "coverage": "the tally covers drives with a SoC channel and at least 120 s; skipped drives are listed under coverage"}
    res.update({"milestone": "M847", "spec": "analyses/M847_spec.md", "specSha256": sha("analyses/M847_spec.md"), "masterMd5": md5("drive_master.csv"), "bands": LABELS, "metrics": {k: list(v) for k, v in metrics.items()},
                "method": "day-clustered percentile bootstrap, seed 42, 4000 draws, stratified by class (not paired), one fresh seed-42 stream per scope (pooled, hp era, kW era; M915); contrast bands are the bands supported in both classes on the observed data, held fixed across draws (support is not re-evaluated per draw); engine-on rpm > 400 (engine_on_rule); logged maximum flag input possible power >= 63.70 kW in both eras",
                "label": "difference between thermal classes (season, route, load, SoC ceiling and period move together), never a temperature effect; SoC band is a mediator: matched bands estimate the difference at a given SoC, not the total difference; Cold exploratory"})
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({"control": res["control"], "support": res["support"]}, default=float))


def splice():
    R = json.load(open(OUT, encoding="utf-8"))
    A = json.load(open(ARR, encoding="utf-8"))
    old = copy.deepcopy(A)
    keep = (A.get(KEY) or {}).get("decimationBracket")                       # M880: the one-shot bracket leaf survives a re-splice of the block (carried, keyed to its own basis stamp)
    A[KEY] = {"_provenance": "GENERATED by tools/m847_soc_ceiling.py (M847). Do not hand-edit.", **{k: R[k] for k in ("spec", "specSha256", "masterMd5", "bands", "metrics", "method", "label", "cells", "contrast", "cellsByEra", "contrastByEra", "support", "control", "sensitivity", "rawContrast", "bandContribution", "coverage", "deviations", "regenAssembled")}}
    st = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
    st.update(corpusHash=md5("drive_master.csv"), generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M847: computed by tools/m847_soc_ceiling.py from per-drive frame tallies; carried at ingestion until a stage is added")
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
