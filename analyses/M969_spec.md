# M969 spec Rev 1 (after Director review): a distance floor for the highest net-draw record, steady-pair cell-spread records

Workflow: skill `new-analysis` (Director review before any result, blind audit, Director decision). Corpus: 878 drives, master MD5 9a77e3e105f98f5d389be104f2c580a1. No master, raw or extractor change. `regenDisplayV2` stays byte-identical.

## 0. What was known when this was written
- Support counts for every candidate floor, and whether the record holder changes (`audit/tmp/m969_counts.json`).
- The M924 floored p95 record, 43.0 mV, and the pooled tight p95, 27 mV.
- Net recovery from the numeric self-audit: 59.8 % [57.0, 62.2] and 57.9 % [55.6, 59.8], pooled over cadence.
- NOT computed: the net-draw value under any floor, any steady-pair maximum, any stratified net recovery.
Part B is therefore a new estimate of a quantity whose approximate size is known, not a blind prediction.

## 1. Part A: rate records
- Estimand: highest `net_draw_per100km` among drives with distance_km >= 1.0 and a canonical-clean flag.
- Threshold: 1.0 km. Reason: it is the project's floor for the same kind of quantity, kWh per 100 km (`cohort_distributions.py`, MIN_KM_INTENSITY). The 0.5 km floor was set to drop parked logs from a time share; 2 km belongs to the fuel rate.
- The same floor applies to "Lowest net battery draw" and both `batteryDrawGross` floors, so that all per-100-km extrema share one rule.
- Sensitivity, always reported: holder and value at > 0.5, >= 1, >= 2 and >= 5 km. If the holder differs between them, the row says that the record depends on the distance floor.
- Output: value, drive, distance, n eligible, n excluded by the floor, runner-up on another day. No interval (sampled extremum).

## 2. Part B: net battery energy over the same decelerations
- Estimand per cell: 100 x sum(charge - discharge) / sum(KE lost), over exactly the intervals of the displayed bars.
- Discharge = the unchanged extractor run on the negated current, in a sidecar with its own cache.
- Strata and cells: fast and slow separately; stratum totals, speed and temperature views, All SOC, observed basis. No pooled value and no contrast between strata.
- Support: >= 200 strict intervals, >= 10 drives, >= 5 days (the M441 floors, unchanged).
- Interval: calendar-day percentile bootstrap, seed 42, 4000 draws, using the same draws as the bars. Also the assumed-mass range and a resolution bracket from the decimated variants, kept separate.
- Values are never clipped; a negative cell is shown as negative.
- Sensitivity: trimmed plateaus included.
- Wording: "net battery energy over the same decelerations (charge minus discharge)". Say that pack current already includes cabin and auxiliary load. Not "true", "corrected", "more accurate", "efficiency" or "simultaneous draw". The B6 FAILED note stays; it was not tested for the net figure.
- Display: one added column in the cell table and one sentence. Bars unchanged.

## 3. Part C: cell-spread records
- C1, loaded pairs: per-drive p95 and single-sample maximum among drives with >= 20 loaded pairs; 50 as sensitivity. Reason: the M924 limit below which a drive is "thin", declared before that result.
- C2, steady pairs: the same two statistics over tight pairs only (M924 S2: voltage skew <= 100 ms, current skew <= 500 ms, adjacent current samples within 5 A), among drives with >= 20 tight pairs; 50 as sensitivity. Same 20-pair rule, applied to the pairs the statistic uses. Expected support 272 drives / 118 days (141 / 70 at 50).
- Sensitivity for C2: the M949 steady rule, restricted to abs(I) > 50 A.
- Output: value, drive, clock, pair counts, load events, skews, inverted pairs, cadence stratum, runner-up on another day. A margin under 1 mV is stated as not resolved.
- Wording: "steady-current pairs"; a sampled extremum; not "true", "worst" or "rest". A steady pair lowers the timing contribution; it does not remove it. No cause is named.

## 4. Known-answer tests
- A: a toy table in which a 0.3 km drive cannot win and a drive of exactly 1.0 km is eligible.
- B: constant discharge gives a negative net; a sign change inside an interval matches the exact integral; intervals and charge equal the base cache.
- C: a step pair is excluded from C2; 19 pairs fail and 20 pass.

## 5. Accept / stop
- Stop if Part B intervals differ from the bars' intervals in any drive, or if charge differs by more than rounding.
- Stop if M924 layers R1 or R2 fail (existing rule).
- Stop if any payload leaf changes other than the new blocks, their stamps and the listed Records leaves, or if the master MD5 changes.
- Report the result whatever its direction. Floors are not changed after the first run; a change needs a new revision with its reason.

## 6. What would falsify the reading
- A: if the holder changes between 1, 2 and 5 km, the row is not a property of the car and must say so, or become audit only.
- B: if net and charge-only intervals overlap in most supported cells, the size of the difference is not described as resolved. A paired day-bootstrap interval of the difference is the deciding figure.
- C: if the steady maximum equals the all-pairs floored maximum, timing steps do not explain the high values.

## 7. Before commit (owner / Director)
Distance floor 1.0 or 0.5 km; replace the headline rows or show the floored rows beside them (M924 chose beside); audit-only option for "Highest net battery draw"; name and place of the net regeneration figure.

## Rev 1 changes (Director; they override the text above). Part B is split off to M972 (computed to the payload, not displayed until the owner answers).
- Known before the run (moved to section 0): the holder of "Highest net battery draw" changes at >0.5, 1, 2 and 5 km (also among canonical-clean drives, n 790 at 1 km). The row must say that the record depends on the distance floor.
- A: 1.0 km, >=. A NEW row beside the existing one (nothing existing is replaced or hidden; M924 layout stands). "Lowest" and both gross-throughput floors unchanged. Column net_draw_per100km (uncorrected; state it; the basis item in docs/open_items.md stays open). 1 km also reported as sensitivity for the other floors only in the CHANGELOG.
- C: a steady maximum cannot exceed the all-pairs maximum of the same drives, so comparison is on the SAME drives (>= 20 tight pairs): all loaded pairs p95 and max, and a seeded (seed 42) random subset of loaded pairs of the same size per drive, p95 and max. Without these no timing reading. At n=20 the p95 is nearly the maximum: say so; use the producer's percentile method. The 43.0 mV loaded-pair record is a reproduction of M924, not a new result. Sensitivity: >= 50 tight pairs; M949 steady rule with abs(I) > 50 A if it can be applied without changing it.
- No interval (sampled extrema); no cause named; wording "steady-current pairs", never "true", "worst" or "rest".
