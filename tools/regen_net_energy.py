#!/usr/bin/env python3
"""M972 (spec analyses/M972_spec.md Rev 0; its section 2 overrides section 1): net battery energy over the same decelerations (charge minus discharge), payload block `regenNetEnergyV2`, NOT DISPLAYED.
Per polling stratum (fast, slow; never pooled, no contrast) and cell (stratum total, speed and temperature views, All SOC, observed basis): 100 x sum(charge - discharge) / sum(KE lost) over exactly the intervals of the
regenDisplayV2 bars. Discharge = the unchanged extractor (tools/regen_v2.py) run on the negated current, kept in a sidecar with its own key (regen_cache/net_discharge/<variant>/). Pack current already includes cabin and auxiliary load.
Day-clustered percentile bootstrap with the draws of the bars, the assumed-mass range, a resolution bracket from the decimated variants (the rule of the bars) and the trimmed-plateau sensitivity are separate quantities.
Discharge / KE (charge-only minus net) is >= 0 by construction: a magnitude, not a test. Values are never clipped.
Stops when the intervals or the charge differ from the cache of the bars in any drive, or when the charge-only cells do not reproduce regenDisplayV2.
Usage: python tools/regen_net_energy.py --check | --splice | --result     (--result writes analyses/M972_result.json from the payload block)"""
import hashlib, json, os, sys, time

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for p_ in (ROOT, os.path.join(ROOT, "tools")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)
import regen_v2 as R
import regen_v2_cache as K

KEY, SPEC, RESULT, ARR = "regenNetEnergyV2", "analyses/M972_spec.md", "analyses/M972_result.json", "summary_arrays.json"
SIDE = os.path.join(K.CACHE_DIR, "net_discharge")
TOL_KWH = 1e-12                                                   # rounding allowance of the per-interval charge identity
VIEWS = (("totals", "all", "noSocCondition"), ("speed", "speed", "allSoc"), ("temperature", "temperature", "allSoc"))      # the regenDisplayV2 stratum total carries no SOC condition
SAME = ("n", "drives", "days", "keKwh", "eff", "ci95", "massRange", "status")
DECIMATED = {f: ["d%dp%d" % (f, q) for q in range(f)] for f in (2, 3)}


# ------------------------------------------------------------------------------------------------ discharge sidecar
def negated_frame(df, C):
    """The same frame with the pack current negated; every other column untouched."""
    out = df.copy()
    for c in [k for k, v in C.RAW_MAP.items() if v == "I"] + ["I"]:
        if c in out:
            out[c] = -pd.to_numeric(out[c], errors="coerce")
    return out


def discharge_of(df, C, **kw):
    """Extractor output on the negated current: its 'charge' arrays are the discharge energy of the same intervals."""
    return R.extract_drive(negated_frame(df, C), C=C, **kw)


def same_intervals(a, b):
    """Every interval attribute except the charge is identical (nan == nan)."""
    if a is None or b is None:
        return a is None and b is None
    return len(a["t0"]) == len(b["t0"]) and all(np.array_equal(a[k], b[k], equal_nan=np.asarray(a[k]).dtype.kind == "f") for k in K.IV_KEYS if k != "charge")


def side_key():
    import compute_summary_arrays as C
    import dep_hash
    return dict(K.code_hashes(), sidecarSrc=dep_hash.closure_hash([negated_frame, discharge_of, same_intervals], modules=(C,))[:16])


def _side_path(fn, variant):
    return os.path.join(SIDE, variant, fn + ".npz")


_FL = None


def _work(job):
    global _FL
    fn, variant, hdr = job
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    if _FL is None:
        _FL = drc.make_frame_loader(raw_dir=K.raw_dir())
    df = _FL(fn)
    if df is None:
        return "%s %s: no frame" % (fn, variant)
    kw = K.variant_kwargs(variant)
    pos, neg = R.extract_drive(df, C=C, **kw), discharge_of(df, C, **kw)
    base = K.load([fn], variant, with_off=False)[0]
    cached = {k: base["iv_" + k] for k in K.IV_KEYS} if len(base["drive"]) else None
    if not (same_intervals(cached, pos["intervals"]) and same_intervals(cached, neg["intervals"])):
        return "%s %s: intervals differ from the cache of the bars" % (fn, variant)
    arr, dmax = {}, 0.0
    if cached is not None:
        dmax = max(float(np.abs(pos["bins"]["charge"] - base["bin_charge"]).max()), float(np.abs(pos["intervals"]["charge"] - cached["charge"]).max()))
        if not dmax <= TOL_KWH:
            return "%s %s: charge differs from the cache of the bars by %g kWh" % (fn, variant, dmax)
        arr = {"iv_t0": cached["t0"], "iv_discharge": neg["intervals"]["charge"], "bin_discharge": neg["bins"]["charge"]}
    os.makedirs(os.path.dirname(_side_path(fn, variant)), exist_ok=True)
    np.savez_compressed(_side_path(fn, variant), hdr=np.array(json.dumps(dict(hdr, maxChargeDiffKwh=dmax), sort_keys=True)), **arr)
    return None


def ensure(files, variant, shas, key, workers):
    """Extract the new or invalidated drives of one variant; exits when a drive breaks the identity with the cache of the bars."""
    from concurrent.futures import ProcessPoolExecutor
    jobs = []
    for fn in files:
        want, h = dict(key, rawSha256=shas[fn], variant=variant), K._hdr(_side_path(fn, variant))
        if h is None or any(h.get(k) != v for k, v in want.items()):
            jobs.append((fn, variant, want))
    if jobs:
        if workers <= 1:
            res = [_work(j) for j in jobs]
        else:
            with ProcessPoolExecutor(max_workers=workers) as ex:
                res = list(ex.map(_work, jobs, chunksize=4))
        bad = [x for x in res if x]
        if bad:
            sys.exit("STOP: %d drive(s) fail the identity with the bars: %s" % (len(bad), bad[:5]))
    return len(jobs)


def with_discharge(T, files, variants):
    """(net table, discharge table, largest charge deviation): copies of a cache table (load of one variant or load_stack of several) whose charge columns are replaced; rows are matched by drive and interval start."""
    iv, bn, t0, dmax = [], [], [], 0.0
    for v in variants:
        for fn in files:
            with np.load(_side_path(fn, v), allow_pickle=False) as z:
                dmax = max(dmax, json.loads(str(z["hdr"]))["maxChargeDiffKwh"])
                if "iv_t0" in z.files:
                    t0.append(z["iv_t0"]); iv.append(z["iv_discharge"]); bn.append(z["bin_discharge"])
    if not np.array_equal(np.concatenate(t0), T["iv_t0"]):
        sys.exit("STOP: the discharge sidecar rows are not the rows of the cache of the bars")
    iv, bn = np.concatenate(iv), np.concatenate(bn)
    return net_tables(T, iv, bn) + (dmax,)


def net_tables(T, iv_dis, bin_dis):
    net = dict(T, iv_charge=T["iv_charge"] - iv_dis, bin_charge=T["bin_charge"] - bin_dis)
    return net, dict(T, iv_charge=iv_dis, bin_charge=bin_dis)


# ------------------------------------------------------------------------------------------------ cells
def cells(co, view, sel, trimmed=False):
    """Published-form cells of one view; trimmed=True adds the trimmed plateaus to the estimator population."""
    import regen_display as RD
    e0, s0 = co.est, co.strict
    try:
        if trimmed:
            co.est, co.strict = np.ones(len(co.drive), bool), ~co.d["iv_plateau"]
        mats, labels = RD.mats_of(co, view)
        cb = co.cell_block(view, co.sel[sel], mats, labels)
        return labels, {l: RD.cell(cb[l]) for l in labels}
    finally:
        co.est, co.strict = e0, s0


def draws(co, view, sel):
    mats = co.mats(view)[0]
    c, _, k = co.sums(mats, co.sel[sel])[:3]
    den = co.counts @ k
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, 100.0 * (co.counts @ c) / np.where(den > 0, den, 1.0), np.nan)


def bracket(dm, native, tdec, cs_masks, mask, days, stratum):
    """Resolution bracket b = max over f of |native - decimated f| by the rule of regenDisplayV2 (fast: f 2 and 3, pooled phases, all intervals; slow: f 2 on the common support, mean of the two phases). {(view, sel): {label: (b, shift, f)}}"""
    import regen_display as RD
    import regen_v2_agg as G
    diffs = {}
    for f in RD.DEC_FACTORS[stratum]:
        pairs = [(None, None, tdec[f])] if stratum == "fast" else cs_masks[f]
        per = []
        for mf, md, td in pairs:
            a = G.Cohort(native, dm, mask, "nat", days=days, row_mask=mf)
            b = G.Cohort(td, dm, mask, "dec", days=days, row_mask=md)
            per.append({(v, s): RD.pair_points(a, b, v, s) for _, v, s in VIEWS})
        for vs in per[0]:
            for j, l in enumerate(per[0][vs][0]):
                xs = [p[vs][1][j] for p in per]
                diffs.setdefault(vs, {}).setdefault(l, {})[f] = float(np.mean(xs)) if np.all(np.isfinite(xs)) else None
    return {vs: {l: RD.b_nat(d) for l, d in by.items()} for vs, by in diffs.items()}


def net_row(chg, net, dis, trim, b):
    """One payload cell. chg / net / dis / trim: cells of the charge-only, net, discharge and net-with-trimmed-plateaus tables; b: the bracket triple."""
    r = {k: chg[k] for k in ("n", "drives", "days", "keKwh", "status") if k in chg}
    if net.get("eff") is None:
        return r
    r.update(chargeOnlyPct=chg["eff"], netPct=net["eff"], netCi95=net["ci95"], netMassRange=sorted(net["massRange"]),
             dischargePct=dis["eff"], dischargeCi95=dis["ci95"], dischargeMassRange=dis["massRange"],
             netTrimmedPlateausIncludedPct=trim["eff"], bNat=b[0], bNatShiftPp=b[1], bNatF=b[2])
    if net.get("ciSuppressed"):
        r["ciSuppressed"] = net["ciSuppressed"]
    return r


def stratum_cells(co_c, co_n, co_d, bn):
    """{view name: {order, rows}} plus the largest departures from charge-only - net = discharge / KE (points and draws) and the smallest discharge draw."""
    assert np.array_equal(co_c.counts, co_n.counts) and np.array_equal(co_c.counts, co_d.counts)
    out, chk = {}, {"maxDrawIdentityPp": 0.0, "minDischargeDrawPct": float("inf")}
    for name, v, s in VIEWS:
        labels, C_ = cells(co_c, v, s)
        N_, D_, T_ = cells(co_n, v, s)[1], cells(co_d, v, s)[1], cells(co_n, v, s, trimmed=True)[1]
        out[name] = {"order": labels, "rows": {l: net_row(C_[l], N_[l], D_[l], T_[l], bn[(v, s)][l]) for l in labels}}
        dc, dn, dd = draws(co_c, v, s), draws(co_n, v, s), draws(co_d, v, s)
        fin = np.isfinite(dd)
        chk["maxDrawIdentityPp"] = max(chk["maxDrawIdentityPp"], float(np.abs(dc - dn - dd)[fin].max()))
        chk["minDischargeDrawPct"] = min(chk["minDischargeDrawPct"], float(dd[fin].min()))
    return out, chk


# ------------------------------------------------------------------------------------------------ build
def sha_lf(p):
    with open(os.path.join(ROOT, p), "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def master_md5():
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def compute(workers=5):
    import m441_study as S41
    import regen_display as RD
    import regen_v2_agg as G
    md5 = master_md5()
    with open(ARR, encoding="utf-8") as f:
        A = json.load(f)
    P = A["regenDisplayV2"]
    dm, _ = G.load_master()
    files, i_off = list(dm["file"]), float(A["offsetUncertainty"]["pointEstimateA"])
    key, stats, shas = side_key(), {}, None
    for v in ["base"] + DECIMATED[2] + DECIMATED[3]:
        st = K.ensure(files, i_off, variant=v, workers=workers)
        shas = shas or st["rawSha"]
        stats[v] = {"barsExtracted": st["extracted"], "sidecarExtracted": ensure(files, v, shas, key, workers)}
    T = K.load(files, "base")[0]
    Tn, Td, dmax = with_discharge(T, files, ["base"])
    dec = {"charge": {}, "net": {}}
    for f, vs in DECIMATED.items():
        S = K.load_stack(files, vs)[0]
        dec["charge"][f] = S
        dec["net"][f], _, d = with_discharge(S, files, vs)
        dmax = max(dmax, d)
    cs = {"charge": {2: []}, "net": {2: []}}
    for v in DECIMATED[2]:
        X = K.load(files, v)[0]
        mf, md = S41.common_support_mask(T, X)
        cs["charge"][2].append((mf, md, X)); cs["net"][2].append((mf, md, with_discharge(X, files, [v])[0]))
    hold = G.protocol_hold()
    held = (dm["date"].astype(str).str[:10] >= hold).values if hold else np.zeros(len(dm), bool)
    masks = RD.stratum_masks(dm["ev_rpm_dt_med_s"].values, held)
    strata, bad, n_cmp, ident = {}, [], 0, {}
    for p in RD.STRATA:
        co_c, co_n, co_d = (G.Cohort(X, dm, masks[p], p) for X in (T, Tn, Td))
        days = list(co_c.days)
        bn = {k: bracket(dm, t, dec[k], cs[k], masks[p], days, p) for k, t in (("charge", T), ("net", Tn))}
        blk, ident[p] = stratum_cells(co_c, co_n, co_d, bn["net"])
        pub = P["cohorts"]["all"]["strata"][p]
        for name, v, s in VIEWS:
            mine = cells(co_c, v, s)[1]
            ref = {"all": pub["totals"]} if name == "totals" else pub["views"][v]["bySoc"][s]["rows"]
            if set(ref) != set(mine):
                bad.append([p, name, "labels"])
            for l in ref:
                n_cmp += 1
                if any(mine[l].get(k) != ref[l].get(k) for k in SAME) or (name != "totals" and bn["charge"][(v, s)][l][0] != ref[l].get("bNat")):
                    bad.append([p, name, l])
                if ref[l].get("payloadOnly"):
                    blk[name]["rows"][l]["outsideDrawnBars"] = True
        d = pub["design"]
        strata[p] = {"definition": P["strata"][p], "design": {k: d[k] for k in ("days", "drives", "draws", "seed")}, "totals": blk["totals"]["rows"]["all"], "views": {k: blk[k] for k in ("speed", "temperature")}}
    if bad:
        sys.exit("STOP: the charge-only cells do not reproduce regenDisplayV2: %s" % bad[:5])
    if master_md5() != md5:
        sys.exit("STOP: the master changed during the run")
    for p, sp in plateau_split().items():
        strata[p]["totals"]["postHocStrictDropsOnly"] = dict(sp, flag="post hoc, not in the spec")
    block = {
        "_provenance": "GENERATED by tools/regen_net_energy.py (M972, spec analyses/M972_spec.md Rev 0). Do not hand-edit.", "schemaVersion": 1, "displayed": False,
        "label": "net battery energy over the same decelerations (charge minus discharge), apparent, percent of the kinetic energy lost (assumed masses)",
        "nDefinition": "n counts strict speed-drop intervals only (support floor); the energy sums also include the kept constant-speed intervals",
        "specStatus": "spec not committed before the run; not claimed as pre-registered",
        "estimand": "100 x sum(charge - discharge) / sum(KE lost) over exactly the intervals of the regenDisplayV2 bars; battery energy is the integral of logged pack current times logged pack voltage; the intervals are the strict speed drops plus the constant-speed intervals (zero kinetic-energy change) kept inside each deceleration",
        "inputs": {"driveMasterMd5": md5, "nDrivesMaster": len(files), "rawListSha256": hashlib.sha256(json.dumps(sorted(shas.items())).encode()).hexdigest(), "extractorVersion": R.EXTRACTOR_VERSION, "policyHash": R.POLICY_HASH,
                   "sidecarSrc": key["sidecarSrc"], "raw": "raw/ = sha256-verified originals (M366)"},
        "cohort": "all thermal classes together; fast-polled and slow-polled drives separately",
        "socSelection": {"totals": "no SOC condition, as the regenDisplayV2 stratum totals", "views": "All SOC (intervals with a known SOC)"}, "basis": "observed",
        "bootstrap": dict(P["bootstrap"], sharedWithBars=True), "support": P["support"],
        "resolutionBracket": "largest change of the net value when the drives of the stratum are thinned, by the rule of regenDisplayV2.resolutionBracket; a sensitivity, never combined with the day interval or the assumed-mass range",
        "strata": strata,
        "checks": {"intervalsIdenticalInEveryDrive": True, "maxChargeDiffKwh": dmax, "chargeToleranceKwh": TOL_KWH, "chargeOnlyCellsCompared": n_cmp, "chargeOnlyCellsDiffering": len(bad), "identity": ident},
        "b6Reference": dict(P["b6Reference"], netFigure="the cadence-invariance check was not run for the net figure"),
        "limits": ["discharge during these intervals includes every load on the pack and is not attributed to regeneration",
                   "the level depends on the time alignment of logged current and voltage, the integration convention, the sampling interval and a constant offset in the logged current; the day interval covers none of these",
                   "pack current already includes cabin and auxiliary load, so the net value contains that load during the decelerations; nothing is added back",
                   "the discharge share equals the charge-only value minus the net value and cannot be negative by construction; its interval describes a magnitude and is not a test",
                   "values are not clipped; a cell can be negative",
                   "the two polling strata differ in date, season and temperature and are not contrasted; no value over both strata is given",
                   "engine off is the RPM <= 400 proxy; assumed class masses; descriptive and unadjusted"],
        "refresh": "recomputed at every ingestion by the stage regen_net_energy (needs regen_v2)"}
    return json.loads(json.dumps(block)), A, stats


def plateau_split():
    """Not in the spec, computed after the primary result was seen: the stratum totals split into strict speed drops and the constant-speed intervals kept inside the decelerations. Copied into each stratum total, flagged post hoc."""
    import regen_display as RD
    import regen_v2_agg as G
    dm, _ = G.load_master()
    files = list(dm["file"])
    Tn, Td, _ = with_discharge(K.load(files, "base")[0], files, ["base"])
    masks, out = RD.stratum_masks(dm["ev_rpm_dt_med_s"].values), {}
    for p in RD.STRATA:
        co, dis = G.Cohort(Tn, dm, masks[p], p), G.Cohort(Td, dm, masks[p], p).d["iv_charge"]
        e0, pl, dt = co.est, co.est & co.d["iv_plateau"], co.d["iv_dt"]
        ke = float((R.KE_FACTOR * co.mass * co.d["iv_dv2"] * e0).sum())
        co.est = e0 & ~co.d["iv_plateau"]
        s = cells(co, "all", "noSocCondition")[1]["all"]
        co.est = e0
        out[p] = {"strictDropsOnlyNetPct": s["eff"], "strictDropsOnlyNetCi95": s["ci95"], "n": s["n"], "drives": s["drives"], "days": s["days"], "strictDropsDischargePct": round(100 * float(dis[co.strict].sum()) / ke, 2),
                  "keptPlateaus": {"n": int(pl.sum()), "secondsSharePct": round(100 * float(dt[pl].sum() / dt[e0].sum()), 1), "dischargePct": round(100 * float(dis[pl].sum()) / ke, 2), "netPct": round(100 * float(co.d["iv_charge"][pl].sum()) / ke, 2)}}
    return out


def write_result():
    with open(ARR, encoding="utf-8") as f:
        A = json.load(f)
    code = ("tools/regen_net_energy.py", "tools/regen_v2.py", "tools/regen_v2_cache.py", "tools/regen_v2_agg.py", "tools/regen_display.py", "tools/m441_study.py")
    B = A[KEY]
    assert B["inputs"]["driveMasterMd5"] == master_md5()
    out = {"milestone": "M972", "spec": SPEC + " Rev 0", "specSha256": sha_lf(SPEC), "payloadKey": KEY, "provenance": {"codeSha256": {p: sha_lf(p) for p in code}, "stampComputedAt": A["_artifactStamps"][KEY]["computedAt"]},
           "knownBeforeTheRun": "self-audit values pooled over cadence, 59.8 % [57.0, 62.2] and 57.9 % [55.6, 59.8] (spec header); not comparable with a stratum value",
           "methodFlags": {"interval": "calendar-day percentile bootstrap, seed 42, 4000 draws, the draws of the bars", "dischargeShare": "magnitude, no test", "displayed": False}, "block": B,
           "postHocNotRegistered": {"what": plateau_split.__doc__, "byStratum": plateau_split()}}
    with open(RESULT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("written " + RESULT)


def drop_inherited_notes():
    """The shared splice clones the stamp of another block; its re-issue notes do not belong to this one."""
    with open(ARR, encoding="utf-8", newline="") as f:
        raw = f.read()
    A = json.loads(raw)
    gone = [A["_artifactStamps"][KEY].pop(k, None) for k in ("reissuedFrom", "reissueNote")]
    if any(gone):
        with open(ARR, "w", encoding="utf-8", newline="") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))


def main(argv):
    if argv == ["--result"]:
        return write_result()
    if argv not in (["--check"], ["--splice"]):
        sys.exit("usage: python tools/regen_net_energy.py --check | --splice | --result")
    t0 = time.time()
    block, A, stats = compute()
    same = A.get(KEY) == block
    print(json.dumps({"seconds": round(time.time() - t0), "extraction": stats, "checks": block["checks"], "equalsPayload": same, "totals": {p: s["totals"] for p, s in block["strata"].items()}}))
    if argv == ["--splice"]:
        import m856_splice
        m856_splice.splice_keys({KEY: (block, "M972: computed by tools/regen_net_energy.py from the per-drive interval cache and its discharge sidecar; additive, not displayed, no published value recomputed; not M299-reproducible.")})
        drop_inherited_notes()
    elif not same:
        sys.exit(1)


if __name__ == "__main__":
    os.chdir(ROOT)
    main(sys.argv[1:])
