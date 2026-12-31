# M1009 spec: turnover per km on drives that carry a turnover value (M1007 follow-up)

Written 2026-12-31, before any paired result was computed by the pipeline. The M1007 blind audit's approximate sizes (below) were already seen; they are not a pipeline result and are not used as thresholds.

## Problem
Three functions in `compute_summary_arrays.py` divide `sum(gtc)` by `sum(distance_km)`. `sum` skips a missing `gtc`, but the distance of that drive stays in the denominator, so it counts as zero turnover. A missing amp-hour value is not zero turnover. 14 master drives (207.2 km) have no `gtc` / `ah_throughput`; canonical eligibility and class remove some of them.

- `_cycle_projection`: per-class intensity and the highway blend weights (feeds cycleLife, and through it fadeModes, officialDisclosureCorrelation, kLadderScenarios if they read it).
- the seasonal projection: the same per-class intensity and highway blend (seasonalLife).
- the observed-mix block: observed and per-class GTC per km (observedMix).

Already paired, unchanged: `highwaySessionGtc.corpusKmWithAh` (the headline turnovers per 1,000 km), `cycleByType` (per-drive ratio with missing dropped), the all-year exposure table (`ok1`).

## Estimand
Turnovers per km on the rated 5.0 Ah reference (verified:false) over canonical-clean drives of a class that carry a turnover value: `sum(gtc) / sum(distance_km)` with BOTH sums over `gtc` not missing.

Assumption (stated, not testable): within a class, the drives without a turnover value have the class's intensity. It replaces the worse implicit assumption that their intensity is zero.

## Scope
- Intensity only. Driving-mix distance shares (observedMix.observedShare, any mix weight) keep ALL drives: they describe driving, not turnover. Annual km, odometer and drive counts elsewhere are unchanged.
- The highway blend weights mixed_highway and highway by the paired km (the same drives as their intensities).
- Out of scope: energy-per-km readers (those drives also lack `gross_throughput_kwh`); recorded as a follow-up if any pooled ratio has the same form.

## Payload
The changed values, plus one new block `turnoverPairing` (drives and km without a turnover value among the canonical-clean class drives, by class; script-computed). `observedMix.n` keeps its meaning (drives in the mix shares); no existing key is renamed. One dashboard sentence in the exposure-basis note, bound to `turnoverPairing`, says those drives are left out of turnover per km (not counted as zero).

## Method
No change to any estimator other than the denominator set. Not a new headline figure; a correction of an eligibility error in shown figures. No interval is added (these blocks carry none today); the limitation is stated in the record. Blind audit reproduces the paired intensities from the data.

## Build and checks
Function-level control, not a full build: a script prepares the frames as the builder does and runs the affected functions. BEFORE editing, the unchanged functions must reproduce the published leaves exactly; otherwise stop. After editing, splice only the leaves that differ, and list them.

Stop if: the control does not reproduce; the `mixed` class (no missing drive expected) intensity changes; any intensity falls; any leaf outside the affected blocks, their stamps and `turnoverPairing` changes; the master MD5 changes; any year / crossing-year / odometer-at-threshold leaf becomes non-null.

Expected (audit sizes, not thresholds): urban about +0.8 %, highway +2.0 %, mixed_highway +2.5 %, observed mix +1.6 %.

## Falsifier
If the paired per-class intensities cannot be reproduced blind from `drive_master.csv` and `throughput_c1.csv`, the change is not merged.

## Rev 2 (2026-12-31, Director go-with-changes; before any pipeline result)
- R1 observedMix `observedGtcPerKm` = unrounded all-drive distance shares x paired city / mixed / highway intensities (not a pooled paired ratio). It must equal cycleLife 'Observed logged mix' gtcPerKm and seasonalLife.observedConstant.warmFloorGtcPerKm to rounding (tested).
- R2 Assumption per planning class: the highway blend weights by paired km, so missing highway and mixed_highway drives are assumed to have the pooled paired highway intensity; other missing drives their class's paired intensity. Untestable.
- R3 The semantic gate's observedMix check pairs both sides and adds an exact paired check.
- R4 `turnoverPairing`: paired and missing drives, days and km by class; class, date range and speed of the missing drives recorded.
- R5 The "falls" stop rule covers per-km class and blend values only (intensityInflationPct may move either way). kLadderScenarios is expected unchanged. Blind-audit tolerance: published rounding.
- Wording: "point estimate, no interval"; "left out of turnover per km", never "corrected data"; estimated, never measured.
- Follow-ups recorded, not in scope: day-clustered interval for class intensities; session-ledger GTC day sums skip missing drives in totals.

Renumbered 2026-12-31 from M1008 to M1009: the parallel session merged its own M1008 first.
