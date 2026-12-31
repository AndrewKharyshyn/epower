# M1008 spec (M998 audit W5): coverage selectivity bounds and cadence bias table

Status: Rev 2 (Director review), before any new number. Auxiliary and methods-only; no released figure changes; nothing article-bound.

## A. How selective is OBD coverage (bounds only)

Question: how far could an all-driving fuel rate (L/100 km) and gross battery use (kWh/100 km) differ from the logged-drive values, given driving seen only by the cloud export?

1. Evidence of selection (already computed, display only): M739 U2 km-weighted differences, unlogged minus logged, with day intervals (speed shares below 30 / 30-80 / above 80 km/h, length terciles, day type, hour class), from the current registered M739 result. Time shares passed the masked-drive validation; distance and duration did not pass the aggregate-bias rule.
2. Missing share m = cloudOutsideKm / (obdKm + cloudOutsideKm) over the cloud window, from `S.cloudMonthlyCoverage.totals`; range from the monthly E2 sensitivity minima and maxima.
3. Observed rates R: ratio of totals over the existing eligible drives (fuel eligibility of the released fuel KPI; canonical-clean for energy), same window.
4. No imputation. Overall = (1-m) R + m r_u, r_u unknown, under three named assumptions: lowest logged class rate; highest logged class rate; rate of logged drives in the shortest length tercile (unlogged units are shorter).
5. Interval: calendar-day bootstrap, seed 42, 4000 draws, R and r_u resampled together; at each m of item 2.
6. Wording: "bounds under stated assumptions", never a corrected or all-driving estimate. Both streams can miss a trip; days without cloud rows are standstill days.
Falsifier for the framing: if the assumption range is wider than the month-to-month spread, the page says coverage limits the reading of that rate.

## B. Cadence bias table

Consolidate existing decimation brackets (`S.*.decimationBracket`, fast-logger drives thinned by factors 2 and 3, mean over phases); no recomputation. One row per study, one pre-named headline leaf, fixed here: bufferImpulse events per 100 km; rampLatency median latency; powerDuration discharge p95 at the 5 s window; warmupCurve urban reached share; socHysteresisV2 and socEpisodes their first displayed headline; powerPeakTemperature and generatorTractionRecon their first displayed headline. Columns: value on native rows, value thinned (x2, x3), relative change, drives, corpus of the study, carried/stale note. No bias correction is applied anywhere.
Studies whose ruling says payload-only or "surfacing is an open owner decision" (fuelStates, fuelWarmup, heatSoakGapSensitivity, warmupCurve, others so marked) are listed by name with "not shown" unless the Director rules that the W5 request of the owner covers them.

Display: Methods tab, two small tables. Payload: `S.coverageBounds` (new script, ingestion stage) and `S.cadenceBiasTable`.

## Accept / reject
Blind audit reproduces m and each bound within 1 %; table rows equal their source leaves exactly.

## Rev 2 (replaces the items above where they differ)
- No missing share is published (M776 D3 bars an OBD plus cloud percentage). Unlogged km enter as assumed weights m = 0.10 / 0.15 / 0.20. Cloud km are cited separately: E2, G1, and the E2 sensitivity range of the Gap35Plus columns.
- Fuel window = the fuel-eligible period; logged km without fuel data are also unobserved and the page says so.
- Classes: length bin (cuts from the M739 result) x thermal class, at least 30 drives and 10 days; lowest and highest fixed on the point estimate. The short-trip case is an extreme, not a central case.
- Wording: "range under stated assumptions"; never a KPI correction. Falsifier: spread = max minus min of the monthly ratio of totals, months with at least 10 days.
- Selection differences (M739 U2) are blind-reproduced with their intervals before display.
- B is titled "Decimation resolution brackets" (never cadence bias, effect or correction). Columns: native, b, b over |native|, audit note, basis. No x2/x3 columns. Study corpus is the older basis (master ce842f32), not current. socHysteresisV2 and socEpisodes thin only fast files (diluted). A slow stratum exists; no contrast is drawn.
- The six headline leaves were chosen after their stored values had been seen.
- Shown: bufferImpulse, rampLatency, powerDuration, powerPeakTemperature, socHysteresisV2, socEpisodes. Others are listed by name as not shown.
- Basis for showing (open_items item on brackets): the owner's instruction of 2026-12-31, verbatim: "4. W5: coverage selectivity bounds and cadence bias table".
- Gross throughput uses the page's active integration rule (M999, tools/throughput_frame.py), adopted after the merge over main; the first computation used the older master column.
