#!/usr/bin/env python3
"""M898: build the blind-audit sandbox for the fit-quality / parking-ambient audit (spec analyses/M898_spec.md) and write the stage briefs.
The definitions in the brief are section 4 of the frozen spec, copied verbatim by this script (spec and brief cannot drift); no result value and no tool code goes in.
The sandbox holds only the three pinned pair tables and the briefs (no master, no raw, no repository file).
Usage (repo root): python tools/m898_brief.py SANDBOX_DIR [--stage 1|2]"""
import hashlib
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

NOT_OPEN = ("compute_summary_arrays.py", "tools/ (any file, in particular soak_fitq.py and soak_tau.py)", "analyses/ (any file, in particular any M430 / M882 / M883 / M897 / M898 file)",
            "summary_arrays.json", "summary_config.json", "drive_master.csv", "CHANGELOG.md", "docs/", "any *.py of the project")


def spec_section(n):
    t = open("analyses/M898_spec.md", encoding="utf-8").read()
    m = re.search(r"^## %d\. .*?(?=^## \d+\. |\Z)" % n, t, flags=re.S | re.M)
    return m.group(0).strip()


DEFS = spec_section(4).split("\n", 1)[1].strip()

STAGE1 = """# Blind audit brief (M898, stage 1): fit sets, folds and held-out predictions of the soak-decay fits

You write your OWN code from the definitions below. Work only with the files in this folder: `pairs_pack.csv`, `pairs_coolant.csv`, `pairs_oil.csv` (the pinned inputs of section 4a) and this brief. There is no other input. Do NOT leave this folder and do NOT open anything else in the repository or on the machine. In particular do not open: %s. The claims are checked by someone else; you receive no registered value and must not look for one. Use `encoding="utf-8"` in every Python open. Record `numpy`, `pandas` and Python versions.

## Stage 1 (this dispatch) - deliver and STOP
For each fit in {pack, coolant, oil}:
1. `work/stage1_fit_<fit>.json`: {nPre, n, nRemoved, nDays, senSlope (unrounded Sen slope of the whole fit set), k10: {foldOfDay: {day: fold}, nSkippedFolds}, lodo: {nSkippedFolds}}.
2. `work/stage1_pred_<fit>_k10.csv` and `work/stage1_pred_<fit>_lodo.csv`: one row per row of the fit set in table order: columns row (0-based position in the fit set), day, fold, M, B0, B1med, B1mean, B2med, B2mean, B3 (full precision, `repr`; the prediction fields EMPTY for a row of a skipped fold).
3. `work/stage1_notes.json`: any place where the definitions allowed two readings and which reading you used.
4. `work/stage1_manifest.json`: sha256 of every stage-1 file, the UTC time of writing, the versions. Do not edit stage-1 files afterwards. Do NOT start any bootstrap: that is the next dispatch.
Mark anything you could not build as "not built" with the reason; never guess.

## What the later stage will ask (for orientation only; nothing to compute now)
Per fit: the cell metrics, the cell bootstraps, the statements, the block bootstrap, the leave-one-day-out cells, the bins, the post-hoc shares and (coolant, oil) the ambient-offset refits (definitions P5-P12).

## Definitions (literal)
%s
""" % (", ".join(NOT_OPEN), DEFS)


STAGE2 = """# Blind audit brief (M898, stage 2): the statistics of the held-out fit-quality blocks

Same sandbox, same rules as BRIEF.md (own code from the definitions, only the files of this folder, no registered value, `encoding="utf-8"` everywhere). Your stage-1 files are final; do not edit them. The definitions of BRIEF.md apply (4a, P1-P12). Record numpy, pandas and Python versions and the start and end time of every job. Run the jobs as background processes (several in parallel) and write each result to its own file.

## Claims, per fit in {pack, coolant, oil}
Write `work/claims_<fit>.json` with this nested key schema (key names only; fill every key from the definitions; `null` where the definitions say null; every number as a JSON number; write a parallel tree `work/claims_<fit>_unr.json` with the UNROUNDED values of every rounded number):
- `inSample.rSquared`; `selection.nBeforeResidualFilter`, `selection.nRemovedByResidualFilter`; `cv.nPairs`, `cv.nScoredHeldOut`, `cv.nSkippedFolds`;
- `cells.<pooled|gapLt1h|gapGe1h>.` {`nPairs`, `nDays`, `eligibleForStatements`, `point` (the 14 metric keys of P5), `ci95` (the same 14 keys, each [lo, hi] or null; absent when P6 says so), `nZeroDenominatorDraws`, `statements` (S1, S2, S3: {`statement`, `reason`?, `metricDisagreement`?}), `b2EqualsB0AllFolds`, `blockBootstrap` ({`blockDays`, `statements` {S1, S2, S3: text}, `differsFromDayBootstrap`}; eligible cells only)};
- in the UNROUNDED tree only: `cells.<cell>.blockBootstrap.unroundedEnds` = {S1, S2, S3: [lo, hi]} (the unrounded percentile ends of P8);
- `bins` (a list of six: `bin`, `nPairs`, and when nPairs > 0 `nDays`, `medianObservedRetained`, `medianPredictedRetained`, `medianResidualLog`);
- `leaveOneDayOut.nSkippedFolds` and `leaveOneDayOut.cells.<pooled|gapLt1h|gapGe1h>.` {`nPairs`, `statements` (S1, S2, S3: text or null), `differsFromK10`};
- `postHoc.logSqErrShareGapGe12h`, `postHoc.shareOfScoredPairsGapGe12h`;
- coolant and oil only: `parkingAmbientSensitivity` (list of two: `ambientOffsetC`, `tau`, `nfit`).
A claim you cannot build: "not audited" with the reason; never guess.

## Diagnostic seed check (separate files `work/tierB_<fit>_s<seed>_B<B>.json`)
For base seeds 1, 2, 3 (instead of 42, with the derived seeds seed + 1 and seed + 7) and for B = 4000 and B = 20000 (B applies to every cell bootstrap, the leave-one-day-out cell bootstraps and the block bootstrap): the same claim tree as above WITHOUT `parkingAmbientSensitivity` and without the pure counts that cannot change (`inSample`, `selection`, `cv`, `bins`, `postHoc`). Nothing else changes (same fit sets, same definitions).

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
    for fit in ("pack", "coolant", "oil"):
        shutil.copy(os.path.join("analyses", "M898_pinned", "pairs_%s.csv" % fit), os.path.join(out_dir, "pairs_%s.csv" % fit))
    with open(os.path.join(out_dir, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(STAGE1)
    print("sandbox", out_dir, "brief sha256", hashlib.sha256(STAGE1.encode("utf-8")).hexdigest(), "spec sha256", hashlib.sha256(open("analyses/M898_spec.md", "rb").read()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[sys.argv.index("--stage") + 1] if "--stage" in sys.argv else "1")
