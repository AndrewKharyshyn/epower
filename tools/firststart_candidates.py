#!/usr/bin/env python3
"""M892 (analyses/M892_spec.md Rev 2): pre-registered candidate first-start definitions (D0 released, D1 per-sample rpm > 400, D2 first rpm > 800, D3 interpolated 400 crossing, D4 hysteresis start event) evaluated under thinning
(thinned cached frames of ONE cadence stratum) and natively, against frozen acceptance criteria. A method record: no adoption, never a correction, never a cadence effect.
Modes: --run OUT.json [--workers 5] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import firststart_decomposition as FSD
import interdrive_matched_regression as M889

SPEC = os.path.join(ROOT, "analyses", "M892_spec.md")
ERRATUM = os.path.join(ROOT, "analyses", "M892_erratum.md")
KEY, LEAF = "interDriveCarryover", "firstStartCandidates"
VARIANTS = FSD.VARIANTS
CANDS = ("D0", "D1", "D2", "D3", "D4")
PRED = ["arrivalPmC", "parkingGapH", "arrivalSocPct"]
# frozen thresholds (spec section 2)
T_SHIFT_S, SHARE_WITHIN, SHARE_LOSTCREATED, TAIL_S, TAIL_SHARE, K_SCALE = 10.0, 0.99, 0.01, 60.0, 0.001, 0.25


def rpm_series(fr):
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
    return rpm


def onsets_of_series(ts, rs):
    """ts: int ns array, rs: float array (the non-missing rpm series in time order); returns the onsets of D1-D4 (int ns or None) and the bracketing samples of D3"""
    out = {"D1": None, "D2": None, "D3": None, "D4": None, "i1": None}
    n = len(rs)
    above = np.flatnonzero(rs > 400)
    if len(above):
        i = int(above[0]); out["D1"] = int(ts[i]); out["i1"] = i
        if i == 0:
            out["D3"] = int(ts[0])
        else:
            rp, rc = rs[i - 1], rs[i]
            frac = (400.0 - rp) / (rc - rp)
            out["D3"] = int(round(float(ts[i - 1]) + frac * float(ts[i] - ts[i - 1])))
    a8 = np.flatnonzero(rs > 800)
    if len(a8):
        out["D2"] = int(ts[int(a8[0])])
    # D4: samples with 100 < rpm <= 800 are ignored; an off run starts at its first retained sample with rpm <= 100; the first retained sample > 800 after an off run held >= 3 s by time is the start event
    off_start = None
    for j in range(n):
        r = rs[j]
        if 100 < r <= 800:
            continue
        if r <= 100:
            if off_start is None:
                off_start = int(ts[j])
        else:
            if off_start is not None and (int(ts[j]) - off_start) >= 3 * 10 ** 9:
                out["D4"] = int(ts[j]); break
            off_start = None
    return out


def candidates_of(fr):
    """per file: t0 (ns) and the onsets of D0..D4 (ns or None); D0 from the released trigger helper"""
    import compute_summary_arrays as C
    rpm = rpm_series(fr)
    if rpm is None:
        return None
    ts = rpm["t"].map(lambda x: int(pd.Timestamp(x).value)).to_numpy(np.int64)
    rs = rpm["rpm"].to_numpy(float)
    trig = C._engine_start_triggers(fr)
    d0 = int(min(pd.Timestamp(x) for x in trig).value) if trig else None
    out = onsets_of_series(ts, rs)
    out["D0"] = d0
    out["t0"] = int(ts[0])
    out["nRpm"] = int(len(rs))
    out["lastLe400Before"] = int(ts[out["i1"] - 1]) if out["i1"] not in (None, 0) else None
    out["gaps"] = np.diff(ts).tolist() if len(ts) > 1 else []
    return out


def outcome(t0, onset, d0=False):
    if t0 is None or onset is None:
        return None
    d = (onset - t0) / 1e9
    if d0 and d < 0:
        return None
    return d


def _job(a):
    files, f, p, tag, force = a[:5]
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    fs = set(files); ff = 1 if force else f
    fl0 = drc.make_frame_loader()
    hits = {}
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
        hits[fn] = hits.get(fn, 0) + 1
        return th
    t0 = time.time()
    res = {}
    for fn in dm["file"]:
        try:
            res[fn] = candidates_of(fl(fn))
        except Exception:
            res[fn] = None
    gaps = []
    for fn in files:
        r = res.get(fn)
        if r and r["gaps"]:
            gaps.extend(r["gaps"])
    gq = None
    if gaps:
        g = np.array(gaps, float) / 1e9
        gq = {"p50": float(np.percentile(g, 50)), "p99": float(np.percentile(g, 99)), "shareOver10s": float((g > 10).mean()), "n": int(len(g))}
    for r in res.values():
        if r:
            r.pop("gaps", None)
    out = {"tag": tag, "f": f, "p": p, "res": res, "gapStats": gq, "nHit": len(hits), "nHitCalls": int(sum(hits.values())), "seconds": round(time.time() - t0)}
    if tag == "native":
        out["pf"] = FSD._build(([], 1, 0, "native", False))["pf"]
        out["parts"] = FSD._build(([], 1, 0, "native", False))["parts"] if False else None
    return out


def ols(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def metrics(nat, var, pairs, nat_pf, cand, scale_override=None):
    """per candidate per variant: channels, shifts, regression criterion"""
    d0 = cand == "D0"
    chans = {"unchanged": 0, "earlier": 0, "later": 0, "lost": 0, "created": 0, "undefined": 0}
    shifts, ndef = [], 0
    for fn, rn in nat.items():
        rv = var.get(fn)
        if rn is None or rv is None:
            continue
        a, b = rn[cand], rv[cand]
        if a is not None:
            ndef += 1
        if a is None and b is None:
            chans["undefined"] += 1
        elif a is None:
            chans["created"] += 1
        elif b is None:
            chans["lost"] += 1
        elif b == a:
            chans["unchanged"] += 1
        else:
            chans["earlier" if b < a else "later"] += 1
            shifts.append((b - a) / 1e9)
        if a is not None and b is not None and b == a:
            shifts.append(0.0)
    sh = np.abs(np.array(shifts, float)) if shifts else np.array([])
    out = {"channels": chans, "nNativeDefined": ndef, "nBothDefined": int(len(sh))}
    if len(sh):
        out["shiftAbs"] = {"p50": float(np.percentile(sh, 50)), "p90": float(np.percentile(sh, 90)), "p99": float(np.percentile(sh, 99)), "max": float(sh.max()),
                           "shareWithin1s": float((sh <= 1).mean()), "shareWithin10s": float((sh <= T_SHIFT_S).mean()), "shareOver60s": float((sh > TAIL_S).mean())}
    out["lostCreatedShare"] = (chans["lost"] + chans["created"]) / ndef if ndef else None
    # regression criterion on the native pair table: native predictors, native vs thinned outcome of the same pairs (complete cases of both)
    pf = pd.DataFrame(nat_pf)
    rows = []
    for i, nx in enumerate(pf["nextFile"]):
        rn, rv = nat.get(nx), var.get(nx)
        yn = outcome(rn["t0"], rn[cand], d0) if rn else None
        yv = outcome(rv["t0"], rv[cand], d0) if rv else None
        rows.append((yn, yv))
    ok = pf[PRED + ["day"]].notna().all(axis=1).to_numpy()
    sel = [k for k in range(len(rows)) if ok[k] and rows[k][0] is not None and rows[k][1] is not None]
    d = pf.iloc[sel].reset_index(drop=True)
    X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in PRED])
    yn = np.array([rows[k][0] for k in sel]); yv = np.array([rows[k][1] for k in sel])
    bn, bv = ols(X, yn), ols(X, yv)
    out["regression"] = {"n": int(len(d)), "estimateN": float(bn[1]), "estimateO": float(bv[1]), "change": float(bv[1] - bn[1]), "signChange": bool(np.sign(bn[1]) != np.sign(bv[1])),
                         "shareOutcomeZeroNative": float(np.mean(yn == 0.0)) if len(yn) else None, "completeCasesNativeOnly": int(sum(1 for k in range(len(rows)) if ok[k] and rows[k][0] is not None))}
    return out


def native_scale(nat, nat_pf, cand):
    import compute_summary_arrays as C
    d0 = cand == "D0"
    pf = pd.DataFrame(nat_pf)
    y = np.array([(outcome(nat[nx]["t0"], nat[nx][cand], d0) if nat.get(nx) else None) for nx in pf["nextFile"]], dtype=object)
    ok = pf[PRED + ["day"]].notna().all(axis=1).to_numpy() & np.array([v is not None for v in y])
    d = pf[ok].reset_index(drop=True)
    X = np.column_stack([d[c].to_numpy(float) for c in PRED])             # _dayboot_ols adds the intercept column itself
    yy = np.array([float(v) for v in y[ok]])
    beta, ci, nd, nb = C._dayboot_ols(X, yy, d["day"].values)
    return {"estimate": float(beta[1]), "ci95": [float(ci[1][0]), float(ci[1][1])], "scale": float((ci[1][1] - ci[1][0]) / 3.92), "n": int(len(d)), "nBoots": int(nb)}


def verdict(m, nscale):
    sh, reg = m.get("shiftAbs"), m["regression"]
    if sh is None:
        return {"passed": False, "reason": "no both-defined drives"}
    gated = abs(reg["estimateN"]) >= K_SCALE * nscale
    crit = {"i_within10s": sh["shareWithin10s"] >= SHARE_WITHIN, "ii_lostCreated": (m["lostCreatedShare"] is not None and m["lostCreatedShare"] <= SHARE_LOSTCREATED),
            "iii_coefficient": (abs(reg["change"]) < K_SCALE * nscale and not reg["signChange"]) if gated else True, "iv_tail": sh["shareOver60s"] <= TAIL_SHARE}
    return {"passed": all(crit.values()), "criteria": crit, "coefficientGated": bool(gated)}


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
        for k, r in enumerate(ex.map(_job, jobs, chunksize=1), 1):
            b[r["tag"]] = r; print("job", k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = M889._fingerprints()
    nat, pf = b["native"]["res"], b["native"]["pf"]
    pdn = pd.DataFrame(pf)
    # G2a: D0 native outcomes equal the stored table outcomes for every pair
    bad = [nx for nx, x in zip(pdn["nextFile"], pdn["followingTimeToFirstStartS"]) if nat.get(nx) is not None and outcome(nat[nx]["t0"], nat[nx]["D0"], True) != (None if pd.isna(x) else x)]
    g2a = not bad
    # G1: wrapped f = 1 equals native for every candidate
    w1 = b["wrapped_1"]["res"]
    g1 = all(((nat[fn] is None) == (w1[fn] is None)) and (nat[fn] is None or all(nat[fn][c] == w1[fn][c] for c in CANDS + ("t0",))) for fn in nat)
    m890 = json.load(open("analyses/M890_firststart_decomposition.json", encoding="utf-8"))
    out = {"milestone": "M892", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "m890ResultSha256": hashlib.sha256(open("analyses/M890_firststart_decomposition.json", "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("firststart_candidates.py", "firststart_decomposition.py", "interdrive_matched_regression.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "thresholds": {"shiftS": T_SHIFT_S, "shareWithin": SHARE_WITHIN, "lostCreated": SHARE_LOSTCREATED, "tailS": TAIL_S, "tailShare": TAIL_SHARE, "scaleK": K_SCALE}, "candidates": {}, "gapStats": {t: b[t]["gapStats"] for t in b}}
    scales = {c: native_scale(nat, pf, c) for c in CANDS}
    scales["D0"]["storedBootScale"] = (A[KEY]["regressionModel"]["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]["ci95"][1] - A[KEY]["regressionModel"]["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]["ci95"][0]) / 3.92
    out["nativeScale"] = scales
    stops, escalate = [], []
    variants = [t for t in b if t not in ("native", "wrapped_1")]
    d0pass = []
    for c in CANDS:
        cv = {}
        for tag in variants:
            s = "fast" if tag.startswith("fast") else "slow"
            m = metrics(nat, b[tag]["res"], None, pf, c)
            m["verdict"] = verdict(m, scales[c]["scale"])
            cv[tag] = m
            sset = set(st[s])
            # STOP: drives outside the stratum are unchanged
            if any(nat[fn] is not None and b[tag]["res"][fn] is not None and fn not in sset and nat[fn][c] != b[tag]["res"][fn][c] for fn in nat):
                stops.append({"cand": c, "variant": tag, "reason": "a drive outside the thinned stratum changed"})
            # code facts: a level-rule onset on a subsample is never earlier than native (D1, D2)
            if c in ("D1", "D2"):
                badc = [fn for fn in nat if nat[fn] and b[tag]["res"][fn] and nat[fn][c] is not None and b[tag]["res"][fn][c] is not None and b[tag]["res"][fn][c] < nat[fn][c]]
                if badc:
                    stops.append({"cand": c, "variant": tag, "reason": "thinned level-rule onset earlier than native", "files": badc[:3]})
            if c == "D3":
                for fn in nat:
                    r = b[tag]["res"][fn]
                    if r and r["D3"] is not None and r["D1"] is not None:
                        lo = r["lastLe400Before"] if r["lastLe400Before"] is not None else r["D1"]
                        if not (lo <= r["D3"] <= r["D1"]):
                            stops.append({"cand": c, "variant": tag, "reason": "thinned D3 outside [last sample <= 400, first sample > 400]", "file": fn}); break
                badd = [fn for fn in nat if nat[fn] and b[tag]["res"][fn] and nat[fn]["D1"] is not None and b[tag]["res"][fn]["D1"] is not None and b[tag]["res"][fn]["D1"] < nat[fn]["D1"]]
                if badd:
                    stops.append({"cand": c, "variant": tag, "reason": "thinned D1 earlier than native D1 (D3 check)", "files": badd[:3]})
        out["candidates"][c] = {"variants": cv, "passedAll": all(v["verdict"]["passed"] for v in cv.values())}
    # D0 positive control: channels equal M890 (counted over the pairs' next files)
    pairs_next = set(pdn["nextFile"])
    d0check = {}
    for tag in variants:
        s = "fast" if tag.startswith("fast") else "slow"
        mine = {k: 0 for k in ("unchanged", "earlier", "later", "lost", "created", "undefined")}
        for nx in pdn["nextFile"]:
            rn, rv = nat.get(nx), b[tag]["res"].get(nx)
            if rn is None or rv is None:
                continue
            a_, b_ = rn["D0"], rv["D0"]
            if a_ is None and b_ is None: mine["undefined"] += 1
            elif a_ is None: mine["created"] += 1
            elif b_ is None: mine["lost"] += 1
            elif b_ == a_: mine["unchanged"] += 1
            elif b_ < a_: mine["earlier"] += 1
            else: mine["later"] += 1
        theirs = m890["strata"][s][tag]["diagnostics"]["channelCounts"]
        # M890 classes by trigger incl. t0only; compare the trigger channels (t0only and unchanged both have equal triggers)
        eq = (mine["lost"] == theirs["lost"] and mine["created"] == theirs["created"] and mine["later"] == theirs["later"] and mine["earlier"] == theirs["earlier"] and mine["undefined"] == theirs["undefined"] and mine["unchanged"] == theirs["unchanged"] + theirs["t0only"])
        d0check[tag] = {"mine": mine, "m890": theirs, "equal": bool(eq)}
        if not eq:
            stops.append({"cand": "D0", "variant": tag, "reason": "D0 channel counts differ from M890"})
    if out["candidates"]["D0"]["passedAll"]:
        escalate.append({"reason": "D0 (the released rule) passes all criteria: the positive control is suspect"})
    for c in CANDS:
        if c == "D0":
            continue
        cv = out["candidates"][c]
        if cv["passedAll"]:
            escalate.append({"cand": c, "reason": "candidate passes all frozen criteria (a candidate for a separate adoption milestone, by meaning, not by score)"})
        else:
            for tag, m in cv["variants"].items():
                cr_ = m["verdict"].get("criteria") or {}
                if cr_ and not cr_.get("iii_coefficient", True) and cr_.get("i_within10s") and cr_.get("ii_lostCreated") and cr_.get("iv_tail"):
                    escalate.append({"cand": c, "variant": tag, "reason": "fails only the coefficient criterion (iii) while passing (i), (ii), (iv)"})
    gates = {"G2a": {"passed": bool(g2a), "bad": bad[:4]}, "G1": {"passed": bool(g1)}, "d0PositiveControl": {"passed": all(v["equal"] for v in d0check.values()), "perVariant": d0check},
             "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after}, "stops": {"passed": not stops, "items": stops[:10]},
             "hitAccounting": {t: {"nHit": b[t]["nHit"], "nHitCalls": b[t]["nHitCalls"]} for t in b}}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = all(gates[k]["passed"] for k in ("G1", "G2a", "d0PositiveControl", "controls", "stops"))
    print("wrote", out_path, json.dumps({k: gates[k]["passed"] for k in ("G1", "G2a", "d0PositiveControl", "controls", "stops")}), "passed:", {c: out["candidates"][c]["passedAll"] for c in CANDS})
    return 0 if ok else 3


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    cands = {c: {"passedAll": v["passedAll"], "variants": {t: {"verdict": m["verdict"], "channels": m["channels"], "shiftAbs": m.get("shiftAbs"), "lostCreatedShare": m["lostCreatedShare"], "regression": m["regression"]} for t, m in v["variants"].items()}} for c, v in res["candidates"].items()}
    return {"_provenance": "GENERATED by tools/firststart_candidates.py (M892, spec analyses/M892_spec.md). Do not hand-edit. A method record on data already seen: pre-registered candidate first-start definitions evaluated on thinned and native rpm series; no definition is adopted; never a correction, never a cadence effect.",
            "covers": ["interDriveCarryover.regressionModel outcome"],
            "wording": "candidate definitions of the first engine-on onset or start event evaluated under thinning (fast f=2,3; slow f=2): 'met the pre-registered thinning criteria' / 'density-stable at the tested thinnings' means only that; D1-D3 are level rules (a different quantity from the released start-event detector D0); the candidates and thresholds were written after the M890 / M891 results were known; thinning subsamples the same polling and is not a real sparser logger; no thesis use of the first-start statistic is licensed by this record",
            "readingNotes": ["No candidate met all pre-registered thinning criteria (fast f=2,3; slow f=2); D1-D3 missed only criterion (iv) in slow f=2 p=1, by one drive of 745 (a lone one-sample burst at the native onset that thinning drops); D4 missed criterion (iv) with 2 drives and criterion (iii); nothing was retuned.",
                             "D1-D3 are the first engine-on sample after logging start (level rules); D0 and D4 are the first start event after an observed off run: different quantities, not alternatives that estimate the same thing. D1-D3 give outcome 0 (engine on at the first sample) for about 2 percent of the pair rows (denominator: pair rows with a native outcome), left-censored because logging starts 20-30 s after key-on.",
                             "Thinning subsamples the same polling; it is not a sparser logger and cannot show which detection is correct. The criteria were written after the M890 / M891 results were known; the two failing drives are now known, so any rule built on them is post hoc. Only the D0 scale is anchored to the stored value; the own scales of D1, D3 and D4 were not reproduced blind (the audit has no bootstrap). One vehicle.",
                             "No thesis use of the first-start statistic is licensed by this record; the next step is an owner decision on which meaning of first start the thesis needs."],
            "thresholds": res["thresholds"], "nativeScale": res["nativeScale"], "gapStats": res["gapStats"], "candidates": cands, "gates": res["gates"], "population": res["population"],
            "escalate": {"status": "escalated items, if any, are ruled by the Director in analyses/M892_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "items": res["escalate"][:40]},
            "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(os.path.join(ROOT, "compute_summary_arrays.py")), "specSha256": res["specSha256"], "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "m890ResultSha256": res["m890ResultSha256"]},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); adoption of any candidate needs its own milestone"}


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not all(g[k]["passed"] for k in ("G1", "G2a", "d0PositiveControl", "controls", "stops")):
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
