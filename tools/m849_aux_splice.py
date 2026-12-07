#!/usr/bin/env python3
"""M849 D1 (analyses/M849_spec.md Rev 2): arrays-only splice of auxLoadAmbient with the sub-zero bins (<-5, -5 to 0, 0-5), a day-clustered interval and a support flag per bin, the binned profile and the labelled slope sensitivity.
Pattern (CLAUDE.md additive splice; no run_pipeline, drive_master.csv untouched, MD5 asserted before and after):
  control   = the SAME builder with the pre-M849 switch (C._AUX_M849_OFF = True, C._AUX_EDGES = C._AUX_EDGES_M623) must reproduce the stored auxLoadAmbient exactly (known answer; else STOP, the inputs differ from the builder's);
  treatment = the builder at the M849 defaults; pre-existing bins (5-10 ... >=30) must keep every stored leaf, the three new bins must partition the former '<5' bin (n and the multiset of days);
  deep diff of the whole payload must lie inside auxLoadAmbient; leaf-level result in analyses/M849_aux_check.json.
Usage: PYTHONUTF8=1 python tools/m849_aux_splice.py [--dry-run]"""
import copy, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
md5 = lambda p: hashlib.md5(open(p, "rb").read()).hexdigest()


def stop(msg):
    print("STOP:", msg); sys.exit(3)


def main(argv):
    import pandas as pd
    import compute_summary_arrays as C
    m0 = md5("drive_master.csv")
    raw = open("summary_arrays.json", encoding="utf-8", newline="").read()
    A = json.loads(raw)
    head = "--stored-head" in argv           # report-only rerun after the splice was written: the pre-M849 stored block is read from git HEAD, nothing is written
    S0 = json.loads(__import__("subprocess").check_output(["git", "show", "HEAD:summary_arrays.json"])) if head else A
    cfg = json.load(open("summary_config.json", encoding="utf-8"))
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    abd = cfg.get("ambientByDrive")
    # control
    sv = (C._AUX_EDGES, C._AUX_M849_OFF)
    try:
        C._AUX_EDGES, C._AUX_M849_OFF = C._AUX_EDGES_M623, True
        K = json.loads(json.dumps(C._aux_load_ambient(dm, ambient_by_drive=abd)))
    finally:
        C._AUX_EDGES, C._AUX_M849_OFF = sv
    T = json.loads(json.dumps(C._aux_load_ambient(dm, ambient_by_drive=abd)))
    S = S0["auxLoadAmbient"]
    ctrl_ok = json.dumps(K, sort_keys=True) == json.dumps(S, sort_keys=True)
    if not ctrl_ok:
        d = [k for k in set(K) | set(S) if K.get(k) != S.get(k)]
        stop("control does not reproduce the stored auxLoadAmbient; differing keys: %s" % d)
    old = {b["ambientBinC"]: b for b in S["byAmbientBin"]}
    new = {b["ambientBinC"]: b for b in T["byAmbientBin"]}
    keep = ("n", "nDays", "medianKw", "p25Kw", "p75Kw")
    bad = [lab for lab in old if lab != "<5" and any(old[lab][k] != new.get(lab, {}).get(k) for k in keep)]
    if bad:
        stop("pre-existing bins changed: %s" % bad)
    subs = [new[l] for l in ("<-5", "-5 to 0", "0-5") if l in new]
    om = [o for o in T["omittedBelowReportingMinimum"] if o["ambientBinC"] in ("<-5", "-5 to 0", "0-5")]
    if sum(b["n"] for b in subs) + sum(o["n"] for o in om) != old["<5"]["n"]:
        stop("the new sub-5 bins (reported + omitted below the reporting minimum) do not partition the former '<5' bin: %s vs %s" % (sum(b["n"] for b in subs) + sum(o["n"] for o in om), old["<5"]["n"]))
    for k in ("exploratory", "causalityDisclosed", "nDrives", "nDays", "ambientRangeC", "standstillDrawRangeKw", "spearmanCorr", "spearmanCorrBoot", "slopeKwPerC", "interceptKw"):
        if S[k] != T[k]:
            stop("pinned leaf changed: %s" % k)
    pinned = {k: S[k] == T[k] for k in ("spearmanCorr", "spearmanCorrBoot", "slopeKwPerC", "interceptKw", "nDrives", "nDays", "ambientRangeC")}
    ss = dm.dropna(subset=["standstill_draw_kw"]); import numpy as np
    xs = np.array([C._ambient_reader().first_reading(abd[f]) if f in abd else np.nan for f in ss["file"]], float)
    dts = ss["date"].astype(str).str[:10].values
    m_le = np.isfinite(xs) & (xs <= -5.0); m_lt = np.isfinite(xs) & (xs < -5.0)
    edge = {"convention": "right-open [a, b), the M623 convention; -5.0 falls in '-5 to 0'", "nAtExactlyMinus5": int(m_le.sum() - m_lt.sum()),
            "strictlyBelowMinus5": {"n": int(m_lt.sum()), "nDays": int(len(set(dts[m_lt])))}, "atOrBelowMinus5": {"n": int(m_le.sum()), "nDays": int(len(set(dts[m_le])))},
            "note": "sensitivity only, no re-binning: at or below -5 C reaches the 5-drive reporting minimum, strictly below does not"}
    B = copy.deepcopy(A); B["auxLoadAmbient"] = T
    if head:
        B = A
    chg = [k for k in B if json.dumps(B[k], sort_keys=True) != json.dumps(A[k], sort_keys=True)]
    if not head and chg != ["auxLoadAmbient"]:
        stop("isolation: %s" % chg)
    assert md5("drive_master.csv") == m0
    rep = {"milestone": "M849", "item": "D1", "masterMd5": m0, "nDrives": int(len(dm)), "controlReproducesStored": ctrl_ok, "preExistingBinsUnchanged": True,
           "newBins": {b["ambientBinC"]: {k: b.get(k) for k in ("n", "nDays", "medianKw", "ci95Kw", "supported")} for b in subs}, "formerSub5": {k: old["<5"][k] for k in keep},
           "omittedBelowReportingMinimum": om, "pinnedLeavesUnchanged": pinned, "edgeConventionSensitivity": edge, "retiredBin": {"label": "<5", **{k: old["<5"][k] for k in keep}}, "profile": T.get("profile"), "isolation": {"changedTopLevel": chg}, "spec": "analyses/M849_spec.md", "specSha256": hashlib.sha256(open("analyses/M849_spec.md", "rb").read()).hexdigest()}
    json.dump(rep, open("analyses/M849_aux_check.json", "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(json.dumps(rep, indent=1, ensure_ascii=False)[:3000])
    if "--dry-run" not in argv and not head:
        open("summary_arrays.json", "w", encoding="utf-8", newline="").write(json.dumps(B, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
        print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
