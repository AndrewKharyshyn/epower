#!/usr/bin/env python3
"""M845 finalisation of summary_arrays.json (additive, deep-diff asserted): adds engineRpmUnification.regenSensitivity300 (every displayed cell, from analyses/M845_regen_sensitivity.json), the admitted-interval evidence,
the B6 / b_nat comparison (analyses/M845_b6_at400.json versus the carried study), the hazard carry statement, and the wording splice of the CARRIED engineStartHazard strings (the carried study keeps its basis: 665 drives, onset at the former threshold).
Every number is read from the JSON files written by tools/m845_regen_sensitivity.py and tools/m441_study.py; nothing is typed.
Usage: PYTHONUTF8=1 python tools/m845_finalize.py"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
ARR = "summary_arrays.json"
md5 = lambda p: hashlib.md5(open(p, "rb").read()).hexdigest()
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    A = json.load(open(ARR, encoding="utf-8"))
    old = copy.deepcopy(A)
    U = A["engineRpmUnification"]
    S = json.load(open("analyses/M845_regen_sensitivity.json", encoding="utf-8"))
    rows = [{"path": r["path"], "eff400": r["eff400"], "eff300": r["eff300"], "delta": r["delta"], "pairedCi95": r["pairedCi95"], "n400": r["n400"], "n300": r["n300"], "days400": r["days400"], "days300": r["days300"],
             "status400": r["status400"], "status300": r["status300"]} for r in S["cells"]]
    sup = [r for r in S["cells"] if r["status400"] == "supported" and r["status300"] == "supported" and r["delta"] is not None]
    d = sorted(abs(r["delta"]) for r in sup)
    U["regenSensitivity300"] = {
        "label": "engine-off proxy at the FORMER threshold (rpm <= 300) against the unified rule (rpm <= 400): a labelled sensitivity, never a headline; paired day-clustered percentile bootstrap (seed 42, 4000 draws, common calendar days per cohort label), no multiplicity claim",
        "source": "analyses/M845_regen_sensitivity.json", "sourceSha256": sha("analyses/M845_regen_sensitivity.json"), "masterMd5": md5("drive_master.csv"), "method": S["method"],
        "nCells": S["nCells"], "summary": S["summary"], "nSupportedInBoth": len(sup),
        "supportedInBoth": {"medianAbsDeltaPp": round(d[len(d) // 2], 2) if d else None, "p90AbsDeltaPp": round(d[int(0.9 * len(d))], 2) if d else None, "maxAbsDeltaPp": round(d[-1], 2) if d else None,
                            "nPairedIntervalExcludesZero": sum(1 for r in sup if r["deltaExcludesZero"])},
        "cellsOnlyAt400": len(S["cellsOnlyAt400"]), "nOtherDisplayedLeavesChanged": S["nOtherLeavesChanged"],
        "admittedIntervals": S["admittedIntervals"], "cells": rows,
        "reading": "admitting the 300-400 rpm intervals as engine-off adds intervals to the numerator (battery-side charge) and the denominator (kinetic energy lost); the direction of the bias is not assumed; the added intervals are described by their own charge power and apparent recovery; the band cannot be classed fuelled or unfuelled from rpm alone"}
    b6 = json.load(open("analyses/M845_b6_at400.json", encoding="utf-8"))
    ci = b6.get("cadenceInvariance") or {}
    dec = ci.get("decision") or {}
    U["b6At400"] = {"source": "analyses/M845_b6_at400.json (tools/m441_study.py --out, the same pre-registered rule at the unified threshold)", "sourceSha256": sha("analyses/M845_b6_at400.json"), "decisionAt400": dec,
                    "carriedStudyAt300": {"supportedCellsFailing": A["regenDisplayV2"]["b6Reference"].get("supportedCellsFailing"), "nSupportedCells": A["regenDisplayV2"]["b6Reference"].get("nSupportedCells")},
                    "note": "B6 stays shown as FAILED beside the display whatever it shows (M446 Rev 1.1 D1); b_nat is a sensitivity on data already seen, never a gate"}
    U["engineStartHazardCarry"] = {"status": "carried", "reason": "the on-demand hazard study (tools/start_hazard.py) keeps its 665-drive basis and its onset at the former threshold (rpm > 300); the code default is the unified rule since M845, so the next study run is at rpm > 400; a basis change was not mixed with the threshold change"}
    # the carried hazard study keeps its basis; its onset wording says so
    H = A["engineStartHazard"]
    txt = json.dumps(H, ensure_ascii=False)
    o = "RPM onset (> 300 rpm, run >= 2 s)"
    n = "RPM onset (> 300 rpm at the former threshold, run >= 2 s; carried study, 665-drive basis, M845)"
    assert txt.count(o) >= 1
    A["engineStartHazard"] = json.loads(txt.replace(o, n))
    A["_artifactStamps"]["engineRpmUnification"] = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
    st = A["_artifactStamps"]["engineRpmUnification"]
    st.update(corpusHash=md5("drive_master.csv"), generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M845: control (former thresholds) and treatment (unified rule) built with the same released builders by tools/m845_accum_refresh.py, regen sensitivity by tools/m845_regen_sensitivity.py, finalised by tools/m845_finalize.py; carried at ingestion (milestone block, not a routine stage)")
    # isolation: only the intended keys changed
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert set(changed) <= {"engineRpmUnification", "engineStartHazard", "_artifactStamps"}, changed
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print(json.dumps({"changedTopLevel": changed, "nCells": S["nCells"], "supportedInBoth": U["regenSensitivity300"]["supportedInBoth"], "b6At400": dec}, default=float)[:900])


if __name__ == "__main__":
    main()
