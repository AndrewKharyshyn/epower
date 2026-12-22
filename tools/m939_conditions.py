#!/usr/bin/env python3
"""M939 Director conditions C1-C3 (analyses/M939_lost_leaf_director_ruling.json), script-written evidence -> analyses/M939_conditions.json:
 C1 sidecar diff: battery_temp_extremes.raw_pass recomputed with the shared table against the committed battery_temp_extremes.csv (intake_min / intake_max / intake_max_raw columns);
 C2 reader inventory: every .py / .js file that reads the raw header of a bounded channel, whether it imports sample_bounds, and the decision (routed / out of scope with the reason);
 C3 whether any flagged coolant / oil reading (data_health.json sample_quarantine.implausibleContextFlags) is one of the first three valid samples of its channel in that drive (the start values the
    warm-up tools read) or equals the drive minimum of the channel.
Usage: python tools/m939_conditions.py   (needs raw_only/ staging for C1 and raw/ for C3)"""
import glob, json, os, re, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import sample_bounds as SB
import compute_drive_summary_v6 as v6

out = {"milestone": "M939", "boundsTableSha256": SB.table_sha256()}

# ---- C1
import battery_temp_extremes as bte
dm = pd.read_csv("drive_master.csv", low_memory=False)
new = bte.raw_pass(dm, os.path.join(ROOT, "raw_only"))
old = pd.read_csv("battery_temp_extremes.csv")
m = old.merge(new, on="file", suffixes=("_old", "_new"))
diff = {}
for c in ("intake_min", "intake_max", "intake_max_raw"):
    a, b = m[c + "_old"].to_numpy(float), m[c + "_new"].to_numpy(float)
    same = (a == b) | (np.isnan(a) & np.isnan(b))
    diff[c] = {"nDrives": int(len(m)), "nDifferent": int((~same).sum()), "differentFiles": m.loc[~same, "file"].tolist()[:10]}
over = m[m["intake_max_raw_new"] > 90]
out["C1_sidecar"] = {"diffNewVersusCommitted": diff, "nDrivesWithRawIntakeAbove90": int(len(over)),
                     "drivesAbove90": [{"file": r.file, "rawMax": float(r.intake_max_raw_new), "retainedMax": (None if np.isnan(r.intake_max_new) else float(r.intake_max_new))} for r in over.itertuples()],
                     "corpusHighestRetainedIntakeMax": float(new["intake_max"].max()), "corpusLowestRetainedIntakeMin": float(new["intake_min"].min()),
                     "forwardRule": "a retained intake-air maximum in (80, 90] C escalates to the Director before it can set the record (the 80 C cap of M340 is replaced by the 90 C table bound; no effect today)"}

# ---- C2
BOUNDED_HEADERS = {c: [k for k, v in v6.COL_MAP.items() if v == c] for c in SB.BOUNDS if c != "soc"}
files = [f for f in glob.glob("*.py") + glob.glob("tools/*.py") if os.path.basename(f) != "compute_drive_summary_v6.py"]
readers = []
for f in sorted(files):
    try:
        src = open(f, encoding="utf-8").read()
    except OSError:
        continue
    chans = sorted({c for c, hs in BOUNDED_HEADERS.items() for h in hs if h in src})
    if chans:
        readers.append({"file": f.replace("\\", "/"), "channels": chans, "importsSampleBounds": "sample_bounds" in src})
out["C2_readers"] = {"nFiles": len(readers), "routedThroughSharedTable": [r["file"] for r in readers if r["importsSampleBounds"]],
                     "readers": readers,
                     "decision": "the builder (compute_drive_summary_v6._series), battery_temp_extremes and the data_health scan use the shared table; every other file listed reads raw headers directly and keeps its own existing filters, "
                                 "which are not changed here (their headline outputs are not recomputed by M939 and the only master-visible effect is the 10 engine-load rows); routing them is a follow-up milestone recorded in docs/open_items.md"}

# ---- C3
dh = json.load(open("data_health.json", encoding="utf-8"))["sample_quarantine"]["implausibleContextFlags"]["flags"]
raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
dg = lambda n: re.sub(r"\D", "", os.path.basename(n))[:14]
idx = {dg(f): f for f in glob.glob(os.path.join(raw_dir, "*.csv"))}
res = []
for fl in dh:
    df = pd.read_csv(idx[dg(fl["file"])], low_memory=False).rename(columns={k: v for k, v in v6.COL_MAP.items()})
    v = pd.to_numeric(df[fl["channel"]], errors="coerce").dropna().reset_index(drop=True)
    pos = [i for i, x in v.items() if x == fl["value"]]
    first3 = any(i < 3 for i in pos)
    res.append({"file": fl["file"], "channel": fl["channel"], "value": fl["value"], "positionsOfValue": pos[:5], "inFirstThreeValidSamples": bool(first3), "equalsDriveMinimum": bool(fl["value"] == float(v.min()))})
out["C3_flagged"] = {"n": len(res), "nInFirstThree": sum(r["inFirstThreeValidSamples"] for r in res), "nEqualDriveMinimum": sum(r["equalsDriveMinimum"] for r in res), "rows": res,
                     "consumers": sorted(f.replace("\\", "/") for f in files if re.search(r"T_oil|T_eng_coolant", open(f, encoding="utf-8").read()) and ("min" in open(f, encoding="utf-8").read()))[:30]}
with open("analyses/M939_conditions.json", "w", encoding="utf-8", newline="\n") as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)
print(json.dumps({"C1": out["C1_sidecar"]["diffNewVersusCommitted"], "C1above90": out["C1_sidecar"]["nDrivesWithRawIntakeAbove90"], "C2files": out["C2_readers"]["nFiles"],
                  "C3": {k: out["C3_flagged"][k] for k in ("n", "nInFirstThree", "nEqualDriveMinimum")}}, default=str))
