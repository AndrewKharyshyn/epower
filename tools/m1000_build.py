#!/usr/bin/env python3
"""M1000: compute only the payload block `socControlSurface` from raw/ and the master (read-only) and write it to analyses/M1000_block.json for
tools/restamp_blocks.py --inject-json. The full arrays build calls the same function at every ingestion."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import compute_summary_arrays as C
import drive_raw_cache as drc

raw = os.path.join(ROOT, "raw_only")          # the staged sources under the master file names (tools/ingest_core.stage_raw)
dm = pd.read_csv("drive_master.csv", low_memory=False)
missing = [f for f in dm["file"].astype(str) if not os.path.exists(os.path.join(raw, f))]
if missing:
    raise SystemExit("STOP: %d master drives have no staged source, e.g. %s" % (len(missing), missing[0]))
drc.add_missing(list(dm["file"].astype(str)), raw, verbose=False)
blk = C._soc_control_surface(dm, frame_loader=drc.make_frame_loader(raw_dir=raw))
with open("analyses/M1000_block.json", "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(blk, ensure_ascii=False, default=float) + "\n")
print(json.dumps({"acceptance": blk["acceptance"], "support": blk["support"], "nDrives": blk["nDrives"], "nDays": blk["nDaysTotal"], "n": blk["nSamplesTotal"],
                  "sens": {k: {m: {x: y for x, y in v.items() if x != "cells"} for m, v in blk["sensitivities"][k].items()} if k != "S3" else blk["sensitivities"][k] for k in blk["sensitivities"]}}, indent=1))
