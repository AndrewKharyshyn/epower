#!/usr/bin/env python3
"""M900 (spec analyses/M900_spec.md Rev 2): main-session comparison of the blind auditor's speed-bin claims with the tool result (NOT auditor code).

  python tools/m900_audit_compare.py --negctl     negative control of the Tier A comparator       -> analyses/M900_negative_control.json
  python tools/m900_audit_compare.py --compare    Tier A, unrounded differences, sealed bins      -> analyses/M900_audit_comparison.json
Sandbox: audit/tmp/m900_sandbox (work/ holds the auditor's files). Tool result: analyses/M900_gtr_family_bracket.json. Sealed bins: audit/tmp/m900_sealed_bins.json (opened by --compare only)."""
import copy
import csv
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SB = os.path.join("audit", "tmp", "m900_sandbox", "work")
RES = os.path.join("analyses", "M900_gtr_family_bracket.json")
SEALED = os.path.join("audit", "tmp", "m900_sealed_bins.json")
RUNS = {"native": None, "fast_2_0": ("fast", "2,0"), "fast_2_1": ("fast", "2,1"), "fast_3_0": ("fast", "3,0"), "fast_3_1": ("fast", "3,1"), "fast_3_2": ("fast", "3,2"), "slow_2_0": ("slow", "2,0"), "slow_2_1": ("slow", "2,1")}
BINS = ("0-20", "20-60", "60-90", "90-120", "120+")
BOUNDARY_TOL = 1e-6
GAP_TOL = 1e-9


def _sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tool_values(res, sealed):
    """{run: {bin: {distKm, distKm_unr, nDrives}}}: payload values from the result, the unrounded bin total from the sealed per-file bin sums accumulated sequentially in file order (as the producer accumulates)."""
    out = {}
    for run, key in RUNS.items():
        out[run] = {}
        s = sealed[run]
        for b in BINS:
            tot = 0.0
            for x in s["included"]:
                tot += s["perBin"][x][b][0]
            if key is None:
                lv = res["strata"]["fast"]["leaves"]
                dk, nd = lv["speedSplit.%s.distKm" % b]["native"], lv["speedSplit.%s.nDrives" % b]["native"]
            else:
                lv = res["strata"][key[0]]["leaves"]
                dk, nd = lv["speedSplit.%s.distKm" % b]["perVariant"][key[1]], lv["speedSplit.%s.nDrives" % b]["perVariant"][key[1]]
            out[run][b] = {"distKm": dk, "distKm_unr": tot, "nDrives": int(nd)}
    return out


def compare(aud, tool):
    """Tier A: nDrives and distKm equal, or a one-unit (0.1 km) boundary case with the auditor's unrounded value within 1e-6 of the tool's; key sets both ways; unrounded differences above 1e-9 reported as definition gaps."""
    r = {"matched": 0, "mismatch": [], "boundary": [], "notAudited": [], "missing": [], "extra": [], "definitionGap": [], "unrDiff": {}}
    for run in sorted(set(aud) | set(tool)):
        if run not in aud or run not in tool:
            (r["missing"] if run not in aud else r["extra"]).append(run)
            continue
        for b in sorted(set(aud[run]) | set(tool[run])):
            if b not in aud[run] or b not in tool[run]:
                (r["missing"] if b not in aud[run] else r["extra"]).append("%s/%s" % (run, b))
                continue
            a, t = aud[run][b], tool[run][b]
            if isinstance(a, str) and a.startswith("not audited"):
                r["notAudited"].append({"run": run, "bin": b, "reason": a})
                continue
            if isinstance(a.get("distKm_unr"), str):          # the brief asks for `repr` precision: a decimal string is read as that float (the comparator's reading, recorded; no auditor change)
                a = dict(a, distKm_unr=float(a["distKm_unr"]))
            for k in sorted(set(a) | set(t)):
                path = "%s/%s/%s" % (run, b, k)
                if k not in a:
                    r["missing"].append(path)
                    continue
                if k not in t:
                    r["extra"].append(path)
                    continue
                if k == "distKm_unr":
                    if a[k] is None or t[k] is None:
                        if a[k] != t[k]:
                            r["mismatch"].append({"path": path, "auditor": a[k], "tool": t[k]})
                        continue
                    d = abs(a[k] - t[k])
                    r["unrDiff"][path] = d
                    if d > GAP_TOL:
                        r["definitionGap"].append({"path": path, "absDiff": d})
                    continue
                if a[k] == t[k]:
                    r["matched"] += 1
                elif k == "distKm" and a[k] is not None and t[k] is not None and abs(abs(a[k] - t[k]) - 0.1) < 1e-9 and a.get("distKm_unr") is not None and t.get("distKm_unr") is not None \
                        and abs(a["distKm_unr"] - t["distKm_unr"]) <= BOUNDARY_TOL:
                    r["boundary"].append({"path": path, "auditor": a[k], "tool": t[k], "unrAuditor": a["distKm_unr"], "unrTool": t["distKm_unr"]})
                else:
                    r["mismatch"].append({"path": path, "auditor": a[k], "tool": t[k]})
    return r


def negctl():
    res = json.load(open(RES, encoding="utf-8"))
    sealed = json.load(open(SEALED, encoding="utf-8"))
    tool = tool_values(res, sealed)
    base = copy.deepcopy(tool)
    cases = []

    def run(name, mut, expect):
        a = copy.deepcopy(base)
        mut(a)
        r = compare(a, tool)
        got = {"mismatch": len(r["mismatch"]), "boundary": len(r["boundary"]), "missing": len(r["missing"]), "extra": len(r["extra"]), "notAudited": len(r["notAudited"]), "definitionGap": len(r["definitionGap"])}
        cases.append({"case": name, **got, "expectedFlag": expect, "flagged": (got[expect] >= 1) if expect else (sum(got.values()) == 0)})
    run("unmutated", lambda a: None, None)

    def far(a):
        a["native"]["20-60"]["distKm"] = round(a["native"]["20-60"]["distKm"] + 0.1, 1)
        a["native"]["20-60"]["distKm_unr"] = a["native"]["20-60"]["distKm_unr"] + 0.1
    run("rounded +0.1, unrounded also 0.1 away (-> mismatch)", far, "mismatch")

    def bnd(a):
        a["native"]["20-60"]["distKm"] = round(a["native"]["20-60"]["distKm"] + 0.1, 1)
        a["native"]["20-60"]["distKm_unr"] = a["native"]["20-60"]["distKm_unr"] + 5e-7
    run("rounded +0.1, unrounded within 1e-6 (-> boundary)", bnd, "boundary")
    run("nDrives + 1", lambda a: a["fast_2_0"]["60-90"].__setitem__("nDrives", a["fast_2_0"]["60-90"]["nDrives"] + 1), "mismatch")
    run("distKm null", lambda a: a["fast_3_2"]["120+"].__setitem__("distKm", None), "mismatch")
    run("unrounded difference above 1e-9", lambda a: a["native"]["0-20"].__setitem__("distKm_unr", a["native"]["0-20"]["distKm_unr"] + 2e-9), "definitionGap")
    run("deleted key", lambda a: a["fast_2_1"]["0-20"].pop("nDrives"), "missing")
    run("added key", lambda a: a["fast_2_1"]["0-20"].__setitem__("extra", 1), "extra")
    run("deleted run", lambda a: a.pop("slow_2_0"), "missing")
    run("deleted bin", lambda a: a["slow_2_1"].pop("90-120"), "missing")
    run("not audited cell", lambda a: a["fast_3_0"].__setitem__("0-20", "not audited: test"), "notAudited")
    ok = all(c["flagged"] for c in cases)
    out = {"milestone": "M900", "control": "negative control of the Tier A comparator", "cases": cases, "allFlagged": ok}
    with open("analyses/M900_negative_control.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"allFlagged": ok, "cases": [(c["case"], c["flagged"]) for c in cases]}))
    return 0 if ok else 1


def read_bins(run):
    p = os.path.join(SB, "bins_%s.csv" % run)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8", newline="") as f:
        return [(r["file"], r["bin"], float(r["km"]), r["contributes"] in ("1", "true", "True")) for r in csv.DictReader(f)]


def compare_main():
    res = json.load(open(RES, encoding="utf-8"))
    sealed = json.load(open(SEALED, encoding="utf-8"))
    tool = tool_values(res, sealed)
    aud = json.load(open(os.path.join(SB, "claims.json"), encoding="utf-8"))
    r = compare(aud, tool)
    per = {}
    for run in RUNS:
        rows = read_bins(run)
        s = sealed[run]
        if rows is None:
            per[run] = {"status": "not delivered"}
            continue
        a_files = {x for x, _, _, _ in rows}
        a_km = {(x, b): km for x, b, km, _ in rows}
        a_c = {(x, b): c for x, b, _, c in rows}
        diffs, flips = [], 0
        for x in s["included"]:
            for b in BINS:
                if (x, b) in a_km:
                    diffs.append(abs(a_km[(x, b)] - s["perBin"][x][b][0]))
                    flips += int(a_c[(x, b)] != s["perBin"][x][b][1])
        per[run] = {"nFilesAuditor": len(a_files), "nFilesTool": len(s["included"]), "filesOnlyAuditor": sorted(a_files - set(s["included"]))[:5], "filesOnlyTool": sorted(set(s["included"]) - a_files)[:5],
                    "maxAbsDiffPerFileBin": max(diffs) if diffs else None, "nOver1e9": sum(1 for d in diffs if d > GAP_TOL), "contributeFlips": flips}
    unr = r.pop("unrDiff")
    out = {"milestone": "M900", "tierA": {k: (v if not isinstance(v, list) else v[:60]) for k, v in r.items()}, "nMismatch": len(r["mismatch"]), "nBoundary": len(r["boundary"]), "nDefinitionGap": len(r["definitionGap"]),
           "unroundedDifference": {"max": max(unr.values()) if unr else None, "nValues": len(unr), "byValue": unr}, "perFileBin": per,
           "files": {"claims": _sha(os.path.join(SB, "claims.json")), "result": _sha(RES)}}
    with open("analyses/M900_audit_comparison.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"matched": r["matched"], "mismatch": len(r["mismatch"]), "boundary": len(r["boundary"]), "missing": len(r["missing"]), "extra": len(r["extra"]), "notAudited": len(r["notAudited"]),
                      "definitionGap": len(r["definitionGap"]), "maxUnrDiff": out["unroundedDifference"]["max"], "perFileBin": {k: (v.get("maxAbsDiffPerFileBin"), v.get("nOver1e9"), v.get("contributeFlips")) for k, v in per.items()}}))
    return 0 if not (r["mismatch"] or r["missing"] or r["extra"]) else 1


if __name__ == "__main__":
    if "--negctl" in sys.argv:
        sys.exit(negctl())
    if "--compare" in sys.argv:
        sys.exit(compare_main())
    print(__doc__)
