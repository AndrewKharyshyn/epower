# M817 spec: Battery vs driver-recorded ambient: peak convention (roadmap F20, from M815)

Rev 1. Committed BEFORE any code changes. Author: main session (Sonnet). Analysis plus display milestone: a script-written sensitivity record, a label and disclosure on the Thermal-tab section, and a Director decision on whether the registered peak convention is kept. No pipeline redefinition without that decision. No article use.

## 0. Verified state
- M815 (merged) found that, under all-four-sensor seconds (variant A), the registered `pm_peak` is lower in 346 of 709 drives (always downward; 148 drives by 2 C or more, 20.9 %) and `pm_min` higher in 283 (76 by 2 C or more). The registered rule takes the maximum and minimum of a pack-mean series that includes seconds with fewer than four sensors.
- Reach of `pm_peak` (grep of `compute_summary_arrays.py` and `xtrail_summary.jsx`): (1) `_battery_vs_ambient` (line ~15859) builds the payload list `batteryVsAmbient` (710 rows: `ambStart`, `ambEnd`, `batStart`, `batPeak`, `batEnd`, `deltaStart`, `deltaPeak`); the Thermal tab prints it per drive ("bat start to end (pk batPeak), start delta, peak delta vs ambient") in the section "Battery vs Driver-Recorded Ambient (N drives)"; (2) `_linked_adjacent_drive_table` stores `prevPeakBatteryC` in an internal table row; it is not read by any other function and is not in the payload. `pm_min` has no consumer. No other payload block or statement reads `batPeak`/`deltaPeak`.
- Wording and literal problems in that section (read from `xtrail_summary.jsx` ~lines 14241 and 14250): the intro says "Pack-mean (4-sensor) battery temperature", but the registered start, peak and end can rest on seconds with fewer than four sensors; and the closing sentence prints a hand-typed range "sustained-highway heat accumulation (pack driven +16 to +26 C above ambient on long fast legs)" that is not bound to any payload value (the payload peak deltas span -9 to +39 C; 209 drives are at +16 or more and 39 at +26 or more). Typed figures are an anti-pattern (CLAUDE.md) and this one has no definition ("long fast legs").
- M799 (Director): the start and end convention is a sensitivity record; neither convention is "corrected" or "in error". M815 recorded no decision for peak/minimum.

## 1. Questions the milestone answers
Q-A How much does the section's content change if the peak is taken on all-four-sensor seconds? (a sensitivity of the payload block `batteryVsAmbient`, M799 pattern.) Q-B Which wording of the label and the closing sentence is accurate under either convention? Q-C Is the registered convention kept (with disclosure) or redefined (pipeline change)? (Director decision; this milestone implements disclosure only.)

## 2. Method (sensitivity record; no estimator)
- Script `tools/battery_ambient_peak_sensitivity.py` (utf-8 IO; read-only on `raw/`, the master and the config): builds the registered trajectories with the pipeline function and the frame loader, runs `_battery_vs_ambient` on them (V0 STOP: the result equals the published `batteryVsAmbient` list leaf for leaf), then runs it on trajectories where only `pm_peak` is replaced by the all-four value (variant A of `tools/pm_peakmin_diagnostic.py`; drives without an all-four second keep the registered value and are counted).
- Record: `analyses/M817_battery_ambient_peak.json`: number of rows compared, number whose `batPeak` and `deltaPeak` change, signed difference counts and sizes (1, 2, 3 or more C, largest), the largest and the 99th-percentile `deltaPeak` under both conventions, the number of rows at or above +15, +20, +26 C under both, and the same for rows with `distKm` of at least 10 km (the closing sentence's "long fast legs" are not defined in the payload; this is a descriptive census, no test, no interval).
- Delivery: a carried leaf `heatSoakCarryover.startConventionSensitivity.peakSensitivity` (script-written from the record by an additive one-leaf splice with a deep diff, template `tools/m808_splice.py`), so the existing Thermal-tab disclosure family carries it; folded into the builder at the next ingestion (listed in `docs/open_items.md`).
- Known-answer test: a synthetic trajectory table with hand-computed `deltaPeak` under both conventions, the leaf shape, and the splice refusing a diff outside the leaf.

## 3. Display (after the Director decision)
1. The intro of the section is reworded to what the number is: "Mean of the pack temperature sensors logged in each second (up to four; seconds with fewer than four sensors are included)". 2. The closing sentence keeps its qualitative statement (below-ambient starts and sustained-highway heat accumulation) but the hand-typed range is replaced by payload-bound values (the largest peak delta in the list under the registered convention, the same under all-four seconds, and the numbers of rows at or above +15 C under both) or removed; the Director gives the wording. 3. A one-line disclosure bound to `peakSensitivity` ("under all-four-sensor seconds the peak is lower in {n} of {m} drives, {k} by 2 C or more; neither convention is preferred"). 4. The registered values in the list stay unchanged (no redefinition here).

## 4. Rules (frozen before the work)
- No change to `pm_peak`, `pm_min`, `batteryVsAmbient` or any other published value; the new leaf is additive and every other leaf is byte-identical (isolation diff).
- Wording ladder: no "corrected", "more accurate", "error", "true" for either convention; neither is preferred; "logged", not "measured", for the sensor means.
- Gates: semantic gate (a REQUIRED check binding the disclosure and the label to the payload), language gate (old wording "Pack-mean (4-sensor)" and the typed range added as rules), jsdom, release check, view test, Overview/Thermal pins that change are re-pinned deliberately.
- The 20 other places in the dashboard that say "4-sensor", "four-sensor" or "pack mean" are censused only (`analyses/M817_*census`), not edited; the master-based record "Battery temp (pack mean)" is a non-consumer (it reads `T_pack_mean_max`).
- Dashboard change rule applies. `drive_master.csv` MD5 checked before and after.

## 5. Out of scope
Redefining `pm_peak`/`pm_min` in `_battery_temp_traj` (pipeline change, ingestion and corpus rebuild, needs the Director decision and its own spec), the start/end convention (M799), the Cold/Warm contrast, the other "4-sensor" statements (census only), any new figure, the Ukrainian companion.

## 6. Questions for the Director
1. Disclose and keep (this spec) or redefine the peak and minimum on all-four-sensor seconds? If redefine: which payload leaves are then expected to change (only `batPeak` and `deltaPeak` of this list) and is a targeted blind audit of the rebuilt list enough?
2. Wording of the intro, the disclosure and the closing sentence (item 3), and whether the hand-typed "+16 to +26" is replaced by bound values or removed.
3. Is a census (no edits) enough for the 20 other "4-sensor"/"pack mean" mentions, or is any of them also a start/peak/end claim that needs the same label?
4. Where the leaf lives (`heatSoakCarryover.startConventionSensitivity.peakSensitivity` versus a new top-level key).
