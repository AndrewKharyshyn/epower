# M1007 spec Rev 2 (after Director review: go-with-changes): capacity stage S2, turnover counts on the rated 5.0 Ah reference

Parent: analyses/M978_spec.md (S2, Rev 1), inventory 4a. Order change, owner 2026-12-31 (chat, verbatim): "Turnover counts now / Do stage S2 only, after a Director check; leave energy and offset".
This departs from the reviewed order (S2 after winter ingestion, scoring and M951 stage 2; the last is done as M999). Winter ingestion and the frozen predictions are not yet done.

## Change
Remove the legacy pin (`_pin_legacy`, M415 Q1/Q5) from the turnover blocks, so they use the active rated basis (5.0 Ah) already used by meta/GTC/FCE headline figures:
cycleLife, seasonalLife, fadeModes, officialDisclosureCorrelation, observedMix, kLadderScenarios. The dailyFingerprints ML feature stays on its pinned frame (`_pin_r0`).
The 20,000 GTC threshold stays an unscaled generic count, verified:false, with no %-of-life reading.
energyUncertaintyMC: GTC/FCE intervals (draws are kWh/2.1) are no longer shown; the interval is shown in kWh only.
NOT changed: energy (S3), current offset (S4), master columns, raw files, hand-typed session-ledger notes (labelled, not multiplied), allYearModel primary basis (amendment M978/M852: V4 promotion was fixed for "after the winter ingestion"; Director to rule whether it stays deferred).

## Expected direction and accept rules (fixed before the build)
Counts rise by about 1/6 in aggregate. Per drive new/legacy count = 2.1 kWh x Ah / (5.0 Ah x kWh) within rounding. Allowed changing leaves: the six blocks above, their _artifactStamps, and energyUncertaintyMC display-only (no payload change). Any other changed leaf stops. A canonical exclusion flip stops.
Blind audit reproduces the new block totals from ah_throughput/throughput_c1 sidecars and drive_master.csv.
Wording: a rise is a reference effect, not more wear; "energy equivalent at the logged voltage", never "rated kWh"; legacy-basis wording on these views is replaced and added to language_gate.py with M1007; semantic_gate checks that require these blocks legacy are changed to require rated, with a negative control.
No article use without the Opus audit and the owner's sign-off.

## Questions for the Director
1. Is the order change acceptable (does S2 touch anything a frozen prediction or freeze record depends on, or make the winter scoring post hoc)? Conditions?
2. allYearModel V4: defer to after winter, or promote now?
3. Which threshold-crossing / years / odometer-at-threshold outputs in cycleLife, fadeModes, kLadderScenarios may stay displayed once counts are rated-basis while the threshold is unscaled (years-of-life outputs are retracted, M114)?
4. Anything to add to the accept/stop rules?

## Rev 2 (Director review, 2026-12-31: go-with-changes). These replace or tighten the lines above.
- Order change accepted and recorded as a dated deviation from M978 (2026-12-31, owner). Hashes of every freeze-pinned file, summary_config.json and seasonalLife.assumptions.monthlyTempC are identical before and after.
- allYearModel: V4 promotion stays deferred. Its primary basis is labelled and the dashboard says two bases remain. Its legacy comparison reads seasonalLife.rate: compare like bases (V4) or freeze that comparison value, labelled.
- No years, crossing-year or odometer-at-threshold output (M114 nulls stay). Rates, accumulations, GTC/km and 20,000 as a historical unverified reference stay. The "brackets threshold" yes/no and "band includes" texts are removed. yearsToOfficialLifeKm stays.
- officialDisclosureCorrelation: the cap_ah_est sentence keeps its legacy 2.1 kWh value (it is not a 5.0 Ah figure).
- Allowed changing leaves (splice leaf by leaf; no block rebuild): names matching the patterns below, plus _artifactStamps of the six blocks and exposureBasis tags/labels.
  cycleLife/(intensityGtcPerKm/*|highwayBlendedIntensity|cycleAtOdo/*|projections/*/(rate|accumulated|warmFloorRate|warmFloorAccumulated|gtcPerKm|rateBand/*|accumulatedBand/*))
  seasonalLife/(intensityGtcPerKm/*|cRateObserved/*|monthly/*/(cyclesPerKm/*|throughputMult/*|calendarFactor|platingShare)|annualCyclesPerKm/*|rate/*|accumulated/*|platingCycleShare|platingSensitivity/*/effRate|selectedConstant/(annualCyclesPerKm/*|rate/*|accumulated/*|warmFloorGtcPerKm)|observedConstant/(annualCyclesPerKm/*|rate/*|accumulated/*|warmFloorGtcPerKm))
  fadeModes/capacity/rows/*/(rateGtcYr|accumulatedGtc|gtcPerKm)
  officialDisclosureCorrelation/capacityFadeAnchor/(rows/*/(gtcPerKm|gtcAtOfficialLife)|rangeLowGtc|rangeHighGtc|bracketsThreshold|note)
  observedMix/(observedGtcPerKm|selectedGtcPerKm|intensityInflationPct|observedRateGtcYr|selectedRateGtcYr|note)
  kLadderScenarios/corpus/fceSum
  Text leaves that state the basis may change wording. Unchanged by rule: mix, km, temperature, resistance, power, rainflow and m(k) leaves. A pattern leaf that does not change is fine; a changed leaf outside the list stops.
- seasonalLife.cRateObserved: capAhBasis 5.83 -> 5.0 and the C-rates follow |A| / 5.0.
- Use throughput_c1.csv (the active rule), not the r0 ah_throughput.csv. The per-drive ratio is an identity check; the blind audit also rebuilds per-class GTC/km and the seasonal rate.
- Update JSX lines near 3110, 7367, 16367, tools/exposure_splice.py LEGACY_BLOCKS and the semantic_gate M415 checks. No GTC/FCE Monte-Carlo interval exists on the rated basis: say so.
- Stop on: changed n or coverage, any non-null year leaf, master MD5 change, canonical-exclusion flip.
- Limits: 5.0 Ah and 20,000 GTC are verified:false. Article use needs the owner's sign-off.

## Rev 3 (2026-12-31, Director ruling; ADDED AFTER THE BUILD WAS SEEN)
The splice stopped on 13 leaves outside the Rev 2 list (nothing written). The Director allows exactly these, no wildcard: turnover rates, and a copy of an already listed note. Conditions: the blind audit recomputes the 12 hot-tail rates from throughput_c1 with AF weights and hotCycleShare unchanged; rows/5/note equals capacityFadeAnchor/note; the rerun diff has 0 leaves outside the list; any further unlisted leaf stops.
- seasonalLife/hotTail/selected/afWeightedRate
- seasonalLife/hotTail/selected/flatSensitivity/0/rate
- seasonalLife/hotTail/selected/flatSensitivity/1/rate
- seasonalLife/hotTail/selected/flatSensitivity/2/rate
- seasonalLife/hotTail/observed/afWeightedRate
- seasonalLife/hotTail/observed/flatSensitivity/0/rate
- seasonalLife/hotTail/observed/flatSensitivity/1/rate
- seasonalLife/hotTail/observed/flatSensitivity/2/rate
- seasonalLife/hotTail/allYear/afWeightedRate
- seasonalLife/hotTail/allYear/flatSensitivity/0/rate
- seasonalLife/hotTail/allYear/flatSensitivity/1/rate
- seasonalLife/hotTail/allYear/flatSensitivity/2/rate
- officialDisclosureCorrelation/rows/5/note

Renumbered 2026-12-31 from M1004 to M1007: a parallel session merged its own M1004 first and holds M1005.

Renumbered 2026-12-31 from M1006 to M1007: the parallel session merged its own M1006 first.
