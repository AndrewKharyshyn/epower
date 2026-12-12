#!/usr/bin/env python3
"""M899 (spec analyses/M899_spec.md Rev 2): main-session comparison of the blind auditor's claims with the tool result (NOT auditor code).

  python tools/m899_audit_compare.py --negctl     negative control of the Tier A comparator       -> analyses/M899_negative_control.json
  python tools/m899_audit_compare.py --compare    Tier A, unrounded differences, sealed rates     -> analyses/M899_audit_comparison.json
Sandbox: audit/tmp/m899_sandbox (work/ holds the auditor's files). Tool result: audit/tmp/m899_result.json. Sealed rates: audit/tmp/m899_sealed_rates.json (opened by --compare only)."""
import copy
import csv
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
SB = os.path.join("audit", "tmp", "m899_sandbox", "work")
RES = os.path.join("audit", "tmp", "m899_result.json")
SEALED = os.path.join("audit", "tmp", "m899_sealed_rates.json")
RUNS = {"native": None, "fast_2_0": ("fast", "2,0"), "fast_2_1": ("fast", "2,1"), "fast_3_0": ("fast", "3,0"), "fast_3_1": ("fast", "3,1"), "fast_3_2": ("fast", "3,2"), "slow_2_0": ("slow", "2,0"), "slow_2_1": ("slow", "2,1")}
COHORTS = ("warm", "shoulder", "cold")
BOUNDARY_TOL = 5e-4
GAP_TOL = 1e-6


def _sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tool_values(res):
    """{run: {cohort: {fuelL, fuelL_unr, nDrives, km}}} from the tool result"""
    out = {}
    for run, key in RUNS.items():
        out[run] = {}
        for c in COHORTS:
            if key is None:
                cs = res["strata"]["fast"]["cohorts"][c]["leaves"]
                get = lambda k: cs[k]["native"]
            else:
                cs = res["strata"][key[0]]["cohorts"][c]["leaves"]
                get = lambda k, cs=cs, key=key: cs[k]["perVariant"][key[1]]
            out[run][c] = {"fuelL": get("corpus.fuelL"), "fuelL_unr": res["fuelLUnrounded"][run][c]["releasedRule"], "nDrives": get("nDrives"), "km": get("kmProduction")}
    return out


def compare(aud, tool):
    """Tier A: rounded fuelL equal, or a one-unit boundary case (the auditor's unrounded value within 5e-4 of the tool's); nDrives and km exact; key sets both ways; null equals null only."""
    r = {"matched": 0, "mismatch": [], "boundary": [], "notAudited": [], "missing": [], "extra": [], "definitionGap": [], "unrDiff": {}}
    for run in sorted(set(aud) | set(tool)):
        if run not in aud or run not in tool:
            (r["missing"] if run not in aud else r["extra"]).append(run)
            continue
        for c in sorted(set(aud[run]) | set(tool[run])):
            if c not in aud[run] or c not in tool[run]:
                (r["missing"] if c not in aud[run] else r["extra"]).append("%s/%s" % (run, c))
                continue
            a, t = aud[run][c], tool[run][c]
            if isinstance(a, str) and a.startswith("not audited"):
                r["notAudited"].append({"run": run, "cohort": c, "reason": a})
                continue
            for k in sorted(set(a) | set(t)):
                path = "%s/%s/%s" % (run, c, k)
                if k not in a:
                    r["missing"].append(path)
                    continue
                if k not in t:
                    r["extra"].append(path)
                    continue
                if k == "fuelL_unr":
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
                elif k == "fuelL" and a[k] is not None and t[k] is not None and abs(abs(a[k] - t[k]) - 0.01) < 1e-9 and a.get("fuelL_unr") is not None and t.get("fuelL_unr") is not None \
                        and abs(a["fuelL_unr"] - t["fuelL_unr"]) <= BOUNDARY_TOL:
                    r["boundary"].append({"path": path, "auditor": a[k], "tool": t[k], "unrAuditor": a["fuelL_unr"], "unrTool": t["fuelL_unr"]})
                else:
                    r["mismatch"].append({"path": path, "auditor": a[k], "tool": t[k]})
    return r


def negctl():
    res = json.load(open(RES, encoding="utf-8"))
    tool = tool_values(res)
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
        a["native"]["warm"]["fuelL"] = round(a["native"]["warm"]["fuelL"] + 0.01, 2)
        a["native"]["warm"]["fuelL_unr"] = a["native"]["warm"]["fuelL_unr"] + 0.01
    run("rounded value + 0.01, unrounded also 0.01 away (-> mismatch)", far, "mismatch")

    def bnd(a):
        a["native"]["warm"]["fuelL"] = round(a["native"]["warm"]["fuelL"] + 0.01, 2)
        a["native"]["warm"]["fuelL_unr"] = a["native"]["warm"]["fuelL_unr"] + 3e-4
    run("rounded value + 0.01, unrounded within 5e-4 (-> boundary)", bnd, "boundary")
    run("nDrives + 1", lambda a: a["fast_2_0"]["shoulder"].__setitem__("nDrives", a["fast_2_0"]["shoulder"]["nDrives"] + 1), "mismatch")
    run("km + 0.1", lambda a: a["slow_2_1"]["cold"].__setitem__("km", round(a["slow_2_1"]["cold"]["km"] + 0.1, 1)), "mismatch")
    run("fuelL null", lambda a: a["fast_3_2"]["cold"].__setitem__("fuelL", None), "mismatch")
    run("unrounded difference above 1e-6", lambda a: a["native"]["cold"].__setitem__("fuelL_unr", a["native"]["cold"]["fuelL_unr"] + 2e-6), "definitionGap")
    run("deleted key", lambda a: a["fast_2_1"]["warm"].pop("km"), "missing")
    run("added key", lambda a: a["fast_2_1"]["warm"].__setitem__("extra", 1), "extra")
    run("deleted run", lambda a: a.pop("slow_2_0"), "missing")
    run("not audited cell", lambda a: a["fast_3_0"].__setitem__("warm", "not audited: test"), "notAudited")
    ok = all(c["flagged"] for c in cases)
    out = {"milestone": "M899", "control": "negative control of the Tier A comparator", "cases": cases, "allFlagged": ok}
    with open("analyses/M899_negative_control.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"allFlagged": ok, "cases": [(c["case"], c["flagged"]) for c in cases]}))
    return 0 if ok else 1


def read_rates(run):
    p = os.path.join(SB, "rates_%s.csv" % run)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8", newline="") as f:
        return {r["file"]: (float(r["r"]) if r["r"] not in ("", "nan", "NaN") else None) for r in csv.DictReader(f)}


def compare_main():
    res = json.load(open(RES, encoding="utf-8"))
    tool = tool_values(res)
    aud = json.load(open(os.path.join(SB, "claims.json"), encoding="utf-8"))
    r = compare(aud, tool)
    # sealed per-drive rates, opened only now
    sealed = json.load(open(SEALED, encoding="utf-8"))
    per = {}
    for run in RUNS:
        a = read_rates(run)
        t = sealed[run]
        if a is None:
            per[run] = {"status": "not delivered"}
            continue
        common = [f for f in t if f in a and a[f] is not None and t[f] is not None]
        diffs = [abs(a[f] - t[f]) for f in common]
        per[run] = {"nCommon": len(common), "nOnlyTool": sum(1 for f in t if t[f] is not None and (f not in a or a[f] is None)), "nOnlyAuditor": sum(1 for f in a if a[f] is not None and (f not in t or t[f] is None)),
                    "maxAbsDiff": max(diffs) if diffs else None, "nOver1e6": sum(1 for d in diffs if d > GAP_TOL)}
    unr = r.pop("unrDiff")
    out = {"milestone": "M899", "tierA": {k: (v if not isinstance(v, list) else v[:60]) for k, v in r.items()}, "nMismatch": len(r["mismatch"]), "nBoundary": len(r["boundary"]), "nDefinitionGap": len(r["definitionGap"]),
           "unroundedDifference": {"max": max(unr.values()) if unr else None, "nValues": len(unr), "byValue": unr}, "perDriveRates": per,
           "files": {"claims": _sha(os.path.join(SB, "claims.json")), "result": _sha(RES)}}
    with open("analyses/M899_audit_comparison.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"matched": r["matched"], "mismatch": len(r["mismatch"]), "boundary": len(r["boundary"]), "missing": len(r["missing"]), "extra": len(r["extra"]), "notAudited": len(r["notAudited"]),
                      "definitionGap": len(r["definitionGap"]), "maxUnrDiff": out["unroundedDifference"]["max"], "rates": {k: (v.get("maxAbsDiff"), v.get("nOver1e6")) for k, v in per.items()}}))
    return 0 if not (r["mismatch"] or r["missing"] or r["extra"]) else 1


if __name__ == "__main__":
    if "--negctl" in sys.argv:
        sys.exit(negctl())
    if "--compare" in sys.argv:
        sys.exit(compare_main())
    print(__doc__)
