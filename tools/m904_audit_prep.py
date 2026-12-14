#!/usr/bin/env python3
"""M904: build the blind-audit sandbox for the DST-aware pair join (spec analyses/M904_spec.md Rev 2, section 4) and write the brief.
The sandbox holds: pairs.csv and drives.csv (pinned tool-derived tables from the UNCHANGED pairing loop tools/heatsoak_gap_sensitivity.build_pairs on the registered master), gaps.csv (the registered M837 cloud gap table, sha256 pinned) and BRIEF.md.
The definitions in the brief are literal and contain no result value and no tool code.
Usage (repo root): XT_RAW_DIR=$PWD/raw python tools/m904_audit_prep.py SANDBOX_DIR"""
import hashlib
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

NOT_OPEN = ("compute_summary_arrays.py", "recon_engine.py", "tools/ (any file)", "analyses/ (any file, in particular any M751 / M756 / M837 / M904 file)", "summary_arrays.json", "summary_config.json", "drive_master.csv", "fuel_recon_master.csv",
            "raw/ and raw_only/", "CHANGELOG.md", "docs/", "any *.py of the project")
GAPS = "analyses/M837_cloud_gaps_796.csv"
GAPS_SHA = "b18349bc573036eb0da626326cb17d5e6315b241207937151101390e0b874d72"

BRIEF = """# Blind audit brief (M904): the pair-to-cloud-gap join compared in UTC

You write your OWN code from the definitions below. Work only with the files in this folder: `pairs.csv`, `drives.csv`, `gaps.csv` and this brief. Do NOT open anything else in the repository or on the machine. In particular do not open: %s. The claims are checked by someone else; you receive no registered value and must not look for one. Use `encoding="utf-8"` in every Python open. Read CSVs with `pandas.read_csv(path, float_precision="round_trip")` (keep `prev`, `next`, `file`, `dayArrival` as strings). Record `numpy`, `pandas` and Python versions.

## Files
- `pairs.csv`: one row per drive pair (previous drive `prev`, next drive `next`), columns `prev`, `next`, `gapH` (hours, naive local-time gap), `retainedFrac` (empty when not defined), `dayArrival` (calendar date of the next drive, text).
- `drives.csv`: columns `file`, `ts_full`, `te_full`: the start and end of every drive that appears in `pairs.csv`, as tz-naive `YYYY-MM-DD HH:MM:SS.ffffff` local clock times of the time zone Europe/Kyiv.
- `gaps.csv`: the cloud gap table: columns `prev`, `next`, `gap_h` (hours, computed in UTC), `class`, `moved_km`, `last_move_to_next_h` (plus other columns you may ignore).

## Definitions (literal)
D1 UTC gap. For a pair (prev, next): localise `te_full` of the drive `prev` and `ts_full` of the drive `next` to the time zone `Europe/Kyiv` (a local time that is ambiguous or does not exist is an error: report it, do not guess), convert both to UTC, and `gapUtcH = (ts_full_next_UTC - te_full_prev_UTC)` in hours (total seconds / 3600).
D2 Join. A pair is MATCHED to a row of `gaps.csv` when a row with the same `prev` and `next` exists. Given a gap value `g` for the pair (the test gap), a matched pair is a MISMATCH when `abs(g - gap_h) > 0.01`. A pair with no row, or a mismatch, gets class `no_cloud_row`; every other pair gets the `class` of its row. Two tests: the NAIVE test uses `g = gapH` of `pairs.csv`; the UTC test uses `g = gapUtcH` of D1. Counts per test: `pairs` (rows of pairs.csv), `matched` (rows with a row in gaps.csv and no mismatch), `no_m729_row` (pairs with no row), `gap_mismatch` (mismatches), `m729_gaps_without_a_pair` (rows of gaps.csv whose (prev, next) is not a pair).
D3 Sets. Set letter by class: `stationary_consistent` -> S; `driving_observed` and `odometer_increase_only` -> D; `uncertain` -> U; `export_break`, `no_cloud_data`, `no_cloud_row` -> X. D1km = a pair of set D whose `moved_km` (from its row) is at least 1.0. Comparison sets (a pair is in a set if): B = set S; C = not set D; C1 = not D1km.
D4 Bins on the NAIVE `gapH` of `pairs.csv` for both tests: [0,1), [1,3), [3,6), [6,12), [12,24), [24,infinity) hours.
D5 Cells. In a bin, the ambient-eligible pairs are those with `retainedFrac` not empty. For a comparison set X in a bin: `nAmb` = number of ambient-eligible pairs in X, `days` = number of distinct `dayArrival` among them, `med` = median of their `retainedFrac` (report both the unrounded value and the value rounded to 4 decimals).

## Deliver (write your own code; do not hand-copy)
`work/claims.json` with these keys, each for BOTH tests (`naive` and `utc`) where stated:
1. `utcDiffPairs`: the list of pairs with `abs(gapUtcH - gapH) > 0.01`, each {prev, next, gapNaiveH, gapUtcH} (3 decimals).
2. `join[test]`: the five counts of D2.
3. `setCounts[test][bin]`: counts of pairs by set letter S, D, U, X in each of the six bins (bin keys "0-1", "1-3", "3-6", "6-12", "12-24", "24-").
4. `cells24plus[test][B|C|C1]`: {nAmb, days, med, med_unrounded} for the [24,infinity) bin.
5. `totals[test]`: {D: number of pairs of set D over all bins, D1km: number of pairs of D1km over all bins}.
6. `notes`: any stop condition met, any place where the definitions allowed two readings and which one you used, and the versions.
`work/claims_unr.json`: the numeric `med_unrounded` values at full `repr` precision. `work/manifest.json`: sha256 of every file you wrote and the UTC time of writing. Reply with a JSON brief under 2 KB.
A claim you cannot build: "not audited" with the reason; never guess.
""" % ", ".join(NOT_OPEN)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(out_dir):
    import pandas as pd
    import compute_summary_arrays as C
    import heatsoak_gap_sensitivity as H
    import ambient_protocol as AP
    if sha(GAPS) != GAPS_SHA:
        raise SystemExit("STOP: the gap table differs from its pin")
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    idx = {re.sub(r"[^0-9]", "", p): os.path.join(raw_dir, p) for p in os.listdir(raw_dir) if p.lower().endswith(".csv")}

    def loader(fn):
        with open(idx[re.sub(r"[^0-9]", "", fn)], "rb") as f:
            return f.read()
    cfg = json.load(open("summary_config.json", encoding="utf-8"))
    traj = C._battery_temp_traj(dm, loader)
    amb = {}
    for fn, pair in (cfg.get("ambientByDrive") or {}).items():
        m = AP.mean_reading(pair)
        if m is not None:
            amb[fn] = m
    d = C._full_datetimes(dm).dropna(subset=["ts_full"]).sort_values("ts_full").reset_index(drop=True)
    pf = H.build_pairs(d, traj, amb)
    os.makedirs(os.path.join(out_dir, "work"), exist_ok=True)
    pf[["prev", "next", "gapH", "retainedFrac", "dayArrival"]].to_csv(os.path.join(out_dir, "pairs.csv"), index=False, lineterminator="\n", encoding="utf-8")
    files = set(pf["prev"]) | set(pf["next"])
    dd = d[d["file"].isin(files)][["file", "ts_full", "te_full"]].copy()
    dd["ts_full"] = dd["ts_full"].dt.strftime("%Y-%m-%d %H:%M:%S.%f")
    dd["te_full"] = dd["te_full"].dt.strftime("%Y-%m-%d %H:%M:%S.%f")
    dd.to_csv(os.path.join(out_dir, "drives.csv"), index=False, lineterminator="\n", encoding="utf-8")
    shutil.copy(GAPS, os.path.join(out_dir, "gaps.csv"))
    with open(os.path.join(out_dir, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(BRIEF)
    print("sandbox", out_dir, "pairs", len(pf), "drives", len(dd), "brief sha256", hashlib.sha256(BRIEF.encode("utf-8")).hexdigest())
    print("pairs.csv sha256", sha(os.path.join(out_dir, "pairs.csv")), "drives.csv sha256", sha(os.path.join(out_dir, "drives.csv")))


if __name__ == "__main__":
    main(sys.argv[1])
