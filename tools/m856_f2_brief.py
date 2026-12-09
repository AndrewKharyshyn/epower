#!/usr/bin/env python3
"""M856 (spec Rev 3 section 5 / 9.2): the BLIND Director brief for the F2 batch ruling, analyses/M856_f2_brief.json. Reads the payload blocks regenDisplayV2Compiled and bmsPowerMapComposite and writes, per held cell, the per-stratum and
compiled n, drives, union days, statuses, the mix share and the F1 / F5 / F6 / F7 booleans and the (i)-(iv) criteria. NEVER an effect size, a value, an interval or a bracket. Usage: python tools/m856_f2_brief.py"""
import json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
A = json.load(open("summary_arrays.json", encoding="utf-8"))
R, B = A["regenDisplayV2Compiled"], A["bmsPowerMapComposite"]
view_flags = {}
for c, cb in R["cohorts"].items():
    for v, vb in (cb.get("views") or {}).items():
        for s, sb in vb["bySoc"].items():
            view_flags["/".join([c, v, s])] = {"F7": sb["flags"]["F7"]}
std = {c + "/" + v: {"F1outside": len(x["f1"]["outside"]), "F1notEvaluable": len(x["f1"]["notEvaluable"]), "standardizedDisplayed": x["standardizedDisplayed"]} for c, cb in R["cohorts"].items() for v, x in (cb.get("standardized") or {}).items()}
cells = []
for h in R["heldCells"]:
    cb = R["cohorts"][h["cohort"]]["views"][h["view"]]["bySoc"][h["soc"]]
    r = cb["rows"][h["label"]]
    cells.append({"key": h["key"], "block": "regen", "support": h["support"], "fastKeSharePct": h["fastKeSharePct"], "criteria": h["criteria"], "F5": r["flags"].get("F5"), "F6": r["flags"].get("F6"), "F7ofView": cb["flags"]["F7"], "cold": h["cohort"] == "cold"})
for h in B["heldCells"]:
    d, key = h["direction"], h["cell"]
    X = B[d]
    rec = (X["cells"].get(key) if not key.startswith("ladder|") else X["ladderSoc55to66"].get(key.split("|")[1])) or {}
    fl = rec.get("flags", {})
    cells.append({"key": h["key"], "block": "bms", "support": h["support"], "earlierLogSecondsSharePct": h["earlierLogSecondsSharePct"], "criteria": h["criteria"], "F4": fl.get("F4"), "F5commonGrid": fl.get("F5commonGrid")})
brief = {"milestone": "M856", "purpose": "blind F2 batch ruling (display with the label 'supported only after combining the two cadences; neither cadence alone meets the support floor', or keep held); values, intervals and brackets are NOT included", "specSha256": R["specSha256"],
         "criteria": "(i) both strata thin (BMS: both periods present with data but below the floor) (ii) fast KE share (BMS: earlier-log seconds share) in [10, 90] % (iii) no F5 and no F6 (BMS: no common-grid flag) (iv) not cold (BMS: not a bin below 10 C)",
         "counts": {"heldCells": len(cells), "regen": len([c for c in cells if c["block"] == "regen"]), "bms": len([c for c in cells if c["block"] == "bms"]), "eligibleByCriteria": len([c for c in cells if c["criteria"]["eligible"]])},
         "flagCounts": {"regen": R["flags"]["counts"], "bms": B["flags"]["counts"]}, "standardizedBasis": std, "cells": cells}
json.dump(brief, open("analyses/M856_f2_brief.json", "w", encoding="utf-8", newline="\n"), indent=1)
print(json.dumps(brief["counts"]))
