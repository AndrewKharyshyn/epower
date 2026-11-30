# M812 spec: pooled fuel figure for fuel-logged trips of at least 2 km, shown as a finding on the Summary (roadmap F2; audit section 1 Fuel row and section 4 fuel headline)

Rev 1. Committed BEFORE the figure exists in the payload. Author: main session (Sonnet). New headline figure: needs a Director review of this spec, a blind audit of the result and a Director decision before the Summary shows it. No article use (article rule of CLAUDE.md stays: Opus audit plus the owner's sign-off).

## 0. Verified state and disclosure
- `S.fuelAnalytics.fuel01.bands` are 0.5-2, 2-5, 5-10, 10-20 and 20+ km; `fuel01.pooledAll` is the pooled L/100 km for all eligible trips of at least 0.5 km (day-clustered, ratio of sums, `tools/fuel_analytics.py` `ratio_ci`, seed 42, 4000 draws, interval only with at least 7 distinct days). No pooled figure exists for trips of at least 2 km. The per-trip rows needed are carried in `fuelAnalytics.trips` (448 rows: `id`, `day`, `km`, `V_cnt`, `V_int`, `durationS`, `dSocPp`, `startCoolant`, `tempBand`, `cohort`, `gap`, `hashPass`, `reset`).
- Fuel is logged / app-calculated (Car Scanner ELM OBD2): never "measured". The rates are not SoC-corrected; SoC change confounds short trips (`fuel01.limits`). Fuel logging begins in August in this corpus.
- The audit's headline wording uses "typical"; the repository wording ladder forbids it. The lead uses "pooled" and "middle half of trips".
- Disclosure (pre-registration honesty): while sizing this spec the author counted the eligible rows (338 trips of at least 2 km without a reset, 85 calendar days) and saw a provisional pooled value. The eligibility rule, the sensitivities and the thresholds below were fixed from the existing `fuel01` rules and the 2 km audit wording, not tuned to that value; the figure that counts is the one the script writes.

## 1. Estimand and population
- Population: fuel-logged trips that are eligible under the `fuel01` rule (ELIG-A, no counter reset, canonical-clean) with `km >= 2.0`.
- E1 (primary): pooled rate = 100 x sum(`V_cnt`) / sum(`km`) over eligible trips (L/100 km), counter delta as the fuel quantity.
- E2 (descriptive): the per-trip rate distribution, unweighted: 25th, 50th and 75th percentile of 100 x `V_cnt` / `km`, with the day-clustered interval on the median only.
- Unit of resampling: calendar day (trip start date, `day`); day-clustered percentile bootstrap, seed 42, 4000 draws; ratio of sums resampled by day (the `ratio_ci` function). Interval only with at least 7 distinct days (5 to 6: low-cluster, fewer: points only), as in `fuel01`.
- Every estimate carries n trips, n days and the first and last trip day.

## 2. Sensitivities (pre-registered; carried in the block, not on the Summary)
S1 fuel quantity = rate integral `V_int` instead of the counter. S2 threshold 1.5 km and S3 threshold 2.5 km. S4 exclude trips with `gap = True`. S5 only trips with `hashPass = True` (sha256-verified originals). S6 warm-cohort trips only (stratum, descriptive; no contrast is drawn). Each reports estimate, interval, n trips, n days.
Decision rule: if any of S1 to S5 has its point estimate outside the primary 95% interval, the Summary does NOT show a single figure; it shows the range of the sensitivities with the sentence that the figure depends on the choice, and the milestone goes back to the Director. A first-pass equivalence is not claimed.

## 3. Method and delivery
- New script `tools/m812_fuel_headline.py` (utf-8 file IO) reads `summary_arrays.json` `fuelAnalytics.trips` (carried leaf, no raw file read), reuses `ratio_ci`/`dayboot` from `tools/fuel_analytics.py`, and writes `fuelAnalytics.headline2km` by an additive one-leaf splice with a deep diff (template `tools/m808_splice.py`; it refuses if the diff lies outside the new leaf). Provenance in the block: master MD5, script sha, spec hash, the eligibility string and the sources of the per-trip rows. At the next ingestion the leaf is re-spliced after the `fuelAnalytics` refresh (`docs/open_items.md`); folding it into the builder is a later tooling change.
- Known-answer tests: (a) a synthetic table with a hand-computed ratio and its own bootstrap seed; (b) the same function applied with threshold 0.5 km reproduces `fuel01.pooledAll` (estimate, interval, n trips, n days) from the same rows; (c) the pooled value equals the km-weighted combination of the four bands that lie above 2 km (a consistency identity on the same rows).
- Blind audit (`analytical-auditor`, Sonnet, high): claim and data path only; reproduce E1 for the threshold-2 km set from the raw drive files (counter delta per trip) and the day-clustered interval.

## 4. Display (after the audit and the Director decision)
One finding on the Summary lead (`SummaryLead`), under the existing structure (no guide, no jump list; owner 2026-11-29): "Fuel-logged trips of at least 2 km used a pooled {est} L/100 km ({ci}; {nTrips} trips on {nDays} days, {firstDay} to {lastDay}). Half of these trips used between {p25} and {p75} L/100 km. Fuel is logged / app-calculated and not SoC-corrected." Every figure binds to `S.fuelAnalytics.headline2km`. Status label and the link into the Fuel tab to the Director. The Fuel tab itself is unchanged.

## 5. Accept / reject / falsify
Accept for display: the audit reproduces E1 within its day-clustered interval half-width of the script value (and the interval within sampling error), the known-answer tests pass, at least 7 days, no sensitivity point outside the primary interval (section 2). Reject: any of these fails, then the lead shows nothing new and the result goes to the Director. The claim would be falsified by an interval that excludes the pooled all-trip figure of `fuel01` in a way the band table cannot explain.

## 6. Out of scope
Fuel cost (rejected, FUEL-13), a stationary-fuel caption (own item), SoC correction, any new Fuel-tab chart, the article, the Ukrainian companion.

## 7. Questions for the Director
1. Is the 2.0 km threshold and the sensitivity set right, and is the stop rule (range instead of a single figure) the right response to disagreement?
2. Median with a day-clustered interval plus unweighted quartiles: is that the right descriptive companion, or should quartiles be km-weighted or dropped?
3. Display: which status label on the lead (derived, limited?), where it sits among the existing lead findings, and the exact wording ("pooled", "middle half of trips").
4. Carried splice now and builder integration at the next ingestion, or builder integration inside this milestone?
5. Is the disclosure in section 0 sufficient, or must the eligibility rule be re-registered?
