#!/usr/bin/env python3
"""M864 (analyses/M864_spec.md Rev 1, N-11 step 2): decimation resolution bracket b for the displayed `powerDuration` percentiles.
Reuses the displayed kernel of tools/power_duration.py (M552) unchanged: pair stream (energy_packets.pair_stream), gap rule 5 s applied AFTER thinning, exact continuous-start
window-mean extremum. Thinning is deterministic (no random draw): for each data column except time and the GPS columns, the non-missing samples are numbered k = 0, 1, ... in row
order and kept iff k mod f = p; all rows are kept. Variants f in {2, 3}, every phase. b_q = max over f of the mean over phases of |P_q(native) - P_q(f, p)| (kW).
A decimation resolution bracket is a sensitivity on data already seen: never a correction, never a cadence effect.
Modes: --pilot [N] (timing only, no metric output) | --run OUT.json | --identity (f = 1 gate)"""
import hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import power_duration as PD

WINDOWS = PD.WINDOWS
PCTS = PD.PCTS
GPS_COLS = ("time", "Latitude", "Longtitude", "lat", "lon", "latitude", "longitude")
VARIANTS_FAST = [(2, 0), (2, 1), (3, 0), (3, 1), (3, 2)]
VARIANTS_SLOW = [(2, 0), (2, 1)]
SEED, DRAWS = 42, 4000
CAP_S = 30 * 60
DROP_ORDER = (120, 60, 30, 10)                       # pre-registered order when the projection exceeds the cap (never drives)
STORED_TOL = 1e-3                                    # kW per cell, native recompute against the stored powerDuration leaf


def thin_series(v, f, p):
    """keep the samples whose rank k (among the non-missing ones, row order) has k mod f == p; the rest become NaN; every row is kept."""
    v = np.asarray(v, float)
    out = np.full(len(v), np.nan)
    ok = np.flatnonzero(~np.isnan(v))
    keep = ok[(np.arange(len(ok)) % f) == p]
    out[keep] = v[keep]
    return out


def thin_frame(df, f, p):
    if f == 1:
        return df
    d = df.copy()
    for c in d.columns:
        if c in GPS_COLS:
            continue
        s = pd.to_numeric(d[c], errors="coerce")
        if s.notna().sum() == 0:
            continue
        d[c] = thin_series(s.values, f, p)
    return d


def extremes_from_stream(ts, P, windows=WINDOWS):
    """per window: (discharge extreme, charge extreme, supported) from one pair stream; None when no stream."""
    segs = PD.segments(ts, P)
    dts = np.diff(np.asarray(ts, float)); dts = dts[(dts > 0) & (dts <= PD.GAP_S)]
    out = {}
    for W in windows:
        dis = chg = 0.0
        sup = False
        for t, p in segs:
            r = PD.window_extremes(t, p, W)
            if r is None:
                continue
            sup = True
            dv, cv = PD._dir(r["max"], r["min"])
            dis, chg = max(dis, dv), max(chg, cv)
        out[W] = (dis, chg, sup)
    return out, (float(np.median(dts)) if len(dts) else None)


def extremes_from_frame(df, t, f, p, windows=WINDOWS):
    import energy_packets as EP
    ps = EP.pair_stream(thin_frame(df, f, p), t)
    if ps is None:
        return None, None
    ts, P, _ = ps
    return extremes_from_stream(ts, P, windows)


def drive_list():
    import compute_summary_arrays as C
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv")[["file", "regime"]]
    cad = dict(zip(cr.file, cr.regime))
    bad = C._canonical_bad(dm)
    rows = []
    for i, r in dm.iterrows():
        reg = cad.get(r["file"])
        if bool(bad.iloc[i]) or not isinstance(reg, str) or reg not in ("fast", "slow"):
            continue
        if pd.notna(r.get("energy_null_reason")) or r.get("sign_check") == "ANOMALY":
            continue
        fn = r["file"]
        rows.append({"file": fn, "cadence": reg, "day": (lambda s: f"{s[:4]}-{s[4:6]}-{s[6:8]}")("".join(c for c in fn if c.isdigit()))})
    return pd.DataFrame(rows), dm


def load_frame(loader, fn):
    import compute_drive_summary_v6 as D
    b = loader(fn)
    if b is None:
        return None, None
    return D._prep_bytes(b)


def percentile_cells(vals_by_drive, windows, supported_by_drive):
    """P_q over supported drives for every (W, direction): vals_by_drive[file][W] = (dis, chg)."""
    out = {}
    for W in windows:
        for di, dn in ((0, "discharge"), (1, "charge")):
            x = [vals_by_drive[f][W][di] for f in vals_by_drive if supported_by_drive[f][W]]
            out[(W, dn)] = {q: (float(np.percentile(x, q)) if x else None) for q in PCTS}
            out[(W, dn)]["n"] = len(x)
    return out


def aggregate(native, variants, windows):
    """native: {file: {W: (dis, chg, sup)}}; variants: {(f, p): {file: {W: (dis, chg, sup)}}}. Paired by drive: the drive set is the native-supported set; a drive with no eligible segment after thinning keeps extreme 0."""
    files = sorted(native)
    sup = {f: {W: native[f][W][2] for W in windows} for f in files}
    nat = {f: {W: native[f][W][:2] for W in windows} for f in files}
    base = percentile_cells(nat, windows, sup)
    perv = {}
    for key, recs in variants.items():
        v = {f: {W: (recs[f][W][:2] if recs.get(f) and recs[f][W][2] else (0.0, 0.0)) for W in windows} for f in files}
        perv[key] = percentile_cells(v, windows, sup)
    b = {}
    for cell in base:
        W, dn = cell
        b[cell] = {}
        for q in PCTS:
            if base[cell][q] is None:
                b[cell][q] = None
                continue
            per_f = []
            for fct in sorted({k[0] for k in variants}):
                ph = [abs(base[cell][q] - perv[(fct, p)][cell][q]) for (ff, p) in variants if ff == fct]
                per_f.append(float(np.mean(ph)))
            b[cell][q] = float(max(per_f))
    return base, b


def support_interval(native, variants, windows, days, W, dn, fct):
    """signed supporting interval: day-clustered bootstrap of the median paired per-drive difference native - phase-mean decimated (descriptive)."""
    di = 0 if dn == "discharge" else 1
    files = [f for f in sorted(native) if native[f][W][2]]
    diff = []
    for f in files:
        ph = [variants[(ff, p)][f][W][di] if variants[(ff, p)].get(f) and variants[(ff, p)][f][W][2] else 0.0 for (ff, p) in variants if ff == fct]
        diff.append(native[f][W][di] - float(np.mean(ph)))
    d = np.asarray(diff)
    dd = [days[f] for f in files]
    ud = sorted(set(dd))
    if len(ud) < PD.MIN_DAYS:
        return {"median": float(np.median(d)) if len(d) else None, "ci95": None, "nDrives": len(d), "nDays": len(ud)}
    by = {u: d[[i for i, x in enumerate(dd) if x == u]] for u in ud}
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(ud), size=(DRAWS, len(ud)))
    bs = [np.median(np.concatenate([by[ud[j]] for j in row])) for row in idx]
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return {"median": float(np.median(d)), "ci95": [float(lo), float(hi)], "nDrives": len(d), "nDays": len(ud)}


def compute(only=None, windows=WINDOWS, with_variants=True, limit=None):
    import ah_throughput as AH
    dl, dm = drive_list()
    if only:
        dl = dl[dl["file"].isin(only)]
    if limit:
        dl = dl.groupby("cadence").head(limit)
    loader = AH.raw_loader()
    native, variants, medp, timing = {}, {}, {}, {"native": 0.0, "variants": 0.0, "nVariantRuns": 0}
    for key in VARIANTS_FAST:
        variants[key] = {}
    for _, r in dl.iterrows():
        df, t = load_frame(loader, r["file"])
        if df is None:
            continue
        t0 = time.time()
        res, med = extremes_from_frame(df, t, 1, 0, windows)
        timing["native"] += time.time() - t0
        if res is None:
            continue
        native[r["file"]] = res; medp[r["file"]] = med
        if with_variants:
            for (f, p) in (VARIANTS_FAST if r["cadence"] == "fast" else VARIANTS_SLOW):
                t0 = time.time()
                v, _ = extremes_from_frame(df, t, f, p, windows)
                timing["variants"] += time.time() - t0; timing["nVariantRuns"] += 1
                variants[(f, p)][r["file"]] = v
    return dl, native, variants, medp, timing


def run(out_path, windows=WINDOWS):
    t0 = time.time()
    import ah_throughput as AH
    dl, native, variants, medp, timing = compute(windows=windows)
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))["powerDuration"]
    days = dict(zip(dl["file"], dl["day"]))
    res = {"spec": "analyses/M864_spec.md", "specSha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M864_spec.md"), "rb").read()).hexdigest(),
           "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
           "timing": {k: round(v, 1) if isinstance(v, float) else v for k, v in timing.items()}, "strata": {}}
    # gate 1: identity: f = 1 through the thinning path equals native on a sample; the b of identical variants is 0 (tested)
    loader = AH.raw_loader()
    ident_ok, n_id = True, 0
    for fn in list(native)[:25]:
        df, tt = load_frame(loader, fn)
        again, _ = extremes_from_frame(df, tt, 1, 0, windows)
        n_id += 1
        ident_ok = ident_ok and all(again[W] == native[fn][W] for W in windows) and thin_frame(df, 1, 0) is df
    res["gates"] = {"identity": {"passed": bool(ident_ok), "drivesChecked": n_id}}
    cells, miss = 0, []
    for cad, vkeys in (("fast", VARIANTS_FAST), ("slow", VARIANTS_SLOW)):
        files = [f for f in dl[dl["cadence"] == cad]["file"] if f in native]
        nat = {f: native[f] for f in files}
        var = {k: {f: variants[k].get(f) for f in files} for k in vkeys}
        base, b = aggregate(nat, var, windows)
        medsp = [medp[f] for f in files if medp.get(f) is not None]
        msp = float(np.median(medsp)) if medsp else None
        blk = {"nDrives": len(files), "nDays": len({days[f] for f in files}), "samplePeriodMedianS": msp, "byW": {}}
        for W in windows:
            row = {"nDrivesSupported": int(sum(1 for f in files if nat[f][W][2])), "resolutionLimited": bool(msp is not None and W < 2 * msp)}
            for dn in ("discharge", "charge"):
                stored = (((A["strata"].get(cad) or {}).get("byW") or {}).get(str(W)) or {}).get(dn, {}).get("exact", {})
                cellv = {}
                for q in PCTS:
                    nv, bv = base[(W, dn)][q], b[(W, dn)][q]
                    sv = (stored.get(f"p{q}") or {})
                    cells += 1
                    if nv is not None and sv.get("value") is not None and abs(nv - sv["value"]) > STORED_TOL:
                        miss.append((cad, W, dn, q, round(nv, 4), sv["value"]))
                    half = (sv["ci95"][1] - sv["ci95"][0]) / 2.0 if sv.get("ci95") else None
                    cellv[f"p{q}"] = {"native": nv, "b": bv, "storedValue": sv.get("value"), "storedHalfWidth": half,
                                      "label": ("resolution-limited by decimation" if (bv is not None and half is not None and bv >= half) else None)}
                fcts = sorted({k[0] for k in vkeys})
                row[dn] = {"cells": cellv, "supportingInterval": {f"f{fc}": support_interval(nat, var, windows, days, W, dn, fc) for fc in fcts}}
            blk["byW"][str(W)] = row
        res["strata"][cad] = blk
    res["nCells"] = cells
    res["gates"]["nativeEqualsStored"] = {"passed": len(miss) == 0, "cellsCompared": cells, "tolerance": STORED_TOL, "misses": miss[:10], "nMisses": len(miss)}
    res["fastListSha256"] = hashlib.sha256(json.dumps(sorted(f for f in dl[dl["cadence"] == "fast"]["file"] if f in native)).encode()).hexdigest()
    res["status"] = "decimation resolution bracket b (f = 2, 3; sensitivity on data already seen)"
    res["timing"]["totalWallS"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=float)
    return res


KEY, LEAF = "powerDuration", "decimationBracket"
LABEL_LIMITED = "resolution-limited by decimation"
LABEL_NOINT = "no displayed interval; threshold not applicable"
LABEL_WITHIN = "below the half-width of the displayed interval"


def _label(b, half):
    if b is None:
        return None
    if half is None:
        return LABEL_NOINT
    return LABEL_LIMITED if b >= half else LABEL_WITHIN


def leaf_from(res):
    """spec section 6 and the Director decision: every cell carries its auditScope; slow stratum f = 2 only and never borrowed; labels never null."""
    out = {"_provenance": "GENERATED by tools/powerduration_decimation.py (M864, spec analyses/M864_spec.md Rev 1). Do not hand-edit. A sensitivity on data already seen: the displayed powerDuration values are unchanged.",
           "status": res["status"], "wording": "decimation resolution bracket b (f = 2, 3; sensitivity on data already seen); shown beside a displayed value and never applied to it; no contrast between the fast and the slow stratum is drawn",
           "definition": "b = max over f of the mean over phases of |P_q(native) - P_q(f, phase)| in kW, paired by drive; a drive with no eligible segment after thinning counts as extreme 0; thinning keeps the samples of each data column with rank k mod f = phase",
           "supportingIntervalDescription": "paired per-drive median difference, native minus decimated (phase mean), day-clustered bootstrap 95% interval, descriptive; sensitivity on data already seen",
           "strata": {}, "gates": res["gates"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "fastListSha256": res["fastListSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check; p95 b is blind-audited, other cells are not independently reproduced)"}
    for cad, blk in res["strata"].items():
        o = {"nDrives": blk["nDrives"], "nDays": blk["nDays"], "samplePeriodMedianS": blk["samplePeriodMedianS"], "factors": [2, 3] if cad == "fast" else [2],
             "note": ("fast stratum: f = 2 and 3" if cad == "fast" else "slow stratum: f = 2 only, its own b, never borrowed; stored but not displayed"), "byW": {}}
        for W, row in blk["byW"].items():
            r = {"nDrivesSupported": row["nDrivesSupported"], "resolutionLimitedByRule": row["resolutionLimited"]}
            for dn in ("discharge", "charge"):
                cells = {}
                for qk, c in row[dn]["cells"].items():
                    cells[qk] = {"native": c["native"], "b": c["b"], "storedHalfWidth": c["storedHalfWidth"], "label": _label(c["b"], c["storedHalfWidth"]),
                                 "auditScope": ("blind-audited (M864 gate 4)" if qk == "p95" else "not independently reproduced")}
                r[dn] = {"cells": cells, "supportingInterval": {k: {**v, "auditScope": "not independently reproduced"} for k, v in row[dn]["supportingInterval"].items()}}
            o["byW"][W] = r
        out["strata"][cad] = o
    return out


def splice(result_path):
    import copy, datetime
    res = json.load(open(result_path, encoding="utf-8"))
    if not (res["gates"]["identity"]["passed"] and res["gates"]["nativeEqualsStored"]["passed"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(os.path.join(ROOT, "analyses", "M864_spec.md"), "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed                                   # the parent stamp is deliberately untouched (on-demand leaf, as C3)
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open(os.path.join(ROOT, "summary_arrays.json"), "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--pilot" in argv:
        n = int(argv[argv.index("--pilot") + 1]) if len(argv) > argv.index("--pilot") + 1 and argv[argv.index("--pilot") + 1].isdigit() else 40
        t0 = time.time()
        dl, native, variants, medp, timing = compute(limit=n, with_variants=False)
        nat_s = time.time() - t0
        fast = dl[dl["cadence"] == "fast"]
        t1 = time.time()
        import ah_throughput as AH
        loader = AH.raw_loader()
        cnt = 0
        for fn in fast["file"]:
            if fn not in native:
                continue
            df, t = load_frame(loader, fn)
            extremes_from_frame(df, t, 2, 0)
            cnt += 1
        var_s = time.time() - t1
        per_native = timing["native"] / max(len(native), 1)
        per_var = var_s / max(cnt, 1)
        _, dm = drive_list()
        dlall, _ = drive_list()
        nf = int((dlall["cadence"] == "fast").sum()); ns = int((dlall["cadence"] == "slow").sum())
        proj = (nf + ns) * per_native + nf * len(VARIANTS_FAST) * per_var + ns * len(VARIANTS_SLOW) * per_var
        out = {"pilotDrives": n, "nativePerDriveS": round(per_native, 3), "variantPerDriveS_incl_load": round(per_var, 3), "fastDrives": nf, "slowDrives": ns, "projectedWallSeconds": round(proj), "capSeconds": CAP_S,
               "withinCap": bool(proj <= CAP_S)}
        print(json.dumps(out))
        return 0
    if "--run" in argv:
        res = run(argv[argv.index("--run") + 1])
        print(json.dumps({"gates": res["gates"], "timing": res["timing"], "nCells": res["nCells"]}))
        return 0 if res["gates"]["identity"]["passed"] and res["gates"]["nativeEqualsStored"]["passed"] else 2
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
