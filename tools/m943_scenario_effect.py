#!/usr/bin/env python3
"""m943_scenario_effect.py (M943, read only): the one real difference the reader-limit inventory found. tools/scenario_frame.py masks every temperature at -40..130 C, the shared table (sample_bounds.py)
at -40..90 C for the pack probes T1-T4 and the battery intake, so the ~107 C artefact samples that the master builder quarantines stay in the scenario frame. This tool re-extracts the affected drives
with the table bound for those channels (extract_drive source patched in memory, nothing written to the repo but the result) and lists which per-drive fields of the frame change and by how much.
Writes analyses/M943_scenario_effect.json. Raw files are read only."""
import glob, json, os, re, sys
import numpy as np
ROOT = os.getcwd()
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import scenario_frame as SF, inspect
src = inspect.getsource(SF.extract_drive)
assert src.count("mask(c, -40, 130)") == 1
ns = dict(SF.__dict__)
exec(src.replace("mask(c, -40, 130)", "mask(c, -40, 90 if c in ('T1','T2','T3','T4','Tbin') else 130)"), ns)
extract_table = ns["extract_drive"]
dh = json.load(open("data_health.json", encoding="utf-8"))["sample_quarantine"]
chs = dh["channels"]
files = sorted({x["file"] for c in ("T1", "T2", "T3", "T4", "T_intake") for x in chs.get(c, {}).get("samples", []) if x.get("reason") == "above_range"})
ev = [{"file": f, "channels": [c for c in ("T1", "T2", "T3", "T4", "T_intake") if any(x["file"] == f and x.get("reason") == "above_range" for x in chs.get(c, {}).get("samples", []))]} for f in files]
print("drives with a pack-probe or intake sample above the table bound:", len(ev))
dig = lambda n: re.sub(r"\D", "", os.path.basename(n))[:14]
idx = {dig(p): p for p in glob.glob(os.path.join(ROOT, "raw", "*.csv"))}
rows = []
for e in ev:
    path = idx.get(dig(e["file"]))
    d = SF.extract_drive(path)
    key = SF.key14(os.path.basename(path)) if hasattr(SF, "key14") else dig(path)
    a = SF.drive_row(key, d)
    d2 = extract_table(path)
    n90 = int(sum((d[c] > 90).sum() for c in ("T1","T2","T3","T4","Tbin") if c in d))
    b = SF.drive_row(key, d2)
    diff = {}
    for k in a:
        va, vb = a[k], b.get(k)
        if isinstance(va, (int, float, np.floating)) and isinstance(vb, (int, float, np.floating)) and np.isfinite(va) and np.isfinite(vb) and va != vb:
            diff[k] = (round(float(va), 4), round(float(vb), 4))
    rows.append({"file": e["file"], "n_over_90": n90, "channels": [c for c in e["channels"] if c in ("T1", "T2", "T3", "T4", "T_intake")], "changed": {k: v for k, v in diff.items() if k in ("T_max", "T_mean", "T1_max", "Tlo_min", "afh_40", "afh_50", "afh_60", "afah_50", "T_start", "T_end")}, "nChangedFields": len(diff)})
out = {"milestone": "M943", "reader": "tools/scenario_frame.py", "patch": "extract_drive with mask(c, -40, 90) for T1-T4 and Tbin (table bound) instead of 130", "nDrives": len(rows), "nDrivesWithChange": sum(1 for r in rows if r["changed"]), "drives": rows}
with open("analyses/M943_scenario_effect.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1)
