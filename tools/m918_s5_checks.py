"""M918 S5 checks (spec Rev 2): stored bracket populations vs masters, ingest stages invoking the affected tools, isolation of the payload files.
Writes analyses/M918_s5_checks.json. Every open() passes encoding='utf-8'."""
import os, sys, json, glob, hashlib, subprocess
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
out = {"brackets": {}}
for f in sorted(glob.glob("analyses/M8*_bracket*.json")):
    try:
        d = json.load(open(f, encoding="utf-8"))
    except Exception:
        continue
    if isinstance(d, dict) and "population" in d and "masterMd5" in d:
        pop = d["population"]
        out["brackets"][f] = {"masterMd5": d["masterMd5"], "population": pop, "populationSum": sum(v for v in pop.values() if isinstance(v, (int, float)))}
st = open("tools/ingest_stages.json", encoding="utf-8").read()
out["ingestStagesInvokingAffectedTools"] = {n: st.count(n) for n in ("fuel_states_decimation", "fuel_warmup_decimation", "interdrive_carryover_decimation", "m918_resolver_audit")}
out["isolationDiff"] = {p: subprocess.run(["git", "diff", "--stat", "origin/main", "--", p], capture_output=True, text=True, encoding="utf-8").stdout.strip() == "" for p in ("summary_arrays.json", "cohort_arrays.json", "summary_config.json", "drive_master.csv", "raw_manifest.json", "analyses/M886_premechanism.json", "analyses/M888_premechanism.json")}
json.dump(out, open("analyses/M918_s5_checks.json", "w", encoding="utf-8", newline="\n"), indent=1)
print(json.dumps(out, indent=1)[:2500])
