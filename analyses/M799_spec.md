# M799 spec: effect of the pack-temperature start-sample convention on the published heat-soak and related blocks (report-only sensitivity; M797 follow-up R5)

Rev 1. Committed BEFORE any tool is written or run. Author: main session (Sonnet). Number taken after the CHANGELOG head (M798). Report-only: no payload key, no dashboard change, no change of any published figure.

## 0. Verified state (read from the repository)
- `compute_summary_arrays._battery_temp_traj` builds, per drive, the pack mean on a 1 s grid (datetime index, so bins are whole clock seconds; gate -40..80 C; `resample('1s').mean()`, `ffill(limit=3)`; row mean over the sensors present at each second) and stores `pm_start`, `pm_end`, `pm_peak`, `pm_min` as `int(round())`. The FIRST and LAST grid second can average fewer than four sensors. M797 (blind audit, drive-by-drive comparison) found that an all-four-sensors rule changes `pm_start` on 120 of 709 drives (range -5 to +4 C) and `pm_end` on 57, and 215 of 706 consecutive-drive pairs change their start-minus-end value.
- Consumers of `pm_start` / `pm_end` in `compute_summary_arrays.py`: `_heat_soak_carryover` (payload `heatSoakCarryover`: per gap bin `medShedC`, `medTEnd`, `medTStart`, `medRetainedFrac`; the Newtonian soak time constant, decay rate, intervals, in-sample R2, held-out cross-validated fit quality, gap split, leave-one-day-out), `_linked_adjacent_drive_table` (`arrivalPmC`, previous-end values; feeds `_carryover_regression` and `interDriveCarryover`, whose battery entry cross-references `heatSoakCarryover`), and `_battery_vs_ambient` (`batteryVsAmbient`, uses `pm_start`, `pm_peak`, `pm_end`). `heatSoakGapSensitivity` (M751, carried) and `heatSoakDelta` (M797) are built from the same pairs. `restartTemperature` and the thermal step response do not read `pm_start`/`pm_end` from this function (to be confirmed by the tool through a leaf-level diff showing no change).
- Nothing in the repository states the size of the effect of the convention on these published figures.

## 1. Estimand and nature
A sensitivity analysis, not a re-estimate: the same functions, the same pairs and the same ambient field, run twice, once on the registered trajectories and once on trajectories in which only `pm_start` and `pm_end` are replaced by their all-four-sensors values (`tools/heatsoak_delta.all_sensor_pm`: gate -40..80 C, whole-second bins, ffill limit 3, only grid seconds where all four sensors have a value, first and last such second). `pm_peak` and `pm_min` are unchanged. Output: for every numeric leaf of the three blocks, the registered value, the alternative value and the difference; plus classification. The registered values stay the published ones; "the alternative" is never called corrected, true or more accurate, and the registered convention is never called an error.

## 2. Population
All drives of the master (717; drives without four sensors or without an all-four second keep their registered value and are counted). Pairs: those of the registered functions (no change of pairing).

## 3. Method
1. A report-only tool `tools/pm_convention_sensitivity.py` builds `traj` (registered, from `_battery_temp_traj`) and `traj_alt` (a copy with `pm_start`/`pm_end` replaced where an all-four value exists), calls `_heat_soak_carryover`, `_linked_adjacent_drive_table` + `_carryover_regression` + `_carryover_thermal_decay` and `_battery_vs_ambient` on both, and writes `analyses/M799_pm_convention_sensitivity.json`.
2. Control V0 (STOP, exit 3): the registered run must reproduce the published `heatSoakCarryover.gapBins`, `soakTauH`, `soakTauCI`, `batteryVsAmbient` and the regression coefficients of `interDriveCarryover.regressionModel` in the payload exactly; otherwise nothing is written.
3. Leaf-level deep diff (all numeric leaves, absolute and relative difference), listing every changed leaf; a table of the headline leaves: per-bin `medShedC`, `medTEnd`, `medTStart`, `medRetainedFrac`; `soakTauH`, `soakDecayRateK` and their intervals; `tauFitR2`; the held-out fit-quality skill cells; the regression coefficients; `batteryVsAmbient` headline leaves.
4. Interval statements use the published interval of the same figure where one exists: "alternative inside / outside the registered interval". Where no interval is published (bin medians), the difference is compared with the day-clustered bootstrap interval of the registered median computed by the tool for this purpose only (day cluster = arrival day, 4000 draws, seed 42), labelled sensitivity.

## 4. Decision rules (frozen before any result)
- Flags (reported, never tuned): F1 an alternative headline value outside the registered interval; F2 a change of the sign or support status of a displayed claim (for example the sign of the in-sample R2 or a held-out skill cell moving across zero); F3 a per-bin median changing by more than the registered day-clustered interval half-width. Any F1 to F3 flag escalates to the Director before the CHANGELOG states a result; with no flag the result is reported as "no headline figure leaves its interval under the alternative convention" with the largest differences listed.
- No change of any published figure, text or code is made in this milestone. A follow-up proposal (for example stating the convention on the heat-soak page, or adopting a different rule) is a separate decision of the owner with a Director review.

## 5. Display
None. Result file, CHANGELOG entry, and one sentence for the owner. No dashboard change.

## 6. Out of scope
Changing `_battery_temp_traj`, any published block, the M751/M797 blocks, the ambient field, `CAP_KWH`, any claim about battery life.

## 7. Questions for the Director
1. Is replacing only `pm_start` and `pm_end` (peak and min unchanged) the right alternative, or must `pm_peak`/`pm_min` also use all-four seconds for `batteryVsAmbient`?
2. Are flags F1 to F3 sufficient, and is the bin-median interval computed only for this comparison acceptable?
3. Should the tool also report the M751 set-C and set-B retained-fraction medians under the alternative (they share the pairs)?
