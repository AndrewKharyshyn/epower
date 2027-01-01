# M1013 spec: day-clustered intervals for the turnover-per-km figures (pre-registered, no interval computed yet)

## Why
M1009 fixed the pairing of the turnover-per-km ratios but left them as point estimates. The project rule asks for a CI and n on every reported estimate.

## Estimand
Ratio of sums, estimated turnover counts (GTC, from logged current, assumed 5.0 Ah basis) per logged km, over `drive_master.csv`, in the exact populations of the published points (no point value may change):
1. Planning classes of `_audit_observed_mix`: city, mixed, highway (mixed_highway + highway). Class intensity = sum(gtc) / sum(distance_km) over drives of the class that carry a turnover value.
2. `observedGtcPerKm` = sum over classes of class intensity x class distance share of ALL typed drives (with and without a turnover value).
3. `selectedGtcPerKm` = the same intensities with the fixed 40 / 10 / 50 weights (weights not resampled).
4. `intensityInflationPct` = (selected / observed - 1) x 100.
The published formulas are reused; the script must reproduce each published point exactly before drawing any bootstrap sample.

## Method
Percentile bootstrap, calendar day as the cluster, seed 42, 4000 draws, 2.5 / 97.5 percentiles. One joint resample of all days per draw: every quantity above is recomputed from the same draw, so the interval of the inflation figure keeps the dependence between selected and observed. A draw in which any class has no paired km is discarded and counted.

## Support
Each class reports paired drives, days and km. A class under 10 paired days gets no interval (`supported:false`), and then observed, selected and inflation get none either.

## Sensitivities (reported, never replacing the primary)
- Leave-one-day-out range for the four quantities (a single long day can dominate the highway class).
- The same bootstrap with ISO week as the cluster (day-to-day dependence from trips).

## Reading
The interval describes day-to-day sampling variation of the logged drives only. It does not cover the assumed capacity, the current sensor, the choice of scenario weights, season composition or future use. No test and no significance wording. Falsifier for the display: if a published point lies outside its own interval, or the discarded-draw share exceeds 1 %, nothing is displayed and the Director decides.

## Output and display
`arrays['turnoverIntensityCI']` (new block; no existing key changes), written by the builder, checked by `semantic_gate.py` (recomputed points; lo <= point <= hi). Display: in the "Selected versus observed drive mix" paragraph, the observed and selected intensities and the inflation figure gain "95 % interval, calendar days resampled, n drives / n days", bound to the block. Not an article figure.

## Audit
Blind `analytical-auditor`: claim + `drive_master.csv` only.

## Rev 2 (Director review: go-with-changes; all applied before any interval was computed)
- C1 basis: the published figures use the rated 5.0 Ah reference (documentary), not master `gtc`: gtc = (ah_throughput / 5.0).round(4) from `throughput_c1.csv`, as `tools/exposure_frame.py` does. This replaces "assumed 5.0 Ah basis" above. The blind auditor gets both files.
- C2 population: `ens_outlier_v2`-clean drives of the four typed classes. The resampled days are the days of that set, including days with only unpaired drives (they move the shares). n is reported for all typed drives (shares) and paired drives (intensities).
- C3 reproduction: published points must match at published rounding (5 dp; inflation 0.1). The bootstrap works unrounded; lo <= point <= hi is checked unrounded.
- C4 support: floor of 10 paired days kept. It is not blind: class day counts were published by M1009. Each class also reports km-weighted effective days (sum km)^2 / sum(km^2); any class under 10 makes that class and observed, selected and inflation "exploratory".
- C5 wording, fixed now: if the day or the ISO-week inflation interval includes 0, the sentence "runs X % hotter" becomes "point estimate X %, interval includes zero". If the week interval is more than 1.25 times as wide as the day interval, both are shown. The leave-one-day-out range is shown if it changes the sign of the inflation figure.
- C6 display: the interval is bound in the "Selected versus observed drive mix" paragraph and in the "Driving-mix bias" paragraph. `turnoverPairing.rule` no longer says "no interval" (the one exception to "no existing key changes"); the capacity-reference note is checked for the same claim.
- C7: nothing is displayed if any published point is not reproduced. The gate recomputes the points from the sidecar, not from master `gtc`.
- Limits to state: excludes the capacity reference, current offset and season mix; drives without a turnover value are assumed to run at their class intensity (untestable); convenience sample of one driver's logging.
