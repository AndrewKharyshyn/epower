# M1027 (audit 2026-12-31, new analysis 3): censored input-limit map and limit utilisation

Rev 0, 2027-01-01, before any result of this analysis. Descriptive, not for display, no dashboard or payload change. Already seen (disclosed): `S.bmsPowerMap` (M657/M658: ladder by mean pack temperature), `S.headroomUtilization`, and the audit's note that the input limit is at its ceiling in most minutes above 20 C.

## Question
How far below its logged maximum does the BMS-reported input possible power sit, by coldest-probe temperature and state of charge, and how much of it does the logged charge power use? A register value (logged / app-calculated), never delivered or physical power, never capability. The channel covers generator charging and regeneration together.

## Data
Conventions of `analyses/M657_spec.md` Rev 1.2 section 2 (unit conversion through `_hdrm_pp_series`, eras, canonical-clean drives, SoC and probe pairing within 5 s, time weight, I and V within 2 s), with ONE declared change: temperature is the **coldest** of the probes (minimum, not mean).
Analysis unit: per drive, per cell (coldest-probe 5 C bin x SoC band 40-55, 55-60, 60-66, 66-72, 72-100): the time-weighted median limit, mean coldest probe, mean SoC, seconds. Censored if the median is at or above 63.70 kW (the logged maximum flag).

## Estimates
1. **Per cell (primary, no model):** share of units censored (time-weighted) and, where that share is below 50 %, the median of the units (the censoring does not affect a median below the flag). Otherwise "at the logged maximum". Support: 10 drives on 5 days and 600 s; effective days < 10 = exploratory.
2. **Smooth map (secondary):** right-censored normal (Tobit) regression of the unit limit on a natural spline of coldest probe (knots 5, 15, 25 C) and of SoC (knots 55, 65, 72 %), weights 1 / units of that day; fitted per era (kW era primary, since only it has cold; hp era reported if it converges and has at least 100 uncensored units). Evaluated at temperature 0, 5, ..., 35 C and SoC 57.5, 63, 69 % where the cell of (1) is supported. The fitted latent median is printed only where it is below 63.70; above it only "at the logged maximum" (no extrapolated value). Check: predicted versus observed censored share per supported cell; if they differ by more than 0.15 in any cell, the map is marked "misfit" there.
3. **Utilisation (input only):** samples with logged charge power I x V > 0.1 kW paired as in M657: ratio charge power / reported limit, per coldest-probe bin and era: time-weighted median, 95th percentile, share above 0.8 and above 1.0. A ratio above 1 is a pairing or register property, not an overload claim.

## Uncertainty
Calendar-day clustered percentile bootstrap, seed 42, 4000 draws (cells: the cell's own days; Tobit: refit per draw, dropped draws counted).

## Not claimed
Degradation, capability, that the limit bound the demand, a causal temperature effect, any cross-era temperature contrast.

## Checks
Known-answer test (planted censored regression recovered; all-censored cell prints no number; coldest probe used). Blind audit; Director decision.

## Rev 1 (2027-01-01, before any result): Director review applied
1. Share censored and median use the **same weights**: unweighted drive units (a unit needs at least 60 s in the cell); the median is printed only if the share is below 50 %. Sensitivity: the M657-style time-weighted sample median and share; a disagreement of class (number against "at the logged maximum") is flagged.
2. **The censored (Tobit) regression is dropped** (recorded deviation from the audit item): it would print only where estimate 1 already gives a model-free value, above the ceiling it rests on normality, and a saturated byte against a design cap is not identified. Its known-answer test is dropped.
3. Coldest probe: every probe the drive logs needs a valid reading within 5 s, otherwise the sample is dropped and counted. The time share that changes 5 C bin against the probe mean is reported.
4. Cells per era, never pooled; seconds at SoC below 40 % are listed.
5. Intervals resample the cell's own days; a bound at or above 63.70 prints "at the logged maximum"; zero width is flagged degenerate; more than 1 % dropped draws is not estimable.
6. Utilisation uses the same support floors; samples with limit at or below 0 are excluded and counted; results are split by limit at the maximum / below it. At the maximum the ratio is an upper bound if the byte saturates; below it is selected on the outcome. Zero exceedances print "none observed".
7. Seen before: 70 to 91 % of time at the maximum by era, utilisation maximum 1.171, the M658 exceedance shares. New here: coldest probe, coarser SoC bands, utilisation by temperature.
8. Output `analyses/M1027_result.json` with the master MD5.
