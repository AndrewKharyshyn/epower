#!/usr/bin/env python3
"""M891 (analyses/M891_spec.md Rev 2): leverage and influence of the minute-scale later-trigger pairs on the first-start regression under thinning (M890 follow-up).
Phase 1 reuses tools/firststart_decomposition._build (native trajectory, thinned cached frames of ONE cadence stratum; first-start parts t0 / trigger per pair); phase 2 is closed-form OLS (np.linalg.lstsq, native row order, as the released _dayboot_ols point estimate):
exact decomposition dB = O(C) - N(C) = A y_diff by pair, the revert cell O_rS60, trimming by |dfbeta|, native leverage (smallest k flipping the sign), leave-one-day-out, alternative estimators (signs only).
Modes: --run OUT.json [--workers 5] | --splice OUT.json.  Every open() passes encoding="utf-8". A sensitivity record: never a correction, never a cadence effect, never causal."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import firststart_decomposition as FSD
import interdrive_matched_regression as M889

SPEC = os.path.join(ROOT, "analyses", "M891_spec.md")
ERRATUM = os.path.join(ROOT, "analyses", "M891_erratum.md")
KEY, LEAF = "interDriveCarryover", "influenceRecord"
VARIANTS = FSD.VARIANTS
PRED = ["arrivalPmC", "parkingGapH", "arrivalSocPct"]
NAMES = ["intercept", "arrivalPmC", "parkingGapH", "arrivalSocPct"]


def design(df):
    return np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in PRED])


def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def dfbeta(X, y):
    """unscaled dfbeta of every pair for every coefficient: (X'X)^-1 x_i e_i / (1 - h_ii); returns (n, 4) and Cook's distance"""
    XtXi = np.linalg.inv(X.T @ X)
    beta = ols(X, y)
    e = y - X @ beta
    h = np.einsum("ij,jk,ik->i", X, XtXi, X)
    d = (X @ XtXi) * (e / (1.0 - h))[:, None]
    p = X.shape[1]; s2 = float(e @ e) / (len(y) - p)
    cook = (e ** 2 / (p * s2)) * (h / (1.0 - h) ** 2)
    return d, cook, h, XtXi


def sets_of(nat, pn, pv, thresholds=(60.0, 10.0)):
    """common pairs C (both outcomes defined, complete predictors, day) in native order with y_n, y_v, the trigger shift and the S60 / S10 flags"""
    a = pd.DataFrame(nat)[FSD.KEEP]
    rows = []
    for i, (nx, x) in enumerate(zip(a["nextFile"], a["followingTimeToFirstStartS"])):
        ch = FSD.channel(pn.get(nx), pv.get(nx))
        if ch in ("lost", "created", "undefined", "undefinedParts"):
            continue
        yn, yv = FSD.outcome_of(*pn[nx]), FSD.outcome_of(*pv[nx])
        if yn is None or yv is None:
            continue
        shift = (pv[nx][1] - pn[nx][1]) / 1e9
        rows.append((i, yn, yv, shift, ch))
    idx = [r[0] for r in rows]
    c = a.iloc[idx].reset_index(drop=True)
    ok = c[PRED + ["day"]].notna().all(axis=1).to_numpy()
    c = c[ok].reset_index(drop=True)
    r = [rows[k] for k in range(len(rows)) if ok[k]]
    out = c[["prevFile", "nextFile", "day"] + PRED].copy()
    out["yn"] = [x[1] for x in r]; out["yv"] = [x[2] for x in r]; out["shift"] = [x[3] for x in r]; out["chan"] = [x[4] for x in r]
    out["S60"] = (out["chan"] == "later") & (out["shift"] > thresholds[0])
    out["S10"] = (out["chan"] == "later") & (out["shift"] > thresholds[1])
    return out


def sign_only_estimators(X, y):
    import statsmodels
    import statsmodels.api as sm
    out = {"statsmodelsVersion": statsmodels.__version__}
    out["log1pOLS"] = float(ols(X, np.log1p(y))[1])
    try:
        q = sm.QuantReg(y, X).fit(q=0.5)
        out["median"] = float(q.params[1]); out["medianIterations"] = int(getattr(q, "n_iter", -1))
    except Exception as ex:
        out["median"] = None; out["medianError"] = repr(ex)
    try:
        r = sm.RLM(y, X, M=sm.robust.norms.HuberT(t=1.345)).fit()
        out["huber"] = float(r.params[1]); out["huberConverged"] = (None if getattr(r, "converged", None) is None else bool(r.converged)); out["huberIterations"] = int(len((getattr(r, "fit_history", None) or {}).get("deviance", [])))
    except Exception as ex:
        out["huber"] = None; out["huberError"] = repr(ex)
    return out


def analyse(C, scale):
    X = design(C); yn, yv = C["yn"].to_numpy(float), C["yv"].to_numpy(float)
    bn, bo = ols(X, yn), ols(X, yv)
    dB = bo - bn
    A = np.linalg.inv(X.T @ X) @ X.T                              # beta = A y; the arrivalPmC row is A[1]
    contrib = A[1] * (yv - yn)                                     # exact: sum = dB[1]
    s60, s10 = C["S60"].to_numpy(bool), C["S10"].to_numpy(bool)
    out = {"nC": int(len(C)), "nS60": int(s60.sum()), "nS10": int(s10.sum()), "nS10only": int((s10 & ~s60).sum()), "scale": float(scale),
           "N_C": {NAMES[i]: float(bn[i]) for i in range(4)}, "O_C": {NAMES[i]: float(bo[i]) for i in range(4)}, "dB_arrivalPmC": float(dB[1]),
           "decomposition": {"S60": float(contrib[s60].sum()), "nonS60": float(contrib[~s60].sum()), "S10only": float(contrib[s10 & ~s60].sum()), "sumEqualsDB": bool(abs(contrib.sum() - dB[1]) < 1e-9)},
           "leverage": {"meanAbsA_S60": float(np.mean(np.abs(A[1][s60]))) if s60.any() else None, "meanAbsA_rest": float(np.mean(np.abs(A[1][~s60]))),
                        "meanAbsDy_S60": float(np.mean(np.abs((yv - yn)[s60]))) if s60.any() else None, "meanAbsDy_rest": float(np.mean(np.abs((yv - yn)[~s60])))},
           "days": {"nDaysS60": int(C.loc[s60, "day"].nunique()), "nDays": int(C["day"].nunique())}}
    # revert cells (rows unchanged, no selection)
    for nm, m in (("O_rS60", s60), ("O_rS10", s10)):
        y = yv.copy(); y[m] = yn[m]
        out[nm] = float(ols(X, y)[1])
    # secondary: the post-treatment subset Cs
    if s60.any() and (~s60).sum() > 20:
        keep = ~s60
        out["Cs"] = {"N": float(ols(X[keep], yn[keep])[1]), "O": float(ols(X[keep], yv[keep])[1]), "selectionTerm": float(ols(X[keep], yn[keep])[1] - bn[1])}
    if s60.sum() >= 15:
        out["S60only"] = {"N": float(ols(X[s60], yn[s60])[1]), "O": float(ols(X[s60], yv[s60])[1]), "descriptiveOnly": True}
    # non-circular trimming by |dfbeta| (union over N(C) and O(C))
    dfn, cn, hn, _ = dfbeta(X, yn); dfo, co, ho, _ = dfbeta(X, yv)
    trim = {}
    for k in sorted({int(s60.sum()), 10}):
        un = set(np.argsort(-np.abs(dfn[:, 1]))[:k]) | set(np.argsort(-np.abs(dfo[:, 1]))[:k])
        keep = np.ones(len(C), bool); keep[list(un)] = False
        if keep.sum() > 20:
            tn, to_ = float(ols(X[keep], yn[keep])[1]), float(ols(X[keep], yv[keep])[1])
            trim["k%d" % k] = {"nDropped": int(len(un)), "N": tn, "O": to_, "dB": to_ - tn, "overlapWithS60": int(sum(1 for u in un if s60[u])), "signFlipsInN": bool(np.sign(tn) != np.sign(bn[1])), "signDiffersNvsO": bool(np.sign(tn) != np.sign(to_))}
    out["trimByDfbeta"] = trim
    out["cookMax"] = {"N": float(cn.max()), "O": float(co.max())}
    out["top10Dfbeta"] = [{"pair": "%s>%s" % (C["prevFile"].iloc[i], C["nextFile"].iloc[i]), "dfbetaN": float(dfn[i, 1]), "dfbetaO": float(dfo[i, 1]), "S60": bool(s60[i]), "chan": C["chan"].iloc[i]} for i in np.argsort(-np.abs(dfo[:, 1]))[:10]]
    out["alternativeEstimators"] = {"N_C": sign_only_estimators(X, yn), "O_C": sign_only_estimators(X, yv)}
    # reading rule (pre-registered)
    material = abs(dB[1]) >= 0.25 * scale
    if not material or int(s60.sum()) < 15:
        out["reading"] = "not classified"
    else:
        out["reading"] = "S60-associated" if abs(out["O_rS60"] - bn[1]) < 0.25 * scale else "not associated with S60"
    return out


def native_leverage(nat, scale):
    """native estimate on the 725 complete cases: smallest k of removed pairs (ordered by the signed change on removal, exact refit) that flips the sign or moves arrivalPmC by 1 x scale; leave-one-day-out"""
    d = pd.DataFrame(nat)[FSD.KEEP]
    d = d.dropna(subset=["followingTimeToFirstStartS"] + PRED + ["day"]).reset_index(drop=True)
    X = design(d); y = d["followingTimeToFirstStartS"].to_numpy(float)
    b = ols(X, y); df, cook, h, _ = dfbeta(X, y)
    delta = -df[:, 1]                                              # change of the arrivalPmC estimate on removing pair i
    toward = np.argsort(-delta) if b[1] < 0 else np.argsort(delta)
    res = {"n": int(len(d)), "estimate": float(b[1]), "flipK": None, "scaleK": None, "byK": {}}
    keep = np.ones(len(d), bool)
    for k in range(1, 201):
        keep[toward[k - 1]] = False
        bk = float(ols(X[keep], y[keep])[1])
        if k in (1, 5, 10, int(round(0.01 * len(d))), int(round(0.02 * len(d)))):
            res["byK"][str(k)] = bk
        if res["flipK"] is None and np.sign(bk) != np.sign(b[1]):
            res["flipK"] = k
        if res["scaleK"] is None and abs(bk - b[1]) >= scale:
            res["scaleK"] = k
        if res["flipK"] is not None and res["scaleK"] is not None and k >= int(round(0.02 * len(d))):
            break
    res["flipShare"] = (res["flipK"] / len(d)) if res["flipK"] else None
    days = sorted(d["day"].unique())
    lod = {dy: float(ols(X[(d["day"] != dy).to_numpy()], y[(d["day"] != dy).to_numpy()])[1]) for dy in days}
    res["leaveOneDayOut"] = {"min": min(lod.values()), "max": max(lod.values()), "argmin": min(lod, key=lod.get), "argmax": max(lod, key=lod.get), "anySignChange": bool(any(np.sign(v) != np.sign(b[1]) for v in lod.values()))}
    res["maxCook"] = float(cook.max())
    return res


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
        for k, r in enumerate(ex.map(FSD._build, jobs, chunksize=1), 1):
            b[r["tag"]] = r; print("build", k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = M889._fingerprints()
    nat, pn = b["native"]["pf"], b["native"]["parts"]
    stored = A[KEY]["regressionModel"]["dayClusteredBootstrap"]["coefficients"]
    ci = stored["arrivalPmC"]["ci95"]; scale = (ci[1] - ci[0]) / 3.92
    # G2a: closed-form OLS on the native complete cases equals the stored bootstrap point estimates
    d = pd.DataFrame(nat)[FSD.KEEP].dropna(subset=["followingTimeToFirstStartS"] + PRED + ["day"]).reset_index(drop=True)
    bn = ols(design(d), d["followingTimeToFirstStartS"].to_numpy(float))
    g2a_diff = {NAMES[i]: float(abs(bn[i] - stored[NAMES[i]]["estimate"])) for i in range(4)}
    g2a = len(d) == A[KEY]["regressionModel"]["nPairs"] and all(v <= 5e-5 for v in g2a_diff.values())
    # G1: f = 1 wrapped job: every pair unchanged / undefined, O(C) = N(C)
    C1 = sets_of(nat, pn, b["wrapped_1"]["parts"])
    w1 = {}
    for nx in pd.DataFrame(nat)["nextFile"]:
        c = FSD.channel(pn.get(nx), b["wrapped_1"]["parts"].get(nx)); w1[c] = w1.get(c, 0) + 1
    g1 = all(k in ("unchanged", "undefined", "undefinedParts") for k in w1) and float(np.abs(C1["yn"].to_numpy() - C1["yv"].to_numpy()).max()) == 0.0
    m890 = json.load(open("analyses/M890_firststart_decomposition.json", encoding="utf-8"))
    out = {"milestone": "M891", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "m890ResultSha256": hashlib.sha256(open("analyses/M890_firststart_decomposition.json", "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("influence_record.py", "firststart_decomposition.py", "interdrive_matched_regression.py")},
           "scale": scale, "population": {k: len(v) for k, v in st.items()}, "nativeLeverage": native_leverage(nat, scale), "strata": {}}
    cons, escalate = {}, []
    for s in ("fast", "slow"):
        sv = {}
        for f_, p_ in VARIANTS[s]:
            tag = "%s_%d_%d" % (s, f_, p_)
            C = sets_of(nat, pn, b[tag]["parts"])
            r = analyse(C, scale)
            stratum_next = set(st[s])
            r["outsideStratumUnchanged"] = bool(all(((pn.get(nx) == b[tag]["parts"].get(nx)) or nx in stratum_next) for nx in C["nextFile"]))
            m890c = m890["strata"][s][tag]["cells"]
            cons[tag] = {"nMine": r["nC"], "nM890Ncm": m890c["Ncm"]["nPairs"], "mineN": r["N_C"]["arrivalPmC"], "m890N": m890c["Ncm"]["ols|arrivalPmC|est"], "mineO": r["O_C"]["arrivalPmC"], "m890O": m890c["Ocm"]["ols|arrivalPmC|est"]}
            cons[tag]["ok"] = (cons[tag]["nMine"] != cons[tag]["nM890Ncm"]) or (abs(cons[tag]["mineN"] - cons[tag]["m890N"]) <= 5e-5 and abs(cons[tag]["mineO"] - cons[tag]["m890O"]) <= 5e-5)
            sv[tag] = r
            signs = {"O_C": np.sign(r["O_C"]["arrivalPmC"]) != np.sign(r["N_C"]["arrivalPmC"]), "O_rS60": np.sign(r["O_rS60"]) != np.sign(r["N_C"]["arrivalPmC"])}
            if any(signs.values()):
                escalate.append({"stratum": s, "variant": tag, "reason": "arrivalPmC sign differs from N(C) in cells", "cells": [k for k, v in signs.items() if v]})
            for e in ("median", "huber", "log1pOLS"):
                a_, o_ = r["alternativeEstimators"]["N_C"].get(e), r["alternativeEstimators"]["O_C"].get(e)
                ols_sign_change = np.sign(r["O_C"]["arrivalPmC"]) != np.sign(r["N_C"]["arrivalPmC"])
                if a_ is not None and o_ is not None and (np.sign(o_) != np.sign(a_)) != bool(ols_sign_change):
                    escalate.append({"stratum": s, "variant": tag, "reason": "alternative estimator sign change differs from OLS", "estimator": e})
        out["strata"][s] = sv
    gates = {"G2a": {"passed": bool(g2a), "absDiff": g2a_diff}, "G1": {"passed": bool(g1), "wrappedChannelCounts": w1}, "consistencyWithM890": {"passed": all(v["ok"] for v in cons.values()), "perVariant": cons},
             "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "outsideStratumUnchanged": {"passed": all(v["outsideStratumUnchanged"] for s in out["strata"].values() for v in s.values())}}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = all(gates[k]["passed"] for k in ("G1", "G2a", "consistencyWithM890", "controls", "outsideStratumUnchanged"))
    print("wrote", out_path, json.dumps({k: gates[k]["passed"] for k in ("G1", "G2a", "consistencyWithM890", "controls", "outsideStratumUnchanged")}), "nEscalate", len(escalate))
    return 0 if ok else 3


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    strata = {s: {tag: {k: v for k, v in r.items() if k not in ("top10Dfbeta",)} | {"top10Dfbeta": r["top10Dfbeta"][:5]} for tag, r in sv.items()} for s, sv in res["strata"].items()}
    return {"_provenance": "GENERATED by tools/influence_record.py (M891, spec analyses/M891_spec.md). Do not hand-edit. A sensitivity record on data already seen: closed-form refits of the first-start regression on the common pairs of thinned runs; never applied to a displayed value, never a correction, never a cadence effect, never causal.",
            "covers": ["interDriveCarryover.regressionModel"],
            "wording": "leverage and influence of the later-trigger pairs on the arrivalPmC OLS estimate under thinning (first start detected from logged rpm), descriptive: the exact decomposition by pair, a revert cell, trimming by |dfbeta|, native leverage and leave-one-day-out; S60 (trigger later by more than 60 s) and S10 are post hoc sets; labels are S60-associated / not associated with S60; alternative estimators are other estimands, signs only; one vehicle, associations only; the audit reproduces point estimates only",
            "readingNotes": ["Under the pre-registered Rev 2 rule the changes of the arrivalPmC OLS estimate in slow f=2 (p=0, p=1) and fast f=3 (p=0, p=1) are S60-associated (S60: later-trigger pairs shifting by more than 60 s, a post hoc set): the exact decomposition places almost all of the change on those pairs, and reverting only their outcomes (rows unchanged) returns the thinned fit to the native estimate; first start detected from logged rpm.",
                             "Fast f=3 p=2 is labelled 'not associated with S60' with a margin of 0.002 over the threshold (borderline; reported as is, not retuned).",
                             "The slow sign change is specific to the OLS estimator; the median, Huber M-estimator and log1p estimates are other estimands compared on sign only (they keep the negative sign) and were not audited; one pair carries a large share of the slow change.",
                             "Native leverage uses a ONE-SHOT full-sample dfbeta ranking with exact refits after each removal; a greedy re-ranked removal is more extreme and is cited only as an audit diagnostic (analyses/M891_audit_lev.json, sha256 in auditDiagnostics); the native estimate keeps its sign under leave-one-day-out, and one native pair has a Cook distance near 1 (its arrivalPmC dfbeta is small).",
                             "Sensitivity on data already seen; thinning cannot show which detection is correct; one vehicle, associations only."],
            "auditDiagnostics": {"file": "analyses/M891_audit_lev.json", "sha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M891_audit_lev.json"), "rb").read()).hexdigest(), "label": "audit diagnostic, post hoc: greedy re-ranked removal; not tool-written"},
            "gates": res["gates"], "population": res["population"], "scale": res["scale"], "nativeLeverage": dict(res["nativeLeverage"], ordering="one-shot full-sample dfbeta ranking with exact refits after each removal"), "strata": strata,
            "escalate": {"status": "escalated items, if any, are ruled by the Director in analyses/M891_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "items": res["escalate"][:40]},
            "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(os.path.join(ROOT, "compute_summary_arrays.py")), "specSha256": res["specSha256"], "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "m890ResultSha256": res["m890ResultSha256"]},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); no thesis use of the first-start statistic until a density-stable definition is pre-registered and in place"}


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not all(g[k]["passed"] for k in ("G1", "G2a", "consistencyWithM890", "controls", "outsideStratumUnchanged")):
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
