#!/usr/bin/env python3
"""M825 (analyses/M823_spec.md Rev 2, Phase 1; stage MF merged with Wave E): the apparent KE recovery of braking intervals ON versus BELOW the BMS-reported input-power plateau.

Additive top-level payload block `bmsRegenState` (+ artifact stamp). Displayed on the Thermal tab since M998 (analyses/M998_director_decision.json). Association only, no on-minus-below difference anywhere.
Per-drive sidecar cache `bms_regen_cache/` keyed by the raw-file SHA-256 and the extractor closure hash holds the channel samples (era, seconds on the v2 cache time basis, kW values); the audited v2 cache
(`regen_cache/`) is read-only and every v2 block stays byte-identical (the splice refuses otherwise). Estimates reuse tools/regen_v2_agg.Cohort (same ratio of sums, day-clustered bootstrap seed 42, 4000 draws,
support floors n >= 200, >= 10 drives, >= 5 days); the ON and BELOW states of one era x stratum share the SAME day-resample draws (one Cohort per era x stratum).
Definitions frozen by the spec (Rev 2, Phase 0 record analyses/M823_phase0.json): era = header label of the input possible power channel ((kW) preferred, (hp) x 0.73549875, the (Short) variant unused); stratum = fast / slow /
unknown by ev_rpm_dt_med_s (< 1.0 s fast); threshold 63.5 kW in both eras (modal plateau minus one 0.25 kW step); age rule 30 s (10 s and 60 s sensitivities, counts only); Part B band = SoC 55 to 66 %;
interval state ON if every held sample is at or above the threshold, BELOW if any is below, NONE if no sample is held.
Usage: python tools/m825_bms_regen_state.py [--dry-run] [--out PATH] [--raw-dir DIR]"""
import collections, copy, datetime, hashlib, json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)

SPEC = "analyses/M823_spec.md"
SPEC_VERSION = "Rev 2"
METHOD_VERSION = "M825-r1"
HP_TO_KW = 0.73549875
THRESHOLD_KW = {"kW": 63.5, "hp": 63.5}          # frozen by the spec from the Phase 0 census (modal plateau minus one step)
FROZEN_PLATEAU_KW, FROZEN_STEP_KW = 63.75, 0.25
PART_A_FLAG_KW = 63.70
AGE_S = 30.0
AGE_SENS = (10.0, 60.0)
KE_FLOOR_SHARE, MIN_DAYS_BELOW = 0.02, 5
SOC_LO, SOC_HI = 55.0, 66.0
ERAS = ("kW", "hp")
STRATA = ("fast", "slow", "unknown")
COLS = {"kW": "[BMS] Input possible power (kW)", "hp": "[BMS] Input possible power (hp)", "short": "[BMS] Input possible power (Short) (hp)"}
CACHE_DIR = os.path.join(ROOT, "bms_regen_cache")
STATE_NAMES = ("ON", "BELOW")


def read_channel(path):
    """(era or 'short' or None, t_s, kW values) on the time basis of the v2 cache: seconds from the first finite sample time of the file, sorted."""
    import compute_summary_arrays as C
    h = pd.read_csv(path, nrows=0, encoding="utf-8-sig").columns.str.strip().tolist()
    era = "kW" if COLS["kW"] in h else ("hp" if COLS["hp"] in h else None)
    if era is None:
        return ("short" if COLS["short"] in h else None), None, None
    d = pd.read_csv(path, usecols=lambda c: c.strip() in ("time", COLS[era]), encoding="utf-8-sig")
    d.columns = [c.strip() for c in d.columns]
    tt = C._ft(d["time"], mixed=True)
    ns = tt.values.astype("datetime64[ns]").astype("int64")
    fin = tt.notna().values
    t_s = (ns - ns[fin].min()) / 1e9
    v = pd.to_numeric(d[COLS[era]], errors="coerce").values.astype(float)
    ok = fin & np.isfinite(v)
    v = v[ok]; t = t_s[ok]
    if era == "hp":
        v = v * HP_TO_KW
    o = np.argsort(t, kind="stable")
    return era, t[o], v[o]


def classify(t0, t1, st, sv, thr, age):
    """0 ON, 1 BELOW, 2 NONE for the interval [t0, t1]: the held sample at t0 (latest sample not older than `age` seconds) plus every sample in (t0, t1]."""
    i0 = np.searchsorted(st, t0, side="right") - 1
    vals = []
    if i0 >= 0 and t0 - st[i0] <= age:
        vals.append(sv[i0])
    a = np.searchsorted(st, t0, side="right"); b = np.searchsorted(st, t1, side="right")
    vals.extend(sv[a:b])
    if not vals:
        return 2
    return 1 if min(vals) < thr - 1e-9 else 0


def _extractor_hash():
    import dep_hash
    import compute_summary_arrays as C
    return dep_hash.closure_hash([read_channel, classify], modules=(C,), extra={"method": METHOD_VERSION, "hpToKw": HP_TO_KW})[:16]


def _sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def _cache_path(sha, ext_hash):
    return os.path.join(CACHE_DIR, "%s_%s.npz" % (sha, ext_hash))


def corpus_channels(raw_dir, files, verbose=False):
    """Sidecar cache: {file: (era, t, v)} for drives with a usable channel; counts of the others. Keyed by raw SHA-256 and the extractor closure hash."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    eh = _extractor_hash()
    chan, recon, nnew = {}, collections.Counter(), 0
    for fn in files:
        p = os.path.join(raw_dir, fn)
        if not os.path.isfile(p):
            recon["noRawFile"] += 1; continue
        cp = _cache_path(_sha_file(p), eh)
        if os.path.isfile(cp):
            z = np.load(cp, allow_pickle=False); era = str(z["era"]); t, v = z["t"], z["v"]
        else:
            era, t, v = read_channel(p); nnew += 1
            np.savez_compressed(cp, era=np.array(era if era else ""), t=t if t is not None else np.zeros(0), v=v if v is not None else np.zeros(0))
            era = era or ""
        if era in ("", "None"):
            recon["noChannel"] += 1; continue
        if era == "short":
            recon["onlyShortVariant"] += 1; continue
        if len(t) < 2:
            recon["channelTooFew"] += 1; continue
        recon["channel_" + era] += 1
        chan[fn] = (era, t, v)
    if verbose:
        print(json.dumps({"extractedNew": nnew, "withChannel": len(chan), "extractorHash": eh}))
    return chan, dict(recon), eh


def census(chan):
    """Plateau and quantisation-step census per era (checked against the frozen values; a difference stops the block)."""
    out = {}
    for e in ERAS:
        mx = collections.Counter(); steps = []
        for fn, (era, t, v) in chan.items():
            if era != e:
                continue
            mx[round(float(np.max(v)), 4)] += 1
            u = np.unique(np.round(v, 6)); ud = np.diff(u)
            if (ud > 1e-9).any():
                steps.append(float(np.min(ud[ud > 1e-9])))
        plateau = max(mx.items(), key=lambda kv: kv[1])[0] if mx else None
        step = float(np.median(steps)) if steps else None
        out[e] = {"nDrives": int(sum(mx.values())), "modalPlateauKw": plateau, "quantisationStepKw": step,
                  "matchesFrozen": bool(plateau is not None and step is not None and abs(plateau - FROZEN_PLATEAU_KW) < 1e-6 and abs(step - FROZEN_STEP_KW) < 1e-6)}
    return out


def interval_states(T, files, chan, thr, age):
    """Per-interval state array over the stacked v2 tables T: -1 no channel, 0 ON, 1 BELOW, 2 NONE (only non-trimmed intervals are classified)."""
    drive = T["drive"]; kept = ~T["iv_trimmed"]
    fi = {fn: i for i, fn in enumerate(files)}
    state = np.full(len(drive), -1, dtype=np.int8)
    order = np.argsort(drive, kind="stable"); ds = drive[order]
    for fn, (era, t, v) in chan.items():
        di = fi.get(fn)
        if di is None:
            continue
        lo = np.searchsorted(ds, di, side="left"); hi = np.searchsorted(ds, di, side="right")
        m = order[lo:hi]; m = m[kept[m]]
        if not m.size:
            continue
        t0 = T["iv_t0"][m]; t1 = t0 + T["iv_dt"][m]
        state[m] = [classify(a, b, t, v, thr[era], age) for a, b in zip(t0, t1)]
    return state


def _cell(c):
    return {k: c.get(k) for k in ("n", "nPlateau", "drives", "days", "eff", "ci95", "precisionHalfWidth", "massRange", "status", "flagAbove100") if k in c}


def build_block(dm, T, files, chan, recon, md5, extractor_hash, script_sha):
    import regen_v2_agg as G
    import compute_summary_arrays as C
    cen = census(chan)
    cad = dm["ev_rpm_dt_med_s"].map(lambda x: "unknown" if not np.isfinite(x) else ("fast" if x < 1.0 else "slow")).values
    days_all = dm["date"].astype(str).str[:10].values
    drive = T["drive"]; kept = ~T["iv_trimmed"]
    era_of_drive = np.array([chan[f][0] if f in chan else "none" for f in files])
    state = interval_states(T, files, chan, THRESHOLD_KW, AGE_S)
    era_i = era_of_drive[drive]; cad_i = cad[drive]; day_i = days_all[drive]
    dv2 = T["iv_dv2"]; soc = T["iv_soc"]
    in_band = np.isfinite(soc) & (soc >= SOC_LO) & (soc < SOC_HI)
    tb = G.temp_bins(); tlabels = [x[2] for x in tb]
    hold = G.protocol_hold()
    block_es = {}
    for e in ERAS:
        for s in STRATA:
            m_es = kept & (era_i == e) & (cad_i == s) & (state >= 0)
            if not m_es.any():
                continue
            ke = float(np.nansum(dv2[m_es])); ke_st = float(np.nansum(dv2[m_es & (state < 2)]))
            cov = {"nIntervalsKept": int(m_es.sum()), "nDrives": int(len(set(drive[m_es]))), "nDays": int(len(set(day_i[m_es]))), "keWeightTotal": ke, "states": {}}
            for nm, code in (("ON", 0), ("BELOW", 1), ("NONE", 2)):
                mm = m_es & (state == code)
                cov["states"][nm] = {"nIntervals": int(mm.sum()), "nDrives": int(len(set(drive[mm]))), "nDays": int(len(set(day_i[mm]))), "keShare": (float(np.nansum(dv2[mm])) / ke if ke else None)}
            below_share = (float(np.nansum(dv2[m_es & (state == 1)])) / ke_st) if ke_st else None
            below_days = cov["states"]["BELOW"]["nDays"]
            futile = not (below_share is not None and below_share >= KE_FLOOR_SHARE and below_days >= MIN_DAYS_BELOW)
            rec = {"coverage": cov, "belowKeShareOfIntervalsWithState": below_share, "futility": {"belowKeShare": below_share, "belowDays": below_days, "keFloorShare": KE_FLOOR_SHARE, "daysFloor": MIN_DAYS_BELOW, "futile": bool(futile)}}
            if futile:
                rec["status"] = "channel uninformative here"
            else:
                mask_drive = (era_of_drive == e) & (cad == s)
                row_mask = (era_i == e) & (cad_i == s) & in_band & ((state == 0) | (state == 1))
                co = G.Cohort(T, dm, mask_drive, "%s|%s" % (e, s), row_mask=row_mask, hold_from=hold)
                st_k = state[co.keep]
                cells = {}
                for nm, code in (("ON", 0), ("BELOW", 1)):
                    cells[nm] = co.cell_block("temperature", (st_k == code))
                bins = {}
                for lab in tlabels:
                    on, be = cells["ON"].get(lab, {"n": 0, "status": "empty"}), cells["BELOW"].get(lab, {"n": 0, "status": "empty"})
                    if on.get("n", 0) + be.get("n", 0) == 0:
                        continue
                    bins[lab] = {"ON": _cell(on), "BELOW": _cell(be), "bothSupported": bool(on.get("status") == "supported" and be.get("status") == "supported")}
                rec["status"] = "computed"
                rec["partB"] = {"socBandPct": [SOC_LO, SOC_HI], "nDaysOwn": int(co.D), "bootstrap": {"draws": G.B_DRAWS, "seed": G.SEED, "interval": "95% percentile, calendar day = cluster, ON and BELOW share the draws"}, "byTempBin": bins,
                                "nSupportedBothStates": int(sum(1 for b in bins.values() if b["bothSupported"]))}
            block_es["%s|%s" % (e, s)] = rec
    n_sup = int(sum(r.get("partB", {}).get("nSupportedBothStates", 0) for r in block_es.values()))
    all_futile = bool(block_es) and all(r["futility"]["futile"] for r in block_es.values())
    cen_ok = all(v["matchesFrozen"] for v in cen.values() if v["nDrives"])
    decision = ("channel census differs from the frozen plateau or step: Director ruling needed, nothing drawn" if not cen_ok else
                ("Part B not drawn: futility gate fails in every era x stratum" if all_futile else
                 ("Part B not drawn: fewer than two supported cells with both states at SoC 55 to 66 %" if n_sup < 2 else "Part B has at least two supported cells")))
    sens = {}
    for age in AGE_SENS:
        st2 = interval_states(T, files, chan, THRESHOLD_KW, age)
        sens["age%ds" % int(age)] = {k: {"nBelow": int((kept & (era_i == k.split("|")[0]) & (cad_i == k.split("|")[1]) & (st2 == 1)).sum()), "nNone": int((kept & (era_i == k.split("|")[0]) & (cad_i == k.split("|")[1]) & (st2 == 2)).sum())} for k in block_es}
    st3 = interval_states(T, files, chan, {"kW": PART_A_FLAG_KW, "hp": PART_A_FLAG_KW}, AGE_S)
    sens["partAFlag%.2fkW" % PART_A_FLAG_KW] = {k: {"nBelow": int((kept & (era_i == k.split("|")[0]) & (cad_i == k.split("|")[1]) & (st3 == 1)).sum())} for k in block_es}
    return {"spec": SPEC, "specVersion": SPEC_VERSION, "methodVersion": METHOD_VERSION, "display": "shown (Thermal tab; M998 blind audit and Director ruling; bins with both states supported only)",
            "label": "BMS-reported possible input power (logged / app-calculated by the Car Scanner ELM OBD2 app) and the cadence-stratified native apparent KE recovery (estimated per-drive car mass) of braking intervals on versus below its logged plateau; association only, not a temperature effect, no limit claim",
            "definitions": {"supportFloor": {"intervals": 200, "drives": 10, "days": 5}, "thresholdKw": THRESHOLD_KW, "thresholdBasis": "modal per-file plateau 63.75 kW minus one quantisation step 0.25 kW (analyses/M823_phase0.json)", "ageRuleS": AGE_S, "ageSensitivitiesS": list(AGE_SENS), "partAFlagKw": PART_A_FLAG_KW,
                            "state": "ON: every held sample at or above the threshold; BELOW: any held sample below it; NONE: no sample held within the age rule (excluded)", "stratum": "ev_rpm_dt_med_s < 1.0 s fast, otherwise slow",
                            "population": "all drives, non-trimmed v2 intervals (variant base); the on and below states are never contrasted or differenced", "keWeight": "sum of iv_dv2 (speed-squared change)"},
            "census": cen, "reconciliation": {"driveMasterRows": int(len(dm)), "byCategory": recon, "closes": bool(sum(recon.values()) == len(dm))},
            "eraStratum": block_es, "decision": decision, "sensitivities": sens,
            "disclosures": ["Part B is an association: below-plateau states co-occur with cold, high SoC and preceding charge, and the comparison is unadjusted for speed and demand.",
                            "The two logger eras are never pooled or contrasted; the kW era coincides with the fast-polled regime; the B6 cadence-invariance check stays FAILED and is shown beside the regeneration chart.",
                            "An interval below the plateau is not evidence that the battery imposed a limit."],
            "provenance": {"masterMd5": md5, "extractorHash": extractor_hash, "scriptSha256": script_sha, "nDrivesWithChannel": len(chan)}}


def stamp(A, md5):
    import stamp_common as _sc
    old = (A.get("_artifactStamps") or {}).get("bmsRegenState")
    st = copy.deepcopy(A["_artifactStamps"]["bmsPowerMap"]) if "bmsPowerMap" in A.get("_artifactStamps", {}) else {}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for k in ("carriedForward", "recomputeMode", "corpusSizeAtRecompute"):
        st.pop(k, None)
    st.update(corpusHash=md5, generatedAt=now, computationStatus="computed", upstreamHashes={"driveMasterMd5": md5},
              computationStatusNote="M825: derived by tools/m825_bms_regen_state.py from the raw possible-power channel, the v2 interval cache and drive_master.csv (spec analyses/M823_spec.md Rev 2); association only")
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A["_artifactStamps"]["bmsRegenState"] = _sc.carry_declared(old, st)


def compute(raw_dir):
    import regen_v2_cache as K
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    files = list(dm["file"])
    chan, recon, eh = corpus_channels(raw_dir, files, verbose=True)
    T, _ = K.load(files, variant="base", with_off=True)
    md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
    block = build_block(dm, T, files, chan, recon, md5, eh, hashlib.sha256(open(__file__, "rb").read()).hexdigest())
    return block, md5


def main(argv):
    raw_dir = argv[argv.index("--raw-dir") + 1] if "--raw-dir" in argv else (os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw_only"))
    block, md5 = compute(raw_dir)
    if "--out" in argv:
        json.dump(block, open(argv[argv.index("--out") + 1], "w", encoding="utf-8"), indent=1, default=float); print("wrote block"); return
    if "--dry-run" in argv:
        print(json.dumps({"decision": block["decision"], "reconciliation": block["reconciliation"], "eraStratum": {k: {"status": v["status"], "nSupportedBothStates": v.get("partB", {}).get("nSupportedBothStates")} for k, v in block["eraStratum"].items()}}, default=float)); return
    p = os.path.join(ROOT, "summary_arrays.json")
    raw = open(p, encoding="utf-8", newline="").read()
    A = json.loads(raw); old = copy.deepcopy(A)
    A["bmsRegenState"] = json.loads(json.dumps(block, default=float))
    stamp(A, md5)
    chk = copy.deepcopy(A); chk.pop("bmsRegenState"); chk["_artifactStamps"].pop("bmsRegenState")
    o2 = copy.deepcopy(old); o2.pop("bmsRegenState", None); o2["_artifactStamps"].pop("bmsRegenState", None)
    assert chk == o2, "unexpected change outside /bmsRegenState"
    open(p, "w", encoding="utf-8", newline="").write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    print(json.dumps({"changed": True, "decision": block["decision"]}))


if __name__ == "__main__":
    main(sys.argv[1:])
