# M815 spec: pack-mean peak and minimum diagnostic, bin-phase axis and rounding rule (roadmap F4 and F10; M799 Director follow-ups)

Rev 1. Committed BEFORE the diagnostic is run. Author: main session (Sonnet). Report-only diagnostic: no payload change, no dashboard change, no propagation into any consumer. Director review of this spec is required; the output is a JSON record in `analyses/`.

## 0. Verified state (read from `compute_summary_arrays.py`, `analyses/M799_spec.md` and `tools/`)
- `_battery_temp_traj` builds the pack mean on a 1 s grid (datetime index so bins are whole clock seconds; gate -40 to 80 C; `resample('1s').mean()`, `ffill(limit=3)`; row mean over the sensors present at each second) and stores `pm_start`, `pm_end`, `pm_peak`, `pm_min` with Python `int(round())` (ties to even). Any grid second can average fewer than four sensors (after a gap longer than 3 s the forward fill stops), not only the first and the last.
- M799 (merged) ran a sensitivity in which only `pm_start` and `pm_end` were replaced by their all-four-sensor values (`tools/heatsoak_delta.all_sensor_pm`, `tools/pm_convention_sensitivity.py`; 114 `pm_start` and 128 `pm_end` values changed on 709 drives with the alternative). The Director deferred three things to later diagnostics (M799 spec section 8 item 0 and the audit note): (F4a) how many drives have `pm_peak` or `pm_min` that change under all-four seconds; (F4b) the bin-phase convention axis (whole-second against offset bins, M797 round 3); (F10) the rounding rule (ties to even against half-up; the M799 audit observed that half-up changes 107 `pm_start` and 132 `pm_end` values).
- `prevPeakBatteryC` is built on `pm_peak` (expected zero diff in M799). Consumers of `pm_peak` and `pm_min` are censused statically (item 4), not recomputed.
- Disclosure: the counts 114, 128, 107 and 132 above are published in M799; the author has seen no `pm_peak`/`pm_min` change count and no bin-phase result.

## 1. Estimands (descriptive; no test, no interval)
For each canonical drive with all four pack sensors present in its raw file, four quantities Q in {`pm_start`, `pm_end`, `pm_peak`, `pm_min`} under these variants (everything else equal; gate -40 to 80 C; ffill limit 3; Python rounding unless stated):
- R registered (the pipeline function itself, so any drift of the loader is not counted).
- A all-four-sensor seconds only (grid seconds where all four sensors have a value; the peak and the minimum of that series; first and last of that series), as in M799 but extended to peak and minimum.
- H half-up rounding of the registered mean (floor(x + 0.5)), ties away from the even rule.
- P offset bins: `resample('1s', offset='500ms')` instead of whole-second bins (registered rules otherwise).
- AH and AP are not run (no combined axis claim): A with half-up and A with offset bins are reported only as a count, if the single axes show a change.
Outputs per variant and per quantity: n drives compared, n drives whose integer value changed, n by absolute difference (1, 2, 3 or more C), largest absolute difference, and the same for the cold subset (registered `pm_start` below 10 C) because the Cold cohort is the thin one.

## 2. Validation (STOP rules, written before the run)
- V0: on drives whose every used grid second carries all four sensors, A equals R for all four quantities (0 mismatches), so loader and rounding are not counted as convention effect (same rule as M799 V1).
- V1: the variant A reproduces the M799 counts for `pm_start` (114 changed) and `pm_end` (128 changed) on the same 709 drives; a mismatch stops the diagnostic and is reported.
- V2: the variant H reproduces the M799 audit counts for half-up (107 for `pm_start`, 132 for `pm_end`) on the same drives; a mismatch is reported, not tuned.
- V3: determinism (two runs produce a byte-identical record).

## 3. Reading rule (pre-registered)
Report-only. A change is "material for propagation" if at least 5% of compared drives change `pm_peak` or `pm_min` by 2 C or more under one variant; that would be filed as a separate propagation spec (consumers of `pm_peak`/`pm_min`), never applied here. A variant that changes fewer drives is recorded as "no action". No convention is called corrected, more accurate or in error; the record is a convention sensitivity, like M799.

## 4. Delivery
- Script `tools/pm_peakmin_diagnostic.py` (utf-8 IO; raw files via the pipeline's raw loader read-only, `drive_master.csv` read-only; imports the registered function and `C._T_SENS_RAW`) writes `analyses/M815_pm_peakmin_diagnostic.json` with provenance (master MD5, script sha, spec hash, counts per variant, the cold subset, the static consumer census of `pm_peak`/`pm_min`/`pm_start`/`pm_end` by function name with the line of its use).
- Known-answer test (`tests/synthetic/`): synthetic four-sensor frames where the all-four peak differs from the registered peak (a gap longer than 3 s makes a one-sensor second), the half-up and ties-to-even values of x.5 means, and an offset-bin case with a hand-computed result.
- No `summary_arrays.json`, `xtrail_summary.jsx` or `release_identity`-covered shipped file changes; the CHANGELOG entry records the record file and the counts.

## 5. Out of scope
Propagating any variant into `heatSoakCarryover`, `interDriveCarryover`, `batteryVsAmbient` or `belowAmbient`; the Cold/Warm contrast; the registered rounding or bin rule (a pipeline change needs its own spec and a corpus re-build); dashboard text.

## 6. Questions for the Director
1. Are the variants (A for peak and minimum, H, P at a 500 ms offset) the right axes, or should a second offset (for example 250 ms) or the ffill limit be varied?
2. Is the materiality rule (5% of drives by 2 C or more in `pm_peak`/`pm_min`) adequate, and should `pm_start`/`pm_end` under P be judged by the M799 consumers (the heat-soak statements) instead?
3. Is a static consumer census adequate, or must the diagnostic recompute `prevPeakBatteryC` and `deltaPeak` under each variant?
4. The record is report-only; is a CHANGELOG entry plus the JSON enough (no dashboard note)?
