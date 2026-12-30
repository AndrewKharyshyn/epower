"""878 vs 948 ladder candidates / support (no bootstrap) and fitted (complete-case) n. Usage: python m984_cands.py T878.pkl T948.pkl"""
import json
import os
import pickle
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import m119v2_model as m
import m320_ladder as L

out = {}
for tag, path in zip(("878", "948"), sys.argv[1:3]):
    P = pickle.load(open(path, "rb"))
    out[tag] = {"drives": len(P["files"])}
    for i, side in enumerate(("start", "stop")):
        tbl = P["tables"][i]
        cc = tbl.dropna(subset=m.CORE5).reset_index(drop=True)
        cands = L.select_levels(cc)
        out[tag][side] = {"eligibleS": int(len(tbl)), "eligibleEvents": int(tbl["y"].sum()), "fittedS": int(len(cc)), "fittedEvents": int(cc["y"].sum()),
                          "candidates": [[c["name"], c["value"], c["nEvents"], c["nDays"], bool(c["admissible"])] for c in cands]}
json.dump(out, open("analyses/M984_878_vs_948.json", "w", encoding="utf-8"), indent=1)
print(json.dumps(out))
