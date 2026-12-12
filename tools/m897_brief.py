#!/usr/bin/env python3
"""M897: build the blind-audit sandbox for the soak-decay interval audit (spec analyses/M897_spec.md Rev 2) and write the stage-1 brief.
The definitions in the brief are section 4 of the frozen spec, copied verbatim by this script (spec and brief cannot drift); no result value and no tool code goes in.
Usage (repo root): python tools/m897_brief.py SANDBOX_DIR [--stage 1|2]"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

NOT_OPEN = ("compute_summary_arrays.py", "tools/ (any file, in particular soak_tau.py and every *_decimation.py)", "analyses/ (any file, in particular M881_traj_variants.csv and every M882 / M883 result or audit file)",
            "summary_arrays.json", "summary_config.json", "CHANGELOG.md", "docs/", "any *.py of the project")


def spec_section(n):
    t = open("analyses/M897_spec.md", encoding="utf-8").read()
    m = re.search(r"^## %d\. .*?(?=^## \d+\. |\Z)" % n, t, flags=re.S | re.M)
    return m.group(0).strip()


STAGE1 = """# Blind audit brief (M897 wave 3, stage 1): endpoints and pair tables of the soak-decay fits

You write your OWN code from the definitions below. Work only with the files in this folder: `drive_master.csv` (columns file, date, time_start, time_end, ...; the drives and their order inputs), `cadence_regime.csv` (columns file, regime), `ambientByDrive.json` (key = file name of the next drive of a pair), the raw drive CSVs in `raw/` (a junction in this folder; a drive's raw file is found by the DIGITS of its name) and this brief. Do NOT open anything else in the repository. In particular do not open: %s. The claims are checked by someone else; you receive no registered value and must not look for one. Use `encoding="utf-8"` in every Python open. Record `numpy`, `pandas` and Python versions.

## Stage 1 (this dispatch) - deliver and STOP
Runs: `native`; `A_fast_3_2` = (stratum fast, f 3, p 2); `B_fast_2_1` = (fast, 2, 1); `C_slow_2_1` = (slow, 2, 1); `D_fast_2_0` = (fast, 2, 0).
1. `work/stage1_endpoints.csv`: one row per (run, drive of the master): columns run, file, pm_start, pm_end, coolant_start, coolant_end, oil_start, oil_end (empty = the endpoint does not exist; integers otherwise). Every drive of the master gets a row for every run (a drive with no endpoints has empty fields).
2. `work/stage1_pairs_<run>_<fit>.csv` for each run and each fit in {pack, coolant, oil}: the fit set in table order: columns row (0-based), prevFile, nextFile, gap_h, y, arrivalDay, departureDay, isoWeek (full float precision, `repr`). Plus `work/stage1_counts.json`: per run and fit the number of fit pairs, and per run the number of all pairs of D6 (`nPairs`) and of pairs with a readable ambient and a positive initial excess for the pack (`nPairsAmbient`), and the number of arrival-day clusters.
3. `work/stage1_notes.json`: per file the rows with a missing time, files taking path 2 of D1, files with duplicate time stamps, files with a time step backward of any size, drives with no endpoints, the count of ties in ts (D6), and any place where the definitions allowed two readings and which reading you used.
4. `work/stage1_manifest.json`: sha256 of every stage-1 file, the UTC time of writing, the versions. Do not edit stage-1 files afterwards. Do NOT start any bootstrap: that is the next dispatch.
Mark anything you could not build as "not built" with the reason; never guess.

## What the later stage will ask (for orientation only; nothing to compute now)
Per fit and run: the point Sen slope, tau, k, half-life, r2, fitIntercept, the primary interval, the four interval methods, leave-one-day-out and the gap split (definitions D8-D11).

## Definitions (literal)
%s
""" % (", ".join(NOT_OPEN), "\n\n".join(spec_section(4).split("\n", 1)[1].strip().split("\n\n")))


STAGE2 = """# Blind audit brief (M897 wave 3, stage 2): the statistics of the soak-decay fits

Same sandbox, same rules as BRIEF.md (own code from the definitions, only the files of this folder, no registered value, `encoding="utf-8"` everywhere). Your stage-1 files are final; do not edit them. The definitions of BRIEF.md apply (D1-D11). Record numpy, pandas and Python versions and the start and end time of every job. Run the jobs as background processes (several in parallel) and write each result to its own file; one Sen-slope draw takes of the order of 10 ms, one fit and run needs about 28000 draws.

## Claims, per run in {native, A_fast_3_2, B_fast_2_1, C_slow_2_1, D_fast_2_0} and per fit in {pack, coolant, oil}
Write `work/run_<run>.json` = {fit: claims}. Every claim: the rounded value as the definitions state AND the unrounded value (suffix `_unr`).
- `n` (fit pairs), `nClusters` (distinct arrival days), `essClusters` (Kish, 1 decimal), `nDays`, `senSlope` (unrounded), `tau`, `decayRateK`, `halfLife`, `r2`, `fitIntercept`, `status` ("fitted" / "not fitted");
- `primary` = the arrival-day method row; `methods` = {iid, arrivalDay, departureDay, isoWeek}, each: `tauCI`, `decayRateKCI`, `halfLifeCI` (rounded), `slopeCI` (the unrounded 2.5 and 97.5 percentiles of the draw slopes), `nonDecayingDrawShare`, `upperUnbounded`, `lowerUnbounded`, `nUndefinedDraws`, `nDraws`, `nClusters` (null for iid), `essClusters` (null for iid);
- `leaveOneDay` = {decayRateKRange, tauRange, nLeaveOutNonDecaying, nClusters};
- `gapSplit` = {thresholdH, strata: [{label ("gap < 1 h" / "gap >= 1 h"), nPairs, nDays, fitted, decayRateK, decayRateKCI, tau, tauCI, nonDecayingDrawShare, slopeCI}]}; an unfitted stratum has fitted false and nulls.
A claim you cannot build: "not audited" with the reason; never guess.

## Diagnostic seed check (separate file `work/tierB.json`)
Native run only, the arrival-day (primary) method of the three fits only, for seeds 1, 2, 3 (instead of 42), once with 4000 draws and once with 20000 draws: per fit, seed and draw count the unrounded `slopeCI`, `tauCI`, `decayRateKCI`. Nothing else changes (same fit sets, same definitions).

## Order and record
Write `work/stage2_manifest.json` with: the job list, each job's UTC start and end, the versions, and the sha256 of every result file. State in it that stage-1 files were not modified (their sha256 must equal the stage-1 manifest). Reply with a JSON brief under 2 KB: files written, anything not audited and why, any place where a definition allowed two readings and the reading used.
"""


def main(out_dir, stage="1"):
    if stage == "2":
        with open(os.path.join(out_dir, "BRIEF_stage2.md"), "w", encoding="utf-8") as f:
            f.write(STAGE2)
        print("stage 2 brief", hashlib.sha256(STAGE2.encode("utf-8")).hexdigest())
        return
    os.makedirs(os.path.join(out_dir, "work"), exist_ok=True)
    shutil.copy("drive_master.csv", os.path.join(out_dir, "drive_master.csv"))
    shutil.copy("cadence_regime.csv", os.path.join(out_dir, "cadence_regime.csv"))
    cfg = json.load(open("summary_config.json", encoding="utf-8"))
    with open(os.path.join(out_dir, "ambientByDrive.json"), "w", encoding="utf-8") as f:
        json.dump(cfg["ambientByDrive"], f)
    junction = os.path.join(out_dir, "raw")
    if not os.path.exists(junction):
        subprocess.run(["cmd", "/c", "mklink", "/J", junction, os.path.abspath("raw")], check=True)
    with open(os.path.join(out_dir, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(STAGE1)
    print("sandbox", out_dir, "brief sha256", hashlib.sha256(STAGE1.encode("utf-8")).hexdigest(), "spec sha256", hashlib.sha256(open("analyses/M897_spec.md", "rb").read()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[sys.argv.index("--stage") + 1] if "--stage" in sys.argv else "1")
