"""M823 Phase 0 (analyses/M823_spec.md Rev 2): coverage, channel sampling, plateau census and futility quantities for the merged BMS possible-power / regeneration chart.
COUNTS ONLY: no recovery, no ratio of sums, no outcome statistic is computed. Read-only on raw_only/, drive_master.csv and regen_cache/. Run-once lock: refuses to overwrite its output.
Output: analyses/M823_phase0.json.   Usage: python tools/m823_phase0.py [--out PATH]

Definitions frozen by the spec (Rev 2):
- era = header label of the input possible power channel ((kW) preferred if both; (hp) converted with 0.73549875; the (Short) (hp) variant is not used); stratum = fast / slow / unknown from ev_rpm_dt_med_s (< 1.0 s fast).
- kept intervals = v2 intervals that are not trimmed (the estimation population of the v2 cache, variant base); KE weight = sum of iv_dv2 (the speed-squared change, proportional to KE per mass; no assumed mass needed for a share).
- state of an interval: ON if every held input-power sample in it is at or above the era threshold, BELOW if any is below, NONE if no sample is held (age rule). Held sample at the interval start = latest sample not older than AGE seconds (primary 30 s; sensitivities 10 s and 60 s) plus every sample inside (t0, t0 + dt].
- threshold per era (frozen from the census): the era's modal plateau minus one era quantisation step (the step = median over files of the smallest positive difference between distinct values); the Part A flag 63.70 kW is computed as a sensitivity.
- cell = era x stratum x pack-temperature bin x SoC band (the ladder band 55 to 66 % is the Part B band); supported = both states with n >= 200 intervals, >= 10 drives and >= 5 days.
"""
import argparse, collections, hashlib, json, os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
HP_TO_KW = 0.73549875
AGES = (30.0, 10.0, 60.0)
MIN_N, MIN_DRIVES, MIN_DAYS = 200, 10, 5
KE_FLOOR_SHARE = 0.02
REGISTERED_MASTER = "d514d6009d6d9a0a168ad4fb09b9bb98"
COLS = {"kW": "[BMS] Input possible power (kW)", "hp": "[BMS] Input possible power (hp)", "short": "[BMS] Input possible power (Short) (hp)"}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def read_channel(path):
    """Returns (era or None, t_s array, kW values array) on the time basis of the v2 cache (seconds from the first finite sample time of the file)."""
    import compute_summary_arrays as C
    h = pd.read_csv(path, nrows=0, encoding="utf-8-sig").columns.str.strip().tolist()
    era = "kW" if COLS["kW"] in h else ("hp" if COLS["hp"] in h else None)
    if era is None:
        return ("short" if COLS["short"] in h else None), None, None
    d = pd.read_csv(path, usecols=lambda c: c.strip() in ("time", COLS[era]), encoding="utf-8-sig")
    d.columns = [c.strip() for c in d.columns]
    tt = C._ft(d["time"], mixed=True)
    ns = tt.values.astype("datetime64[ns]").astype("int64")
    fin = np.isfinite(ns.astype(float)) & (tt.notna().values)
    t_s = (ns - ns[fin].min()) / 1e9
    v = pd.to_numeric(d[COLS[era]], errors="coerce").values.astype(float)
    ok = fin & np.isfinite(v)
    v = v[ok]; t = t_s[ok]
    if era == "hp":
        v = v * HP_TO_KW
    o = np.argsort(t, kind="stable")
    return era, t[o], v[o]


def classify(t0, t1, st, sv, thr, age):
    """ON / BELOW / NONE for one interval [t0, t1]."""
    i0 = np.searchsorted(st, t0, side="right") - 1          # latest sample at or before t0
    vals = []
    if i0 >= 0 and t0 - st[i0] <= age:
        vals.append(sv[i0])
    a = np.searchsorted(st, t0, side="right"); b = np.searchsorted(st, t1, side="right")
    vals.extend(sv[a:b])
    if not vals:
        return 2
    return 1 if min(vals) < thr - 1e-9 else 0              # 0 ON, 1 BELOW, 2 NONE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M823_phase0.json"))
    ap.add_argument("--limit", type=int, default=0, help="smoke test on the first N drives (output must go to a scratch path)")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("run-once lock: %s exists (the first output is kept)" % a.out)
    import regen_v2_cache as K
    import compute_summary_arrays as C
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    if md5 != REGISTERED_MASTER:
        sys.exit("STOP master MD5 %s differs from the registered master" % md5)
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    if a.limit:
        if os.path.abspath(a.out).startswith(os.path.join(ROOT, "analyses")):
            sys.exit("--limit output must go outside analyses/")
        dm = dm.head(a.limit)
    files = list(dm["file"]); n_dm = len(files)
    rawdir = K.raw_dir()
    # 1) channel per drive
    chan = {}; recon = collections.Counter(); gaps = {"kW": [], "hp": []}; fmax = {"kW": [], "hp": []}; steps = {"kW": [], "hp": []}; modal = {"kW": collections.Counter(), "hp": collections.Counter()}
    nsamp = {"kW": [], "hp": []}
    for fn in files:
        p = os.path.join(rawdir, fn)
        if not os.path.exists(p):
            recon["noRawFile"] += 1; continue
        era, t, v = read_channel(p)
        if era in (None,):
            recon["noChannel"] += 1; continue
        if era == "short":
            recon["onlyShortVariant"] += 1; continue
        if len(t) < 2:
            recon["channelTooFew"] += 1; continue
        recon["channel_" + era] += 1
        chan[fn] = (era, t, v)
        d = np.diff(t); gaps[era].append(d[d > 0])
        vm = float(np.max(v)); fmax[era].append(vm); nsamp[era].append(int(len(v)))
        u = np.unique(np.round(v, 6)); ud = np.diff(u)
        if len(ud):
            steps[era].append(float(np.min(ud[ud > 1e-9])) if (ud > 1e-9).any() else np.nan)
        modal[era][round(vm, 4)] += 1
    accounted = sum(recon.values())
    # 2) era census and frozen thresholds
    census = {}; thr = {}
    for e in ("kW", "hp"):
        g = np.concatenate(gaps[e]) if gaps[e] else np.array([])
        st = float(np.nanmedian(steps[e])) if steps[e] else None
        plateau = max(modal[e].items(), key=lambda kv: kv[1])[0] if modal[e] else None
        census[e] = {"nDrives": len(fmax[e]), "samplesPerDrive": {"min": int(min(nsamp[e])) if nsamp[e] else None, "median": float(np.median(nsamp[e])) if nsamp[e] else None, "max": int(max(nsamp[e])) if nsamp[e] else None},
                     "sampleGapS": {"p50": float(np.percentile(g, 50)), "p90": float(np.percentile(g, 90)), "p99": float(np.percentile(g, 99)), "shareAbove10s": float((g > 10).mean()), "shareAbove30s": float((g > 30).mean()), "shareAbove60s": float((g > 60).mean())} if g.size else None,
                     "perFileMaximumKwModes": [[k, v] for k, v in modal[e].most_common(6)], "modalPlateauKw": plateau, "quantisationStepKw": st}
        thr[e] = (plateau - st) if (plateau is not None and st is not None) else None
    # 3) intervals
    T, hdrs = K.load(files, variant="base", with_off=False)
    drive = T["drive"]; kept = ~T["iv_trimmed"]
    fi = {fn: i for i, fn in enumerate(files)}
    cad = dm["ev_rpm_dt_med_s"].map(lambda x: "unknown" if not np.isfinite(x) else ("fast" if x < 1.0 else "slow")).values
    days = dm["date"].astype(str).str[:10].values
    tb = C.REGEN_TEMP_BINS
    tpack = T["iv_tpack"]; soc = T["iv_soc"]; dv2 = T["iv_dv2"]
    tidx = np.full(len(tpack), -1)
    for j, (lo, hi, _) in enumerate(tb):
        tidx[np.isfinite(tpack) & (tpack >= lo) & (tpack < hi)] = j
    soc_band = np.where(np.isfinite(soc) & (soc >= 55) & (soc < 66), 1, 0)
    def run_age(age, thr_map):
        state = np.full(len(drive), -1, dtype=np.int8)      # -1: drive without channel
        for fn, (era, t, v) in chan.items():
            di = fi[fn]; m = np.where((drive == di) & kept)[0]
            if not m.size or thr_map[era] is None:
                continue
            t0 = T["iv_t0"][m]; t1 = t0 + T["iv_dt"][m]
            state[m] = [classify(a_, b_, t, v, thr_map[era], age) for a_, b_ in zip(t0, t1)]
        return state
    thr_main = dict(thr)
    state = run_age(AGES[0], thr_main)
    era_of = np.array([chan[files[d]][0] if files[d] in chan else "none" for d in drive])
    cad_of = cad[drive]; day_of = days[drive]
    def tally(state_, mask):
        out = {}
        tot_ke = {}
        for e in ("kW", "hp"):
            for s in ("fast", "slow", "unknown"):
                m_es = mask & (era_of == e) & (cad_of == s) & (state_ >= 0)
                if not m_es.any():
                    continue
                ke = float(np.nansum(dv2[m_es])); rec = {"nIntervalsKept": int(m_es.sum()), "nDrives": int(len(set(drive[m_es]))), "nDays": int(len(set(day_of[m_es]))), "KEtotal_v2": ke, "states": {}}
                for nm, code in (("ON", 0), ("BELOW", 1), ("NONE", 2)):
                    m = m_es & (state_ == code)
                    rec["states"][nm] = {"nIntervals": int(m.sum()), "nDrives": int(len(set(drive[m]))), "nDays": int(len(set(day_of[m]))), "KEshare": (float(np.nansum(dv2[m])) / ke if ke else None)}
                ke_st = float(np.nansum(dv2[m_es & (state_ < 2)]))
                rec["BELOW_KEshareOfIntervalsWithState"] = (float(np.nansum(dv2[m_es & (state_ == 1)])) / ke_st) if ke_st else None
                out["%s|%s" % (e, s)] = rec
        return out
    main_tab = tally(state, kept)
    # futility per era x stratum
    fut = {}
    for k, r in main_tab.items():
        b = r["states"]["BELOW"]
        fut[k] = {"belowKEshare": r["BELOW_KEshareOfIntervalsWithState"], "belowDays": b["nDays"], "passesKEfloor": bool(r["BELOW_KEshareOfIntervalsWithState"] is not None and r["BELOW_KEshareOfIntervalsWithState"] >= KE_FLOOR_SHARE), "passesDaysFloor": bool(b["nDays"] >= MIN_DAYS)}
        fut[k]["futile"] = not (fut[k]["passesKEfloor"] and fut[k]["passesDaysFloor"])
    # cells: era x stratum x temperature bin at the ladder band 55-66 (primary) and at all SoC (information)
    cells = {}
    for band_name, bmask in (("soc55to66", soc_band == 1), ("allSoc", np.ones(len(soc), bool))):
        rows = []
        for e in ("kW", "hp"):
            for s in ("fast", "slow", "unknown"):
                for j, (_, _, lab) in enumerate(tb):
                    m = kept & bmask & (era_of == e) & (cad_of == s) & (tidx == j) & (state >= 0)
                    if not m.any():
                        continue
                    on = m & (state == 0); be = m & (state == 1)
                    sup = lambda mm: bool(mm.sum() >= MIN_N and len(set(drive[mm])) >= MIN_DRIVES and len(set(day_of[mm])) >= MIN_DAYS)
                    rows.append({"era": e, "stratum": s, "tempBin": lab, "ON": {"n": int(on.sum()), "drives": int(len(set(drive[on]))), "days": int(len(set(day_of[on])))}, "BELOW": {"n": int(be.sum()), "drives": int(len(set(drive[be]))), "days": int(len(set(day_of[be])))}, "NONE": int((m & (state == 2)).sum()), "supportedBothStates": bool(sup(on) and sup(be))})
        cells[band_name] = {"cells": rows, "nSupportedCellsBothStates": int(sum(r["supportedBothStates"] for r in rows))}
    # sensitivities: ages and the Part A flag threshold
    sens = {}
    for age in AGES[1:]:
        t_ = tally(run_age(age, thr_main), kept)
        sens["age%ds" % int(age)] = {k: {"belowKEshare": r["BELOW_KEshareOfIntervalsWithState"], "nBelow": r["states"]["BELOW"]["nIntervals"], "nNone": r["states"]["NONE"]["nIntervals"]} for k, r in t_.items()}
    t_a = tally(run_age(AGES[0], {"kW": 63.70, "hp": 63.70}), kept)
    sens["partAFlag63.70kW"] = {k: {"belowKEshare": r["BELOW_KEshareOfIntervalsWithState"], "nBelow": r["states"]["BELOW"]["nIntervals"]} for k, r in t_a.items()}
    n_sup = cells["soc55to66"]["nSupportedCellsBothStates"]
    all_futile = bool(fut) and all(v["futile"] for v in fut.values())
    decision = ("STOP: Part B is not drawn (%s)" % ("futility gate fails in every era x stratum" if all_futile else "fewer than two supported cells with both states at SoC 55 to 66 %")) if (all_futile or n_sup < 2) else "PASS: Phase 1 may proceed"
    rec = {"spec": "analyses/M823_spec.md Rev 2", "specSha256": sha("analyses/M823_spec.md"), "scriptSha256": sha("tools/m823_phase0.py"), "masterMd5": md5, "countsOnly": True,
           "reconciliation": {"driveMasterRows": n_dm, "accounted": int(accounted), "closes": bool(accounted == n_dm), "byCategory": dict(recon)},
           "channelCensus": census, "frozenThresholdKw": thr, "partAFlagKw": 63.70, "agePrimaryS": AGES[0], "kept": {"nIntervalsAllDrives": int(kept.sum())},
           "eraStratum": main_tab, "futility": fut, "cells": cells, "sensitivities": sens, "decision": decision}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1, default=float)
    print(json.dumps({"reconciliation": rec["reconciliation"], "frozenThresholdKw": thr, "decision": decision, "nSupportedCells55to66": n_sup}, indent=1))
    for k, v in fut.items():
        print(k, v)


if __name__ == "__main__":
    main()
