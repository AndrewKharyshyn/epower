#!/usr/bin/env python3
"""M899: build the blind-audit sandbox for the cohort-split fuel-rate audit (spec analyses/M899_spec.md section 7) and write the brief.
The definitions in the brief are A1-A3 of the frozen spec, copied verbatim by this script (spec and brief cannot drift); no result value and no tool code goes in.
The sandbox holds the staged raw_only files (a junction), raw_sha256.csv, cadence_regime.csv, cohort_files.csv and the per-run f_gen-NaN lists (inputs written from the masters and the tool run), and the brief.
Usage (repo root): python tools/m899_brief.py SANDBOX_DIR   (after tools/gtr_recon_cohort_decimation.py --run has written audit/tmp/m899_fgen_nan.json and m899_raw_sha256.csv)"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

NOT_OPEN = ("compute_summary_arrays.py", "recon_engine.py", "fuel_recon.py", "wire_gtr_seasonal.py", "tools/ (any file)", "analyses/ (any file, in particular any M879 / M899 file)", "summary_arrays.json", "summary_config.json",
            "drive_master.csv", "fuel_recon_master.csv", "CHANGELOG.md", "docs/", "any *.py of the project")
RUNS = ("native", "fast_2_0", "fast_2_1", "fast_3_0", "fast_3_1", "fast_3_2", "slow_2_0", "slow_2_1")


def spec_block(start, end):
    t = open("analyses/M899_spec.md", encoding="utf-8").read()
    a = t.index(start)
    b = t.index(end)
    return t[a:b].strip()


DEFS = spec_block("A1 Per drive", "Tier A (the gate)")

BRIEF = """# Blind audit brief (M899): the fuel rate per 100 km of the warm / shoulder / cold cohorts, native and thinned

You write your OWN code from the definitions below. Work only with the files in this folder: `raw_only/` (a junction: the staged raw drive CSVs of the 568 drives; a drive's file is `raw_only/<file>`), `raw_sha256.csv` (file, sha256: verify every raw file you read against it; STOP and report on a mismatch), `cadence_regime.csv` (columns file, regime), `cohort_files.csv` (columns file, cohort, distance_km_full, excluded), `fgen_nan_<run>.json` (per run, a list of files; see A3) and this brief. Do NOT open anything else in the repository or on the machine. In particular do not open: %s. The claims are checked by someone else; you receive no registered value and must not look for one. Use `encoding="utf-8"` in every Python open. Record `numpy`, `pandas` and Python versions (pandas and numpy must be the versions your environment has; they are compared with the reference).

## Runs
`native`; `fast_2_0`, `fast_2_1`, `fast_3_0`, `fast_3_1`, `fast_3_2` (stratum fast, thinning f, phase p); `slow_2_0`, `slow_2_1` (stratum slow). Cohorts: `warm`, `shoulder`, `cold` (column `cohort` of `cohort_files.csv`). The drive universe is the 568 files of `cohort_files.csv`.

## Deliver
1. `work/claims.json`: {run: {cohort: {fuelL (the payload value, 2 decimals), fuelL_unr (unrounded), nDrives, km}}} for the 8 runs and 3 cohorts.
2. `work/rates_<run>.csv` for each run: columns file, r (the per-drive rate of A1, full `repr` precision; empty for a skipped drive).
3. `work/notes.json`: files skipped (with the reason), any STOP condition met, any place where the definitions allowed two readings and which reading you used, the versions.
4. `work/manifest.json`: sha256 of every file you wrote, the UTC time of writing. Reply with a JSON brief under 2 KB.
A claim you cannot build: "not audited" with the reason; never guess.

## Definitions (literal)
%s
""" % (", ".join(NOT_OPEN), DEFS)


def main(out_dir):
    import pandas as pd
    import eligibility as EL
    os.makedirs(os.path.join(out_dir, "work"), exist_ok=True)
    fuel = list(pd.read_csv("fuel_recon_master.csv")["file"])
    dm = pd.read_csv("drive_master.csv", low_memory=False).set_index("file")
    sdm = pd.read_csv("seasonal_drive_master.csv")[["file", "thermal_regime"]].set_index("file")["thermal_regime"].to_dict()
    ex = set(EL.excluded_files(EL.load_flags("drive_master.csv"), pd.Series(fuel)))
    with open(os.path.join(out_dir, "cohort_files.csv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("file,cohort,distance_km_full,excluded\n")
        for fn in fuel:
            f.write("%s,%s,%s,%s\n" % (fn, sdm[fn], repr(float(dm.loc[fn, "distance_km"])), "true" if fn in ex else "false"))
    shutil.copy("cadence_regime.csv", os.path.join(out_dir, "cadence_regime.csv"))
    shutil.copy(os.path.join("audit", "tmp", "m899_raw_sha256.csv"), os.path.join(out_dir, "raw_sha256.csv"))
    nan = json.load(open(os.path.join("audit", "tmp", "m899_fgen_nan.json"), encoding="utf-8"))
    for run in RUNS:
        with open(os.path.join(out_dir, "fgen_nan_%s.json" % run), "w", encoding="utf-8") as f:
            json.dump(nan[run], f)
    src = os.environ.get("XT_RAW_ONLY") or next(p for p in (os.path.join(ROOT, "raw_only"), os.path.join(ROOT, "..", "xtrail-repo", "raw_only")) if os.path.isdir(p))
    junction = os.path.join(out_dir, "raw_only")
    if not os.path.exists(junction):
        subprocess.run(["cmd", "/c", "mklink", "/J", junction, os.path.abspath(src)], check=True)
    with open(os.path.join(out_dir, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(BRIEF)
    print("sandbox", out_dir, "brief sha256", hashlib.sha256(BRIEF.encode("utf-8")).hexdigest(), "spec sha256", hashlib.sha256(open("analyses/M899_spec.md", "rb").read()).hexdigest(), "excluded", len(ex), "of", len(fuel))


if __name__ == "__main__":
    main(sys.argv[1])
