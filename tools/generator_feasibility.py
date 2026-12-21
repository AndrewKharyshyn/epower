#!/usr/bin/env python3
"""M928 (spec analyses/M928_spec.md Rev 2): bounded-interval generator allocation, a COMPANION beside the untouched flow diagram (M360 point allocation, generatorTractionRecon, gtrClosure stay byte-identical).
Per closure drive (analyses/M377c_closure_perdrive.csv, kWh, model-derived intermediate quantities): b = E_gen - g2t - eng_only; a fraction f in [0, 1] of the ambiguous charge `dual` can be assigned to the engine iff 0 <= b <= dual (strict test).
Signed gap r (allocated minus generated): -b when b < 0; dual - b when b > dual; else 0. Classes: Z (E_gen = 0 while g2t + eng_only > 0), D0 (dual = 0), PE (dual > 0 and E_gen > 0: the headline population).
No fitted fraction, no forced closure. Intervals: calendar-day percentile bootstrap (seed 42, 4000 draws); support floor: >= 7 days AND >= 10 drives (5-6 days and >= 10 drives: low-cluster), a stratum with no events is 0/n with no interval.
Modes: --check (writes analyses/M928_result.json) | --splice"""
import hashlib, json, os, re, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
OUT = os.path.join(ROOT, "analyses", "M928_result.json")
CLOSURE = os.path.join(ROOT, "analyses", "M377c_closure_perdrive.csv")
STEP2 = os.path.join(ROOT, "analyses", "M377c_step2_result.json")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "generatorFeasibility"
SEED, DRAWS = 42, 4000
RES_KWH = 3 * 0.5e-4                     # the file stores kWh to four decimals: three terms, each rounded to 0.5e-4 kWh
LATE_KEY_FROM = "20261201195500"         # the frozen M927 later set (start key from)
NONPHYSICAL = ("paux_0_nonphysical_bound",)
MIN_DAYS, MIN_DAYS_LOW, MIN_DRIVES = 7, 5, 10
GAP_WH = (10.0, 50.0)


# ---------------------------------------------------------------- kernels (pure; toy-testable)
def feasibility(e_gen, g2t, eng_only, dual):
    """vectorised: b, feasible (strict 0 <= b <= dual), signed gap r in kWh (allocated minus generated)."""
    e_gen, g2t, eng_only, dual = (np.asarray(x, float) for x in (e_gen, g2t, eng_only, dual))
    b = e_gen - g2t - eng_only
    feas = (b >= 0) & (b <= dual)
    r = np.where(b < 0, -b, np.where(b > dual, dual - b, 0.0))
    return b, feas, r


def classes(e_gen, g2t, eng_only, dual):
    """class per drive: 'Z' (no generated energy while the allocation is positive), 'D0' (dual = 0), 'PE' (dual > 0 and E_gen > 0), 'P1other' (dual > 0, E_gen = 0 and no allocation)."""
    e_gen, g2t, eng_only, dual = (np.asarray(x, float) for x in (e_gen, g2t, eng_only, dual))
    z = (e_gen == 0) & ((g2t + eng_only) > 0)
    out = np.where(z, "Z", np.where(dual == 0, "D0", np.where(e_gen > 0, "PE", "P1other")))
    return out


def support(n_days, n_drives, n_events):
    if n_events == 0 or n_drives == 0:
        return "no events (0/n, no interval)" if n_drives else "empty"
    if n_days >= MIN_DAYS and n_drives >= MIN_DRIVES:
        return "ci"
    if MIN_DAYS_LOW <= n_days < MIN_DAYS and n_drives >= MIN_DRIVES:
        return "low-cluster CI"
    return "points only"


def share(df, flag, label=None):
    """share of drives with `flag` true, day-clustered percentile bootstrap, support rule applied."""
    n = int(len(df)); k = int(df[flag].sum()) if n else 0
    days = df.day.nunique() if n else 0
    out = {"n": n, "nOutside": k, "nDays": int(days), "share": None if n == 0 else round(k / n, 5), "support": support(days, n, k), "ci95": None}
    if out["support"] in ("ci", "low-cluster CI"):
        g = df.groupby("day")[flag].agg(["sum", "count"]).to_numpy(float)
        rng = np.random.default_rng(SEED); m = len(g)
        cnt = np.stack([np.bincount(rng.integers(0, m, m), minlength=m) for _ in range(DRAWS)])
        S = cnt @ g
        with np.errstate(divide="ignore", invalid="ignore"):
            r = S[:, 0] / S[:, 1]
        out["ci95"] = [round(float(np.nanpercentile(r, 2.5)), 5), round(float(np.nanpercentile(r, 97.5)), 5)]
    return out


def two_sample_diff(a, b, flag):
    """two-sample day-clustered bootstrap of (share in b) minus (share in a): days resampled within each period separately (the periods share no days apart from one split day)."""
    ga = a.groupby("day")[flag].agg(["sum", "count"]).to_numpy(float); gb = b.groupby("day")[flag].agg(["sum", "count"]).to_numpy(float)
    if len(ga) < 2 or len(gb) < 2:
        return None
    est = float(gb[:, 0].sum() / gb[:, 1].sum() - ga[:, 0].sum() / ga[:, 1].sum())
    rng = np.random.default_rng(SEED)
    out = np.empty(DRAWS)
    for i in range(DRAWS):
        ia = rng.integers(0, len(ga), len(ga)); ib = rng.integers(0, len(gb), len(gb))
        out[i] = gb[ib, 0].sum() / gb[ib, 1].sum() - ga[ia, 0].sum() / ga[ia, 1].sum()
    return {"est": round(est, 5), "ci95": [round(float(np.percentile(out, 2.5)), 5), round(float(np.percentile(out, 97.5)), 5)]}


def sum_abs_ci(df, col):
    """day-clustered percentile bootstrap of the sum of |gap| (kWh)."""
    g = df.groupby("day")[col].sum().to_numpy(float)
    est = float(g.sum())
    if len(g) < 2:
        return est, None
    rng = np.random.default_rng(SEED)
    out = np.array([g[rng.integers(0, len(g), len(g))].sum() for _ in range(DRAWS)])
    return est, [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def envelope_feasible(e_gen, g2t, eng_only, dual, s_lo, s_hi):
    """the feasible interval of the generation scale s (0 <= s E_gen - g2t - eng_only <= dual) intersects [s_lo, s_hi]; g2t and eng_only held fixed; E_gen > 0 only."""
    e_gen, g2t, eng_only, dual = (np.asarray(x, float) for x in (e_gen, g2t, eng_only, dual))
    with np.errstate(divide="ignore", invalid="ignore"):
        lo = (g2t + eng_only) / e_gen; hi = (g2t + eng_only + dual) / e_gen
    return np.where(e_gen > 0, (lo <= s_hi) & (hi >= s_lo), False)


def start_key(file):
    return re.sub(r"\D", "", file)


# ---------------------------------------------------------------- inputs and build
def m931_classes():
    """per-drive M931 fuel-counter class (U, C, Z0, Zunk, Q, X) and the start temperature, from the M926 probe cache and the M931 extraction cache (needs the raw files)."""
    import fuel_trip_fullres as FT
    import fuel_short_trips as FS
    recs, _ = FT.load_records()
    FS.load_extra(recs)
    out = {}
    for r in recs:
        if r.get("none"):
            continue
        key = start_key(r["file"])
        if not r.get("colCounter"):
            out[key] = {"cls": "no counter column", "coolant": None, "dfr": None}; continue
        x = r["m931"]
        c0 = FS.classify(x["nCounter"], x["counterMax"] if x["counterMax"] is not None else 0.0, x["counterMin"] if x["counterMin"] is not None else 0.0, x["nRate"], x["rateMax"] if x["rateMax"] is not None else 0.0)
        if c0 == "Z":
            zs = FS.z_state(x["nRpm"], x["nOn"]); c1 = "Q" if zs == "Zq" else zs
        else:
            c1 = c0
        sc = x["startCoolant"] if x["startCoolant"] is not None else x["startOil"]
        s, ch = FT.derive_fr(r)
        out[key] = {"cls": c1, "coolant": sc, "dfr": None if ch is None or not np.isfinite(ch["D"]) else float(ch["D"])}
    return out


def build(c, master, seas, step2, payload, m931):
    c = c.copy()
    key = c.file.map(start_key)
    c["day"] = c.date.astype(str).str[:10]
    mm = master.set_index("file")
    c["dur_min"] = c.file.map(lambda f: float(mm.loc[f, "duration_s"]) / 60.0 if f in mm.index else np.nan)
    c["stat"] = c.file.map(lambda f: float(mm.loc[f, "stationary_pct"]) if f in mm.index else np.nan)
    reg = dict(zip(seas.file.map(start_key), seas.thermal_regime))
    c["cohort"] = key.map(reg)
    b, feas, r = feasibility(c.E_gen, c.g2t, c.eng_only, c.dual)
    c["b"] = b; c["feas"] = feas; c["r_wh"] = r * 1000.0; c["abs_wh"] = np.abs(c.r_wh)
    c["cls"] = classes(c.E_gen, c.g2t, c.eng_only, c.dual)
    c["out"] = ~c.feas
    c["atRes"] = c.out & (np.abs(r) < RES_KWH)
    c["out_res"] = c.out & ~c.atRes                      # outside beyond the file's own rounding
    c["period"] = np.where(key >= LATE_KEY_FROM, "LATE", "EARLY")
    c["f_impl"] = np.where(c.dual > 0, c.b / c.dual.where(c.dual > 0, np.nan), np.nan)
    # ---- reproduction layers
    base_ids = set(step2["variants"]["baseline"]["infeasible_alpha_files"])
    p1 = c[c.dual > 0]
    mine = set(p1.file[p1.out])
    R2 = {"mineCount": len(mine), "baselineCount": len(base_ids), "equalSets": bool(mine == base_ids), "onlyMine": sorted(mine - base_ids)[:20], "onlyBaseline": sorted(base_ids - mine)[:20], "column": "E_gen (not E_gen_ps)", "test": "strict 0 <= b <= dual, no tolerance"}
    g = payload["generatorTractionRecon"]["gtrClosure"]
    km = float(c.km.sum())
    pm = {"generator": c.E_gen.sum() / km * 100, "genToTraction": c.g2t.sum() / km * 100, "genToBattEngineOn": c.eng_only.sum() / km * 100, "genToBattDual": c.dual.sum() / km * 100}
    R1 = {"nDrives": int(len(c)), "payloadNDrives": g["scope"]["nDrives"], "per100km": {k: [round(float(v), 3), g["per100km"][k]] for k, v in pm.items()}}
    R1["equal"] = bool(R1["nDrives"] == R1["payloadNDrives"] and all(abs(v[0] - v[1]) < 0.0015 for v in R1["per100km"].values()))
    ex = float(c.excess.sum() / c.E_gen.sum()); exn = float(c.excess_engonly.sum() / c.E_gen.sum())
    R3 = {"derived": {"relToGenerator": round(ex, 4), "excessWithoutDual": round(exn, 4)}, "payload": {"relToGenerator": g["nodeExcess"]["relToGenerator"], "excessWithoutDual": g["excessWithoutDual"]["relToGenerator"]}}
    R3["equal"] = bool(abs(ex - g["nodeExcess"]["relToGenerator"]) < 6e-5 and abs(exn - g["excessWithoutDual"]["relToGenerator"]) < 6e-5)
    # ---- E1 counts and shares
    PE = c[c.cls == "PE"]
    pops = {"EgenZeroTotal": int((c.E_gen == 0).sum()), "P0": int(len(c)), "P1": int((c.dual > 0).sum()), "PE": int(len(PE)), "Z": int((c.cls == "Z").sum()), "D0": int((c.cls == "D0").sum()), "P1other": int((c.cls == "P1other").sum())}
    def thresholds(df):
        return {"n": int(len(df)), "nOutside": int(df.out.sum()), "nOutsideBeyondResolution": int(df.out_res.sum()), "nAtResolution": int(df.atRes.sum()),
                f"nAbove{int(GAP_WH[0])}Wh": int((df.abs_wh > GAP_WH[0]).sum()), f"nAbove{int(GAP_WH[1])}Wh": int((df.abs_wh > GAP_WH[1]).sum()), "sumAbsGapKWh": round(float(df.abs_wh.sum() / 1000), 4)}
    rows = {"PE": {**thresholds(PE), **{"outside": share(PE, "out_res")}}, "Z": thresholds(c[c.cls == "Z"]), "D0": thresholds(c[c.cls == "D0"]), "P0": thresholds(c)}
    sa, sa_ci = sum_abs_ci(PE, "abs_wh")
    rows["PE"]["sumAbsGapKWhCi95Day"] = None if sa_ci is None else [round(sa_ci[0] / 1000, 4), round(sa_ci[1] / 1000, 4)]
    rows["PE"]["sumAbsGapKWh"] = round(sa / 1000, 4)
    rows["PE"]["gapPerKm"] = round(float(PE.abs_wh.sum() / PE.km.sum()), 3)
    # ---- periods (post hoc split) and the two-sample difference
    per = {}
    for p in ("EARLY", "LATE"):
        sub = PE[PE.period == p]
        per[p] = {**thresholds(sub), "outside": share(sub, "out_res")}
    diff = two_sample_diff(PE[PE.period == "EARLY"], PE[PE.period == "LATE"], "out_res")
    n_late = int((c.period == "LATE").sum())
    periods = {"label": "post hoc split (the M916 audit looked at it first); confounded with season and trip length; E_gen is derived from the logged fuel rate, so a change of the fuel-rate channel family can move it; not a batch effect", "lateDrivesInClosure": n_late, "byPeriod": per, "lateMinusEarly": diff}
    # ---- E2 strata
    strata = {"cohort": {}, "trip": {}, "driveType": {}}
    for k in ("warm", "shoulder", "cold"):
        strata["cohort"][k] = {**thresholds(PE[PE.cohort == k]), "outside": share(PE[PE.cohort == k], "out_res")}
    for nm, m in (("under 2 km", PE.km < 2), ("2 km and longer", PE.km >= 2)):
        strata["trip"][nm] = {**thresholds(PE[m]), "outside": share(PE[m], "out_res")}
    for k in sorted(PE.drive_type.dropna().unique()):
        strata["driveType"][k] = {**thresholds(PE[PE.drive_type == k]), "outside": share(PE[PE.drive_type == k], "out_res")}
    # ---- E3 robustness across the physical variants of the step-2 result
    phys = [v for v in step2["variants"] if v not in NONPHYSICAL]
    sets = {v: set(step2["variants"][v].get("infeasible_alpha_files", [])) for v in phys}
    inter = set.intersection(*sets.values())
    counts = {v: len(s) for v, s in sets.items()}
    ids_pe = set(PE.file)
    rob = {"physicalVariants": phys, "excluded": list(NONPHYSICAL) + ["drive-type strata are not variants"], "nPerVariantMin": min(counts.values()), "nPerVariantMax": max(counts.values()), "perVariantCounts": counts,
           "nInfeasibleInEveryPhysicalVariant": len(inter), "nInEveryVariantAndInPE": len(inter & ids_pe), "nBaselineButFeasibleSomewhere": len(sets["baseline"] - inter), "nBaselineButFeasibleSomewhereInPE": len((sets["baseline"] - inter) & ids_pe),
           "everyVariantIds": sorted(inter)}
    # secondary: the crude generation-scale envelope
    sens = payload["generatorTractionRecon"]["sensitivity"]
    base = next(x for x in sens if str(x["axis"]).startswith("BASE"))["gen100"]
    ratios = [x["gen100"] / base for x in sens]
    s_lo, s_hi = min(ratios), max(ratios)
    feas_env = envelope_feasible(PE.E_gen, PE.g2t, PE.eng_only, PE.dual, s_lo, s_hi)
    out_env = PE.out_res & ~pd.Series(feas_env, index=PE.index)
    env = {"label": "secondary and crude: the corpus-level axes understate the per-drive (cold) uncertainty and g2t is coupled to E_gen; g2t and eng_only held fixed", "scaleRange": [round(float(s_lo), 4), round(float(s_hi), 4)],
           "nOutsideBaselinePE": int(PE.out_res.sum()), "nStillOutsideUnderEnvelope": int(out_env.sum()), "notDisplayed": "kept in the payload only (Director M928): each drive picks its own scale, so it is a lenient test and not a robustness test; it disagrees with the coupled variants (the drives outside in every physical variant)"}
    # ---- E4 the list above 50 Wh, with rule-based candidate explanations
    stat_p75 = float(c.stat.quantile(0.75))
    def flags(row):
        k = start_key(row.file); m = m931.get(k)
        f = []
        f.append("class Z (no generated energy)" if row.cls == "Z" else None)
        f.append((("fuel counter usable (M931 U; not a candidate explanation)" if m["cls"] == "U" else "M931 " + m["cls"])) if m else None)
        f.append(("start coolant below 40 C" if m["coolant"] < 40 else None) if (m and m["coolant"] is not None) else None)
        f.append("trip under 2 km" if ((m["dfr"] if (m and m["dfr"] is not None) else row.km) < 2) else None)
        f.append("high stationary share" if (row.stat > stat_p75) else None)
        f.append("SoC change of 10 points or more" if abs(row.soc_end - row.soc_start) >= 10 else None)
        f.append("no ambiguous charge (dual = 0)" if row.dual == 0 else None)
        return [x for x in f if x]
    big = c[(c.abs_wh > GAP_WH[1])].sort_values("abs_wh", ascending=False)
    lst = []
    for row in big.itertuples():
        lst.append({"file": row.file, "date": row.day, "km": float(row.km), "durationMin": None if not np.isfinite(row.dur_min) else round(row.dur_min, 1), "driveType": row.drive_type, "cohort": row.cohort, "class": row.cls,
                    "E_gen_Wh": round(row.E_gen * 1000, 1), "g2t_Wh": round(row.g2t * 1000, 1), "engOnly_Wh": round(row.eng_only * 1000, 1), "dual_Wh": round(row.dual * 1000, 1), "gapWh": round(float(row.r_wh), 1),
                    "whPerMin": None if not np.isfinite(row.dur_min) or row.dur_min <= 0 else round(float(row.r_wh / row.dur_min), 2), "flags": flags(row)})
    nz = [x for x in lst if x["class"] != "Z"]
    m10 = c[(c.abs_wh > GAP_WH[0])]
    flag_names = ["class Z (no generated energy)", "start coolant below 40 C", "trip under 2 km", "high stationary share", "SoC change of 10 points or more", "no ambiguous charge (dual = 0)"]
    flag_share = {fl: round(float(np.mean([fl in flags(rw) for rw in m10.itertuples()])), 4) if len(m10) else None for fl in flag_names}
    # ---- E5 aggregate bookkeeping
    agg = {"sumE_genKWh": round(float(c.E_gen.sum()), 3), "sumEngOnlyKWh": round(float(c.eng_only.sum()), 3), "sumDualKWh": round(float(c.dual.sum()), 3),
           "aggregateImpliedFractionOfDual": round(float((c.E_gen.sum() - c.g2t.sum() - c.eng_only.sum()) / c.dual.sum()), 4),
           "label": "a fitted closure parameter solved from the same data: circular, never confirmation of the energy path"}
    points = [{"d": row.day, "g": round(float(row.r_wh), 2), "c": row.cls, "r": bool(row.atRes)} for row in c.itertuples()]
    return {"populations": pops, "rows": rows, "periods": periods, "strata": strata, "robustness": rob, "envelope": env, "list": lst, "listNonZ": len(nz), "flagShareAbove10Wh": {"n": int(len(m10)), "shares": flag_share, "stationaryP75": round(stat_p75, 3)},
            "aggregate": agg, "R1": R1, "R2": R2, "R3": R3, "resolutionKWh": RES_KWH, "points": points,
            "deferred": {"nativeWindowTorqueFlows": "not assessed here: needs a decoder of the logged torque registers that has passed its own validation, and timing (separate spec)", "winterVersusFrozenSummer": "not assessed here: the corpus has no winter months yet; waits for the winter ingestion"}}


def block_from(res):
    return {"_provenance": "GENERATED by tools/generator_feasibility.py (M928, spec analyses/M928_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "model-derived intermediate quantities of the fuel-PID closure drives (analyses/M377c_closure_perdrive.csv, kWh); a companion beside the unchanged flow diagram; feasible allocation interval 0 <= E_gen - g2t - engine-only charge <= ambiguous charge; no fitted fraction, no forced closure",
            "inputs": {"driveMasterMd5": res["masterMd5"], "closureFileSha256": res["closureSha256"], "step2ResultSha256": res["step2Sha256"]},
            "rule": {"feasible": "0 <= b <= dual with b = E_gen - g2t - eng_only (strict)", "gapSign": "allocated minus generated: positive when the minimum allocation exceeds the generation, negative when the generation exceeds the maximum allocation",
                     "classes": {"Z": "E_gen = 0 while g2t + eng_only > 0", "D0": "dual = 0", "PE": "dual > 0 and E_gen > 0 (the headline population)"}, "support": "interval needs >= 7 days and >= 10 drives; no events is 0/n without an interval", "seed": SEED, "draws": DRAWS, "clusteringUnit": "calendar day", "gapThresholdsWh": list(GAP_WH)},
            **{k: res[k] for k in ("populations", "rows", "periods", "strata", "robustness", "envelope", "list", "flagShareAbove10Wh", "aggregate", "R1", "R2", "R3", "resolutionKWh", "points", "deferred")},
            "limits": ["intermediate model quantities, not measurements: the combustion map, the efficiencies, the auxiliary draw and the charge classes are assumptions of the reconstruction",
                       "a feasible allocation interval is not a closure; the flow diagram above (point allocation with its explicit residual) is unchanged",
                       "the candidate explanations are rule-based flags, not identified causes; no source attribution is made without an independent measurement",
                       "the later-versus-earlier comparison is post hoc and confounded with season and trip length; E_gen is derived from the logged fuel rate, so a change of the fuel-rate channel family can move it",
                       "the generation-scale envelope is crude: the corpus-level sensitivity axes understate the per-drive (cold) uncertainty and g2t is coupled to E_gen",
                       "the implied closure parameter is fitted from the same data and is circular; no saturation or efficiency verdict is drawn",
                       "native-window torque x angular velocity flows and the winter-versus-frozen-summer fit are not assessed here"],
            "extractorSourceHash": res["extractorSourceHash"]}


def splice(res):
    import copy, datetime
    block = json.loads(json.dumps(block_from(res), default=float))
    A2 = json.load(open(ARR, encoding="utf-8"))
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    A2[KEY] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M928: computed by tools/generator_feasibility.py from the closure per-drive file; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(block["inputs"]))
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"][KEY] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print(json.dumps({KEY: "written"}))


def main():
    c = pd.read_csv(CLOSURE)
    master = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    seas = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), usecols=["file", "thermal_regime"])
    step2 = json.load(open(STEP2, encoding="utf-8")); payload = json.load(open(ARR, encoding="utf-8"))
    m931 = m931_classes()
    res = build(c, master, seas, step2, payload, m931)
    res.update(milestone="M928", spec="analyses/M928_spec.md Rev 2", masterMd5=hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               closureSha256=hashlib.sha256(open(CLOSURE, "rb").read()).hexdigest(), step2Sha256=hashlib.sha256(open(STEP2, "rb").read()).hexdigest(),
               extractorSourceHash=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16])
    json.dump(res, open(OUT, "w", encoding="utf-8"), indent=1, default=float)
    stop = not (res["R2"]["equalSets"] and res["R1"]["equal"] and res["R3"]["equal"])
    print(json.dumps({"ok": not stop, "out": os.path.relpath(OUT, ROOT), "populations": res["populations"], "R1": res["R1"]["equal"], "R2": {k: res["R2"][k] for k in ("mineCount", "baselineCount", "equalSets")}, "R3": res["R3"],
                      "PE": {k: res["rows"]["PE"][k] for k in ("n", "nOutside", "nOutsideBeyondResolution", "nAtResolution", "nAbove10Wh", "nAbove50Wh", "sumAbsGapKWh", "outside")},
                      "periods": {k: {"n": v["n"], "nOutside": v["nOutside"], "outside": v["outside"]} for k, v in res["periods"]["byPeriod"].items()}, "diff": res["periods"]["lateMinusEarly"],
                      "robustness": {k: res["robustness"][k] for k in ("nPerVariantMin", "nPerVariantMax", "nInfeasibleInEveryPhysicalVariant", "nInEveryVariantAndInPE", "nBaselineButFeasibleSomewhere")}, "envelope": res["envelope"],
                      "nList": len(res["list"]), "nListNonZ": res["listNonZ"]}, default=float))
    if stop:
        print(json.dumps({"STOP": "a reproduction layer failed (R1 / R2 / R3 must hold); return to the Director"})); sys.exit(2)
    if "--splice" in sys.argv:
        splice(res)


if __name__ == "__main__":
    main()
