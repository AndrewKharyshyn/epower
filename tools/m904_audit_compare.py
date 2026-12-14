#!/usr/bin/env python3
"""M904: main-session comparator for the blind audit of the DST-aware join (spec analyses/M904_spec.md Rev 2, section 4).
`impl(sandbox)` is a second implementation of D1-D5 of the brief (tools/m904_audit_prep.py) run on the SAME pinned tables; `tool_values()` reads the same quantities from the tool result analyses/M904_rerun and the M837 record
(naive test) so that the audit is exact against the registered results; `--compare AUDIT_CLAIMS` checks the auditor's claims.json (Tier A: exact on counts and sets, medians equal after rounding to 4 decimals and unrounded to 1e-12).
Usage: python tools/m904_audit_compare.py --selfcheck SANDBOX | --negctl SANDBOX | --compare SANDBOX AUDIT_WORK_DIR"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
BINS = (("0-1", 0, 1), ("1-3", 1, 3), ("3-6", 3, 6), ("6-12", 6, 12), ("12-24", 12, 24), ("24-", 24, 1e9))
SETMAP = {"stationary_consistent": "S", "driving_observed": "D", "odometer_increase_only": "D", "uncertain": "U", "export_break": "X", "no_cloud_data": "X", "no_cloud_row": "X"}


def impl(sb):
    pf = pd.read_csv(os.path.join(sb, "pairs.csv"), float_precision="round_trip", dtype={"prev": str, "next": str, "dayArrival": str})
    dr = pd.read_csv(os.path.join(sb, "drives.csv"), dtype={"file": str})
    gp = pd.read_csv(os.path.join(sb, "gaps.csv"), float_precision="round_trip", dtype={"prev": str, "next": str})
    te = pd.to_datetime(dr.set_index("file")["te_full"]).dt.tz_localize("Europe/Kyiv", ambiguous="raise", nonexistent="raise").dt.tz_convert("UTC")
    ts = pd.to_datetime(dr.set_index("file")["ts_full"]).dt.tz_localize("Europe/Kyiv", ambiguous="raise", nonexistent="raise").dt.tz_convert("UTC")
    gu = np.array([(ts[n] - te[p]).total_seconds() / 3600.0 for p, n in zip(pf["prev"], pf["next"])])
    out = {"utcDiffPairs": [{"prev": p, "next": n, "gapNaiveH": round(float(g), 3), "gapUtcH": round(float(u), 3)} for p, n, g, u in zip(pf["prev"], pf["next"], pf["gapH"], gu) if abs(u - g) > 0.01],
           "join": {}, "setCounts": {}, "cells24plus": {}, "totals": {}}
    rows = {(r["prev"], r["next"]): r for r in gp.to_dict("records")}
    keys = set(zip(pf["prev"], pf["next"]))
    unr = {}
    for test, gg in (("naive", pf["gapH"].to_numpy(float)), ("utc", gu)):
        cls, moved, nomatch, bad = [], [], 0, 0
        for p, n, g in zip(pf["prev"], pf["next"], gg):
            r = rows.get((p, n))
            if r is None:
                nomatch += 1
                cls.append("no_cloud_row"); moved.append(np.nan)
            elif abs(g - r["gap_h"]) > 0.01:
                bad += 1
                cls.append("no_cloud_row"); moved.append(r["moved_km"])
            else:
                cls.append(r["class"]); moved.append(r["moved_km"])
        out["join"][test] = {"pairs": int(len(pf)), "matched": int(len(pf) - nomatch - bad), "no_m729_row": int(nomatch), "gap_mismatch": int(bad),
                             "m729_gaps_without_a_pair": int(sum(1 for k in rows if k not in keys))}
        st = np.array([SETMAP[c] for c in cls])
        d1 = (st == "D") & (np.nan_to_num(np.array(moved, float), nan=0.0) >= 1.0)
        out["setCounts"][test] = {}
        for key, lo, hi in BINS:
            sel = (pf["gapH"].to_numpy(float) >= lo) & (pf["gapH"].to_numpy(float) < hi)
            out["setCounts"][test][key] = {s: int(((st == s) & sel).sum()) for s in "SDUX"}
        out["totals"][test] = {"D": int((st == "D").sum()), "D1km": int(d1.sum())}
        sets = {"B": st == "S", "C": st != "D", "C1": ~d1}
        sel24 = (pf["gapH"].to_numpy(float) >= 24) & pf["retainedFrac"].notna().to_numpy()
        out["cells24plus"][test], unr[test] = {}, {}
        for k, mask in sets.items():
            sub = pf[sel24 & mask]
            v = sub["retainedFrac"].to_numpy(float)
            med = float(np.median(v)) if len(v) else None
            out["cells24plus"][test][k] = {"nAmb": int(len(sub)), "days": int(sub["dayArrival"].nunique()), "med": None if med is None else round(med, 4), "med_unrounded": med}
            unr[test][k] = med
    return out, unr


def tool_values(sb):
    """the same quantities from the registered tool results: naive = M837 record, utc = M904 record (pair-class CSV for the join and set counts; result JSON for the 24 h+ cells)."""
    rec = {}
    for test, d in (("naive", "analyses/M837_rerun"), ("utc", "analyses/M904_rerun")):
        r = json.load(open(os.path.join(d, "M751_heatsoak_gap_sensitivity.json"), encoding="utf-8"))
        comp = r["E1_composition_by_gap_bin"]
        cells = {k: {kk: r["E2_retained_fraction_shift"]["primaryArrivalDay"][5][k][kk] for kk in ("nAmb", "days", "med")} for k in ("B", "C", "C1")}
        rec[test] = {"reconciliation": r["reconciliation"], "comp": {k: {s: comp[k][s] for s in "SDUX"} for k in comp}, "cells24plus": cells, "D": r["unlogged_shares"]["D"], "D1km": r["d1PairsMovedKmAtLeast1"]}
    return rec


def compare_to_tool(imp, tv):
    bad = []
    for test in ("naive", "utc"):
        rc = tv[test]["reconciliation"]
        for k in ("pairs", "matched", "no_m729_row", "gap_mismatch", "m729_gaps_without_a_pair"):
            if imp["join"][test][k] != rc[k]:
                bad.append(("join", test, k, imp["join"][test][k], rc[k]))
        for k, v in tv[test]["comp"].items():
            if imp["setCounts"][test][k] != v:
                bad.append(("setCounts", test, k, imp["setCounts"][test][k], v))
        for k, v in tv[test]["cells24plus"].items():
            for kk in ("nAmb", "days", "med"):
                if imp["cells24plus"][test][k][kk] != v[kk]:
                    bad.append(("cell24", test, k, kk, imp["cells24plus"][test][k][kk], v[kk]))
        if imp["totals"][test] != {"D": tv[test]["D"], "D1km": tv[test]["D1km"]}:
            bad.append(("totals", test, imp["totals"][test], tv[test]["D"], tv[test]["D1km"]))
    if imp["utcDiffPairs"] != tv["utc"]["reconciliation"]["utcGapDiffPairs"]:
        bad.append(("utcDiffPairs", imp["utcDiffPairs"], tv["utc"]["reconciliation"]["utcGapDiffPairs"]))
    return bad


def compare_claims(imp, unr, claims, claims_unr):
    """Tier A: exact on every claimed leaf; returns (nMatched, mismatches)."""
    mism, n = [], 0

    def eq(path, a, b):
        nonlocal n
        n += 1
        if a != b:
            mism.append((path, a, b))
    eq("utcDiffPairs", claims.get("utcDiffPairs"), imp["utcDiffPairs"])
    for test in ("naive", "utc"):
        for k, v in imp["join"][test].items():
            eq("join/%s/%s" % (test, k), (claims.get("join", {}).get(test) or {}).get(k), v)
        for b, v in imp["setCounts"][test].items():
            for s, c in v.items():
                eq("setCounts/%s/%s/%s" % (test, b, s), ((claims.get("setCounts", {}).get(test) or {}).get(b) or {}).get(s), c)
        for k, v in imp["cells24plus"][test].items():
            cl = ((claims.get("cells24plus", {}).get(test) or {}).get(k) or {})
            for kk in ("nAmb", "days", "med"):
                eq("cells24plus/%s/%s/%s" % (test, k, kk), cl.get(kk), v[kk])
            cu = (claims_unr or {})
            u = ((cu.get("cells24plus") or cu).get(test) or {}).get(k)      # the auditor's file is {test: {set: value}}; the value may be a decimal string
            n += 1
            if v["med_unrounded"] is None or u is None or abs(float(u) - v["med_unrounded"]) > 1e-12:
                mism.append(("unr/%s/%s" % (test, k), u, v["med_unrounded"]))
        for kk, v in imp["totals"][test].items():
            eq("totals/%s/%s" % (test, kk), (claims.get("totals", {}).get(test) or {}).get(kk), v)
    return n, mism


def main(argv):
    mode, sb = argv[0], argv[1]
    imp, unr = impl(sb)
    tv = tool_values(sb)
    bad = compare_to_tool(imp, tv)
    if mode == "--selfcheck":
        json.dump({"milestone": "M904", "selfcheckMismatchesAgainstToolResults": bad, "passed": not bad}, open("analyses/M904_selfcheck.json", "w", encoding="utf-8", newline="\n"), indent=1, default=float)
        print("selfcheck", "PASSED" if not bad else bad)
        return 0 if not bad else 1
    if mode == "--negctl":
        import copy
        cases = []
        base = copy.deepcopy(imp)
        mut = []
        m = copy.deepcopy(base); m["utcDiffPairs"] = []; mut.append(("empty diff list", m))
        m = copy.deepcopy(base); m["join"]["utc"]["gap_mismatch"] += 1; mut.append(("mismatch count", m))
        m = copy.deepcopy(base); m["setCounts"]["utc"]["24-"]["D"] += 1; mut.append(("24+ D count", m))
        m = copy.deepcopy(base); m["cells24plus"]["utc"]["C"]["nAmb"] += 1; mut.append(("cell nAmb", m))
        m = copy.deepcopy(base); m["cells24plus"]["utc"]["C"]["med"] = round(m["cells24plus"]["utc"]["C"]["med"] + 0.0001, 4); mut.append(("cell med rounded", m))
        m = copy.deepcopy(base); m["totals"]["naive"]["D1km"] -= 1; mut.append(("D1km total", m))
        m = copy.deepcopy(base); m["cells24plus"]["naive"]["B"]["days"] += 1; mut.append(("cell days", m))
        u2 = copy.deepcopy(unr)
        flagged = []
        for name, m in mut:
            nn, mm = compare_claims(base, unr, m, {"cells24plus": {t: {k: unr[t][k] for k in unr[t]} for t in unr}})
            flagged.append((name, bool(mm)))
        nn, mm = compare_claims(base, unr, base, {"cells24plus": {t: {k: unr[t][k] + 1e-9 for k in unr[t]} for t in unr}})
        flagged.append(("unrounded +1e-9", bool(mm)))
        res = {"milestone": "M904", "cases": [{"case": n_, "flagged": f} for n_, f in flagged], "allFlagged": all(f for _, f in flagged)}
        json.dump(res, open("analyses/M904_negative_control.json", "w", encoding="utf-8", newline="\n"), indent=1)
        print("negctl", flagged)
        return 0 if res["allFlagged"] else 1
    if mode == "--compare":
        wd = argv[2]
        claims = json.load(open(os.path.join(wd, "claims.json"), encoding="utf-8"))
        cu = json.load(open(os.path.join(wd, "claims_unr.json"), encoding="utf-8")) if os.path.exists(os.path.join(wd, "claims_unr.json")) else {}
        n, mism = compare_claims(imp, unr, claims, cu)
        res = {"milestone": "M904", "tier": "A (exact counts and sets; medians equal after rounding to 4 decimals and unrounded to 1e-12)", "nClaims": n, "nMatched": n - len(mism), "mismatches": mism,
               "auditorAgainstMainSession": not mism, "mainSessionAgainstToolResults": not bad, "toolMismatches": bad}
        json.dump(res, open("analyses/M904_audit_comparison.json", "w", encoding="utf-8", newline="\n"), indent=1, default=float)
        print("compare", n, "matched", n - len(mism), "mismatches", mism[:5], "tool", bad[:3])
        return 0 if (not mism and not bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
