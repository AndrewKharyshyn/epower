#!/usr/bin/env python3
"""M799 (analyses/M799_spec.md Rev 2): REPORT-ONLY sensitivity of the published heat-soak and related blocks to the pack-temperature start-sample convention.
The registered trajectories (compute_summary_arrays._battery_temp_traj: 1 s whole-second bins, row mean over the sensors present at each second) are run through the released functions
once as they are and once with pm_start / pm_end replaced by their all-four-sensors values (pm_peak and pm_min unchanged). Nothing in the repository is changed; the result is analyses/M799_pm_convention_sensitivity.json.
Controls (STOP, exit 3, nothing written): V0 the registered run reproduces the published heatSoakCarryover, interDriveCarryover (regression and thermal decay), batteryVsAmbient and belowAmbient leaf for leaf;
V1 on drives whose registered first and last second already had all four sensors the alternative equals the registered value; V2 the alternative A-set per-bin medShedC equals minus the median of heatSoakDelta.sensitivityAllSensors.
Usage: python tools/pm_convention_sensitivity.py [--out PATH] [--skip-regression]"""
import argparse, copy, hashlib, io, json, math, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd

SPEC_REV = "analyses/M799_spec.md Rev 2"
REGISTERED_MASTER = "d514d6009d6d9a0a168ad4fb09b9bb98"
SEED, NB = 42, 4000


class Stop(Exception):
    pass


def jr(x):
    return json.loads(json.dumps(x, default=float))


def flatten(o, path=""):
    out = {}
    if isinstance(o, dict):
        for k, v in o.items():
            out.update(flatten(v, f"{path}/{k}"))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            out.update(flatten(v, f"{path}[{i}]"))
    else:
        out[path] = o
    return out


def leaf_diff(a, b):
    """leaf paths whose values differ; numeric leaves carry the signed difference."""
    fa, fb = flatten(a), flatten(b)
    rows = []
    for k in sorted(set(fa) | set(fb)):
        x, y = fa.get(k, "<missing>"), fb.get(k, "<missing>")
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and not (isinstance(v, float) and math.isnan(v))
        if num(x) and num(y):
            if abs(x - y) > 0:
                rows.append({"path": k, "registered": x, "alternative": y, "diff": round(y - x, 6)})
        elif x != y:
            rows.append({"path": k, "registered": x if isinstance(x, (str, bool, type(None))) else str(x), "alternative": y if isinstance(y, (str, bool, type(None))) else str(y), "diff": None})
    return rows


def all4_pm(raw_bytes):
    """(start, end, first_second_had_all4, last_second_had_all4, registered_first_sensors, registered_last_sensors) on the registered grid; all-four start/end are the first/last grid seconds with every sensor present."""
    import compute_summary_arrays as C
    cols = list(C._T_SENS_RAW)
    try:
        hdr = pd.read_csv(io.BytesIO(raw_bytes), nrows=0).columns
        use = [c for c in cols if c in hdr]
        if "time" not in hdr or not use:
            return None
        df = pd.read_csv(io.BytesIO(raw_bytes), usecols=["time"] + use, low_memory=False)
        g = pd.DataFrame({"t": C._ft(df["time"], mixed=True)})
        for c in use:
            v = pd.to_numeric(df[c], errors="coerce"); v[(v < -40) | (v > 80)] = np.nan; g[c] = v
        g = g.dropna(subset=["t"]).set_index("t")
        al = g[use].resample("1s").mean().ffill(limit=3)
        anyrow = al.dropna(how="all")
        if not len(anyrow):
            return None
        first_all = bool(anyrow.iloc[0].notna().all()) and len(use) == 4
        last_all = bool(anyrow.iloc[-1].notna().all()) and len(use) == 4
        full = al.dropna(how="any").mean(axis=1) if len(use) == 4 else pd.Series(dtype=float)
    except Exception:
        return None
    if not len(full):
        return {"start": None, "end": None, "firstAll4": first_all, "lastAll4": last_all}
    return {"start": int(round(full.iloc[0])), "end": int(round(full.iloc[-1])), "firstAll4": first_all, "lastAll4": last_all}


def blocks(C, dm, traj, ambient_by_drive, frame_loader, do_regression=True):
    hs = C._heat_soak_carryover(dm, traj, ambient_by_drive)
    pf = C._linked_adjacent_drive_table(dm, traj, ambient_by_drive, frame_loader=frame_loader)
    out = {"heatSoakCarryover": jr(hs)}
    bva = C._battery_vs_ambient(dm, traj, ambient_by_drive)
    neg = [r for r in bva if r.get("deltaStart") is not None and r["deltaStart"] < 0]
    out["batteryVsAmbient"] = jr(bva)
    out["belowAmbient"] = jr({"n": len(neg), "nCovered": len(bva), "maxDeltaC": (min(r["deltaStart"] for r in neg) if neg else None),
                              "maxDeltaDrive": (min(neg, key=lambda r: r["deltaStart"])["label"] if neg else None), "firstDrive": neg[0]["label"] if neg else None, "lastDrive": neg[-1]["label"] if neg else None})
    if pf is not None and len(pf):
        out["thermalDecay"] = jr({"coolant": C._carryover_thermal_decay(pf, "arrivalCoolantC", "prevEndCoolantC", "arrivalAmbientC"),
                                  "oil": C._carryover_thermal_decay(pf, "arrivalOilC", "prevEndOilC", "arrivalAmbientC")})
        out["nLinkedPairs"] = int(len(pf))
        if do_regression:
            out["regressionModel"] = jr(C._carryover_regression(pf))
    return out


def published_blocks(A, do_regression=True):
    i = A["interDriveCarryover"]
    out = {"heatSoakCarryover": A["heatSoakCarryover"], "batteryVsAmbient": A["batteryVsAmbient"], "belowAmbient": A["belowAmbient"],
           "thermalDecay": {"coolant": i["thermalDecay"]["coolant"], "oil": i["thermalDecay"]["oil"]}, "nLinkedPairs": i["nPairs"]}
    if do_regression:
        out["regressionModel"] = i["regressionModel"]
    return out


def interval_pairs(o, path=""):
    """(path, estimate, ci) triples: a dict with a numeric 'est' (or 'coef') and a two-number list under a key containing 'ci'."""
    res = []
    if isinstance(o, dict):
        est = next((o[k] for k in ("est", "coef", "estimate") if isinstance(o.get(k), (int, float))), None)
        ci = next((o[k] for k in o if "ci" in k.lower() and isinstance(o[k], list) and len(o[k]) == 2), None)
        if est is not None and ci is not None:
            res.append((path, float(est), ci))
        for k, v in o.items():
            res += interval_pairs(v, f"{path}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            res += interval_pairs(v, f"{path}[{i}]")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M799_pm_convention_sensitivity.json"))
    ap.add_argument("--skip-regression", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        import compute_summary_arrays as C
        import drive_raw_cache as drc
        import regen_seasonal_raw as R
        import heatsoak_gap_sensitivity as H
        import ambient_protocol as AP
        dm = pd.read_csv("drive_master.csv", low_memory=False)
        md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
        if md5 != REGISTERED_MASTER:
            raise Stop("master MD5 %s differs from the registered master (this assessment is registered at d514d600...)" % md5)
        A = json.load(open("summary_arrays.json", encoding="utf-8"))
        cfg = json.load(open("summary_config.json", encoding="utf-8"))
        ambient = cfg.get("ambientByDrive")
        fl = drc.make_frame_loader()
        traj = C._battery_temp_traj(dm, R.raw_loader, frame_loader=fl)
        do_reg = not a.skip_regression
        reg = blocks(C, dm, traj, ambient, fl, do_reg)
        pub = published_blocks(A, do_reg)
        v0 = leaf_diff(pub, reg)
        if v0:
            raise Stop("control V0 failed: the registered run differs from the published blocks in %d leaves, first: %s" % (len(v0), v0[:3]))
        # all-four values per drive
        alt_pm, v1_bad, n_first_all, n_last_all = {}, [], 0, 0
        for fn in dm["file"]:
            try:
                r = all4_pm(R.raw_loader(fn))
            except Exception:
                r = None
            if r is None or fn not in traj or "pm_start" not in traj[fn]:
                continue
            n_first_all += int(r["firstAll4"]); n_last_all += int(r["lastAll4"])
            if r["start"] is None:
                continue
            alt_pm[fn] = r
            if r["firstAll4"] and r["start"] != traj[fn]["pm_start"]:
                v1_bad.append((fn, "start", traj[fn]["pm_start"], r["start"]))
            if r["lastAll4"] and r["end"] != traj[fn]["pm_end"]:
                v1_bad.append((fn, "end", traj[fn]["pm_end"], r["end"]))
        if v1_bad:
            raise Stop("control V1 failed: %d drives with all four sensors in the registered first/last second differ, first: %s" % (len(v1_bad), v1_bad[:3]))
        traj_alt = copy.deepcopy(traj)
        n_start_changed = n_end_changed = 0
        for fn, r in alt_pm.items():
            if r["start"] != traj[fn]["pm_start"]:
                n_start_changed += 1
            if r["end"] != traj[fn]["pm_end"]:
                n_end_changed += 1
            traj_alt[fn]["pm_start"], traj_alt[fn]["pm_end"] = r["start"], r["end"]
        alt = blocks(C, dm, traj_alt, ambient, fl, do_reg)
        # V2: per-bin medShedC of the alternative equals minus the M797 sensitivity median (A set)
        D = A.get("heatSoakDelta")
        v2 = []
        if D:
            for gb, sb in zip(alt["heatSoakCarryover"]["gapBins"], D["sensitivityAllSensors"]["bins"]):
                m = sb["sets"]["A"]["median"]
                if m is not None and round(-m, 2) != round(gb["medShedC"], 2):
                    v2.append((gb["gapLoH"], gb["medShedC"], m))
        if v2:
            raise Stop("control V2 failed: alternative medShedC differs from -heatSoakDelta sensitivity median: %s" % v2[:3])
        diffs = leaf_diff(reg, alt)
        # headline table
        h0, h1 = reg["heatSoakCarryover"], alt["heatSoakCarryover"]
        bins = []
        for b0, b1 in zip(h0["gapBins"], h1["gapBins"]):
            bins.append({"gapLoH": b0["gapLoH"], "gapHiH": b0["gapHiH"], "n": b0["n"], **{k: {"registered": b0[k], "alternative": b1[k], "diff": None if b0[k] is None or b1[k] is None else round(b1[k] - b0[k], 4)} for k in ("medShedC", "medTEnd", "medTStart", "medRetainedFrac")},
                         "nAmb": {"registered": b0["nAmb"], "alternative": b1["nAmb"]}})
        scal = lambda k: {"registered": h0.get(k), "alternative": h1.get(k)}
        headline = {"soakTauH": scal("soakTauH"), "soakTauCI": scal("soakTauCI"), "soakDecayRateK": scal("soakDecayRateK"), "soakDecayRateKCI": scal("soakDecayRateKCI"), "soakHalfLifeH": scal("soakHalfLifeH"), "tauFitN": scal("tauFitN"), "tauFitR2": scal("tauFitR2"), "nPairs": scal("nPairs"), "nPairsAmbient": scal("nPairsAmbient")}
        # flags
        f1, f2 = [], []
        for path, est, ci in interval_pairs(reg):
            alt_flat = flatten(alt)
            # the alternative estimate at the same path
            node = alt
            try:
                for tok in re.findall(r"/([^/\[\]]+)|\[(\d+)\]", path):
                    node = node[int(tok[1])] if tok[1] != "" else node[tok[0]]
                est2 = next(node[k] for k in ("est", "coef", "estimate") if isinstance(node.get(k), (int, float)))
                lo, hi = ci
                if (lo is not None and est2 < lo) or (hi is not None and est2 > hi):
                    f1.append({"path": path, "registered": est, "alternative": est2, "registeredInterval": ci})
            except Exception:
                continue
        for gb0, gb1 in zip(h0["gapBins"], h1["gapBins"]):
            if gb0["medShedC"] is not None and gb1["medShedC"] is not None and gb0["medShedC"] * gb1["medShedC"] < 0:
                f2.append({"flag": "medShedC sign", "gapLoH": gb0["gapLoH"], "registered": gb0["medShedC"], "alternative": gb1["medShedC"]})
        ci0, ci1 = h0.get("soakTauCI"), h1.get("soakTauCI")
        if (ci0 is None) != (ci1 is None) or (ci0 and ci1 and ((ci0[1] is None) != (ci1[1] is None))):
            f2.append({"flag": "tau interval bounded/unbounded", "registered": ci0, "alternative": ci1})
        rm0, rm1 = reg.get("regressionModel", {}).get("mixedEffects", {}), alt.get("regressionModel", {}).get("mixedEffects", {})
        for k in ("optimizer", "reVarianceIdentified"):
            if rm0.get(k) != rm1.get(k):
                f2.append({"flag": "mixed fit " + k, "registered": rm0.get(k), "alternative": rm1.get(k)})
        if (rm0.get("startSensitivity") or {}).get("flagReason") != (rm1.get("startSensitivity") or {}).get("flagReason"):
            f2.append({"flag": "mixed fit flagReason", "registered": (rm0.get("startSensitivity") or {}).get("flagReason"), "alternative": (rm1.get("startSensitivity") or {}).get("flagReason")})
        # zero inclusion of every interval pair
        a_pairs = {p: (e, c) for p, e, c in interval_pairs(alt)}
        for p, e, c in interval_pairs(reg):
            if p in a_pairs:
                inc = lambda cc: cc[0] is not None and cc[1] is not None and cc[0] <= 0 <= cc[1]
                if inc(c) != inc(a_pairs[p][1]):
                    f2.append({"flag": "interval zero inclusion", "path": p, "registered": c, "alternative": a_pairs[p][1]})
        # F1 for the scalar estimate/interval pairs of heatSoakCarryover that do not use est/ci key names
        for ek, ck in (("soakTauH", "soakTauCI"), ("soakDecayRateK", "soakDecayRateKCI"), ("soakHalfLifeH", "soakHalfLifeCI")):
            lo, hi = (h0.get(ck) or [None, None])
            e2 = h1.get(ek)
            if e2 is not None and ((lo is not None and e2 < lo) or (hi is not None and e2 > hi)):
                f1.append({"path": "/heatSoakCarryover/" + ek, "registered": h0.get(ek), "alternative": e2, "registeredInterval": h0.get(ck)})
        # F2 on the held-out fit-quality cells: statements, eligibility, point sign and zero inclusion of every skill interval
        def fq_cells(h):
            q = (h.get("soakFitQuality") or {}).get("cells") or {}
            return {k: v for k, v in q.items() if isinstance(v, dict)}
        c0, c1 = fq_cells(h0), fq_cells(h1)
        for cname in sorted(set(c0) | set(c1)):
            x, y = c0.get(cname), c1.get(cname)
            if x is None or y is None:
                f2.append({"flag": "fit-quality cell present only in one run", "cell": cname}); continue
            if x.get("eligibleForStatements") != y.get("eligibleForStatements"):
                f2.append({"flag": "fit-quality eligibility", "cell": cname, "registered": x.get("eligibleForStatements"), "alternative": y.get("eligibleForStatements")})
            sx, sy = json.dumps(x.get("statements"), sort_keys=True), json.dumps(y.get("statements"), sort_keys=True)
            if sx != sy:
                f2.append({"flag": "fit-quality statement", "cell": cname, "registered": x.get("statements"), "alternative": y.get("statements")})
            for mk in (x.get("point") or {}):
                px, py = x["point"].get(mk), (y.get("point") or {}).get(mk)
                if px is not None and py is not None and px * py < 0:
                    f2.append({"flag": "fit-quality point sign", "cell": cname, "metric": mk, "registered": px, "alternative": py})
                cx, cy = (x.get("ci95") or {}).get(mk), (y.get("ci95") or {}).get(mk)
                if cx and cy and ((cx[0] <= 0 <= cx[1]) != (cy[0] <= 0 <= cy[1])):
                    f2.append({"flag": "fit-quality interval zero inclusion", "cell": cname, "metric": mk, "registered": cx, "alternative": cy})
            zx, zy = x.get("nZeroDenominatorDraws") or {}, y.get("nZeroDenominatorDraws") or {}
            for mk in set(zx) | set(zy):
                if abs((zx.get(mk) or 0) - (zy.get(mk) or 0)) > 0.1 * NB:
                    f2.append({"flag": "fit-quality zero-denominator draws (support)", "cell": cname, "metric": mk, "registered": zx.get(mk), "alternative": zy.get(mk), "draws": NB})
        # any other non-numeric leaf of the heat-soak block that names a statement, verdict, support or status
        for r in diffs:
            if r["diff"] is None and re.search(r"statement|verdict|support|eligible|status|flag|optimizer", r["path"], re.I) and not re.search(r"soakFitQuality/cells", r["path"]):
                f2.append({"flag": "status or statement leaf", "path": r["path"], "registered": r["registered"], "alternative": r["alternative"]})
        # F3 and the M751 sets, from the pair level
        import heatsoak_delta as HD
        d = C._full_datetimes(dm).dropna(subset=["ts_full"]).sort_values("ts_full").reset_index(drop=True)
        amb = {}
        for fn, pair in (ambient or {}).items():
            m = AP.mean_reading(pair)
            if m is not None:
                amb[fn] = m
        pf0, pf1 = H.build_pairs(d, traj, amb), H.build_pairs(d, traj_alt, amb)
        gaps = pd.read_csv(os.path.join(ROOT, "analyses", "M729_cloud_gaps.csv"))
        m0, _ = H.join_classes(pf0, gaps); m1, _ = H.join_classes(pf1, gaps)
        f3, perbin_ci = [], []
        for gb0, gb1 in zip(h0["gapBins"], h1["gapBins"]):
            lo, hi = gb0["gapLoH"], (1e9 if gb0["gapHiH"] is None else gb0["gapHiH"])
            sel = (m0["gapH"] >= lo) & (m0["gapH"] < hi)
            for col, key in (("tEnd", "medTEnd"), ("tStart", "medTStart"), ("shedC", "medShedC")):
                vals = m0.loc[sel, col].values; dl = m0.loc[sel, "dayArrival"].values
                ci = HD.cluster_ci(vals, dl, NB, SEED) if len(vals) >= 10 else None
                perbin_ci.append({"gapLoH": gb0["gapLoH"], "key": key, "registeredMedian": gb0[key], "alternativeMedian": gb1[key], "registeredDayClusteredCi95": ci})
                if ci is not None and gb1[key] is not None and not (ci[0] <= gb1[key] <= ci[1]):
                    f3.append({"gapLoH": gb0["gapLoH"], "key": key, "alternative": gb1[key], "registeredCi95": ci})
        # fit-set membership and changed pairs
        def fitset(m):
            fit = m.dropna(subset=["initExcessC", "residExcessC"])
            fit = fit[(fit["initExcessC"] > 3.0) & (fit["residExcessC"] > 0.5)]
            return set(zip(fit["prev"], fit["next"]))
        s0, s1 = fitset(m0), fitset(m1)
        key = lambda m: dict(zip(zip(m["prev"], m["next"]), (m["tStart"] - m["tEnd"]).tolist()))
        k0, k1 = key(m0), key(m1)
        changed_by_bin = []
        for gb0 in h0["gapBins"]:
            lo, hi = gb0["gapLoH"], (1e9 if gb0["gapHiH"] is None else gb0["gapHiH"])
            sel = m0[(m0["gapH"] >= lo) & (m0["gapH"] < hi)]
            changed_by_bin.append({"gapLoH": lo, "pairs": int(len(sel)), "changed": int(sum(1 for p in zip(sel["prev"], sel["next"]) if k0.get(p) != k1.get(p)))})
        fitmem = {"registered": len(s0), "alternative": len(s1), "entering": len(s1 - s0), "leaving": len(s0 - s1)}
        # M751 sets (Q3), only if the registered pair level reproduces the published heatSoakGapSensitivity medians
        G = A["heatSoakGapSensitivity"]
        masks0, masks1 = H.masks(m0), H.masks(m1)
        sets_out, reproduced = [], True
        for gb, sb in zip(G["bins"], G["bins"]):
            lo, hi = sb["gapLoH"], (1e9 if sb["gapHiH"] is None else sb["gapHiH"])
            row = {"label": sb["label"]}
            for nm, mk_key, pub in (("A", "A", sb["allPairs"]["med"]), ("C", "C", sb["C"]["med"]), ("B", "B", sb["B"]["med"])):
                v0 = m0[(m0["gapH"] >= lo) & (m0["gapH"] < hi) & masks0[mk_key] & m0["retainedFrac"].notna()]["retainedFrac"]
                v1 = m1[(m1["gapH"] >= lo) & (m1["gapH"] < hi) & masks1[mk_key] & m1["retainedFrac"].notna()]["retainedFrac"]
                r0 = round(float(v0.median()), 4) if len(v0) else None
                if r0 is not None and pub is not None and abs(r0 - pub) > 1e-4:
                    reproduced = False
                row[nm] = {"registered": r0, "alternative": round(float(v1.median()), 4) if len(v1) else None, "published": pub}
            sets_out.append(row)
        diff_lite = [r for r in diffs]
        by_block = {}
        for r in diffs:
            by_block.setdefault(re.sub(r"\[\d+\]", "", r["path"].split("/")[1]), []).append(r)
        result = {"_provenance": "GENERATED by tools/pm_convention_sensitivity.py (M799). REPORT-ONLY: no payload key, no dashboard change, no published figure changed.", "specRev": SPEC_REV,
                  "alternative": "pm_start and pm_end replaced by the first and last grid second at which all four pack sensors have a value (whole-second bins, ffill limit 3, gate -40..80 C); pm_peak and pm_min unchanged. Neither convention is called corrected, true or more accurate.",
                  "provenance": {"driveMasterMd5": md5, "seconds": round(time.time() - t0, 1)},
                  "controls": {"V0": "reproduced: zero leaf differences against the published heatSoakCarryover, interDriveCarryover (regression and thermal decay), batteryVsAmbient, belowAmbient", "V1": f"0 mismatches on drives whose registered first/last second had all four sensors ({n_first_all} first, {n_last_all} last)", "V2": "alternative medShedC equals minus the M797 sensitivity median in every bin"},
                  "drives": {"withAlternative": len(alt_pm), "pmStartChanged": n_start_changed, "pmEndChanged": n_end_changed},
                  "headline": headline, "bins": bins, "changedPairsByBin": changed_by_bin, "fitSetMembership": fitmem, "perBinMedianIntervals": perbin_ci,
                  "belowAmbient": {"registered": reg["belowAmbient"], "alternative": alt["belowAmbient"]},
                  "regressionModel": None if not do_reg else {"registered": reg["regressionModel"].get("dayClusteredBootstrap", {}).get("coefficients"), "alternative": alt["regressionModel"].get("dayClusteredBootstrap", {}).get("coefficients"),
                                                              "mixedRegistered": {k: rm0.get(k) for k in ("optimizer", "converged", "reVarianceIdentified")}, "mixedAlternative": {k: rm1.get(k) for k in ("optimizer", "converged", "reVarianceIdentified")}},
                  "m751Sets": sets_out if reproduced else "not reproducible at the current corpus (registered pair level does not reproduce the published heatSoakGapSensitivity medians); omitted",
                  "flags": {"F1_estimateOutsideRegisteredInterval": f1, "F2_signSupportOrStatusChange": f2, "F3_binMedianOutsideRegisteredDayClusteredCi": f3},
                  "leafDifferences": {"count": len(diffs), "all": diffs, "byBlock": {k: len(v) for k, v in by_block.items()}, "maxAbs": sorted([r for r in diffs if r["diff"] is not None], key=lambda r: -abs(r["diff"]))[:25],
                                      "mustBeZero": {"thermalDecay": len(by_block.get("thermalDecay", [])), "nLinkedPairs": len(by_block.get("nLinkedPairs", []))}},
                  "sentence": ("no headline figure leaves its registered interval under the alternative start and end convention; the largest differences are listed" if not (f1 or f2 or f3) else "FLAGS PRESENT: escalate to the Director before stating a result")}
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1, default=float)
        print(json.dumps({"written": a.out, "leafDifferences": len(diffs), "byBlock": result["leafDifferences"]["byBlock"], "F1": len(f1), "F2": len(f2), "F3": len(f3), "drives": result["drives"], "seconds": round(time.time() - t0, 1)}, default=float))
        return 0
    except Stop as e:
        print("STOP:", e); return 3


if __name__ == "__main__":
    sys.exit(main())
