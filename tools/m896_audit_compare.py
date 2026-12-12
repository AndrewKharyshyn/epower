"""M896: compare the blind auditor output (analyses/M896_audit.json) with the registered native `fuelWarmup` block (summary_arrays.json, without its
decimationBracket leaf) and the M886 bracket table (variant values n / days / est and status), and report the Tier B interval-end spread.
Writes analyses/M896_audit_comparison.json. Run from the repo root (UTF-8 everywhere)."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
TOL = 1e-5
AU = json.load(open("analyses/M896_audit.json", encoding="utf-8"))
REG = {k: v for k, v in json.load(open("summary_arrays.json", encoding="utf-8"))["fuelWarmup"].items() if k != "decimationBracket"}
BR = json.load(open("analyses/M886_fuel_warmup_bracket.json", encoding="utf-8"))
KEYS = ("timeCum", "distCumTotal", "distCumStationary", "distCumMoving")
MISS = []
CNT = {"native": [0, 0], "A_fast_3_2": [0, 0], "C_slow_2_1": [0, 0]}
NOTCMP = {"A_fast_3_2": 0, "C_slow_2_1": 0}


def eq(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= TOL + 1e-12


def rec(run, ok, what, exp, got):
    CNT[run][0 if ok else 1] += 1
    if not ok:
        MISS.append({"run": run, "what": what, "expected": exp, "audit": got})


def status_str(c):
    return "%s|ci=%s" % (c.get("support"), bool(c.get("ci95")))


# ---- native vs the registered block (all cells, ci95 ends included)
nat = AU["runs"]["native"]
for k in ("nAnalysis", "nCurves"):
    rec("native", nat["topLevel"][k] == REG[k], "top|" + k, REG[k], nat["topLevel"][k])
for k, v in REG["excluded"].items():
    rec("native", nat["topLevel"]["excluded"][k] == v, "top|excluded|" + k, v, nat["topLevel"]["excluded"][k])
for b, d in REG["constantPopulationCounts"].items():
    for k, v in d.items():
        rec("native", nat["topLevel"]["constantPopulationCounts"][b][k] == v, "top|pop|%s|%s" % (b, k), v, nat["topLevel"]["constantPopulationCounts"][b][k])
for ax, d in REG["censoring"].items():
    for k, v in d.items():
        rec("native", nat["topLevel"]["censoring"][ax][k] == v, "top|censor|%s|%s" % (ax, k), v, nat["topLevel"]["censoring"][ax][k])
for gname, g in REG["groups"].items():
    a = nat["groups"][gname]
    rec("native", a["nTrips"] == g["nTrips"] and a["nDays"] == g["nDays"], "g|%s|counts" % gname, [g["nTrips"], g["nDays"]], [a["nTrips"], a["nDays"]])
    for s, sd in g["sets"].items():
        for key in KEYS:
            for j, c in enumerate(sd[key]):
                x = a["sets"][s][key][j]
                w = "g|%s|%s|%s|%d" % (gname, s, key, j)
                ok = (x["n"] == c["n"] and x["days"] == c["days"] and eq(x.get("est"), c.get("est")) and x["support"] == c["support"]
                      and ((x.get("ci95") is None) == (c.get("ci95") is None))
                      and (c.get("ci95") is None or all(eq(x["ci95"][t], c["ci95"][t]) for t in (0, 1))))
                rec("native", ok, w, c, x)
    for j, c in enumerate(g["intervalConsumption"]):
        x = a["intervals"][j]
        ok = (x["n"] == c["n"] and x["support"] == c["support"] and (c["n"] == 0 or (x["days"] == c["days"] and eq(x.get("est"), c.get("est"))
              and ((x.get("ci95") is None) == (c.get("ci95") is None)) and (c.get("ci95") is None or all(eq(x["ci95"][t], c["ci95"][t]) for t in (0, 1))))))
        rec("native", ok, "g|%s|iv|%d" % (gname, j), c, x)

# ---- variants vs the bracket table (n, days, est and status only; ci95 ends are not in the table)
VAR = {"A_fast_3_2": ("fast", "3,2"), "C_slow_2_1": ("slow", "2,1")}
for run, (stratum, fp) in VAR.items():
    S = BR["strata"][stratum]
    L, F = S["leaves"], S["statusFlips"]
    au = AU["runs"][run]
    got = {}
    t = au["topLevel"]
    got["top|nAnalysis"], got["top|nCurves"] = t["nAnalysis"], t["nCurves"]
    for k, v in t["excluded"].items():
        got["top|excluded|" + k] = v
    for b, d in t["constantPopulationCounts"].items():
        if b == "ALL":
            continue
        for k, v in d.items():
            if k != "nCurves":
                got["top|pop|%s|%s" % (b, k)] = v
    for ax, d in t["censoring"].items():
        for k, v in d.items():
            got["top|censor|%s|%s" % (ax, k)] = v
    statuses = {}
    for gname, a in au["groups"].items():
        got["g|%s|nTrips" % gname], got["g|%s|nDays" % gname] = a["nTrips"], a["nDays"]
        for s, sd in a["sets"].items():
            for key in KEYS:
                for j, x in enumerate(sd[key]):
                    pos = "%g" % x["position"]
                    base = "g|%s|%s|%s|%s" % (gname, s, key, pos)
                    got[base + "|n"], got[base + "|days"], got[base + "|est"] = x["n"], x["days"], x.get("est")
                    statuses[base + "|status"] = status_str(x)
        for j, x in enumerate(a["intervals"]):
            base = "g|%s|iv|%g" % (gname, j * 0.5)   # bracket leaf key = fromKm in km
            got[base + "|n"] = x["n"]
            if x["n"]:
                got[base + "|days"], got[base + "|est"] = x["days"], x.get("est")
    for key, v in got.items():
        if key not in L:
            NOTCMP[run] += 1
            continue
        exp = L[key]["perVariant"].get(fp)
        rec(run, (exp == v) if not isinstance(v, float) and not isinstance(exp, float) else eq(exp, v), key, exp, v)
    for key, v in statuses.items():
        if key in F:
            exp = F[key].get(fp)
            if exp is None:
                continue        # flip table has no entry for this variant: not compared
            rec(run, exp == v, key, exp, v)
        else:
            nv = [l for l in L if l == key]
            # unflipped: the variant status equals the native status of the registered block
            NOTCMP[run] += 0

# ---- Tier B: interval-end spread against the seed-42 ends of the audit's native run
tb = {}
for s in ("tierB_seed1", "tierB_seed2", "tierB_seed3"):
    r = AU["runs"][s]
    mx, n, absent, mxa = 0.0, 0, 0, 0.0
    for gname, g in nat["groups"].items():
        for sname, sd in g["sets"].items():
            for key in KEYS:
                for j, c in enumerate(sd[key]):
                    y = r["groups"][gname]["sets"][sname][key][j]
                    if (c.get("ci95") is None) != (y.get("ci95") is None):
                        absent += 1
                    elif c.get("ci95"):
                        n += 1
                        mx = max(mx, max(abs(c["ci95"][t] - y["ci95"][t]) / max(abs(c["ci95"][t]), 1e-12) for t in (0, 1)))
                        mxa = max(mxa, max(abs(c["ci95"][t] - y["ci95"][t]) for t in (0, 1)))
        for j, c in enumerate(g["intervals"]):
            y = r["groups"][gname]["intervals"][j]
            if (c.get("ci95") is None) != (y.get("ci95") is None):
                absent += 1
            elif c.get("ci95"):
                n += 1
                mx = max(mx, max(abs(c["ci95"][t] - y["ci95"][t]) / max(abs(c["ci95"][t]), 1e-12) for t in (0, 1)))
                mxa = max(mxa, max(abs(c["ci95"][t] - y["ci95"][t]) for t in (0, 1)))
    tb[s] = {"cellsWithInterval": n, "maxRelativeEndDifferenceVsSeed42": round(mx, 5), "maxAbsoluteEndDifferenceVsSeed42": round(mxa, 5), "presenceDiffers": absent}

out = {"milestone": "M896", "spec": "analyses/M896_spec.md", "tolerance": TOL, "matched": {k: v[0] for k, v in CNT.items()}, "mismatched": {k: v[1] for k, v in CNT.items()},
       "variantLeavesNotInBracketTable": NOTCMP, "tierB": tb, "mismatches": MISS[:200], "nMismatches": len(MISS)}
json.dump(out, open("analyses/M896_audit_comparison.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: out[k] for k in ("matched", "mismatched", "variantLeavesNotInBracketTable", "tierB", "nMismatches")}, indent=1))
for m in MISS[:15]:
    print(m)
