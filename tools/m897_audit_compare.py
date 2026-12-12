#!/usr/bin/env python3
"""M897 stage-2 comparison (spec analyses/M897_spec.md Rev 2.1, section 3 and 6, C3 and C5): the auditor's claims against the main-session reference run (released code on the M881 trajectories;
for the native run the reference equals the stored blocks, analyses/M897_control.json R0), Tier A exact scheme with the rounding-boundary rule, and the diagnostic seed check (Tier B).
Writes analyses/M897_audit.json (assembled auditor output) and analyses/M897_audit_comparison.json. Usage: python tools/m897_audit_compare.py SANDBOX_DIR"""
import hashlib
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
RUNS = ["native", "A_fast_3_2", "B_fast_2_1", "C_slow_2_1", "D_fast_2_0"]
FITS = ["pack", "coolant", "oil"]
METHODS = ["iid", "arrivalDay", "departureDay", "isoWeek"]
MID = {"iid": "iidPairsB4000", "arrivalDay": "arrivalDay", "departureDay": "departureDay", "isoWeek": "isoWeek"}
ROWF = ["tauCI", "decayRateKCI", "halfLifeCI", "nonDecayingDrawShare", "upperUnbounded", "lowerUnbounded", "nUndefinedDraws", "nClusters", "essClusters"]


def close(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


class Cmp:
    def __init__(self):
        self.n = 0
        self.mism = []
        self.boundary = []

    def eq(self, path, a, r, unr_ok=None, unit=None):
        """exact equality of rounded values / counts / strings / lists; unr_ok: True if the unrounded values agree. A rounding-boundary case needs the unrounded values to agree AND every
        differing rounded element to differ by at most one unit in the last place (`unit`); anything else is a mismatch (Director C1)."""
        self.n += 1
        if isinstance(a, list) and isinstance(r, list):
            ok = len(a) == len(r) and all((x is None and y is None) or (x is not None and y is not None and x == y) for x, y in zip(a, r))
            within = len(a) == len(r) and unit is not None and all((x is None) == (y is None) and (x is None or abs(x - y) <= unit * (1 + 1e-9)) for x, y in zip(a, r))
        else:
            ok = (a is None and r is None) or (a is not None and r is not None and a == r)
            within = unit is not None and a is not None and r is not None and abs(a - r) <= unit * (1 + 1e-9)
        if not ok:
            (self.boundary if (unr_ok and within) else self.mism).append([path, a, r])
        return ok

    def near(self, path, a, r):
        self.n += 1
        ok = (a is None and r is None) or (a is not None and r is not None and close(float(a), float(r)))
        if not ok:
            self.mism.append([path, a, r])
        return ok


def ref_view(ref, fit):
    B = ref["fits"][fit]["block"]
    pt = ref["fits"][fit]["pairs"][0]["pointSlope"]
    if fit == "pack":
        v = dict(n=B["tauFitN"], tau=B["soakTauH"], K=B["soakDecayRateK"], KCI=B["soakDecayRateKCI"], tauCI=B["soakTauCI"], hlCI=B["soakHalfLifeCI"], hl=B["soakHalfLifeH"], r2=B["tauFitR2"],
                 fi=B["tauFitIntercept"], cim=B["soakTauCiMethod"], mt=B["soakTauMethodTable"], loo=B["soakTauLeaveOneDay"], gs=B["soakTauGapSplit"], nDays=None)
    else:
        v = dict(n=B["nfit"], tau=B.get("tau"), K=B["decayRateK"], KCI=B["decayRateKCI"], tauCI=B.get("tauCI"), hlCI=B["halfLifeCI"], hl=None, r2=B["r2"], fi=B.get("fitIntercept"), cim=B["tauCiMethod"],
                 mt=B["methodTable"], loo=B["leaveOneDay"], gs=B["gapSplit"], nDays=B.get("nDays"))
    v["pt"] = pt
    v["pct"] = ref["fits"][fit]["pct"]
    return v


def compare_fit(c, run, fit, a, ref):
    R = ref_view(ref, fit)
    p = "%s/%s/" % (run, fit)
    c.eq(p + "n", a["n"], R["n"])
    c.eq(p + "nClusters", a["nClusters"], R["cim"]["nClusters"])
    c.eq(p + "essClusters", a["essClusters"], R["cim"]["essClusters"])
    c.near(p + "senSlope", a["senSlope"], R["pt"])
    c.eq(p + "tau", a["tau"], R["tau"])
    c.eq(p + "decayRateK", a["decayRateK"], R["K"])
    if R["hl"] is not None:
        c.eq(p + "halfLife", a["halfLife"], R["hl"])
    c.eq(p + "r2", a["r2"], R["r2"])
    if R["fi"] is not None:
        c.eq(p + "fitIntercept", a["fitIntercept"], R["fi"])
    if R["nDays"] is not None:
        c.eq(p + "nDays", a["nDays"], R["nDays"])
    # primary row (block level) and the stored cim support flags
    pr = a["primary"]
    c.eq(p + "primary/tauCI", pr["tauCI"], R["tauCI"])
    c.eq(p + "primary/decayRateKCI", pr["decayRateKCI"], R["KCI"])
    c.eq(p + "primary/halfLifeCI", pr["halfLifeCI"], R["hlCI"])
    for k in ("nonDecayingDrawShare", "upperUnbounded", "nUndefinedDraws"):
        c.eq(p + "primary/" + k, pr[k], R["cim"][k])
    c.eq(p + "primary/nDraws", pr["nDraws"], 4000)
    rows = {r["id"]: r for r in R["mt"]}
    for i, m in enumerate(METHODS):
        row, ar = rows[MID[m]], a["methods"][m]
        for k in ROWF:
            if k in ("tauCI", "decayRateKCI", "halfLifeCI"):
                lo, hi = R["pct"][i]
                unr_ok = close(ar["slopeCI"][0], lo) and close(ar["slopeCI"][1], hi)
                c.eq("%smethods/%s/%s" % (p, m, k), ar[k], row[k], unr_ok, 1e-5 if k == "decayRateKCI" else 0.01)
            else:
                c.eq("%smethods/%s/%s" % (p, m, k), ar.get(k), row.get(k))
        c.near("%smethods/%s/slopeCI/lo" % (p, m), ar["slopeCI"][0], R["pct"][i][0])
        c.near("%smethods/%s/slopeCI/hi" % (p, m), ar["slopeCI"][1], R["pct"][i][1])
    for k in ("decayRateKRange", "tauRange", "nLeaveOutNonDecaying", "nClusters"):
        c.eq(p + "leaveOneDay/" + k, a["leaveOneDay"][k], R["loo"][k])
    j = 0
    for si, srow in enumerate(R["gs"]["strata"]):
        ar = a["gapSplit"]["strata"][si]
        c.eq("%sgapSplit/%d/label" % (p, si), ar["label"], srow["label"])
        c.eq("%sgapSplit/%d/nPairs" % (p, si), ar["nPairs"], srow["nPairs"])
        c.eq("%sgapSplit/%d/nDays" % (p, si), ar["nDays"], srow["nDays"])
        fitted = "note" not in srow
        c.eq("%sgapSplit/%d/fitted" % (p, si), ar["fitted"], fitted)
        if fitted:
            lo, hi = R["pct"][4 + j][0], R["pct"][4 + j][1]
            unr_ok = close(ar["slopeCI"][0], lo) and close(ar["slopeCI"][1], hi)
            for k in ("decayRateK", "tau", "nonDecayingDrawShare"):
                c.eq("%sgapSplit/%d/%s" % (p, si, k), ar[k], srow[k])
            for k in ("decayRateKCI", "tauCI"):
                c.eq("%sgapSplit/%d/%s" % (p, si, k), ar[k], srow[k], unr_ok, 1e-5 if k == "decayRateKCI" else 0.01)
            c.near("%sgapSplit/%d/slopeCI/lo" % (p, si), ar["slopeCI"][0], lo)
            c.near("%sgapSplit/%d/slopeCI/hi" % (p, si), ar["slopeCI"][1], hi)
            j += 1


VAR = {"A_fast_3_2": ("fast", "3,2"), "B_fast_2_1": ("fast", "2,1"), "C_slow_2_1": ("slow", "2,1"), "D_fast_2_0": ("fast", "2,0")}


def c4_value(fit, leaf, a):
    """auditor value for a bracket leaf path (None, False = not mapped / not an audited leaf)."""
    parts = leaf.split("|")
    if fit == "pack":
        d = {"soakTauH": a["tau"], "soakHalfLifeH": a["halfLife"], "tauFitN": a["n"], "tauFitR2": a["r2"], "tauFitIntercept": a["fitIntercept"], "soakDecayRateK": a["decayRateK"],
             "soakTauCiMethod|nClusters": a["nClusters"], "soakTauCiMethod|essClusters": a["essClusters"], "soakTauCiMethod|nPairs": a["n"]}
        if leaf in d:
            return d[leaf], True
        base, rest = "soakTauLeaveOneDay|", leaf[len("soakTauLeaveOneDay|"):] if leaf.startswith("soakTauLeaveOneDay|") else None
        gs = "soakTauGapSplit|strata|i"
    else:
        if not leaf.startswith(fit + "|"):
            return None, False
        sub = leaf[len(fit) + 1:]
        d = {"tau": a["tau"], "r2": a["r2"], "nfit": a["n"], "decayRateK": a["decayRateK"], "fitIntercept": a["fitIntercept"], "nDays": a["nDays"], "tauCiMethod|nClusters": a["nClusters"],
             "tauCiMethod|essClusters": a["essClusters"], "tauCiMethod|nPairs": a["n"]}
        if sub in d:
            return d[sub], True
        rest = sub[len("loo|"):] if sub.startswith("loo|") else None
        gs = "gapSplit|"
        leaf = sub if not sub.startswith("gapSplit|") else sub
    L = a["leaveOneDay"]
    if rest is not None:
        m = {"nLeaveOutNonDecaying": L["nLeaveOutNonDecaying"], "nClusters": L["nClusters"], "tauRange|lo": L["tauRange"][0], "tauRange|hi": L["tauRange"][1],
             "decayRateKRange|lo": L["decayRateKRange"][0], "decayRateKRange|hi": L["decayRateKRange"][1]}
        if rest in m:
            return m[rest], True
    if leaf.startswith(gs):
        lab, fld = leaf[len(gs):].rsplit("|", 1)
        for s in a["gapSplit"]["strata"]:
            if s["label"] == lab and fld in ("nPairs", "nDays", "decayRateK", "tau"):
                return s[fld], True
    return None, False


def c4(runs):
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    br = {"pack": A["heatSoakCarryover"]["decimationBracket"], "coolant": A["interDriveCarryover"]["decimationBracket"], "oil": A["interDriveCarryover"]["decimationBracket"]}
    n, bad, ex, unmapped = 0, 0, [], 0
    for run, (stratum, key) in VAR.items():
        for fit in FITS:
            leaves = br[fit]["strata"][stratum]["leaves"]
            for leaf, rec in leaves.items():
                v, ok = c4_value(fit, leaf, runs[run][fit])
                if not ok:
                    unmapped += 1
                    continue
                if "perVariant" not in rec or key not in rec["perVariant"]:
                    continue
                n += 1
                sv = rec["perVariant"][key]
                if not ((sv is None and v is None) or (sv is not None and v is not None and sv == v)):
                    bad += 1
                    if len(ex) < 10:
                        ex.append([run, fit, leaf, v, sv])
    return {"fieldsCompared": n, "mismatches": bad, "examples": ex, "leavesNotMapped(not an audited leaf)": unmapped}


def tier_b(tb, ref):
    out = {}
    rel_all = {}
    for fit in FITS:
        R = ref_view(ref, fit)
        reg = {"tau": R["tauCI"], "k": R["KCI"]}
        for key, v in tb[fit].items():
            B = key.split("_B")[1]
            for nm, aud, rg in (("tau", v["tauCI"], reg["tau"]), ("k", v["decayRateKCI"], reg["k"])):
                for end in (0, 1):
                    a_, r_ = aud[end], rg[end]
                    cell = {"fit": fit, "run": key, "quantity": nm, "end": ("lo", "hi")[end], "aud": a_, "reg": r_}
                    if a_ is None or r_ is None:
                        cell["statusFlip"] = (a_ is None) != (r_ is None)
                        cell["both_null"] = a_ is None and r_ is None
                    else:
                        cell["abs"] = abs(a_ - r_)
                        cell["rel"] = abs(a_ - r_) / max(abs(r_), 0.01)
                        rel_all.setdefault(B, []).append(cell["rel"])
                    out.setdefault(B, []).append(cell)
    summ = {}
    for B, cells in out.items():
        rel = [c["rel"] for c in cells if "rel" in c]
        ab = [c["abs"] for c in cells if "abs" in c]
        summ[B] = {"cells": len(cells), "withValue": len(rel), "statusFlips": sum(1 for c in cells if c.get("statusFlip")), "medianRel": float(np.median(rel)) if rel else None,
                   "shareAbove5pct": float(np.mean([r > 0.05 for r in rel])) if rel else None, "maxRel": max(rel) if rel else None, "maxAbs": max(ab) if ab else None,
                   "worst": sorted([c for c in cells if "rel" in c], key=lambda c: -c["rel"])[:3]}
    return {"summary": summ, "cells": out}


def main(sb):
    work = os.path.join(sb, "work")
    runs = {r: json.load(open(os.path.join(work, "run_%s.json" % r), encoding="utf-8")) for r in RUNS}
    tb = json.load(open(os.path.join(work, "tierB.json"), encoding="utf-8"))
    audit = {"milestone": "M897", "specSha256": hashlib.sha256(open("analyses/M897_spec.md", "rb").read()).hexdigest(), "runs": runs, "tierB": tb,
             "stage1": {k: json.load(open(os.path.join(work, "stage1_%s.json" % k), encoding="utf-8")) for k in ("counts", "notes", "manifest")},
             "stage2Manifest": json.load(open(os.path.join(work, "stage2_manifest.json"), encoding="utf-8"))}
    with open("analyses/M897_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f)
    c = Cmp()
    per_run = {}
    for run in RUNS:
        ref = json.load(open(os.path.join("audit", "tmp", "m897_ref_%s.json" % run), encoding="utf-8"))
        n0, m0, b0 = c.n, len(c.mism), len(c.boundary)
        for fit in FITS:
            compare_fit(c, run, fit, runs[run][fit], ref)
        per_run[run] = {"fieldsCompared": c.n - n0, "mismatches": len(c.mism) - m0, "roundingBoundary": len(c.boundary) - b0}
    refn = json.load(open(os.path.join("audit", "tmp", "m897_ref_native.json"), encoding="utf-8"))
    ctrl = json.load(open("analyses/M897_control.json", encoding="utf-8"))
    out = {"milestone": "M897", "tierA": {"fieldsCompared": c.n, "mismatches": len(c.mism), "roundingBoundaryCases": len(c.boundary), "perRun": per_run, "mismatchList": c.mism[:40],
                                           "boundaryList": c.boundary[:40]},
           "C4_bracketLeaves": c4(runs), "controlR0Equal": ctrl["equal"], "tierB": tier_b(tb, refn),
           "versions": {"auditor": audit["stage2Manifest"].get("versions"), "reference": {k: ctrl[k] for k in ("numpy", "pandas", "python")}},
           "auditSha256": hashlib.sha256(open("analyses/M897_audit.json", "rb").read()).hexdigest(), "stage1Comparison": json.load(open("analyses/M897_stage1_comparison.json", encoding="utf-8"))["stage1Equal"]}
    with open("analyses/M897_audit_comparison.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"C4": out["C4_bracketLeaves"], "tierA": {k: out["tierA"][k] for k in ("fieldsCompared", "mismatches", "roundingBoundaryCases")}, "mismatchList": c.mism[:12], "boundaryList": c.boundary[:6],
                      "tierBsummary": {B: {k: v for k, v in s.items() if k != "worst"} for B, s in out["tierB"]["summary"].items()}}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
