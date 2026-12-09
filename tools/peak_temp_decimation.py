#!/usr/bin/env python3
"""M868 (analyses/M868_spec.md Rev 2, N-11): decimation resolution bracket b for the displayed `powerPeakTemperature` block.
Reuses the M550 extractor (tools/power_peak_temp.py extract_frames) UNCHANGED on a thinned frame (tools/powerduration_decimation.py thin_frame: per column, the non-missing
samples are numbered k = 0, 1, ... and kept iff k mod f = p; all rows kept). b = max over f of the mean over phases of |S(native) - S(f, p)|.
A decimation resolution bracket is a sensitivity on data already seen: never applied to a displayed value, never a correction, never a cadence effect.
Population: the plotted drives (keys of S.powerPeakTemperature.kwViewX) that are native-ok and have a fast or slow cadence regime.
Modes: --pilot [N] (timing only) | --run OUT.json | --splice OUT.json"""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import power_peak_temp as PP
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M868_spec.md")
KEY, LEAF = "powerPeakTemperature", "decimationBracket"
SEED, DRAWS, MIN_DAYS = 42, 4000, 5
TIERS = ("cotimed", "nearby", "late", "none")
LOST_FLAG = 0.02
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}


def derive(rec):
    """the displayed per-drive quantities of one extractor record (the same rules as power_peak_temp.build); a record that is not ok has tier none and no value."""
    if not rec or not rec.get("ok"):
        return {"ok": False, "tier": "none", "acTier": "none"}
    c = PP._cls(rec.get("ageKwS"))
    v = rec.get("T1AtPeakKw") if c in ("cotimed", "nearby") else (rec.get("T1AtPeakKw_10s") if c == "late" else None)
    ac = PP._tier_ac(rec)
    return {"ok": True, "kw": rec["peakKwRebuilt"], "dis": rec.get("peakDisRebuilt"), "tier": c if v is not None else "none", "x": v,
            "age": rec.get("ageKwS"), "acTier": ac["tier"], "acX": ac["x"], "t1Kw": rec.get("T1AtPeakKw"), "t1I": rec.get("T1AtPeakI"),
            "ageDis": rec.get("ageDisS"), "disX": (rec.get("T1AtPeakDis") if PP._cls(rec.get("ageDisS")) in ("cotimed", "nearby") else None)}


def _work(a):
    fn, cad, day = a
    import compute_drive_summary_v6 as D
    import ah_throughput as AH
    global _LOADER
    try:
        _LOADER
    except NameError:
        _LOADER = AH.raw_loader()
    b = _LOADER(fn)
    if b is None:
        return {"file": fn, "error": "no raw"}
    df, t = D._prep_bytes(b)
    out = {"file": fn, "cad": cad, "day": day, "native": derive(PP.extract_frames(df, t)), "var": {}}
    ident = derive(PP.extract_frames(PDD.thin_frame(df, 1, 0), t))
    out["identityEqual"] = bool(json.dumps(ident, sort_keys=True, default=float) == json.dumps(out["native"], sort_keys=True, default=float))
    for f, p in VARIANTS.get(cad, []):
        out["var"]["%d,%d" % (f, p)] = derive(PP.extract_frames(PDD.thin_frame(df, f, p), t))
    return out


def _med(v):
    v = [x for x in v if x is not None]
    return float(np.median(v)) if v else None


def _boot_signed(vals, days):
    ud = sorted(set(days))
    if not vals:
        return {"median": None, "ci95": None, "nDrives": 0, "nDays": 0}
    pt = float(np.median(vals))
    if len(ud) < MIN_DAYS:
        return {"median": pt, "ci95": None, "nDrives": len(vals), "nDays": len(ud)}
    by = {u: [v for v, d in zip(vals, days) if d == u] for u in ud}
    rng = np.random.default_rng(SEED); idx = rng.integers(0, len(ud), size=(DRAWS, len(ud)))
    bs = np.array([np.median(np.concatenate([by[ud[j]] for j in row])) for row in idx])
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return {"median": pt, "ci95": [float(lo), float(hi)], "nDrives": len(vals), "nDays": len(ud)}


def _bracket(per_variant, native):
    """per_variant: {(f,p): value or None}; b = max over f of the mean over phases of |native - value|."""
    byf = {}
    for (f, p), v in per_variant.items():
        if v is not None and native is not None:
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def stratum(rows, cad, A, cold):
    rows = [r for r in rows if r["cad"] == cad and r["native"]["ok"]]
    n = len(rows)
    if n == 0:
        return {"nDrives": 0}
    out = {"nDrives": n, "nDays": len({r["day"] for r in rows}), "variants": [list(k) for k in VARIANTS[cad]]}
    keys = [(f, p) for f, p in VARIANTS[cad]]
    vk = lambda r, fp: r["var"]["%d,%d" % fp]
    lost = {"%d,%d" % fp: int(sum(1 for r in rows if not vk(r, fp)["ok"])) for fp in keys}
    out["lostPairing"] = {"counts": lost, "maxShare": max(lost.values()) / n if n else None, "flag": bool(n and max(lost.values()) / n > LOST_FLAG)}
    cells = {}

    def cell(name, native, per, unit):
        cells[name] = {"native": native, "b": _bracket(per, native), "unit": unit, "perVariant": {"%d,%d" % fp: v for fp, v in per.items()}}
    # S1 / S2: medians over drives ok in both
    for name, key in (("S1_medianPeakChargeKw", "kw"), ("S2_medianPeakDischargeKw", "dis")):
        nat, per = {}, {}
        for fp in keys:
            both = [r for r in rows if vk(r, fp)["ok"] and r["native"].get(key) is not None and vk(r, fp).get(key) is not None]
            nat[fp] = _med([r["native"][key] for r in both]); per[fp] = _med([vk(r, fp)[key] for r in both])
        base = _med([r["native"].get(key) for r in rows])
        cells[name] = {"native": base, "b": (max(np.mean([abs(nat[fp] - per[fp]) for fp in keys if fp[0] == f and nat[fp] is not None and per[fp] is not None] or [np.nan]) for f in sorted({k[0] for k in keys}))),
                       "unit": "kW", "perVariant": {"%d,%d" % fp: per[fp] for fp in keys}, "note": "native and variant medians over the drives ok in both"}
        cells[name]["b"] = None if cells[name]["b"] != cells[name]["b"] else float(cells[name]["b"])
    # S3 / S9 tier shares (lost pairing counts as none), pp
    for lab, fld in (("S3_tierShare", "tier"), ("S9_acTierShare", "acTier")):
        for t in TIERS:
            nat = 100.0 * sum(1 for r in rows if r["native"][fld] == t) / n
            cell("%s_%s" % (lab, t), nat, {fp: 100.0 * sum(1 for r in rows if vk(r, fp)[fld] == t) / n for fp in keys}, "pp")
    near = lambda fld, d: 100.0 * sum(1 for r in rows if d(r)[fld] in ("cotimed", "nearby")) / n
    cell("S4_shareT1Within3s", near("tier", lambda r: r["native"]), {fp: near("tier", lambda r, fp=fp: vk(r, fp)) for fp in keys}, "pp")
    # S5 median |age| over drives with an age in both
    nat5, per5 = {}, {}
    for fp in keys:
        both = [r for r in rows if vk(r, fp)["ok"] and r["native"].get("age") is not None and vk(r, fp).get("age") is not None]
        nat5[fp] = _med([abs(r["native"]["age"]) for r in both]); per5[fp] = _med([abs(vk(r, fp)["age"]) for r in both])
    cells["S5_medianAbsAgeS"] = {"native": _med([abs(r["native"]["age"]) for r in rows if r["native"].get("age") is not None]),
                                 "b": None,
                                 "unit": "s", "perVariant": {"%d,%d" % fp: per5[fp] for fp in keys}}
    byf = {}
    for fp in keys:
        if nat5[fp] is not None and per5[fp] is not None:
            byf.setdefault(fp[0], []).append(abs(nat5[fp] - per5[fp]))
    cells["S5_medianAbsAgeS"]["b"] = float(max(np.mean(v) for v in byf.values())) if byf else None
    # S6 paired |dT1| under the x rule (both have x), count losing x
    per6, lostx = [], {}
    for fp in keys:
        both = [r for r in rows if r["native"]["x"] is not None and vk(r, fp)["x"] is not None]
        per6.append(((fp), [abs(r["native"]["x"] - vk(r, fp)["x"]) for r in both]))
        lostx["%d,%d" % fp] = int(sum(1 for r in rows if r["native"]["x"] is not None and vk(r, fp)["x"] is None))
    byf = {}
    for fp, v in per6:
        if v:
            byf.setdefault(fp[0], []).append(float(np.median(v)))
    cells["S6_medianPairedAbsDT1"] = {"native": 0.0, "b": float(max(np.mean(v) for v in byf.values())) if byf else None, "unit": "degC", "nLosingX": lostx,
                                      "note": "median of the paired per-drive |T1(native) - T1(thinned)| under the displayed x rule; native is the reference (0 by definition)"}
    # S7 paired kW difference (signed, native minus phase mean) with the day interval; support, descriptive
    d7, days7 = [], []
    for r in rows:
        ds = [r["native"]["kw"] - vk(r, fp)["kw"] for fp in keys if vk(r, fp)["ok"]]
        if ds:
            d7.append(float(np.mean(ds))); days7.append(r["day"])
    cells["S7_pairedPeakChargeKwDiff"] = {**_boot_signed(d7, days7), "unit": "kW", "note": "median over drives of (native minus the mean over all thinned variants), day-clustered 95% interval; support, descriptive", "medianAbs": _med([abs(x) for x in d7])}
    # S8 displayed dT1 (T1 at power peak minus T1 at current peak, within 3 s), recomputed native and thinned
    def dt1(get):
        v, d = [], []
        for r in rows:
            q = get(r)
            if q["ok"] and q.get("t1Kw") is not None and q.get("t1I") is not None and q["tier"] in ("cotimed", "nearby"):
                v.append(q["t1Kw"] - q["t1I"]); d.append(r["day"])
        return _boot_signed(v, d)
    nat8 = dt1(lambda r: r["native"]); per8 = {fp: dt1(lambda r, fp=fp: vk(r, fp)) for fp in keys}
    cells["S8_dT1SignedKwMinusI"] = {"native": nat8, "b": _bracket({fp: per8[fp]["median"] for fp in keys}, nat8["median"]), "unit": "degC",
                                     "perVariant": {"%d,%d" % fp: per8[fp] for fp in keys}, "halfWidthOfNativeInterval": (None if not nat8["ci95"] else (nat8["ci95"][1] - nat8["ci95"][0]) / 2)}
    # S9 cold count (tier rule)
    nc = lambda d: int(sum(1 for r in rows if d(r)["acX"] is not None and cold is not None and d(r)["acX"] < cold))
    cell("S9_acNColdTierRule", nc(lambda r: r["native"]), {fp: nc(lambda r, fp=fp: vk(r, fp)) for fp in keys}, "drives")
    # per-drive tier transition matrix (native tier by thinned tier), pooled over the variants
    tm = {a: {b: 0 for b in TIERS} for a in TIERS}
    for r in rows:
        for fp in keys:
            tm[r["native"]["tier"]][vk(r, fp)["tier"]] += 1
    out["cells"] = cells
    out["tierTransition"] = {"rows": "native tier", "cols": "thinned tier", "counts": tm, "pooledOverVariants": True}
    return out


def gates(rows_all, A, dm):
    nat = {r["file"]: r["native"] for r in rows_all}
    dmi = dm.set_index("file")
    kwx, dis = A[KEY]["kwViewX"], A[KEY]["dischargePeak"]
    miss = {"peakChargeKw": [], "peakDischargeKw": [], "tier": [], "age": [], "x": []}
    n = 0
    for f, s in kwx.items():
        q = nat.get(f)
        if q is None or not q["ok"]:
            miss["tier"].append((f, "native not ok")); continue
        n += 1
        row = dmi.loc[f] if f in dmi.index else None
        if row is not None and pd.notna(row.get("peak_charge_kw")) and round(q["kw"], 1) != round(float(row["peak_charge_kw"]), 1):
            miss["peakChargeKw"].append(f)
        if row is not None and pd.notna(row.get("peak_discharge_kw")) and q["dis"] is not None and round(q["dis"], 1) != round(float(row["peak_discharge_kw"]), 1):
            miss["peakDischargeKw"].append(f)
        if q["tier"] != s["tier"]:
            miss["tier"].append(f)
        a_, b_ = q["age"], s["ageS"]
        if (a_ is None) != (b_ is None) or (a_ is not None and abs(round(a_, 3) - b_) > 1e-3):
            miss["age"].append(f)
        if (q["x"] is None) != (s["x"] is None) or (q["x"] is not None and abs(q["x"] - s["x"]) > 1e-9):
            miss["x"].append(f)
    return {"nPlotted": len(kwx), "nChecked": n, "misses": {k: len(v) for k, v in miss.items()}, "examples": {k: v[:5] for k, v in miss.items()},
            "passed": bool(all(len(v) == 0 for v in miss.values()) and n == len(kwx))}


def run(out_path, limit=None, workers=10):
    t0 = time.time()
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr0 = pd.read_csv("cadence_regime.csv")
    cr = cr0[["file", "regime"]]
    cad = dict(zip(cr.file, cr.regime))
    dayof = dict(zip(cr0.file, cr0.date.astype(str).str[:10]))
    plotted = list(A[KEY]["kwViewX"])
    if limit:
        plotted = plotted[:limit]
    assert all(dayof.get(f) for f in plotted), "a plotted drive has no master date"
    jobs = [(f, cad.get(f) if cad.get(f) in ("fast", "slow") else "unknown", dayof.get(f)) for f in plotted]
    rows = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for n, r in enumerate(ex.map(_work, jobs, chunksize=2), 1):
            rows.append(r)
            if n % 50 == 0:
                print(n, "of", len(jobs), round(time.time() - t0), "s", flush=True)
    errs = [r for r in rows if "error" in r]
    rows = [r for r in rows if "error" not in r]
    cold = ((A.get("cRateRefLines") or {}).get("zones") or {}).get("coldBelowC")
    G = gates(rows, A, dm) if not limit else {"passed": None, "note": "limited run"}
    G["identity"] = {"nChecked": len(rows), "nEqual": int(sum(1 for r in rows if r["identityEqual"])), "passed": bool(all(r["identityEqual"] for r in rows))}
    res = {"milestone": "M868", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {f: hashlib.sha256(open(os.path.join(ROOT, "tools", f), "rb").read()).hexdigest()[:16] for f in ("peak_temp_decimation.py", "power_peak_temp.py", "powerduration_decimation.py")},
           "population": {"nPlotted": len(plotted), "nUnknownCadence": int(sum(1 for r in rows if r["cad"] == "unknown")), "nNativeNotOk": int(sum(1 for r in rows if not r["native"]["ok"])), "nErrors": len(errs)},
           "gates": G, "strata": {c: stratum(rows, c, A, cold) for c in ("fast", "slow")}, "timing": {"seconds": round(time.time() - t0)}}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=float)
    print("wrote", out_path, json.dumps(G)[:300])
    return 0 if (limit or (G["passed"] and G["identity"]["passed"])) else 3


def leaf_from(res):
    """additive leaf powerPeakTemperature.decimationBracket (spec section 5 and the Director decision): every cell labelled; not displayed in this milestone."""
    out = {"_provenance": "GENERATED by tools/peak_temp_decimation.py (M868, spec analyses/M868_spec.md Rev 2). Do not hand-edit. A decimation resolution bracket on data already seen; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (emulated thinning; the T1 channel is thinned together with the other PIDs, which is not what a slower real polling does); shown beside a displayed value and never applied to it; no contrast between the strata",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; f = 2, 3 (all phases) for the fast-polled stratum, f = 2 for the slow stratum (its own b, never borrowed); a drive that loses its pairing under thinning counts as tier none in the shares; kW values are rounded to 0.1 kW by the unchanged extractor",
           "strata": {}, "gates": {"identity": res["gates"]["identity"], "nativeEqualsStored": {k: res["gates"][k] for k in ("nPlotted", "nChecked", "misses", "passed")}},
           "population": res["population"], "deviations": ["the day key of S7 and S8 was corrected to the master date after the first blind audit (nDays 25 and 62 became 66 and 89); S1 to S5 and the lost counts were unchanged", "peak kW is rounded to 0.1 kW by the unchanged extractor", "the second blind audit reproduced S7 (point, day interval, counts) and the S8 point, interval and native counts, but not the S8 counts of the thinned variants (auditor 119/131/84/83/100 fast, 255/255 slow against 117/131/83/81/97 and 255/254): the spec text does not define the master current-peak sample under thinning (the extractor uses its channel-gated sample); the spec was not edited and nothing was tuned"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for cad, st in res["strata"].items():
        if not st.get("nDrives"):
            continue
        cells = {}
        for k, c in st["cells"].items():
            if k.startswith("S7"):
                cells[k] = {x: c[x] for x in ("median", "ci95", "nDrives", "nDays", "unit", "note")}
                cells[k]["label"] = "support, descriptive"
                continue
            o = {"native": c.get("native"), "b": (None if c.get("b") is None else round(c["b"], 1 if c.get("unit") == "kW" else 2)), "unit": c.get("unit")}
            if k.startswith(("S6", "S8")):
                o["label"] = "zero at the 1 degC T1 resolution; not informative" + ("; variant counts not independently reproduced (the current-peak sample under thinning is the extractor's channel-gated sample, not defined in the spec text)" if k.startswith("S8") else "")
                o["paired"] = c.get("nLosingX") if k.startswith("S6") else {"nDrives": {v: x["nDrives"] for v, x in c["perVariant"].items()}}
            else:
                o["label"] = "decimation resolution bracket"
            cells[k] = o
        out["strata"][cad] = {"nDrives": st["nDrives"], "nDays": st["nDays"], "variants": st["variants"], "lostPairing": st["lostPairing"], "cells": cells, "tierTransition": st["tierTransition"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    if not (res["gates"]["passed"] and res["gates"]["identity"]["passed"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open(os.path.join(ROOT, "summary_arrays.json"), "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--pilot" in argv:
        n = int(argv[argv.index("--pilot") + 1]) if len(argv) > argv.index("--pilot") + 1 else 20
        t0 = time.time()
        rows = [_work((f, "fast", "x")) for f in list(json.load(open("summary_arrays.json", encoding="utf-8"))[KEY]["kwViewX"])[:n]]
        print("pilot drives", len(rows), "seconds", round(time.time() - t0, 1), "per drive", round((time.time() - t0) / max(1, len(rows)), 2))
        return 0
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1])
        return 0
    if "--run" in argv:
        lim = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
        return run(argv[argv.index("--run") + 1], limit=lim)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
