"""M883 condition C2: the cached frame holds the logged rpm samples for EVERY drive (non-missing count equal to the raw file's), raw files located through the raw-directory mapping of tools/heatsoak_delta_decimation.py (PP.resolve_raw finds only 429 of 796). Writes analyses/M883_frame_check_all.json. Every open() passes encoding='utf-8'."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import drive_raw_cache as drc
import heatsoak_delta_decimation as HDD
fl = drc.make_frame_loader(); dm = pd.read_csv("drive_master.csv", low_memory=False)
paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
col = "Оберти двигуна (rpm)"
res = {"nDrives": int(len(dm)), "pathsResolved": len(inv), "checked": 0, "frameNone": 0, "colMissing": 0, "mismatch": []}
for fn in dm["file"]:
    pth = inv.get(fn); fr = fl(fn)
    if pth is None:
        continue
    if fr is None:
        res["frameNone"] += 1; continue
    raw = pd.read_csv(pth, usecols=lambda c: c == col, low_memory=False)
    if col not in fr.columns or col not in raw.columns:
        res["colMissing"] += 1; continue
    res["checked"] += 1
    if int(pd.to_numeric(fr[col], errors="coerce").notna().sum()) != int(pd.to_numeric(raw[col], errors="coerce").notna().sum()):
        res["mismatch"].append(fn)
res["mismatch"] = res["mismatch"][:20]
print(json.dumps(res))
json.dump(res, open("analyses/M883_frame_check_all.json", "w", encoding="utf-8"), indent=1)
