"""M895: compare the blind auditor output (analyses/M895_audit.json) with the registered M751 result and the M887 bracket status flips; writes analyses/M895_audit_comparison.json. Run from the repo root."""
import json, sys
R = "analyses/M837_rerun/M751_heatsoak_gap_sensitivity.json"
BR = "analyses/M887_heatsoak_gap_bracket.json"
AU = "analyses/M895_audit.json"
reg = json.load(open(R, encoding="utf-8"))
br = json.load(open(BR, encoding="utf-8"))
au = json.load(open(AU, encoding="utf-8"))
sys.path.insert(0, "tools")
import heatsoak_gap_payload as P

BINLAB = ["[0,1)", "[1,3)", "[3,6)", "[6,12)", "[12,24)", "[24,inf)"]
out = {"milestone": "M895", "spec": "analyses/M895_spec.md", "native": {}, "variants": {}, "tierB": {}, "mismatches": []}


def word_of(cell):
    return P.verdict_word(cell)


def native_cells():
    cells = {}
    for i, b in enumerate(reg["E2_retained_fraction_shift"]["primaryArrivalDay"]):
        for s in ("B", "C"):
            c = b[s]
            d = {"n": c["nAmb"], "days": c["days"], "supported": bool(c["supported"]), "verdict": c["verdict"]}
            if c["supported"]:
                d.update(shiftPp=c["shiftPp"], ci95Pp=list(c["ci95Pp"]), mdePp=c["mdePp"])
            d["word"] = word_of(c)
            cells["%d|%s" % (i, s)] = d
    return cells


def aud_cells(run):
    cells = {}
    for i, lab in enumerate(BINLAB):
        for s in ("B", "C"):
            c = run["bins"][lab][s]
            d = {"n": c["n"], "days": c["days"], "supported": c["supported"], "verdict": c["verdict"], "word": c["word"]}
            if c["supported"]:
                d.update(shiftPp=c["shiftPp"], ci95Pp=c["ci95Pp"], mdePp=c["mdePp"])
            cells["%d|%s" % (i, s)] = d
    return cells


def cmp_cells(tag, exp, got, check_num=True):
    n_ok = n_bad = 0
    for k, e in exp.items():
        g = got[k]
        for f in ("n", "days", "supported", "verdict", "word"):
            if e.get(f) != g.get(f):
                n_bad += 1; out["mismatches"].append({"run": tag, "cell": k, "field": f, "registered": e.get(f), "audit": g.get(f)})
            else:
                n_ok += 1
        if check_num and e.get("supported"):
            for f, tol in (("shiftPp", 0.01), ("mdePp", 0.01)):
                if abs(e[f] - g[f]) > tol + 1e-9:
                    n_bad += 1; out["mismatches"].append({"run": tag, "cell": k, "field": f, "registered": e[f], "audit": g[f]})
                else:
                    n_ok += 1
            for j in (0, 1):
                if abs(e["ci95Pp"][j] - g["ci95Pp"][j]) > 0.01 + 1e-9:
                    n_bad += 1; out["mismatches"].append({"run": tag, "cell": k, "field": "ci95Pp[%d]" % j, "registered": e["ci95Pp"][j], "audit": g["ci95Pp"][j]})
                else:
                    n_ok += 1
    return n_ok, n_bad


# native
nat = au["runs"]["native_s42_4000"]
ok, bad = cmp_cells("native", native_cells(), aud_cells(nat))
t = reg["E3_tau"]
tk_ok = tk_bad = 0
tau_rows = {}
for s in ("A", "B", "C"):
    a = nat["tau"][s]
    row = {"nFit": (t[s]["nFit"], a["nFit"]), "decayRateK": (t[s]["decayRateK"], a["decayRateK"])}
    if s != "A":
        row.update(kShiftCI95=(t[s]["kShiftCI95"], a["kShiftCI95"]), kShiftVsA=(t[s]["kShiftVsA"], round(a["kShift"], 5)), ratio=(t[s]["kRatioAOverSet"], round(a["ratio"], 3)), verdictK=(t[s]["verdictK"], a["verdictK"]))
    tau_rows[s] = row
    for f, (e, g) in row.items():
        if f == "kShiftCI95":
            good = all(abs(e[j] - g[j]) <= 1e-5 + 1e-9 for j in (0, 1))
        elif f in ("kShiftVsA", "decayRateK"):
            good = abs(e - g) <= 1e-5 + 1e-9
        elif f == "ratio":
            good = abs(e - g) <= 1e-3 + 1e-9
        else:
            good = e == g
        if good: tk_ok += 1
        else:
            tk_bad += 1; out["mismatches"].append({"run": "native", "cell": "tau|" + s, "field": f, "registered": e, "audit": g})
ov_e, ov_g = reg["overall"], nat["overall"]
out["native"] = {"cells": {"matched": ok, "mismatched": bad}, "tau": {"matched": tk_ok, "mismatched": tk_bad, "rows": tau_rows}, "overall": {"registered": ov_e, "audit": ov_g, "equal": ov_e == ov_g}}
if ov_e != ov_g:
    out["mismatches"].append({"run": "native", "cell": "overall", "registered": ov_e, "audit": ov_g})


# stage-1 medians (Director condition R7)
s1 = nat["stage1"]
md_ok = md_bad = 0
for i, b in enumerate(reg["E2_retained_fraction_shift"]["primaryArrivalDay"]):
    a = s1["bins"][BINLAB[i]]
    pairs = [("nAmbA", b["nAmbA"], a["nAmbA"]), ("medA", b["medA"], round(a["medA"], 4))]
    for st in ("B", "C", "C1"):
        pairs.append(("%s.n" % st, b[st]["nAmb"], a[st]["n"]))
        pairs.append(("%s.days" % st, b[st]["days"], a[st]["days"]))
        if "med" in b[st]:
            pairs.append(("%s.med" % st, b[st]["med"], round(a[st]["median"], 4)))
    for f, e, g in pairs:
        if e == g: md_ok += 1
        else:
            md_bad += 1; out["mismatches"].append({"run": "native", "cell": "stage1|%d" % i, "field": f, "registered": e, "audit": g})
out["native"]["stage1Medians"] = {"matched": md_ok, "mismatched": md_bad, "fields": "nAmbA, medA (4 dp), n, days, median (4 dp) for B, C, C1 per bin"}
print("stage1", md_ok, md_bad)

# variants: expected = native registered status unless the bracket flips it for that stratum and variant
VAR = {"A_fast_3_2_s42_4000": ("fast", "3,2"), "B_fast_2_1_s42_4000": ("fast", "2,1"), "C_slow_2_1_s42_4000": ("slow", "2,1"), "D_fast_2_0_s42_4000": ("fast", "2,0")}
nat_cells = native_cells()
for run, (stratum, fp) in VAR.items():
    flips = br["strata"][stratum]["statusFlips"]
    exp = {k: dict(v) for k, v in nat_cells.items()}
    for leaf, per in flips.items():
        if leaf == "overall" or fp not in per:
            continue
        _, bi, s, fld = leaf.split("|")
        exp["%d|%s" % ({"0":0,"1":1,"3":2,"6":3,"12":4,"24":5}[bi], s)][fld] = per[fp]
    got = aud_cells(au["runs"][run])
    vok = vbad = 0
    for k, e in exp.items():
        for f in ("verdict", "word"):
            if e[f] == got[k][f]: vok += 1
            else:
                vbad += 1; out["mismatches"].append({"run": run, "cell": k, "field": f, "bracketExpected": e[f], "audit": got[k][f]})
    exp_ov = flips.get("overall", {}).get(fp, reg["overall"])
    got_ov = au["runs"][run]["overall"]
    out["variants"][run] = {"statusCellsMatched": vok, "statusCellsMismatched": vbad, "overall": {"bracketExpected": exp_ov, "audit": got_ov, "equal": exp_ov == got_ov}}
    if exp_ov != got_ov:
        out["mismatches"].append({"run": run, "cell": "overall", "bracketExpected": exp_ov, "audit": got_ov})

# Tier B
base = aud_cells(nat)
for k, r in au["tierB"].items():
    cells = aud_cells(r)
    diffs = [(c, f, base[c][f], cells[c][f]) for c in base for f in ("verdict", "word") if base[c][f] != cells[c][f]]
    kd = [(s, nat["tau"][s]["verdictK"], r["tau"][s]["verdictK"]) for s in ("B", "C") if nat["tau"][s]["verdictK"] != r["tau"][s]["verdictK"]]
    out["tierB"][k] = {"verdictOrWordChanges": diffs, "verdictKChanges": kd, "overallEqualToSeed42": r["overall"] == nat["overall"],
                       "B_6_12_ci": r["bins"]["[6,12)"]["B"]["ci95Pp"]}
out["seedSensitiveCells"] = sorted({d[0] for v in out["tierB"].values() for d in v["verdictOrWordChanges"]})
json.dump(out, open("analyses/M895_audit_comparison.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({"native": out["native"]["cells"], "tau": {k: v for k, v in out["native"]["tau"].items() if k != "rows"}, "overallEqual": out["native"]["overall"]["equal"],
                  "variants": out["variants"], "seedSensitive": out["seedSensitiveCells"], "nMismatches": len(out["mismatches"])}, indent=1, ensure_ascii=False))
for m in out["mismatches"][:25]:
    print(m)
