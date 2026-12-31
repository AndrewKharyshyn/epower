#!/usr/bin/env python3
"""M1004 A8 (spec analyses/M1004_spec.md): census of the fuel-log coverage rule over every drive that carries a fuel-rate column, by logger cadence and day,
with the pre-registered sensitivities (thresholds 0.5 / 0.99, a 1.5 s window, no rule). Writes analyses/M1004_fuel_census.json; reads only."""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
RAW = os.path.join(ROOT, "raw_only")
os.environ["XT_RAW_DIR"] = RAW
import pandas as pd
import fuel_support as FS
import fuel_recon as FR
import cadence_regime as CR

dm = pd.read_csv("drive_master.csv")
table = set(pd.read_csv("fuel_recon_master.csv")["file"])
rows = []
for m in dm.itertuples():
    p = os.path.join(RAW, m.file)
    cols = pd.read_csv(p, nrows=0, low_memory=False).columns
    if not any(FR.FUEL_FLOW_COL.lower() in c.lower() or c == FS.RE.FLOW_ALIAS for c in cols):
        continue
    on, _, c = FS.drive_coverage(p)
    c15 = FS.drive_coverage(p, window_s=1.5)[2] if on > 0 else None
    rows.append({"file": m.file, "date": str(m.date)[:10], "cadence": CR.classify(m.I_sample_period_s) or "unknown", "engineOnS": round(on, 1),
                 "coverage": None if c is None else round(c, 4), "coverage1p5s": None if c15 is None else round(c15, 4), "inFuelTable": m.file in table})


def below(th, key="coverage"):
    return [r["file"] for r in rows if r[key] is not None and r[key] < th]


primary = below(FS.MIN_COVERAGE)
out = {"spec": "analyses/M1004_spec.md", "rule": "coverage = engine-on time (tools/engine_on_rule.py, above %g rev/min) with a fuel sample within %s s; eligible at >= %s" % (FS.ENGINE_ON_RPM, FS.RE.DT_CAP, FS.MIN_COVERAGE),
       "nDrivesWithColumn": len(rows), "nDaysWithColumn": len({r["date"] for r in rows}), "nEngineRan": sum(r["coverage"] is not None for r in rows),
       "byCadence": {k: {"nDrives": sum(r["cadence"] == k for r in rows), "nBelow": sum(r["cadence"] == k and r["file"] in primary for r in rows)} for k in sorted({r["cadence"] for r in rows})},
       "excluded": [r for r in rows if r["file"] in primary], "nDaysExcluded": len({r["date"] for r in rows if r["file"] in primary}),
       "sensitivities": {"threshold0.5": below(0.5), "threshold0.99": below(0.99), "window1.5s": below(FS.MIN_COVERAGE, "coverage1p5s"), "noRule": []},
       "noRuleHeadline": "the published figures before M1004 (git cc987c98: headline 718 drives, f_gen 0.527; closure 716 drives, node excess 4.93 %, not closed)",
       "drives": rows}
with open("analyses/M1004_fuel_census.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
print(json.dumps({k: out[k] for k in ("nDrivesWithColumn", "nEngineRan", "byCadence", "nDaysExcluded")}))
print({k: (v == primary) for k, v in out["sensitivities"].items() if k != "noRule"}, len(primary))
