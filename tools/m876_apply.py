#!/usr/bin/env python3
"""M876 (analyses/M876_spec.md Rev 2): the legacy `socHysteresis` block moves to the ONE engine On/Off rule (rpm > 400, tools/engine_on_rule.py); the former rpm > 500 results are kept as the labelled `socHysteresis.former500`.
Modes (run in this order):
  --g1            gate G1 (STOP on a miss): the released function with the explicit former gate reproduces the stored block EXACTLY; then the block at the rule is computed (audit/tmp/m876_block400.json),
                  the former500 archive is written (analyses/M876_former500.json + .sha256) and the escalation report (analyses/M876_escalation.json) is built.
  --splice-block  writes ONLY socHysteresis (the block at the rule + former500, stamp re-issued) into summary_arrays.json; refuses when an escalation trigger fired unless --reviewed (a Director ruling) is given.
  --ratio-check   after tools/m497_refresh.py: the start-ratio escalation triggers (rung, thinSupport, frozenBins, interval) against the archived former500 start ratio.
Usage: python tools/m876_apply.py --g1 | --splice-block [--reviewed] | --ratio-check"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd

KEY = "socHysteresis"
EXTRA = ("startRatioClustered", "decimationBracket", "former500")                  # additive leaves outside the function output
TABLES = ("startProbBySoc", "stopProbBySoc", "startProbBySocSpeed", "stopProbBySocSpeed")
ARCHIVE = os.path.join(ROOT, "analyses", "M876_former500.json")
ESC = os.path.join(ROOT, "analyses", "M876_escalation.json")
BLOCK400 = os.path.join(ROOT, "audit", "tmp", "m876_block400.json")
SPEC = os.path.join(ROOT, "analyses", "M876_spec.md")
RAW_ONLY = os.environ.get("XT_RAW_ONLY") or next((p for p in (os.path.join(ROOT, "raw_only"), os.path.join(ROOT, "..", "xtrail-repo", "raw_only")) if os.path.isdir(p)), None)


def canon(o):
    return json.dumps(json.loads(json.dumps(o, default=float)), sort_keys=True)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def ctx():
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    fl = drc.make_frame_loader(raw_dir=os.path.abspath(RAW_ONLY))
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    return C, fl, dm


def cells(block, tab):
    return {(r["socBin"], r.get("speedBand")): r for r in (block.get(tab) or [])}


def escalation(old, new, flick):
    """pre-registered triggers (spec Rev 2 R5) at block level; each is reported, any trigger stops the splice until a Director ruling."""
    trig = {}
    top = lambda b: sorted(c["socBin"] for c in (b.get("stationaryVsHighwayContrast") or []))
    trig["top5ContrastMembershipChanged"] = bool(top(old) != top(new))
    sup = {}
    for t in TABLES:
        o, n = cells(old, t), cells(new, t)
        ch = []
        for k in sorted(set(o) | set(n), key=lambda x: (x[0], str(x[1]))):
            so = (k in o, (o[k]["n"] >= 200) if k in o else None)
            sn = (k in n, (n[k]["n"] >= 200) if k in n else None)
            if so != sn:
                ch.append({"cell": "%s|%g|%s" % (t, k[0], k[1]), "former500": {"displayed": so[0], "n>=200": so[1]}, "new": {"displayed": sn[0], "n>=200": sn[1]}})
        sup[t] = ch
    trig["supportStatusChangedCells"] = sup
    trig["anySupportStatusChange"] = bool(any(sup.values()))
    trig["fired"] = bool(trig["top5ContrastMembershipChanged"] or trig["anySupportStatusChange"])
    return trig


def flicker(C, fl, dm):
    """report only: grid seconds in the reclassified band 380-520 rpm and short engine-off gaps (<= 2 s) between engine-on runs, at the rule and at the former gate."""
    tot = band = 0
    gaps = {"rule": 0, "former": 0}
    for fn in dm["file"]:
        fr = fl(fn)
        if fr is None:
            continue
        g = C._soc_hysteresis_grid(fr)
        if g is None:
            continue
        g = g.dropna(subset=["rpm", "soc"])
        if len(g) < 5:
            continue
        r = g["rpm"].to_numpy()
        tot += len(r); band += int(((r > 380) & (r <= 520)).sum())
        for key, thr in (("rule", float(C._ER.THRESHOLD_RPM)), ("former", float(C.SOCHYST_FORMER_RPM))):
            on = r > thr
            i = 0
            while i < len(on):
                if not on[i]:
                    j = i
                    while j < len(on) and not on[j]:
                        j += 1
                    if 0 < i and j < len(on) and (j - i) <= 2:
                        gaps[key] += 1
                    i = j
                else:
                    i += 1
    return {"validGridSeconds": tot, "secondsIn380to520rpm": band, "densityIn380to520": (band / tot if tot else None), "offGapsLe2sBetweenOnRuns": gaps}


def g1():
    C, fl, dm = ctx()
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    stored = A[KEY]
    core = {k: v for k, v in stored.items() if k not in EXTRA}
    b500 = C._soc_hysteresis_summary(dm, frame_loader=fl, engine_on_rpm=C.SOCHYST_FORMER_RPM)
    ok = canon(b500) == canon(core)
    print("G1 explicit-500 regression:", "PASS" if ok else "FAIL")
    if not ok:
        diffs = [k for k in set(b500) | set(core) if canon(b500.get(k)) != canon(core.get(k))]
        raise SystemExit("STOP: G1 failed; differing keys " + str(diffs[:8]))
    if C._ER.THRESHOLD_RPM != 400.0:
        raise SystemExit("STOP: the rule constant is not 400")
    b400 = C._soc_hysteresis_summary(dm, frame_loader=fl)
    os.makedirs(os.path.dirname(BLOCK400), exist_ok=True)
    json.dump(b400, open(BLOCK400, "w", encoding="utf-8", newline="\n"), indent=1, default=float)
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    arch = {"label": "socHysteresis at the former rpm > 500 gate (pre-M876); a labelled sensitivity, kept by the owner decision of 2026-12-09 (the block moved to the one engine On/Off rule, rpm > 400)",
            "basisRpmGate": 500, "basisStatus": "former gate (pre-unification)", "masterMd5": md5, "specSha256": sha(SPEC),
            "former500": {k: stored[k] for k in stored if k in core or k in ("startRatioClustered", "decimationBracket")}}
    json.dump(arch, open(ARCHIVE, "w", encoding="utf-8", newline="\n"), indent=1, default=float)
    open(ARCHIVE.replace(".json", ".sha256"), "w", encoding="utf-8", newline="\n").write(sha(ARCHIVE))
    esc = {"milestone": "M876", "masterMd5": md5, "specSha256": sha(SPEC), "blockLevel": escalation(core, b400, None), "flicker": flicker(C, fl, dm),
           "countsFormer500": {k: core.get(k) for k in ("nDrivesCovered", "nAtRiskStart", "nStarts", "nAtRiskStop", "nStops")}, "countsRule": {k: b400.get(k) for k in ("nDrivesCovered", "nAtRiskStart", "nStarts", "nAtRiskStop", "nStops")}}
    json.dump(esc, open(ESC, "w", encoding="utf-8", newline="\n"), indent=1, default=float)
    print("block at the rule written;", "ESCALATION FIRED" if esc["blockLevel"]["fired"] else "no block-level escalation trigger", "| counts former500", esc["countsFormer500"], "| rule", esc["countsRule"])
    return 0


def splice_block(reviewed):
    esc = json.load(open(ESC, encoding="utf-8"))
    arch = json.load(open(ARCHIVE, encoding="utf-8"))
    if sha(ARCHIVE) != open(ARCHIVE.replace(".json", ".sha256"), encoding="utf-8").read().strip():
        raise SystemExit("STOP: the former500 archive does not match its sha256")
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    if esc["masterMd5"] != md5 or arch["masterMd5"] != md5:
        raise SystemExit("STOP: the escalation report or the archive is not keyed to the current master MD5")
    if esc["blockLevel"]["fired"] and not reviewed:
        raise SystemExit("STOP: a pre-registered escalation trigger fired; a Director ruling is required (run with --reviewed after it)")
    b400 = json.load(open(BLOCK400, encoding="utf-8"))
    P = "summary_arrays.json"
    raw = open(P, encoding="utf-8", newline="").read()
    A = json.loads(raw)
    old = copy.deepcopy(A)
    blk = dict(b400)
    blk["former500"] = arch["former500"]
    blk["former500"]["_note"] = "labelled sensitivity at the former rpm > 500 gate; frozen by M876 (analyses/M876_former500.json); restored by the ingestion stage tools/m876_former500.py"
    A[KEY] = blk
    import stamp_common as _sc
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    st = copy.deepcopy(A["_artifactStamps"][KEY])
    st.update(generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed",
              computationStatusNote="M876: recomputed at the one engine On/Off rule (rpm > 400) by tools/m876_apply.py from the cached frames (owner decision 2026-12-09, spec analyses/M876_spec.md Rev 2); the former rpm > 500 results are the labelled socHysteresis.former500")
    A["_artifactStamps"][KEY] = _sc.carry_declared(old["_artifactStamps"][KEY], st)
    chk = copy.deepcopy(A); chk.pop(KEY); chk["_artifactStamps"].pop(KEY)
    o2 = copy.deepcopy(old); o2.pop(KEY); o2["_artifactStamps"].pop(KEY)
    assert chk == o2, "unexpected change outside /socHysteresis"
    open(P, "w", encoding="utf-8", newline="").write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    print("spliced socHysteresis (block at the rule + former500, stamp re-issued); isolation diff ok")
    return 0


def ratio_check():
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    new = (A[KEY].get("startRatioClustered") or {})
    old = ((A[KEY].get("former500") or {}).get("startRatioClustered") or {})
    if not new or not old:
        raise SystemExit("STOP: the start ratio of the rule or of former500 is missing")
    lo, hi = (old.get("dayBootstrap") or {}).get("lo"), (old.get("dayBootstrap") or {}).get("hi")
    trig = {"decisionRungChanged": bool(old["decision"]["wording"] != new["decision"]["wording"]), "thinSupportChanged": bool(old["decision"]["thinSupport"] != new["decision"]["thinSupport"]),
            "frozenBinsChanged": bool(old.get("frozenBins") != new.get("frozenBins")), "newRatioOutsideFormer500DayInterval": bool(lo is not None and hi is not None and not (lo <= new["R"] <= hi)),
            "R": {"former500": old.get("R"), "rule": new.get("R")}, "former500DayInterval": [lo, hi], "ruleDayInterval": [(new.get("dayBootstrap") or {}).get("lo"), (new.get("dayBootstrap") or {}).get("hi")],
            "pairedLogRatio_note": "log(R_rule / R_former500) = %.4f" % float(np.log(new["R"] / old["R"]))}
    trig["fired"] = bool(trig["decisionRungChanged"] or trig["thinSupportChanged"] or trig["frozenBinsChanged"] or trig["newRatioOutsideFormer500DayInterval"])
    esc = json.load(open(ESC, encoding="utf-8"))
    esc["ratioLevel"] = trig
    json.dump(esc, open(ESC, "w", encoding="utf-8", newline="\n"), indent=1, default=float)
    print("start-ratio escalation:", "FIRED" if trig["fired"] else "none", json.dumps({k: v for k, v in trig.items() if k != "pairedLogRatio_note"}, default=float)[:500])
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--g1" in a:
        sys.exit(g1())
    if "--splice-block" in a:
        sys.exit(splice_block("--reviewed" in a))
    if "--ratio-check" in a:
        sys.exit(ratio_check())
    print(__doc__)
    sys.exit(2)
