#!/usr/bin/env python3
"""M845 Director pre-merge checks (analyses/M845_director_checks.json): (a) starts per-class estimates and ordering versus the previous build and its day-clustered intervals, (b)/(d) regen support-status changes with direction, (c) leaf-level text diff of the Overview and Conclusions tab dumps is done separately from tabtext. Reads HEAD (git show) versus the working tree; writes nothing else.
Usage: PYTHONUTF8=1 python tools/m845_director_checks.py"""
import json, os, subprocess
from collections import Counter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
h = json.loads(subprocess.run(["git", "show", "HEAD:summary_arrays.json"], capture_output=True, check=True).stdout.decode("utf-8"))
n = json.load(open("summary_arrays.json", encoding="utf-8"))


def cells(o, p=""):
    if isinstance(o, dict):
        if "status" in o and ("eff" in o or "n" in o):
            yield p, o
        for k, v in o.items():
            yield from cells(v, p + "/" + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from cells(v, f"{p}[{i}]")


out = {"milestone": "M845", "kind": "directorPreMergeChecks"}
# (a) starts
a = {}
for cls in ("all", "warm", "shoulder", "cold"):
    o, w = h["engineStartRate"]["primary"].get(cls), n["engineStartRate"]["primary"].get(cls)
    if isinstance(o, dict) and isinstance(w, dict) and "est" in o and "est" in w:
        a["pooled_" + cls] = {"previous": [o["est"], o["ci95"]], "now": [w["est"], w["ci95"]], "nowInsidePreviousCi": bool(o["ci95"][0] <= w["est"] <= o["ci95"][1]), "previousInsideNowCi": bool(w["ci95"][0] <= o["est"] <= w["ci95"][1])}
bo = {x["label"]: x for x in h["engineStartsByType"]}
bn = {x["label"]: x for x in n["engineStartsByType"]}
a["byType"] = {k: {"previousAvg": bo[k]["avg"], "nowAvg": bn[k]["avg"], "previousMedian": bo[k].get("median"), "nowMedian": bn[k].get("median")} for k in bn if k in bo}
a["orderPreviousByMedian"] = sorted(bo, key=lambda k: bo[k]["median"], reverse=True)
a["orderNowByMedian"] = sorted(bn, key=lambda k: bn[k]["median"], reverse=True)
a["orderPreviousByAvg"] = sorted(bo, key=lambda k: bo[k]["avg"], reverse=True)
a["orderNowByAvg"] = sorted(bn, key=lambda k: bn[k]["avg"], reverse=True)
bc = n["engineStartRate"].get("byClass")
a["byClassNow"] = bc if isinstance(bc, (dict, list)) else None
bco = h["engineStartRate"].get("byClass")
a["byClassPrevious"] = bco if isinstance(bco, (dict, list)) else None
out["a_starts"] = a
# (b)/(d) regen status
H, N = dict(cells(h["regenDisplayV2"])), dict(cells(n["regenDisplayV2"]))
shared = set(H) & set(N)
rank = {"empty": 0, "failed": 1, "thin": 2, "supported": 3}
chg = [(p, H[p]["status"], N[p]["status"]) for p in shared if H[p]["status"] != N[p]["status"]]
out["b_d_regenStatus"] = {"nSharedCells": len(shared), "nStatusChanged": len(chg), "transitions": {f"{a_}->{b_}": c for (a_, b_), c in Counter((x[1], x[2]) for x in chg).items()},
                          "nDowngrades": sum(1 for x in chg if rank[x[2]] < rank[x[1]]), "nUpgrades": sum(1 for x in chg if rank[x[2]] > rank[x[1]]),
                          "nSupportedLevelCellsOutsidePreviousCi": sum(1 for p in shared if H[p]["status"] == "supported" == N[p]["status"] and H[p].get("ci95") and N[p].get("eff") is not None and not (H[p]["ci95"][0] <= N[p]["eff"] <= H[p]["ci95"][1])),
                          "note": "cells with a status change change the displayed wording (supported level / thin exploratory / below support): the pre-registered stop rule (spec section 5, change 2) reads 'changes its wording-ladder rung'; reported for the owner"}
json.dump(out, open("analyses/M845_director_checks.json", "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
print(json.dumps(out, default=float)[:2500])
