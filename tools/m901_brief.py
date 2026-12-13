#!/usr/bin/env python3
"""M901: build the blind-audit sandbox for the interval-layer audit (spec analyses/M901_spec.md section 7) and write the brief.
The definitions in the brief are A0-A2 of the frozen spec, copied verbatim by this script (spec and brief cannot drift); no result value and no tool code goes in.
The sandbox holds the pinned tables diag_<run>.csv and base_<run>.csv of the 8 runs (written by tools/gtr_closure_decimation.py --run into audit/tmp/m901_tables) and the brief; nothing else.
Usage (repo root): python tools/m901_brief.py SANDBOX_DIR"""
import hashlib
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

NOT_OPEN = ("compute_summary_arrays.py", "recon_engine.py", "tools/ (any file)", "analyses/ (any file, in particular any M879 / M899 / M900 / M901 file)", "summary_arrays.json", "summary_config.json", "drive_master.csv", "fuel_recon_master.csv",
            "raw/ and raw_only/", "CHANGELOG.md", "docs/", "any *.py of the project")
RUNS = ("native", "fast_2_0", "fast_2_1", "fast_3_0", "fast_3_1", "fast_3_2", "slow_2_0", "slow_2_1")


def spec_block(start, end):
    t = open("analyses/M901_spec.md", encoding="utf-8").read()
    a = t.index(start)
    b = t.index(end, a)
    return t[a:b].strip()


DEFS = spec_block("A0 Totals.", "Sandbox: `diag_<run>.csv`")

BRIEF = """# Blind audit brief (M901): the interval layer of the closure block, native and thinned runs

You write your OWN code from the definitions below. Work only with the files in this folder: `diag_<run>.csv` and `base_<run>.csv` for the 8 runs (pinned input tables; read them with `pandas.read_csv(path, float_precision="round_trip", dtype={"file": str, "date": str})`) and this brief. Do NOT open anything else in the repository or on the machine. In particular do not open: %s. The claims are checked by someone else; you receive no registered value and must not look for one. Use `encoding="utf-8"` in every Python open. Record `numpy`, `pandas` and Python versions, the numpy build information (`numpy.show_config()` summary), the BLAS thread environment variables (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, as set or unset) and the CPU model.

## Runs
`native`; `fast_2_0`, `fast_2_1`, `fast_3_0`, `fast_3_1`, `fast_3_2`, `slow_2_0`, `slow_2_1`. Per run: `diag_<run>.csv` (columns file, date, km, E_gen, g2t, eng_only, dual, regen, b2t, trac) and `base_<run>.csv` (columns file, date, km, E_gen, G, trac, L, dual, regen).

## Deliver
1. `work/claims.json`: {run: {key: payload value}} for the 8 runs and these keys: `per100km.generator`, `per100km.genToTraction`, `per100km.genToBattEngineOn`, `per100km.genToBattDual`, `per100km.genToBattUpper`, `per100km.regenToBatt`, `per100km.battToTractionResidual` (A0); `nodeExcess.est`, `nodeExcess.lo`, `nodeExcess.hi`, `excessWithoutDual.est`, `excessWithoutDual.lo`, `excessWithoutDual.hi` (A1; est = the estimate, lo / hi = the interval endpoints); `fGen.est`, `fGen.lo`, `fGen.hi`, `alphaStar.est`, `alphaStar.lo`, `alphaStar.hi`, `interval.lo`, `interval.hi` (A2); and the booleans `nodeExcess.closedUnderRule`, `fGen.ciContains0p5`. Values are the rounded payload values of the definitions (JSON numbers).
2. `work/claims_unr.json`: the same numeric keys (not the booleans) with the UNROUNDED values, as JSON numbers at full `repr` precision (not strings).
3. `work/notes.json`: any STOP condition met, any place where the definitions allowed two readings and which reading you used, the versions and the build / thread / CPU record.
4. `work/manifest.json`: sha256 of every file you wrote, the UTC time of writing. Reply with a JSON brief under 2 KB.
A claim you cannot build: "not audited" with the reason; never guess.

## Definitions (literal)
%s
""" % (", ".join(NOT_OPEN), DEFS)


def main(out_dir):
    os.makedirs(os.path.join(out_dir, "work"), exist_ok=True)
    tdir = os.path.join("audit", "tmp", "m901_tables")
    for run in RUNS:
        for kind in ("diag", "base"):
            shutil.copy(os.path.join(tdir, "%s_%s.csv" % (kind, run)), os.path.join(out_dir, "%s_%s.csv" % (kind, run)))
    with open(os.path.join(out_dir, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(BRIEF)
    print("sandbox", out_dir, "brief sha256", hashlib.sha256(BRIEF.encode("utf-8")).hexdigest(), "spec sha256", hashlib.sha256(open("analyses/M901_spec.md", "rb").read()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
