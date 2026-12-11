#!/usr/bin/env python3
"""M890 (analyses/M890_spec.md Rev 2): decomposition of the first-start outcome change into trigger-earlier, trigger-later, lost, newly-defined and t0-shift components under thinning (M883 / M889 follow-up).
Per pair of the released _linked_adjacent_drive_table (NATIVE trajectory, so predictors are native; thinned cached frames of ONE cadence stratum) the first-start parts t0 (first non-NaN rpm sample) and the first trigger are recomputed with the
released helpers (_engine_start_triggers, same rule as _first_window_engine_metrics) and checked against the table outcome; the released compute_summary_arrays._carryover_regression is refit UNCHANGED on counterfactual cells.
Modes: --run OUT.json [--workers 5] | --splice OUT.json.  Every open() passes encoding="utf-8". A sensitivity record: never a correction, never a cadence effect, never causal."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import heatsoak_delta_decimation as HDD
import interdrive_matched_regression as M889

SPEC = os.path.join(ROOT, "analyses", "M890_spec.md")
ERRATUM = os.path.join(ROOT, "analyses", "M890_erratum.md")
KEY, LEAF = "interDriveCarryover", "firstStartDecomposition"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
KEEP = ["prevFile", "nextFile", "parkingGapH", "arrivalPmC", "arrivalSocPct", "followingTimeToFirstStartS", "day"]
COMPONENTS = ("E", "L", "X", "C", "T")           # trigger earlier, trigger later, lost, created (by trigger), t0 shift
# cells: the thinned-component set per cell (N = none; add-from-N singles; remove-from-O = all minus one; O = all; Ncm / Ocm = the M889 common set)
CELLS = {"N": (), "aE": ("E",), "aL": ("L",), "aX": ("X",), "aC": ("C",), "aT": ("T",),
         "rE": ("L", "X", "C", "T"), "rL": ("E", "X", "C", "T"), "rX": ("E", "L", "C", "T"), "rC": ("E", "L", "X", "T"), "rT": ("E", "L", "X", "C"), "O": COMPONENTS}
EXTRA = ("Ncm", "Ocm")


def parts_of(fr):
    """t0 and first trigger of one file exactly as _first_window_engine_metrics: (t0 ns or None, trigger ns or None)"""
    import compute_summary_arrays as C
    if fr is None or C._BUFIMP_RPM_COL not in fr.columns:
        return None
    rpm = fr[['time', C._BUFIMP_RPM_COL]].dropna().reset_index(drop=True)
    rpm.columns = ['time', 'rpm']
    if len(rpm) < 2:
        return None
    t = C._ft(rpm['time'])
    rpm = rpm.assign(t=t).dropna(subset=['t'])
    if len(rpm) < 2:
        return None
    t0 = rpm['t'].iloc[0]
    trig = C._engine_start_triggers(fr)
    first = min(pd.Timestamp(x) for x in trig) if trig else None
    return (int(pd.Timestamp(t0).value), int(first.value) if first is not None else None)


def outcome_of(t0, trig):
    """released rule: first trigger minus t0 in seconds, undefined if no trigger or negative"""
    if t0 is None or trig is None:
        return None
    d = (trig - t0) / 1e9
    return d if d >= 0 else None


def channel(pn, pv):
    """trigger channel of a pair from the native / thinned parts (t0 ns, trigger ns) (None = undefined); 't0only' = same trigger, shifted t0; exact integer equality"""
    if pn is None or pv is None:
        return "undefinedParts"
    tn, gn = pn; tv, gv = pv
    if gn is None and gv is None:
        return "undefined"
    if gn is None:
        return "created"
    if gv is None:
        return "lost"
    if gv < gn:
        return "earlier"
    if gv > gn:
        return "later"
    return "t0only" if tv != tn else "unchanged"


def cell_value(pn, pv, comps):
    """outcome of a pair in a cell whose thinned components are 'comps' (subset of E, L, X, C, T); the pair's own trigger channel decides which trigger version is used"""
    ch = channel(pn, pv)
    if pn is None or pv is None:
        return outcome_of(*(pn or (None, None)))
    tn, gn = pn; tv, gv = pv
    use_v_trig = ((ch == "earlier" and "E" in comps) or (ch == "later" and "L" in comps) or (ch == "lost" and "X" in comps) or (ch == "created" and "C" in comps)
                  or (ch in ("t0only", "unchanged") and False))
    trig = gv if use_v_trig else gn
    if ch == "lost" and "X" in comps:
        trig = None
    t0 = tv if "T" in comps else tn
    return outcome_of(t0, trig)


def build_table(nat, parts_n, parts_v, comps, common_only=False):
    a = pd.DataFrame(nat)[KEEP]
    outs, chans = [], []
    for nx, x in zip(a["nextFile"], a["followingTimeToFirstStartS"]):
        pn, pv = parts_n.get(nx), parts_v.get(nx)
        ch = channel(pn, pv); chans.append(ch)
        if common_only and ch in ("lost", "created", "undefined", "undefinedParts"):
            outs.append(np.nan); continue
        v = cell_value(pn, pv, comps)
        outs.append(np.nan if v is None else v)
    t = pd.DataFrame({"followingTimeToFirstStartS": outs, "arrivalPmC": a["arrivalPmC"], "parkingGapH": a["parkingGapH"], "arrivalSocPct": a["arrivalSocPct"], "day": a["day"]})
    return t, chans


def _build(a):
    files, f, p, tag, force = a[:5]
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    fs = set(files); ff = 1 if force else f
    hits = {"frame": {}}
    cfg = json.load(open("summary_config.json", encoding="utf-8")).get("ambientByDrive") or {}
    t0 = time.time()
    traj = C._battery_temp_traj(dm, lambda fn: open(inv[fn], "rb").read())               # NATIVE trajectory in every job (predictors native)
    fl0 = drc.make_frame_loader()
    def fl(fn):
        fr = fl0(fn)
        if fr is None or not (force or (ff > 1 and fn in fs)):
            return fr
        h0 = int(pd.util.hash_pandas_object(fr, index=True).sum())
        th = PDD.thin_frame(fr, ff, p)
        if "time" in fr.columns and not th["time"].equals(fr["time"]):
            raise SystemExit("STOP: thin_frame changed the time column of %s" % fn)
        if len(th) != len(fr):
            raise SystemExit("STOP: row count changed for %s" % fn)
        if int(pd.util.hash_pandas_object(fr, index=True).sum()) != h0:
            raise SystemExit("STOP: the cached frame of %s was mutated by the wrapper" % fn)
        hits["frame"][fn] = hits["frame"].get(fn, 0) + 1
        return th
    pf = C._linked_adjacent_drive_table(dm, traj, cfg, frame_loader=fl)
    parts = {}
    for nx in set(pf["nextFile"]):
        try:
            parts[nx] = parts_of(fl(nx))
        except Exception:
            parts[nx] = None
    bad = [nx for nx, x in zip(pf["nextFile"], pf["followingTimeToFirstStartS"]) if parts.get(nx) is not None and outcome_of(*parts[nx]) != (None if pd.isna(x) else x)]
    if bad:
        raise SystemExit("STOP: the first-start parts do not reproduce the table outcome for %s" % bad[:4])
    return {"tag": tag, "f": f, "p": p, "pf": pf[KEEP].astype(object).where(pf[KEEP].notna(), None).to_dict("list"), "parts": parts, "nFrame": len(hits["frame"]), "nFrameCalls": int(sum(hits["frame"].values())), "seconds": round(time.time() - t0)}


def _fit(a):
    tag, cell, nat, pn, pv = a
    t0 = time.time()
    if cell in EXTRA:
        table, chans = build_table(nat, pn, pv, () if cell == "Ncm" else COMPONENTS, common_only=True)
    else:
        table, chans = build_table(nat, pn, pv, CELLS[cell])
    out, _ = M889.regress(table)
    out.update({"tag": tag, "cell": cell, "seconds": round(time.time() - t0)})
    return out


def classify(est, scale):
    """pre-registered reading rule (spec Rev 2): add-from-N channel changes; leave-one-out as a cross-check; order: material, dominated, interaction-dominated, mixed"""
    N = est["N"]
    d = {c: est["a" + c] - N for c in COMPONENTS}
    dO = est["O"] - N
    inter = dO - sum(d.values())
    loo = {c: est["O"] - est["r" + c] for c in COMPONENTS}          # change of O when channel c is put back to native
    out = {"addFromN": {c: round(v, 4) for c, v in d.items()}, "leaveOneOut": {c: round(v, 4) for c, v in loo.items()}, "dO": round(dO, 4), "interaction": round(inter, 4), "scale": round(scale, 4)}
    out["channelFlags"] = [c for c in COMPONENTS if abs(d[c]) >= 0.25 * scale]                # any channel with a material add-from-N change, even if dO is not material
    out["materialChange"] = bool(abs(dO) >= 0.25 * scale)
    mags = {c: abs(v) for c, v in d.items()}
    if not out["materialChange"]:
        out["reading"] = "no material change (not classified)"
    else:
        top = max(mags, key=mags.get); rest = max(v for k, v in mags.items() if k != top)
        if mags[top] >= 2 * rest:
            out["reading"] = "%s-dominated" % {"E": "trigger-earlier", "L": "trigger-later", "X": "lost", "C": "created", "T": "t0-shift"}[top]
        elif abs(inter) >= max(mags.values()):
            out["reading"] = "interaction-dominated"
        else:
            out["reading"] = "mixed"
    return out


def run(out_path, workers=5):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    fp_before = M889._fingerprints()
    jobs = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    b = {}
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        for k, r in enumerate(ex.map(_build, jobs, chunksize=1), 1):
            b[r["tag"]] = r; print("build", k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    nat, pn = b["native"]["pf"], b["native"]["parts"]
    variants = [tag for tag in b if tag not in ("native", "wrapped_1")]
    fit_jobs = [("native", "N", nat, pn, pn)] + [("wrapped_1", c, nat, pn, b["wrapped_1"]["parts"]) for c in ("N", "O")]
    fit_jobs += [(tag, c, nat, pn, b[tag]["parts"]) for tag in variants for c in list(CELLS) + list(EXTRA)]
    fits = {}
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        for k, r in enumerate(ex.map(_fit, fit_jobs, chunksize=1), 1):
            fits[(r["tag"], r["cell"])] = r
            if k % 10 == 0:
                print("fit", k, "of", len(fit_jobs), round(time.time() - t0), "s", flush=True)
    fp_after = M889._fingerprints()
    stored = A[KEY]["regressionModel"]
    _, full = M889.regress(pd.DataFrame(nat))
    g2a = json.dumps(full, sort_keys=True, default=float) == json.dumps(stored, sort_keys=True, default=float)
    strip = lambda r: {k: v for k, v in r.items() if k not in ("tag", "cell", "seconds")}
    w1_chan = {}
    for nx, in zip(pd.DataFrame(nat)["nextFile"]):
        c = channel(pn.get(nx), b["wrapped_1"]["parts"].get(nx)); w1_chan[c] = w1_chan.get(c, 0) + 1
    g1 = strip(fits[("wrapped_1", "O")]) == strip(fits[("wrapped_1", "N")]) == strip(fits[("native", "N")]) and all(k in ("unchanged", "undefined", "undefinedParts") for k in w1_chan)
    # n identities (STOP) and the pair outside the stratum (STOP)
    nN = fits[("native", "N")]["nPairs"]
    ident, ident_ok = {}, True
    outside_bad = {}
    for tag in variants:
        s = "fast" if tag.startswith("fast") else "slow"
        _, chans = build_table(nat, pn, b[tag]["parts"], ())
        cnt = {k: chans.count(k) for k in ("unchanged", "earlier", "later", "lost", "created", "t0only", "undefined", "undefinedParts")}
        # lost / created counted on complete-predictor pairs only (the regression's own complete-case rule)
        pdn = pd.DataFrame(nat)
        cp = pdn[["arrivalPmC", "parkingGapH", "arrivalSocPct", "day"]].notna().all(axis=1).to_numpy()
        lost = sum(1 for c, k in zip(chans, cp) if c == "lost" and k); created = sum(1 for c, k in zip(chans, cp) if c == "created" and k)
        exp = {"N": nN, "aE": nN, "aL": nN, "aT": nN, "aX": nN - lost, "aC": nN + created, "O": nN - lost + created}
        got = {c: fits[(tag, c)]["nPairs"] for c in exp}
        ok = all(got[c] == exp[c] for c in exp)
        ident[tag] = {"expected": exp, "got": got, "channelCounts": cnt, "ok": ok}; ident_ok = ident_ok and ok
        stratum_next = {fn for fn in st[s]}
        # a pair whose next file is outside the stratum must not change
        for nx, ch in zip(pdn["nextFile"], chans):
            if nx not in stratum_next and ch not in ("unchanged", "undefined", "undefinedParts"):
                outside_bad.setdefault(tag, []).append(nx)
    # consistency with the M889 cells N and O on the M889 common set (STOP when the sets coincide; reported otherwise)
    m889 = json.load(open("analyses/M889_matched_regression.json", encoding="utf-8"))
    cons = {}
    for s in ("fast", "slow"):
        for tag, v in m889["strata"][s].items():
            if tag in variants:
                nn, oo = fits[(tag, "Ncm")], fits[(tag, "Ocm")]
                c = {"mineN": nn["ols|arrivalPmC|est"], "mineO": oo["ols|arrivalPmC|est"], "nMine": nn["nPairs"], "m889N": v["cells"]["N"]["ols|arrivalPmC|est"], "m889O": v["cells"]["O"]["ols|arrivalPmC|est"], "nM889": v["cells"]["N"]["nPairs"]}
                c["sameSet"] = c["nMine"] == c["nM889"]
                c["equal"] = (c["mineN"] == c["m889N"] and c["mineO"] == c["m889O"]) if c["sameSet"] else None
                cons[tag] = c
    gates = {"G2a": {"passed": bool(g2a)}, "G1": {"passed": bool(g1), "wrappedChannelCounts": w1_chan}, "nIdentities": {"passed": bool(ident_ok), "perVariant": ident},
             "outsideStratumUnchanged": {"passed": not outside_bad, "bad": {k: v[:4] for k, v in outside_bad.items()}},
             "consistencyWithM889": {"passed": all(v["equal"] in (True, None) for v in cons.values()), "perVariant": cons},
             "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after}}
    scale = (stored["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]["ci95"][1] - stored["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]["ci95"][0]) / 3.92
    out = {"milestone": "M890", "block": "interDriveCarryover.regressionModel outcome", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"],
           "m889ResultSha256": hashlib.sha256(open("analyses/M889_matched_regression.json", "rb").read()).hexdigest(), "scaleFromStoredCI": scale,
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("firststart_decomposition.py", "interdrive_matched_regression.py", "heatsoak_delta_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "nativeRegressionNPairs": nN, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        sv = {}
        for f_, p_ in VARIANTS[s]:
            tag = "%s_%d_%d" % (s, f_, p_)
            cells = {c: fits[(tag, c)] for c in list(CELLS) + list(EXTRA)}
            est = {c: cells[c]["ols|arrivalPmC|est"] for c in CELLS}
            cls = classify(est, scale)
            cls["signChangeCells"] = [c for c in CELLS if (est[c] > 0) != (est["N"] > 0)]
            if cls["signChangeCells"]:
                escalate.append({"stratum": s, "variant": tag, "reason": "arrivalPmC sign change in cells", "cells": cls["signChangeCells"]})
            if cls["channelFlags"] and not cls["materialChange"]:
                escalate.append({"stratum": s, "variant": tag, "reason": "a channel add-from-N change >= 0.25 x scale while dO is not material", "channels": cls["channelFlags"]})
            _, chans = build_table(nat, pn, b[tag]["parts"], ())
            sh = [(b[tag]["parts"][nx][1] - pn[nx][1]) / 1e9 for nx, c in zip(pd.DataFrame(nat)["nextFile"], chans) if c in ("earlier", "later")]
            dt0 = [(b[tag]["parts"][nx][0] - pn[nx][0]) / 1e9 for nx, c in zip(pd.DataFrame(nat)["nextFile"], chans) if c in ("t0only", "earlier", "later", "unchanged") and pn.get(nx) and b[tag]["parts"].get(nx)]
            q = lambda arr, pc: float(np.percentile(arr, pc)) if len(arr) else None
            diag = {"channelCounts": ident[tag]["channelCounts"], "triggerShiftS": {"earlierMedian": q([v for v in sh if v < 0], 50), "laterMedian": q([v for v in sh if v > 0], 50)},
                    "t0ShiftS": {"nShifted": int(sum(1 for v in dt0 if v != 0)), "median": q([v for v in dt0 if v != 0], 50)}}
            sv[tag] = {"cells": cells, "arrivalPmC": cls, "diagnostics": diag}
        out["strata"][s] = sv
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = all(gates[k]["passed"] for k in ("G1", "G2a", "nIdentities", "outsideStratumUnchanged", "consistencyWithM889", "controls"))
    print("wrote", out_path, json.dumps({k: gates[k]["passed"] for k in ("G1", "G2a", "nIdentities", "outsideStratumUnchanged", "consistencyWithM889", "controls")}), "nEscalate", len(escalate))
    return 0 if ok else 3


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    strata = {s: {tag: {"arrivalPmC": v["arrivalPmC"], "diagnostics": v["diagnostics"], "cellEstimates": {c: {"est": v["cells"][c]["ols|arrivalPmC|est"], "ci95": v["cells"][c]["ols|arrivalPmC|ci"], "nPairs": v["cells"][c]["nPairs"]} for c in list(CELLS) + list(EXTRA)}} for tag, v in sv.items()} for s, sv in res["strata"].items()}
    return {"_provenance": "GENERATED by tools/firststart_decomposition.py (M890, spec analyses/M890_spec.md). Do not hand-edit. A sensitivity record on data already seen: the released regression refit on counterfactual first-start outcome cells built from thinned frames and the native trajectory; never applied to a displayed value, never a correction, never a cadence effect, never causal.",
            "covers": ["interDriveCarryover.regressionModel"],
            "wording": "decomposition of the first-start outcome change (first start detected from logged rpm) into trigger-earlier, trigger-later, lost, newly-defined and t0-shift components, descriptive; cells are counterfactual refits on the native pair set with native predictors; labels are pre-registered classifications of a coefficient change, associations on one vehicle, not explanations; the audit reproduces point estimates only (bootstrap intervals and mixed effects are not audited)",
            "readingNotes": ["Under the pre-registered rule the change of the arrivalPmC coefficient in the slow f=2 variants and at fast f=3 is trigger-later-dominated: it is associated with first starts whose detected trigger moves later under thinning (first start detected from logged rpm; trigger rule > 800 rpm after <= 100 rpm); the t0 component, earlier triggers and created starts are not material and selection (lost starts) is secondary.",
                             "The tail of the later-trigger shifts (a minority of pairs moving by minutes while most move by about a second) is an AUDIT diagnostic, computed post hoc by the blind auditor and recorded in analyses/M890_audit.json (not written by this tool); it is consistent with the thinned rule detecting a later qualifying rpm rise, not verified per pair.",
                             "Thinning simulates sparser sampling: it shows that the trigger rule depends on sample density, not which native detections are right. Sensitivity on data already seen; the audit reproduced point estimates only (bootstrap intervals and mixed effects are not audited); one vehicle, associations only. The M883 counts of starts detected earlier / later went by the outcome direction (they absorb t0-only shifts) and are not trigger channels."],
            "auditDiagnostic": {"file": "analyses/M890_audit.json", "sha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M890_audit.json"), "rb").read()).hexdigest(), "label": "audit diagnostic (M890_audit.json), post hoc: distribution of the later-trigger shifts"},
            "components": list(COMPONENTS), "cells": list(CELLS) + list(EXTRA), "gates": res["gates"], "population": res["population"], "strata": strata,
            "escalate": {"status": "escalated items, if any, are ruled by the Director in analyses/M890_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "items": res["escalate"][:40]},
            "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(os.path.join(ROOT, "compute_summary_arrays.py")), "specSha256": res["specSha256"], "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "m889ResultSha256": res["m889ResultSha256"]},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); needs a second blind audit including the bootstrap before any display"}


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not all(g[k]["passed"] for k in ("G1", "G2a", "nIdentities", "outsideStratumUnchanged", "consistencyWithM889", "controls")):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block interDriveCarryover is not a dict")
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res, result_path)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 5
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
