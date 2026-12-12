#!/usr/bin/env python3
"""M898 (spec analyses/M898_spec.md Rev 2): main-session comparison of the blind auditor's files with the stored native blocks and the reference run (NOT auditor code).

  python tools/m898_audit_compare.py --c0            C0: filtered rows of the pinned tables vs the M897 auditor pair tables      -> analyses/M898_c0.json
  python tools/m898_audit_compare.py --stage1        C1 / C2 vs the reference tables                                             -> analyses/M898_stage1_comparison.json
  python tools/m898_audit_compare.py --negctl        negative control of the Tier A comparator                                    -> analyses/M898_negative_control.json
  python tools/m898_audit_compare.py --stage2        C3 Tier A, C4 Tier B, C5 battery copy                                        -> analyses/M898_audit_comparison.json
Sandbox: audit/tmp/m898_sandbox (work/ holds the auditor's files). Reference: audit/tmp/m898_ref_native.json (tools/m898_reference.py)."""
import copy
import csv
import hashlib
import json
import math
import os
import re
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SB = os.path.join("audit", "tmp", "m898_sandbox", "work")
REF = os.path.join("audit", "tmp", "m898_ref_native.json")
FITS = ("pack", "coolant", "oil")
CELLS = ("pooled", "gapLt1h", "gapGe1h")
PRIMARY = ("skillMAE_B0", "skillMAE_B1", "skillMAE_B2")
M897_WORK = os.path.join("audit", "tmp", "m897_sandbox", "work")
M897_SHA = {"pack": "741de059fd0812095043155e99685706541aa35b8dc0bcbc3a7f19c8ece8fcc7", "coolant": "963d2e428320ff867de311962a599c7d3e2c53701f9fbec6911be2be94b3128f",
            "oil": "6872ec55762dc9b5060efc2a3863088ff6e11948e2627ca6260a4376a75e026d"}
# fixed text constants and descriptors (OUT by name, spec section 1)
OUT_RE = re.compile(r"(^|/)(label|reading|note|references|multiplicity|eligibility|primaryMetric|bootstrap|k)$|^/?parkingAmbientNote$|/inSample/reading$|/selection/note$|/cv/(k|bootstrap|primaryMetric|references|multiplicity|eligibility)$")


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def agree(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def flat(o, path=""):
    """leaf path -> value; dict keys by name, list items by index"""
    out = {}
    if isinstance(o, dict):
        for k, v in o.items():
            out.update(flat(v, path + "/" + k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            out.update(flat(v, "%s[%d]" % (path, i)))
    else:
        out[path] = o
    return out


def out_path(p):
    return bool(OUT_RE.search(p)) or p.endswith("/label") or "/bootstrap/" in p


def decimals(path):
    if path.endswith("/rSquared"):
        return 3
    if path.endswith("/tau"):
        return 2
    return 4


def isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def stored_trees():
    A = load("summary_arrays.json")
    t = A["interDriveCarryover"]["thermalDecay"]
    return {"pack": {"fitQuality": A["heatSoakCarryover"]["soakFitQuality"]},
            "coolant": {"fitQuality": t["coolant"]["fitQuality"], "parkingAmbientSensitivity": t["coolant"]["parkingAmbientSensitivity"]},
            "oil": {"fitQuality": t["oil"]["fitQuality"], "parkingAmbientSensitivity": t["oil"]["parkingAmbientSensitivity"]}}, A


def to_audit_shape(fit, tree):
    """the stored tree in the shape of the auditor's claim schema (no outer 'fitQuality' key; sensitivity under its own key)"""
    d = dict(tree["fitQuality"])
    if "parkingAmbientSensitivity" in tree:
        d["parkingAmbientSensitivity"] = tree["parkingAmbientSensitivity"]
    return d


def compare_tree(aud, aud_unr, stored, ref_unr):
    """Tier A: key sets both ways, exact equality after the released rounding, rounding-boundary rule (spec section 3)."""
    fa, fs = flat(aud), flat(stored)
    fu, fr = flat(aud_unr) if aud_unr is not None else {}, flat(ref_unr) if ref_unr is not None else {}
    res = {"matched": 0, "mismatch": [], "boundary": [], "notAudited": [], "missing": [], "extra": []}
    paths = [p for p in set(fa) | set(fs) if not out_path(p)]
    boundary_cells = set()
    for p in sorted(paths):
        if p not in fa:
            res["missing"].append(p)
            continue
        if p not in fs:
            res["extra"].append(p)
            continue
        a, s = fa[p], fs[p]
        if isinstance(a, str) and a.startswith("not audited"):
            res["notAudited"].append({"path": p, "reason": a})
            continue
        if a == s and type(a) == type(s) or (isnum(a) and isnum(s) and a == s):
            res["matched"] += 1
            continue
        if isnum(a) and isnum(s):
            u = 10.0 ** -decimals(p)
            if abs(abs(a - s) - u) <= 1e-9 * max(1.0, abs(a), abs(s)) * 10 or abs(abs(a - s) - u) <= 1e-9:
                ua, ur = fu.get(p), fr.get(p)
                mid = (a + s) / 2.0
                if isnum(ua) and isnum(ur) and agree(ua, ur) and abs(ua - mid) <= 1e-9:
                    res["boundary"].append({"path": p, "auditor": a, "stored": s, "unrounded": ua})
                    m = re.match(r"(/cells/[^/]+|/leaveOneDayOut/cells/[^/]+)/", p)
                    if m:
                        boundary_cells.add(m.group(1))
                    continue
        res["mismatch"].append({"path": p, "auditor": a, "stored": s})
    # a statement that differs only because a listed boundary end of its own cell falls on the other side of 0 is a boundary case
    keep = []
    for m in res["mismatch"]:
        p = m["path"]
        cm = re.match(r"(/cells/[^/]+)/(statements|blockBootstrap)", p) or re.match(r"(/leaveOneDayOut/cells/[^/]+)/(statements|differsFromK10)", p)
        if cm and cm.group(1) in boundary_cells and isinstance(m["auditor"], (str, type(None))):
            res["boundary"].append({"path": p, "auditor": m["auditor"], "stored": m["stored"], "viaBoundaryEndOfCell": cm.group(1)})
        else:
            keep.append(m)
    res["mismatch"] = keep
    # block bootstrap ends: an unrounded end within 1e-9 of 0 makes a differing block statement a boundary case
    keep = []
    for m in res["mismatch"]:
        cm = re.match(r"(/cells/[^/]+)/blockBootstrap/(statements|differsFromDayBootstrap)", m["path"])
        if cm:
            ends = [v for k, v in fu.items() if k.startswith(cm.group(1) + "/blockBootstrap/unroundedEnds") and isnum(v)]
            if any(abs(v) <= 1e-9 for v in ends):
                res["boundary"].append({"path": m["path"], "auditor": m["auditor"], "stored": m["stored"], "viaBlockEnd0": True})
                continue
        keep.append(m)
    res["mismatch"] = keep
    return res


# ---------------------------------------------------------------- C0
def c0():
    ref = load(REF)
    out = {"milestone": "M898", "check": "C0 pinned filtered rows vs the M897 auditor native pair tables", "fits": {}}
    ok_all = True
    for fit in FITS:
        p = os.path.join(M897_WORK, "stage1_pairs_native_%s.csv" % fit)
        if not os.path.exists(p) or _sha(p) != M897_SHA[fit]:
            out["fits"][fit] = {"status": "not run", "reason": "file missing or sha256 differs"}
            ok_all = False
            continue
        sys.path.insert(0, ROOT)
        from tools import m898_reference as R
        x, y, days, n_pre, n_rem = R.fit_arrays(R.read_pinned(fit))
        with open(p, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        d = {"nPinnedFiltered": int(len(x)), "nM897": len(rows), "rowOrderAndCountEqual": len(rows) == len(x)}
        bad = 0
        if len(rows) == len(x):
            for i, r in enumerate(rows):
                if not (agree(float(r["gap_h"]), float(x[i])) and agree(float(r["y"]), float(y[i])) and r["arrivalDay"] == days[i]):
                    bad += 1
        d["nRowsDifferent"] = bad
        d["equal"] = d["rowOrderAndCountEqual"] and bad == 0
        ok_all = ok_all and d["equal"]
        out["fits"][fit] = d
    out["allEqual"] = ok_all
    with open("analyses/M898_c0.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: (v if k != "fits" else {a: b.get("equal", b.get("status")) for a, b in v.items()}) for k, v in out.items()}))
    return 0 if ok_all else 1


# ---------------------------------------------------------------- stage 1
def _read_pred(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def stage1():
    ref = load(REF)
    out = {"milestone": "M898", "fits": {}, "stage1Equal": True}
    for fit in FITS:
        r = ref["stage1"][fit]
        a = load(os.path.join(SB, "stage1_fit_%s.json" % fit))
        d = {"differences": []}

        def chk(name, av, rv, num=False):
            ok = (agree(float(av), float(rv)) if num and av is not None and rv is not None else av == rv)
            if not ok:
                d["differences"].append({"field": name, "auditor": av, "reference": rv})
        for k in ("nPre", "n", "nRemoved", "nDays"):
            chk(k, a.get(k), r[k])
        chk("senSlope", a.get("senSlope"), r["senSlope"], True)
        chk("k10.foldOfDay", a.get("k10", {}).get("foldOfDay"), r["k10"]["foldOfDay"])
        chk("k10.nSkippedFolds", a.get("k10", {}).get("nSkippedFolds"), r["k10"]["nSkippedFolds"])
        chk("lodo.nSkippedFolds", a.get("lodo", {}).get("nSkippedFolds"), r["lodo"]["nSkippedFolds"])
        for tag in ("k10", "lodo"):
            rows = _read_pred(os.path.join(SB, "stage1_pred_%s_%s.csv" % (fit, tag)))
            rp = r[tag]
            n = len(rp["fold"])
            if len(rows) != n:
                d["differences"].append({"field": tag + ".rows", "auditor": len(rows), "reference": n})
                continue
            nbad = 0
            for i, row in enumerate(rows):
                if int(row["fold"]) != rp["fold"][i]:
                    nbad += 1
                    continue
                for m in ("M", "B0", "B1med", "B1mean", "B2med", "B2mean", "B3"):
                    av = row[m]
                    rv = rp["pred"][m][i]
                    if (av == "" or av.lower() == "nan") != (rv is None):
                        nbad += 1
                    elif rv is not None and not agree(float(av), rv):
                        nbad += 1
            d[tag + "NFieldsDifferent"] = nbad
            if nbad:
                d["differences"].append({"field": tag + ".pred", "nFieldsDifferent": nbad})
        d["equal"] = not d["differences"]
        out["stage1Equal"] = out["stage1Equal"] and d["equal"]
        out["fits"][fit] = d
    man = load(os.path.join(SB, "stage1_manifest.json"))
    out["manifestSha"] = _sha(os.path.join(SB, "stage1_manifest.json"))
    out["manifestWrittenUtc"] = man.get("writtenUtc") or man.get("utc") or man.get("time")
    with open("analyses/M898_stage1_comparison.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"stage1Equal": out["stage1Equal"], "fits": {k: (v["equal"], len(v["differences"])) for k, v in out["fits"].items()}, "manifestUtc": out["manifestWrittenUtc"]}))
    return 0 if out["stage1Equal"] else 1


# ---------------------------------------------------------------- negative control
def _setpath(tree, path, value):
    parts = re.findall(r"/([^/\[]+)|\[(\d+)\]", path)
    cur = tree
    for i, (k, idx) in enumerate(parts):
        key = k if k else int(idx)
        if i == len(parts) - 1:
            cur[key] = value
        else:
            cur = cur[key]


def _delpath(tree, path):
    parts = re.findall(r"/([^/\[]+)|\[(\d+)\]", path)
    cur = tree
    for k, idx in parts[:-1]:
        cur = cur[k if k else int(idx)]
    k, idx = parts[-1]
    del cur[k if k else int(idx)]


def negctl():
    ref = load(REF)
    st, _ = stored_trees()
    fit = "coolant"
    base = to_audit_shape(fit, st[fit])
    unr = to_audit_shape(fit, {"fitQuality": ref["unrounded"][fit]["block"], "parkingAmbientSensitivity": ref["unrounded"][fit]["parkingAmbientSensitivity"]})
    fs = flat(base)
    cases = []

    def run(name, mutate, mutate_unr=None):
        a = copy.deepcopy(base)
        u = copy.deepcopy(unr)
        mutate(a)
        if mutate_unr:
            mutate_unr(u)
        res = compare_tree(a, u, base, copy.deepcopy(unr))
        cases.append({"case": name, "nMismatch": len(res["mismatch"]), "nBoundary": len(res["boundary"]), "nMissing": len(res["missing"]), "nExtra": len(res["extra"])})
        return res
    run("unmutated", lambda a: None)
    sp = next(p for p in fs if re.search(r"/cells/pooled/statements/S1/statement$", p))
    run("statement text", lambda a: _setpath(a, sp, "MUTATED"))
    # null -> value: the stored side carries a null where the auditor reports a number (the stored coolant tree has no null leaf, so the stored copy is mutated)
    vp0 = next(p for p in fs if isnum(fs[p]) and p.endswith("/point/MAE_B0"))
    st_null = copy.deepcopy(base)
    _setpath(st_null, vp0, None)
    r_nv = compare_tree(copy.deepcopy(base), copy.deepcopy(unr), st_null, copy.deepcopy(unr))
    cases.append({"case": "null -> value", "nMismatch": len(r_nv["mismatch"]), "nBoundary": len(r_nv["boundary"]), "nMissing": len(r_nv["missing"]), "nExtra": len(r_nv["extra"])})
    vpath = next(p for p in fs if isnum(fs[p]) and p.endswith("/point/MAE_M"))
    run("value -> null", lambda a: _setpath(a, vpath, None))
    cpath = next(p for p in fs if p.endswith("/cells/pooled/nPairs"))
    run("count +1", lambda a: _setpath(a, cpath, fs[cpath] + 1))
    epath = next(p for p in fs if re.search(r"/cells/pooled/ci95/skillMAE_B0\[0\]$", p))
    run("one unit in the 4th decimal of an interval end (far from the midpoint -> mismatch)", lambda a: _setpath(a, epath, round(fs[epath] + 1e-4, 4)))
    mid = fs[epath] + 0.5e-4
    run("one unit with the unrounded value on the midpoint (-> boundary)", lambda a: _setpath(a, epath, round(fs[epath] + 1e-4, 4)),
        lambda u: _setpath(u, epath, mid)) if False else None
    # boundary case: stored r, auditor r' = r + 1e-4, auditor and reference unrounded both on the midpoint
    a = copy.deepcopy(base)
    _setpath(a, epath, round(fs[epath] + 1e-4, 4))
    u1, u2 = copy.deepcopy(unr), copy.deepcopy(unr)
    _setpath(u1, epath, mid)
    _setpath(u2, epath, mid)
    res = compare_tree(a, u1, base, u2)
    cases.append({"case": "one unit with the unrounded value on the midpoint (-> boundary)", "nMismatch": len(res["mismatch"]), "nBoundary": len(res["boundary"]), "nMissing": 0, "nExtra": 0})
    run("deleted key", lambda a: _delpath(a, sp.rsplit("/", 1)[0] + "/statement") if False else _delpath(a, epath.rsplit("[", 1)[0] + "[1]"))
    run("added key", lambda a: a.__setitem__("addedKey", 1))
    lp = next((p for p in fs if re.search(r"/leaveOneDayOut/cells/[^/]+/differsFromK10", p)), None)
    if lp:
        run("differsFromK10 list", lambda a: _setpath(a, lp, "S9"))
    else:
        cases.append({"case": "differsFromK10 list", "note": "the stored coolant list is empty; mutation done by adding an element", "nMismatch": len(compare_tree({**copy.deepcopy(base), "leaveOneDayOut": {**base["leaveOneDayOut"], "cells": {**base["leaveOneDayOut"]["cells"], "pooled": {**base["leaveOneDayOut"]["cells"]["pooled"], "differsFromK10": ["S9"]}}}}, unr, base, unr)["mismatch"]), "nBoundary": 0, "nMissing": 0, "nExtra": 0})
    tp = next(p for p in fs if re.search(r"/parkingAmbientSensitivity\[0\]/tau$", p))
    run("parkingAmbientSensitivity tau", lambda a: _setpath(a, tp, fs[tp] + 0.01))
    expected = {"unmutated": (0, 0)}
    ok = (cases[0]["nMismatch"] == 0 and cases[0]["nBoundary"] == 0
          and all((c["nMismatch"] + c.get("nMissing", 0) + c.get("nExtra", 0) + c["nBoundary"]) >= 1 for c in cases[1:]))
    out = {"milestone": "M898", "control": "negative control of the Tier A comparator", "fit": fit, "cases": cases, "allFlagged": ok}
    with open("analyses/M898_negative_control.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return 0 if ok else 1


# ---------------------------------------------------------------- stage 2
def _ends(tree):
    return {p: v for p, v in flat(tree).items() if re.search(r"/cells/[^/]+/ci95/(skillMAE_B[012])\[[01]\]$", p) and isnum(v)}


def tier_b(fit, stored_shape):
    rows = []
    base_flat = flat(stored_shape)
    for seed in (1, 2, 3):
        for B in (4000, 20000):
            p = os.path.join(SB, "tierB_%s_s%d_B%d.json" % (fit, seed, B))
            if not os.path.exists(p):
                rows.append({"seed": seed, "B": B, "status": "not audited (file missing)"})
                continue
            t = flat(load(p))
            ends, flips, counts = [], [], []
            for path, reg in base_flat.items():
                if path not in t:
                    continue
                v = t[path]
                if re.search(r"/cells/[^/]+/ci95/skillMAE_B[012]\[[01]\]$", path) and isnum(reg) and isnum(v):
                    ab = abs(v - reg)
                    ends.append({"path": path, "abs": ab, "rel": ab / max(abs(reg), 0.01)})
                elif re.search(r"(/statements/S[123]/(statement|reason)|/statements/S[123]$|/metricDisagreement|/differsFromK10|/differsFromDayBootstrap|/blockBootstrap/statements)", path) and not out_path(path):
                    if v != reg:
                        if path.endswith("/reason") and isinstance(v, str) and isinstance(reg, str) and re.sub(r"\d+", "N", v) == re.sub(r"\d+", "N", reg):
                            counts.append({"path": path, "tierB": v, "registered": reg})
                        else:
                            flips.append({"path": path, "tierB": v, "registered": reg})
            rows.append({"seed": seed, "B": B, "nEnds": len(ends), "maxAbs": max([e["abs"] for e in ends], default=None), "maxRel": max([e["rel"] for e in ends], default=None),
                         "nRelOver5pct": sum(1 for e in ends if e["rel"] > 0.05), "flips": flips, "countChanges": counts})
    return rows


def stage2():
    ref = load(REF)
    st, A = stored_trees()
    out = {"milestone": "M898", "tierA": {}, "tierB": {}, "batteryCopy": None}
    tot = {"matched": 0, "mismatch": 0, "boundary": 0, "notAudited": 0, "missing": 0, "extra": 0}
    for fit in FITS:
        stored_shape = to_audit_shape(fit, st[fit])
        aud = load(os.path.join(SB, "claims_%s.json" % fit))
        unr_p = os.path.join(SB, "claims_%s_unr.json" % fit)
        aud_unr = load(unr_p) if os.path.exists(unr_p) else None
        ref_unr = to_audit_shape(fit, {"fitQuality": ref["unrounded"][fit]["block"], **({"parkingAmbientSensitivity": ref["unrounded"][fit]["parkingAmbientSensitivity"]} if fit != "pack" else {})})
        res = compare_tree(aud, aud_unr, stored_shape, ref_unr)
        out["tierA"][fit] = {k: (v if not isinstance(v, list) else v[:50]) for k, v in res.items()}
        out["tierA"][fit]["nMismatchTotal"] = len(res["mismatch"])
        for k in tot:
            tot[k] += res[k] if isinstance(res[k], int) else len(res[k])
        out["tierB"][fit] = tier_b(fit, stored_shape)
    out["tierATotals"] = tot
    pk, bat = A["heatSoakCarryover"]["soakFitQuality"], A["interDriveCarryover"]["thermalDecay"].get("battery", {})
    out["batteryCopy"] = {"equalToPackBlock": (bat.get("fitQuality") == pk) if bat else None, "batteryHasFitQuality": bool(bat and "fitQuality" in bat)}
    allr = [r for fit in FITS for r in out["tierB"][fit] if "flips" in r]
    out["tierBSummary"] = {"nRuns": len(allr), "nRunsWithFlips": sum(1 for r in allr if r["flips"]), "nCountChanges": sum(len(r["countChanges"]) for r in allr),
                           "ge5pctCells": sum(r["nRelOver5pct"] for r in allr), "cells": sum(r["nEnds"] for r in allr)}
    out["auditSha256"] = {os.path.basename(p): _sha(p) for p in [os.path.join(SB, n) for n in sorted(os.listdir(SB)) if re.match(r"(claims|tierB)_.*\.json$", n)]}
    with open("analyses/M898_audit_comparison.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"tierATotals": tot, "tierBSummary": out["tierBSummary"], "batteryCopy": out["batteryCopy"]}))
    return 0 if tot["mismatch"] + tot["missing"] + tot["extra"] == 0 else 1


def main(argv):
    for flag, fn in (("--c0", c0), ("--stage1", stage1), ("--negctl", negctl), ("--stage2", stage2)):
        if flag in argv:
            return fn()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
