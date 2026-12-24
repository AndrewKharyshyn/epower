# M954 spec: day-bootstrap multiplicity fix in `_thermal_fuel_penalty` (self-audit A1)

Written 2026-12-24, before any corrected interval was computed in this milestone. The self-audit's own trial values (8000 draws, audit/self_audit_2026-12-22/code/findings.md A1) are known and are not targets.

## Defect
`compute_summary_arrays.py` `_thermal_fuel_penalty`: `comb_ratio_from` and `duty_ratio_from` select a bootstrap draw with `agg['day'].isin(day_list)`. A day drawn k times is used once, so each draw is a random subset of about 63 % of the days, not a day-clustered bootstrap resample. The method text already states "day-clustered bootstrap, seed 42, 4000 draws"; the code does not do that.

## Estimand, population, eligibility
Unchanged. `combustionPenalty.exposureWeightedRatio` (warm-up vs warm engine-on fuel per second, cells rpm x load, nWarmup >= 15 and nWarm >= 15, weighted by warm counts) and `dutyCycle.matched2040Ratio` (engine-on fraction, 20-40 km/h, warm-up vs warm). Same qualifying drives, same four populations (all, warm, shoulder, cold).

## Change
Each draw weights each day by its multiplicity: per-day sums and counts are multiplied by the number of times the day was drawn, then the existing formula is applied. The cell eligibility rule (>= 15 per state) is applied to the weighted counts of the draw, as it would be on the concatenated resample. Unchanged: seed 42, one generator, 4000 draws for each of the two quantities in the same order (so the drawn day lists are the same as before), percentile 95 % interval, non-finite draws dropped.

## Acceptance criteria
1. Known-answer test (synthetic, new, listed in ci.yml): per-draw values equal a reference that concatenates the rows of the drawn days; a draw with one day taken twice differs from the `isin` value.
2. Isolation: in `thermalFuelPenalty` and `seasonalCharts.charts.ThermalFuelPenalty.data.{all,warm,shoulder,cold}` only `combustionPenalty.ci95`, `combustionPenalty.resolvedAboveUnity` and `dutyCycle.matched2040Ci95` may change. Every point estimate and n recomputed by the fixed function equals the stored value; otherwise STOP.
3. No other payload key changes; `drive_master.csv` unchanged.

## Decision rule
Whatever the fixed intervals are, they replace the stored ones. A change of `resolvedAboveUnity` or of whether an interval includes 1 in any population is reported to the Director before any dashboard text is touched.

## Falsification
The fix is wrong if the blind reproduction (auditor writes its own bootstrap from raw data) differs by more than Monte Carlo error from the stored intervals, or if any point estimate moves.

## Not in scope
Other bootstraps (a search found no second `isin`-style draw; the others concatenate per-day arrays), `_thermal_fuel_penalty_continuous`, the recurrence gates (M955), any wording claim about winter or temperature effect.

## Disclosure
CHANGELOG records that the previously displayed intervals were too narrow because of this defect, with old and new values written by script (`analyses/M954_result.json`).

## Rev 1 (Director review 2026-12-24: revise; method accepted). These clauses replace the matching ones above.
1. Attribution control: before the fixed run, the OLD function on the same corpus and loaders must reproduce all stored points, n and both intervals in the four populations; otherwise STOP. After the splice the top-level block equals `seasonalCharts...data.all` on the changed leaves.
2. Criterion 3: no payload leaf changes except the two interval leaves and the flag per population, plus the refresh/stamp metadata of `_artifactStamps.thermalFuelPenalty` and `_artifactStamps.seasonalCharts` if the splice path rewrites it; any such leaf is listed in the result file.
3. Blind reproduction: independent seed, >= 4000 draws. Pass per endpoint: |auditor - stored| <= 3 x sqrt(SE_a^2 + SE_s^2) + 0.001, the Monte Carlo SE of each quantile estimated from its draws; `resolvedAboveUnity` agrees.
4. Known-answer test also covers: the >= 15 rule on weighted counts (a cell passes only through multiplicity), a drawn day with no rows in the band or cell, all weights 1 returns the point, both ratios.
5. Dropped non-finite draws per population and quantity are written to `analyses/M954_result.json`, not to the payload.
6. Disclosure says "too narrow" for an interval only where the result shows it widened; old and new widths are reported.
Follow-ups recorded, not done here: the engine-on callout says "more often when cold" although the Cold interval includes 1; `attenuationDistance.ci95Km` bootstraps unweighted day means while its point is sample-pooled.
