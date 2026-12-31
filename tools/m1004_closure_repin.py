#!/usr/bin/env python3
"""M1004 (analyses/M1004_director_ruling.json Q2): re-pin the closure's previous per-drive file as the former pin MINUS the two drives that carry no fuel samples while
the engine ran. No value is changed or computed: the next closure run still has to reproduce every remaining row (1e-5 rule). The former pin file is kept."""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import pandas as pd
import m372_closure_common as CM

REMOVED = ["20260515_075207.csv", "20260603_122008.csv"]
prev, rec = CM.previous_perdrive()
missing = [f for f in REMOVED if f not in set(prev["file"])]
assert not missing and len(prev) == 716, (len(prev), missing)
sub = prev[~prev["file"].isin(REMOVED)]
dest = "analyses/closure_baselines/perdrive_714drives_m1004.csv"
sub.to_csv(dest, index=False, lineterminator="\n")
new = {"previousPerDrive": {"path": dest, "sha256": CM.sha256(os.path.join(ROOT, dest)), "nDrives": int(len(sub)), "master": rec["previousPerDrive"].get("master") if "previousPerDrive" in rec else rec.get("master")},
       "repinnedFrom": rec, "repinReason": "M1004 A8: generation not reconstructable (%s)" % ", ".join(REMOVED),
       "note": "the former pin minus the two named drives; identity stays exact (1e-5) for later runs"}
for k in ("specSha256Frozen", "originalPin"):
    if k in CM.load_record():
        new[k] = CM.load_record()[k]
with open(CM.RECORD, "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(new, indent=1) + "\n")
print(json.dumps(new["previousPerDrive"]))
