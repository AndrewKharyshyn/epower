#!/usr/bin/env python3
"""M900: build the blind-audit sandbox for the speedSplit bin-geometry audit (spec analyses/M900_spec.md section 7) and write the brief.
The definitions in the brief are A1-A3 of the frozen spec, copied verbatim by this script (spec and brief cannot drift); no result value and no tool code goes in.
The sandbox holds the staged raw_only files (a junction), raw_sha256.csv, cadence_regime.csv, speedsplit_files.csv (inputs written by tools/gtr_family_decimation.py --run from the masters) and the brief.
Usage (repo root): python tools/m900_brief.py SANDBOX_DIR"""
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

NOT_OPEN = ("compute_summary_arrays.py", "recon_engine.py", "speed_split.py", "fuel_recon.py", "tools/ (any file)", "analyses/ (any file, in particular any M879 / M899 / M900 file)", "summary_arrays.json", "summary_config.json",
            "drive_master.csv", "fuel_recon_master.csv", "CHANGELOG.md", "docs/", "any *.py of the project")
RUNS = ("native", "fast_2_0", "fast_2_1", "fast_3_0", "fast_3_1", "fast_3_2", "slow_2_0", "slow_2_1")


def spec_block(start, end):
    t = open("analyses/M900_spec.md", encoding="utf-8").read()
    a = t.index(start)
    b = t.index(end)
    return t[a:b].strip()


DEFS = spec_block("A1 Per drive", "Tier A (the gate)")

BRIEF = """# Blind audit brief (M900): speed-bin distances and drive counts, native and thinned

You write your OWN code from the definitions below. Work only with the files in this folder: `raw_only/` (a junction: the staged raw drive CSVs; a drive's file is `raw_only/<file>`), `raw_sha256.csv` (file, sha256: verify every raw file you read against it; STOP and report on a mismatch), `cadence_regime.csv` (columns file, regime), `speedsplit_files.csv` (the file list of A3, in order) and this brief. Do NOT open anything else in the repository or on the machine. In particular do not open: %s. The claims are checked by someone else; you receive no registered value and must not look for one. Use `encoding="utf-8"` in every Python open. Record `numpy`, `pandas` and Python versions.

## Runs
`native`; `fast_2_0`, `fast_2_1`, `fast_3_0`, `fast_3_1`, `fast_3_2` (stratum fast, thinning f, phase p); `slow_2_0`, `slow_2_1` (stratum slow). Bins: `0-20`, `20-60`, `60-90`, `90-120`, `120+` (the bin labels of A1). The file universe is `speedsplit_files.csv`.

## Deliver
1. `work/claims.json`: {run: {bin: {distKm (the payload value, 1 decimal), distKm_unr (the unrounded bin total of A3, `repr` precision), nDrives}}} for the 8 runs and 5 bins.
2. `work/bins_<run>.csv` for each run: columns file, bin, km (the per-file bin sum of A3, full `repr` precision), contributes (1 or 0), one row per file and bin for every file with a flow series of at least 10 rows; files skipped for a shorter flow series are listed in notes.
3. `work/notes.json`: files skipped (with the reason), any STOP condition met, any place where the definitions allowed two readings and which reading you used, the versions.
4. `work/manifest.json`: sha256 of every file you wrote, the UTC time of writing. Reply with a JSON brief under 2 KB.
A claim you cannot build: "not audited" with the reason; never guess.

## Definitions (literal)
%s
""" % (", ".join(NOT_OPEN), DEFS)


def main(out_dir):
    os.makedirs(os.path.join(out_dir, "work"), exist_ok=True)
    shutil.copy("cadence_regime.csv", os.path.join(out_dir, "cadence_regime.csv"))
    shutil.copy(os.path.join("audit", "tmp", "m900_raw_sha256.csv"), os.path.join(out_dir, "raw_sha256.csv"))
    shutil.copy(os.path.join("audit", "tmp", "m900_speedsplit_files.csv"), os.path.join(out_dir, "speedsplit_files.csv"))
    src = os.environ.get("XT_RAW_ONLY") or next(p for p in (os.path.join(ROOT, "raw_only"), os.path.join(ROOT, "..", "xtrail-repo", "raw_only")) if os.path.isdir(p))
    junction = os.path.join(out_dir, "raw_only")
    if not os.path.exists(junction):
        subprocess.run(["cmd", "/c", "mklink", "/J", junction, os.path.abspath(src)], check=True)
    with open(os.path.join(out_dir, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(BRIEF)
    print("sandbox", out_dir, "brief sha256", hashlib.sha256(BRIEF.encode("utf-8")).hexdigest(), "spec sha256", hashlib.sha256(open("analyses/M900_spec.md", "rb").read()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
