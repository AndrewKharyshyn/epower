#!/usr/bin/env python3
"""M917: before / after of socCeilingView (stored block vs the rebuilt analyses/M847_soc_ceiling.json). Writes analyses/M917_comparison.json.
Usage: PYTHONUTF8=1 python tools/m917_compare.py BEFORE_BLOCK.json"""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
B = json.load(open(sys.argv[1], encoding="utf-8"))
A = json.load(open("analyses/M847_soc_ceiling.json", encoding="utf-8"))
SKIP = {"specSha256", "masterMd5", "method", "decimationBracket", "_provenance"}


def flat(x, p=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from flat(v, p + "/" + k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from flat(v, p + "/" + str(i))
    else:
        yield p, x


out = {"milestone": "M917", "unchangedTopLevel": [], "changedTopLevel": [], "cellsByEra": [], "statusChanges": [], "contrastByEra": [], "support": {}, "coverage": {}}
for k in A:
    if k in SKIP or k not in B:
        continue
    (out["changedTopLevel"] if json.dumps(A[k], sort_keys=True) != json.dumps(B[k], sort_keys=True) else out["unchangedTopLevel"]).append(k)
for e in ("hp", "kW"):
    for c in ("warm", "shoulder", "cold"):
        for band, cb in B["cellsByEra"][e][c].items():
            ca = A["cellsByEra"][e][c][band]
            row = {"era": e, "class": c, "band": band, "before": {"status": cb["status"], "nDrives": cb["nDrives"], "nDays": cb["nDays"], "seconds": cb["seconds"], "ppAtMaxShare": cb.get("ppAtMaxShare")},
                   "after": {"status": ca["status"], "nDrives": ca["nDrives"], "nDays": ca["nDays"], "seconds": ca["seconds"], "ppAtMaxShare": ca.get("ppAtMaxShare")}}
            if row["before"] != row["after"]:
                out["cellsByEra"].append(row)
            if cb["status"] != ca["status"]:
                out["statusChanges"].append({"era": e, "class": c, "band": band, "before": cb["status"], "after": ca["status"]})
    out["contrastByEra"].append({"era": e, "before": B["contrastByEra"][e], "after": A["contrastByEra"][e]})
out["support"] = {"before": B["support"], "after": A["support"]}
out["coverage"] = {"before": {k: v for k, v in B["coverage"].items() if k != "skipped"}, "after": {k: v for k, v in A["coverage"].items() if k != "skipped"}}
n_changed = sum(1 for (p, v), (p2, v2) in zip(flat(B["cellsByEra"]), flat(A["cellsByEra"])) if v != v2) if sum(1 for _ in flat(B["cellsByEra"])) == sum(1 for _ in flat(A["cellsByEra"])) else None
out["nChangedLeavesCellsByEra"] = n_changed
json.dump(out, open("analyses/M917_comparison.json", "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
print("changed top-level:", out["changedTopLevel"], "\nunchanged:", out["unchangedTopLevel"])
print("cells changed:", len(out["cellsByEra"]), "status changes:", json.dumps(out["statusChanges"]))
for r in out["cellsByEra"]:
    print(r["era"], r["class"], r["band"], r["before"]["status"], r["before"]["nDrives"], r["before"]["ppAtMaxShare"] and r["before"]["ppAtMaxShare"]["est"], "->", r["after"]["status"], r["after"]["nDrives"], r["after"]["nDays"], r["after"]["ppAtMaxShare"] and r["after"]["ppAtMaxShare"]["est"])
for c in out["contrastByEra"]:
    print(c["era"], json.dumps(c["before"]), "\n  ->", json.dumps(c["after"]))
