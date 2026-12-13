#!/usr/bin/env python3
"""M901 (spec analyses/M901_spec.md Rev 2): main-session tools for the blind audit of the interval layer (NOT auditor code).

  python tools/m901_audit_compare.py --selfcheck   second implementation of the spec definitions A0-A2 on the pinned tables; must equal the tool's payload values (run BEFORE the auditor is dispatched)
  python tools/m901_audit_compare.py --negctl      negative control of the Tier A comparator                       -> analyses/M901_negative_control.json
  python tools/m901_audit_compare.py --compare     Tier A, unrounded differences                                    -> analyses/M901_audit_comparison.json
Pinned tables: audit/tmp/m901_tables (diag_<run>.csv, base_<run>.csv). Tool result: analyses/M901_gtr_closure_bracket.json. Sandbox work: audit/tmp/m901_sandbox/work (the auditor's files).
The unrounded reference values are produced by THIS second implementation (the producers round internally); they are opened by --compare only."""
import copy
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
import numpy as np
import pandas as pd

TABLES = os.path.join("audit", "tmp", "m901_tables")
SB = os.path.join("audit", "tmp", "m901_sandbox", "work")
RES = os.path.join("analyses", "M901_gtr_closure_bracket.json")
RUNS = {"native": None, "fast_2_0": ("fast", "2,0"), "fast_2_1": ("fast", "2,1"), "fast_3_0": ("fast", "3,0"), "fast_3_1": ("fast", "3,1"), "fast_3_2": ("fast", "3,2"), "slow_2_0": ("slow", "2,0"), "slow_2_1": ("slow", "2,1")}
TOTALS = {"per100km.generator": "E_gen", "per100km.genToTraction": "g2t", "per100km.genToBattEngineOn": "eng_only", "per100km.genToBattDual": "dual", "per100km.genToBattUpper": "g2b", "per100km.regenToBatt": "regen", "per100km.battToTractionResidual": "b2t"}
DECIMALS = {k: 3 for k in TOTALS}
NUM_KEYS = list(TOTALS) + ["nodeExcess.est", "nodeExcess.lo", "nodeExcess.hi", "excessWithoutDual.est", "excessWithoutDual.lo", "excessWithoutDual.hi", "fGen.est", "fGen.lo", "fGen.hi", "alphaStar.est", "alphaStar.lo", "alphaStar.hi", "interval.lo", "interval.hi"]
BOOL_KEYS = ["nodeExcess.closedUnderRule", "fGen.ciContains0p5"]
for _k in NUM_KEYS:
    DECIMALS.setdefault(_k, 3 if _k.startswith("alphaStar") else 4)
BOUNDARY_TOL, GAP_TOL = 1e-9, 1e-12


def _sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _read(path):
    return pd.read_csv(path, float_precision="round_trip", dtype={"file": str, "date": str})


def impl(run):
    """second implementation of A0-A2: (payload values, unrounded values)."""
    dg = _read(os.path.join(TABLES, "diag_%s.csv" % run))
    bs = _read(os.path.join(TABLES, "base_%s.csv" % run))
    P, U = {}, {}
    dg["g2b"] = dg["eng_only"] + dg["dual"]
    dg["excess"] = (dg["g2t"] + dg["g2b"]) - dg["E_gen"]
    dg["excess_eo"] = (dg["g2t"] + dg["eng_only"]) - dg["E_gen"]
    for k, c in TOTALS.items():
        v = float(dg[c].sum() / dg["km"].sum() * 100.0)
        U[k], P[k] = v, round(v, 3)
    uniq = list(dict.fromkeys(dg["date"]))
    di = np.array([uniq.index(x) for x in dg["date"]])
    nd = len(uniq)
    for name, num in (("nodeExcess", "excess"), ("excessWithoutDual", "excess_eo")):
        sn = np.bincount(di, weights=dg[num].to_numpy(float), minlength=nd)
        sd = np.bincount(di, weights=dg["E_gen"].to_numpy(float), minlength=nd)
        rng = np.random.default_rng(42)
        pick = np.stack([rng.choice(nd, nd) for _ in range(4000)])
        dtot = sd[pick].sum(axis=1)
        ok = (dtot != 0) & np.isfinite(dtot)
        out = 1.0 * sn[pick].sum(axis=1)[ok] / dtot[ok]
        est = float(dg[num].sum() / dg["E_gen"].sum())
        lo, hi = float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))
        U[name + ".est"], U[name + ".lo"], U[name + ".hi"] = est, lo, hi
        P[name + ".est"], P[name + ".lo"], P[name + ".hi"] = round(est, 4), round(lo, 4), round(hi, 4)
    P["nodeExcess.closedUnderRule"] = bool(P["nodeExcess.lo"] >= -0.05 and P["nodeExcess.hi"] <= 0.05)
    bs["X_lo"] = (bs["G"] + bs["L"]) - bs["E_gen"]
    bs["X_hi"] = ((bs["G"] + bs["L"]) + bs["dual"]) - bs["E_gen"]
    cols = ["km", "E_gen", "G", "trac", "L", "dual", "regen", "X_lo", "X_hi"]
    day = bs.groupby("date")[cols].sum()
    A = day.values
    n = len(A)
    rng = np.random.default_rng(42)
    cnt = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(4000)])
    S = cnt @ A
    ix = {c: i for i, c in enumerate(cols)}
    est = lambda c: float(day[c].sum())

    def ratio(key, num, den):
        r = S[:, ix[num]] / S[:, ix[den]]
        e, lo, hi = est(num) / est(den), float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))
        U[key + ".est"], U[key + ".lo"], U[key + ".hi"] = e, lo, hi
        P[key + ".est"], P[key + ".lo"], P[key + ".hi"] = round(e, 4), round(lo, 4), round(hi, 4)
    ratio("fGen", "G", "trac")
    for key, num in (("interval.lo", "X_lo"), ("interval.hi", "X_hi")):
        e = est(num) / est("E_gen")
        U[key], P[key] = e, round(e, 4)
    al = (S[:, ix["E_gen"]] - S[:, ix["G"]] - S[:, ix["L"]]) / np.where(S[:, ix["dual"]] > 0, S[:, ix["dual"]], np.nan)
    a0 = (est("E_gen") - est("G") - est("L")) / est("dual")
    lo, hi = float(np.nanpercentile(al, 2.5)), float(np.nanpercentile(al, 97.5))
    U["alphaStar.est"], U["alphaStar.lo"], U["alphaStar.hi"] = a0, lo, hi
    P["alphaStar.est"], P["alphaStar.lo"], P["alphaStar.hi"] = round(a0, 3), round(lo, 3), round(hi, 3)
    P["fGen.ciContains0p5"] = bool(P["fGen.lo"] <= 0.5 <= P["fGen.hi"])
    return P, U


def tool_values(res):
    """{run: {key: payload value}} from the tool result (the stored-block leaves of each run)."""
    out = {}
    for run, key in RUNS.items():
        v = {}
        for k in NUM_KEYS:
            blk, _, sub = k.partition(".")
            if blk in ("nodeExcess", "excessWithoutDual", "fGen", "alphaStar"):
                leaf = {"est": (blk + (".relToGenerator" if blk in ("nodeExcess", "excessWithoutDual") else ".est")), "lo": blk + ".ci95.lo", "hi": blk + ".ci95.hi"}[sub]
            else:
                leaf = k
            lv = res["strata"]["fast"]["leaves"][leaf]
            v[k] = lv["native"] if key is None else res["strata"][key[0]]["leaves"][leaf]["perVariant"][key[1]]
        for bk in BOOL_KEYS:
            fl = res["strata"]["fast"]["verdictFlips"][bk]
            v[bk] = fl["native"] if key is None else res["strata"][key[0]]["verdictFlips"][bk]["perVariant"][key[1]]
        out[run] = v
    return out


def compare(aud, tool, unr_aud, unr_ref):
    """Tier A: payload values equal (booleans equal); a one-unit rounded difference with the auditor's unrounded value within 1e-9 of the reference is a boundary case; key sets both ways; unrounded differences above 1e-12 are definition gaps."""
    r = {"matched": 0, "mismatch": [], "boundary": [], "notAudited": [], "missing": [], "extra": [], "definitionGap": [], "unrDiff": {}}
    for run in sorted(set(aud) | set(tool)):
        if run not in aud or run not in tool:
            (r["missing"] if run not in aud else r["extra"]).append(run)
            continue
        a, t = aud[run], tool[run]
        if isinstance(a, str) and a.startswith("not audited"):
            r["notAudited"].append({"run": run, "reason": a})
            continue
        for k in sorted(set(a) | set(t)):
            path = "%s/%s" % (run, k)
            if k not in a:
                r["missing"].append(path)
                continue
            if k not in t:
                r["extra"].append(path)
                continue
            if a[k] == t[k] and not (isinstance(a[k], bool) != isinstance(t[k], bool)):
                r["matched"] += 1
            elif k in DECIMALS and isinstance(a[k], (int, float)) and isinstance(t[k], (int, float)) and abs(abs(a[k] - t[k]) - 10.0 ** -DECIMALS[k]) < 1e-9 * 10 \
                    and (unr_aud.get(run, {}).get(k) is not None) and abs(unr_aud[run][k] - unr_ref[run][k]) <= BOUNDARY_TOL:
                r["boundary"].append({"path": path, "auditor": a[k], "tool": t[k]})
            else:
                r["mismatch"].append({"path": path, "auditor": a[k], "tool": t[k]})
        for k in sorted(unr_ref[run]):
            if run in unr_aud and k in unr_aud[run] and isinstance(unr_aud[run][k], (int, float)):
                d = abs(unr_aud[run][k] - unr_ref[run][k])
                r["unrDiff"]["%s/%s" % (run, k)] = d
                if d > GAP_TOL:
                    r["definitionGap"].append({"path": "%s/%s" % (run, k), "absDiff": d})
            elif run in unr_aud:
                r["missing"].append("unrounded %s/%s" % (run, k))
    return r


def selfcheck():
    res = json.load(open(RES, encoding="utf-8"))
    tool = tool_values(res)
    bad, sealed = [], {}
    for run in RUNS:
        P, U = impl(run)
        sealed[run] = U
        for k in NUM_KEYS + BOOL_KEYS:
            if P[k] != tool[run][k]:
                bad.append({"run": run, "key": k, "impl": P[k], "tool": tool[run][k]})
    out = {"milestone": "M901", "control": "second implementation of the spec definitions A0-A2 on the pinned tables vs the tool payload values (before the auditor)", "nValues": len(RUNS) * len(NUM_KEYS + BOOL_KEYS), "nBad": len(bad), "bad": bad[:20]}
    print(json.dumps({k: out[k] for k in ("nValues", "nBad")}), bad[:5])
    with open("analyses/M901_selfcheck.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    return 0 if not bad else 1


def negctl():
    res = json.load(open(RES, encoding="utf-8"))
    tool = tool_values(res)
    unr = {run: impl(run)[1] for run in RUNS}
    base_a, base_u = copy.deepcopy(tool), copy.deepcopy(unr)
    cases = []

    def run(name, mut, expect):
        a, u = copy.deepcopy(base_a), copy.deepcopy(base_u)
        mut(a, u)
        r = compare(a, tool, u, unr)
        got = {"mismatch": len(r["mismatch"]), "boundary": len(r["boundary"]), "missing": len(r["missing"]), "extra": len(r["extra"]), "notAudited": len(r["notAudited"]), "definitionGap": len(r["definitionGap"])}
        cases.append({"case": name, **got, "expectedFlag": expect, "flagged": (got[expect] >= 1) if expect else (sum(got.values()) == 0)})
    run("unmutated", lambda a, u: None, None)
    run("rounded +0.0001, unrounded 0.0001 away (-> mismatch)", lambda a, u: (a["native"].__setitem__("fGen.est", round(a["native"]["fGen.est"] + 1e-4, 4)), u["native"].__setitem__("fGen.est", u["native"]["fGen.est"] + 1e-4)), "mismatch")
    run("rounded +0.0001, unrounded within 1e-9 (-> boundary)", lambda a, u: (a["native"].__setitem__("fGen.est", round(a["native"]["fGen.est"] + 1e-4, 4)), u["native"].__setitem__("fGen.est", u["native"]["fGen.est"] + 5e-10)), "boundary")
    run("boolean flipped", lambda a, u: a["fast_2_0"].__setitem__("nodeExcess.closedUnderRule", not a["fast_2_0"]["nodeExcess.closedUnderRule"]), "mismatch")
    run("total + 0.001, unrounded also 0.001 away (-> mismatch)", lambda a, u: (a["slow_2_1"].__setitem__("per100km.generator", round(a["slow_2_1"]["per100km.generator"] + 1e-3, 3)), u["slow_2_1"].__setitem__("per100km.generator", u["slow_2_1"]["per100km.generator"] + 1e-3)), "mismatch")
    run("value null", lambda a, u: a["fast_3_2"].__setitem__("alphaStar.hi", None), "mismatch")
    run("unrounded difference above 1e-12", lambda a, u: u["native"].__setitem__("interval.lo", u["native"]["interval.lo"] + 2e-12), "definitionGap")
    run("deleted key", lambda a, u: a["fast_2_1"].pop("interval.hi"), "missing")
    run("added key", lambda a, u: a["fast_2_1"].__setitem__("extra", 1), "extra")
    run("deleted run", lambda a, u: a.pop("slow_2_0"), "missing")
    run("not audited run", lambda a, u: a.__setitem__("fast_3_0", "not audited: test"), "notAudited")
    ok = all(c["flagged"] for c in cases)
    out = {"milestone": "M901", "control": "negative control of the Tier A comparator (10 mutations and the unmutated case)", "cases": cases, "allFlagged": ok}
    with open("analyses/M901_negative_control.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"allFlagged": ok, "cases": [(c["case"], c["flagged"]) for c in cases]}))
    return 0 if ok else 1


def compare_main():
    res = json.load(open(RES, encoding="utf-8"))
    tool = tool_values(res)
    unr_ref = {run: impl(run)[1] for run in RUNS}
    aud = json.load(open(os.path.join(SB, "claims.json"), encoding="utf-8"))
    unr_aud = json.load(open(os.path.join(SB, "claims_unr.json"), encoding="utf-8"))
    unr_aud = {run: {k: (float(v) if isinstance(v, str) and not v.startswith("not audited") else v) for k, v in d.items()} for run, d in unr_aud.items() if isinstance(d, dict)}
    r = compare(aud, tool, unr_aud, unr_ref)
    unr = r.pop("unrDiff")
    out = {"milestone": "M901", "tierA": {k: (v if not isinstance(v, list) else v[:60]) for k, v in r.items()}, "nMismatch": len(r["mismatch"]), "nBoundary": len(r["boundary"]), "nDefinitionGap": len(r["definitionGap"]),
           "unroundedDifference": {"max": max(unr.values()) if unr else None, "nValues": len(unr), "byValue": unr}, "files": {"claims": _sha(os.path.join(SB, "claims.json")), "claimsUnr": _sha(os.path.join(SB, "claims_unr.json")), "result": _sha(RES)},
           "referenceNote": "the unrounded reference values come from the main-session second implementation of the spec definitions (tools/m901_audit_compare.py impl), checked equal to the tool payload values on all 8 runs before the auditor was dispatched (analyses/M901_selfcheck.json)"}
    with open("analyses/M901_audit_comparison.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"matched": r["matched"], "mismatch": len(r["mismatch"]), "boundary": len(r["boundary"]), "missing": len(r["missing"]), "extra": len(r["extra"]), "notAudited": len(r["notAudited"]), "definitionGap": len(r["definitionGap"]), "maxUnrDiff": out["unroundedDifference"]["max"]}))
    return 0 if not (r["mismatch"] or r["missing"] or r["extra"]) else 1


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        sys.exit(selfcheck())
    if "--negctl" in sys.argv:
        sys.exit(negctl())
    if "--compare" in sys.argv:
        sys.exit(compare_main())
    print(__doc__)
