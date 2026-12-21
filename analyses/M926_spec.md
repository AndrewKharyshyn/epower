# M926 spec Rev 1: fuel-trip eligibility and distance at full resolution (pre-registered; no result exists at the time of writing)

Roadmap `docs/roadmap_m916_audit.md` row 8 (audit M916, section "Rounding is a selection rule"; precision row "metres before filtering"). Depends on M920 (the `distance_source` backfill, merged). Method change: escalates to the Director; any figure for the article needs the Opus audit and Andrii's sign-off (not requested here). Language: "logged / app-calculated" fuel counter and rate, never "measured"; "full-resolution distance basis", never "corrected".

## 1. What exists and what is missing (current tree)

- `tools/fuel_analytics.py` (M337, stage after the fuelContract post-pass) builds `fuelAnalytics`. Trip distance `km` is the master `distance_km`, which is the odometer end minus start rounded to 0.1 km (`distance_source = odo_endpoint` in 877 of 878 rows; one `trip_meter` row, the 2026-09-06 counter reset).
- The FUEL-11 primary set is `km >= 2` on that rounded value, counter delta from the app-calculated fuel counter, reset trips excluded, canonical-clean. M812 pools it as `sum(V_cnt)/sum(km)*100` with a day-clustered interval.
- The raw files carry two distance channels (trip meter and total odometer) at a per-file resolution that varies by export (probe of five files: steps of 0.1, 0.01 and about 0.0005 km). The master keeps neither at full resolution, so the 2 km cut is applied to a rounded number and its side is decided by rounding for some trips.
- Missing: (a) a per-drive full-resolution distance; (b) a count of trips whose side of 2 km changes; (c) the pooled fuel rate on the full-resolution selection and denominator; (d) an explicit regression case for the 2026-09-06 reset.

## 2. Estimands (declared before any result is read)

All per drive, from `raw/` (sha256-verified originals), canonical-clean (`ens_outlier_v2` and `ens_invalid` not True, eligibility.py).

- D_fr (full-resolution trip distance, km): sum of the non-negative successive differences of the raw trip-meter channel over its valid samples. Where that channel is absent, the raw total-odometer channel by the same rule. A negative step beyond the channel resolution is a reset: it is not summed (the segment before and after it are summed separately) and the drive is flagged `reset`. `last minus first` is reported beside it (sensitivity D_lf).
- D_odo (cross-check): max minus min of the raw total-odometer channel. |D_fr - D_odo| distribution reported; a drive above 0.05 km is listed, not dropped.
- Resolution class per drive: smallest positive step of the distance channel, binned {0.1, 0.01, finer}, counts by class and cadence stratum (`cadence_regime.csv`).
- Side change: trips whose side of 2 km differs between master `distance_km` and D_fr (count, list with dates, median and p95 of |D_fr - distance_km| over all drives with both).
- Fuel volume V_cnt: last valid minus first valid of the app-calculated fuel counter (as in M337). Usable counter: at least two numeric values and `max > min` ("positive counter"); usable rate: any positive value (ELIG-A of the fuelContract).
- Rate: L/100 km = 100 * sum(V_cnt) / sum(km), ratio of sums, per-trip rates are not averaged.

## 3. Primary and sensitivity

Primary (P): trips with usable counter and usable rate, no reset, canonical-clean, D_fr >= 2 km; rate = sum(V_cnt) / sum(D_fr) * 100.

Matched decomposition (all on the same code path, reported side by side, none displayed as "the" figure alone):
- L (legacy, reproduction): master `distance_km >= 2`, denominator master km. Must reproduce the current `fuelAnalytics` primary set (trip count, day count, pooled L/100 km, interval) exactly.
- S (selection only): selection by D_fr >= 2, denominator master km.
- N (denominator only): selection by master km >= 2, denominator D_fr.
- P (both).
Differences P - L, S - L, N - L reported with the day-clustered paired interval (same resampled days for both arms).

Sensitivities (labelled, never primary): flat-counter cases (counter present but flat, rate positive; the audit names two) included with V_cnt from the integrated rate on the 5 s capped basis; D_lf instead of D_fr; threshold 1.95 / 2.05 km on D_fr; the rate-integral variant (the existing 5 s cap, plus the 2 s and 10 s caps already in the module) on the P trips with D_fr; each of the three resolution classes alone; fast-polled and slow-polled strata separately (no contrast, B6 stays failed).

Regression cases that must hold and are asserted by the test: the 2026-09-06 reset trip (`20260906_122920`, `distance_source = trip_meter`) is flagged reset and excluded from P in both L and P; a synthetic toy trip with a counter reset mid-trip; a toy trip whose rounded distance is 1.96 and full-resolution distance 1.96 (stays out) versus 1.96 rounded and 2.04 raw (crosses).

## 4. Intervals and unit

Calendar day is the only resampling unit (owner rule, no week clustering). Day-clustered percentile bootstrap, seed 42, 4000 draws, ratio of sums via the existing `ratio_ci`; every estimate carries trips, drives and days. Support: at least 7 days for an interval, 5 for a low-cluster interval, else points only (existing M337 rule). Side-change counts and distance differences are descriptive (no interval).

## 5. Reproduction layer R (internal; stop above 1 % mismatch or any difference in L)

- R1: L reproduces `fuelAnalytics` (`fuel11PrimaryTrips`, pooled L/100 km, day count) exactly.
- R2: master `distance_km` equals D_odo rounded to 0.1 km for every `distance_source = odo_endpoint` drive (tolerance 0.05); mismatching drives are listed.
- R3: for the five probed files the resolution classes match the probe.
Stop and return to the Director if R1 differs or R2 fails for more than 1 % of drives.

## 6. Known-answer targets for the blind audit only (never typed into the repo)

The audit document (M916 section "Rounding is a selection rule" and the fuel ledger row) gives targets for the side-change count, median and p95 of the distance difference, the qualifying-trip count and the pooled rate under its own selection. They are held in the audit brief, not in code or payload. The blind auditor gets the claim wording and the data path only and reproduces: side-change count, qualifying-trip count and pooled rate on P, and the resets handling. Disagreement with the external audit's number is reported as a method difference (its trip definition may differ), never tuned.

## 7. Display (beside, never replacing)

Payload block `fuelTripEligibility` (additive, key and stamp only; other keys byte-identical). The Fuel tab gets one compact table below the existing FUEL-11 view: rows L, S, N, P with trips, days, pooled L/100 km and interval; one sentence naming the number of trips that change side of 2 km and the median and p95 distance difference; a resolution-class table. The legacy view stays as is. Wording: "full-resolution distance basis", "logged / app-calculated fuel counter", "the fuel counter is not an external calibration" and "not cleared for the article". Flat-counter trips appear only as a labelled sensitivity row. Language-gate rule `M926-fullres-wording`.

## 8. Implementation and gates

`tools/fuel_trip_fullres.py` (`--check` writes `analyses/M926_result.json`, `--splice`); per-drive sufficient statistics cached in git-ignored `probe_cache/` keyed by raw sha256 and extractor source hash; ingestion stage `fuel_trip_fullres` after `fuel_analytics`; STAMP_POLICY kind regen; `delta_report.py` reading for P and the side-change count; test `tests/synthetic/test_m926_fuel_fullres.py` (toy kernels, reset, side change, ratio of sums, paired decomposition) and `test_m926_fuel_view.js`; every Python `open` with `encoding="utf-8"`. Gates: master MD5 unchanged (`eb7eeecf...` at the start), isolation diff (only the new key and stamp), `ci_local`, `release_check`, semantic gate, blind audit, Director decision.

## 9. Falsifiers

- If R1 does not reproduce, the full-resolution path is not trusted and nothing is shown.
- If D_fr and D_odo disagree for more than 1 % of drives beyond 0.05 km, D_fr is not a single quantity and the table is not shown (payload only).
- If the P minus L difference is inside a 0.01 L/100 km band and no trip changes side, the finding is "rounding does not matter here", recorded and shown as such.
- If the interval of P minus L excludes zero, it is reported as a basis difference, never as a correction of the legacy figure.

## 10. Rev 2 (Director review of 2026-12-21: go-with-changes; all applied before any code or result)

1. **D_fr kernel.** Per segment, D_fr is the sum of increments of the running maximum of the valid samples of the trip meter (a fall of at most the tolerance is held, not summed, and counted as `heldDrops`). Reset rule per channel, declared numerically: a fall larger than max(5 x channel resolution, 0.05 km) starts a new segment (segment start = the first sample after the fall; the new segment's running maximum restarts from that sample), and the drive is flagged `distReset` with the number of segments. Channel resolution = the smallest positive step of the valid samples of that channel in that file. This replaces "sum of every non-negative difference" (jitter at about 0.0005 km would inflate it). D_lf (last minus first) stays a sensitivity.
2. **Channel provenance.** Per export the report states whether the trip meter reaches the file as its own logged channel or only by the app (not knowable from the file: stated as "logged distance channel, origin not established"); wording "logged / app-calculated distance" unless the origin is established. Report the median signed D_fr minus D_odo and the ratio sum(D_fr)/sum(D_odo) with a day-clustered interval, by resolution class. A systematic offset is called a "distance-channel basis difference", and N and P then describe a change of distance definition as well as of rounding; the table says so.
3. **Resolution-aware tolerance.** The cross-check tolerance is tol = res_trip + res_odo + 0.01 km per drive (not 0.05). Resolution is reported for each channel separately. A drive whose trip-meter resolution is 0.1 km (or whose only channel is the 0.1 km odometer) is labelled "not full-resolution" and stays in P with that label and counted per class; a sensitivity drops them. Falsifier 2 uses the per-drive tolerance.
4. **Two resets.** The legacy fuel-counter reset flag (`minDecrease` on the fuel counter, M337) is unchanged and defines L. The new `distReset` (distance channel) is a separate flag; S, N and P exclude a trip when EITHER flag is set; both counts and their overlap are reported. Verified on disk before this revision: for `20260906_122920` the trip meter runs 0 to 0.443 km without a decrease and the fuel counter has no decrease; the drop is in the total-odometer channel (-2.94 km), so the legacy fuel-counter rule does NOT flag it and the trip meter is the reason the master row reads `trip_meter` at 0.44 km. The regression case therefore asserts: legacy flag false, `distReset` true for the odometer channel only, D_fr from the trip meter 0.443 km, below 2 km in every arm. A toy trip with a trip-meter reset and a toy trip with an odometer-only reset are added.
5. **Paired interval.** One bootstrap count vector over the union of the days of all four arms; an arm's absent day contributes 0 to its numerator and denominator; the paired differences (P-L, S-L, N-L, interaction P-S-N+L) use the same draws. L additionally keeps its own `ratio_ci` interval, which must equal `fuelAnalytics` for R1.
6. **Quarantine.** The distance channels go through the shared sample-level entry point (M919): range rule (non-negative, trip meter at most 2000 km, odometer at most 1,000,000 km) first, then a spike rule on the implied speed between successive samples (above 250 km/h, using the sample timestamps). Quarantined samples are set to missing with a reason code in the result (counts per file), never a dropped drive. D_odo uses the same filtered samples. Only the distance channels are in scope: bounds for the other channels need the owner-approved table (roadmap 5c).
7. **R3 probe files:** `20260611_215131`, `20260830_192834`, `2026-09-24_20-27-48`, `2026-11-08_11-49-25`, `2026-12-02_14-41-47` (resolution about 0.0006, 0.1, 0.01, 0.0004, 0.0005 km on the trip meter).
8. **Falsifier 3 reworded.** The 0.01 L/100 km band is a pre-declared review margin, not an equivalence bound: if |P - L| is below it the result is recorded as "no practical difference at this margin" and shown as such; otherwise the interval and the decomposition are shown as a basis difference. The audit already reports side changes, so no conjunction with side changes is used.

Optional items taken: a sensitivity with distance on the counter's valid window; D_fr is stored per drive in the result and the probe cache, never in the master; the spec hash goes into the CHANGELOG entry before the first run; the blind auditor is not given `docs/roadmap_m916_audit.md` (line 100 holds the targets); flat-counter rows are labelled as mixing the integrated rate with the counter, and the FUEL-12 dt-cap sign flip is named beside them.
## 11. Result, blind audit and Director decision (2026-12-21)

Result file `analyses/M926_result.json` (corpus MD5 unchanged, 878 drives, all with a raw file and a distance channel: 875 trip meter, 3 odometer fallback), audit `analyses/M926_audit.json`, payload block `fuelTripEligibility`, stage `fuel_trip_fullres` after `buffer_power_band`.

- R1 (legacy set reproduces `fuelAnalytics`): exact (430 trips, 107 days, 6.02179 L/100 km, interval 5.79976 to 6.34348). R3 (five probe files): found 5 of 5, trip-meter resolution 0.00061, 0.1, 0.01, 0.00044 and 0.00047 km.
- Arms (L/100 km, own day-clustered intervals): L 430 trips / 107 days 6.02179; S 416 / 107 6.00456; N 430 / 107 6.02252; P 416 / 107 6.00463 (5.78587 to 6.31738). Paired (one count vector over the union of days): P-L -0.01716 (-0.03988 to -0.00261), S-L -0.01722, N-L +0.00074 (-0.00069 to +0.00239), interaction -0.00067. The both-changed difference is above the 0.01 review margin and is shown as a basis difference (selection and distance definition), not a correction.
- Side changes at 2 km: 16 of 878 drives, all from above to below (14 are fuel-logged trips, hence 430 to 416); median |D_fr - master| 30 m, p95 78 m, max 0.1 km. The one-sided direction is structural: the master rounds to the nearest 0.1 km and the cut is inclusive, so only trips stored as 2.0 can lie below 2 km.
- Resolution classes of the trip meter: finer than 0.01 km in 696 drives, 0.01 km in 153, 0.1 km in 26 (labelled not full-resolution), 3 on the odometer fallback. Trip meter versus odometer: ratio of sums 0.9998 (finer), 1.0001 (0.01 km), 0.9996 (0.1 km); one drive beyond the resolution-aware tolerance (the 2026-09-06 odometer fall). Quarantine: 0 range and 0 spike samples on both distance channels. Trip-meter resets: 0 drives (`distReset` 0); the 2026-09-06 total-odometer fall (-2.94 km) is reported as an odometer-only reset.
- Sensitivities (descriptive): D_lf 6.00463; threshold 1.95 / 2.05 km on D_fr 6.00868 / 5.99370; rate integral on P with caps 2 / 5 / 10 s 5.99434 / 6.00833 / 6.00883; distance on the counter window 6.00483; resolution classes alone 7.08859 (0.01 km, 91 trips), 5.21816 (0.1 km, 26), 6.08942 (finer, 299), dropping the not-full-resolution trips 6.16385 (390 trips): composition-driven strata (season, route, cadence, period), no contrast drawn; cadence strata fast L 6.25265 / P 6.22792, slow L 5.50942 / P 5.50921; flat-counter inclusion adds 0 trips (definition in the payload; the external audit's two cases use another definition and are not reconciled).
- Blind audit (claim and data path only): ACCEPT. The auditor reproduced the side changes (16 down, 0 up; median 30 m, p95 78 m), the legacy and primary trip counts, rates and intervals (after correcting its own file-name day parse), the paired difference (-0.0172, interval -0.0399 to -0.0026, same as the tool), the 2026-09-06 case and the resolution classes (26 / 153 / 694 on its 873-drive clean set).

Deviations recorded: (1) R2 as pre-registered (master `distance_km` against the odometer maximum minus minimum rounded to 0.1 km, tolerance 0.05) FAILED at 217 of 877 drives (24.7 %, stop limit 1 %). The reference was mis-specified: the master distance is the difference of the separately rounded odometer endpoints. The run was not stopped; the stop was routed to the Director. The post-hoc diagnostic R2b (master against round(odometer last, 1) - round(odometer first, 1)) matches 868 of 877; the 9 misses are listed in the result and all have an endpoint at an x.x5 rounding tie. R2 stays recorded as FAILED. (2) `distReset` is judged on the channel that supplies D_fr; a fall in the other channel is reported separately and does not exclude a trip (clarification of item 4 of section 10). (3) The no-distance-floor sensitivity asked by the owner during the run was not pre-registered and is not part of M926; trips under 2 km are not discarded elsewhere (the FUEL-01 trip-length bands start at 0.5 km); a full-resolution 0.5 km row is a separate optional milestone.

Director decision: accept-with-changes; the four changes (R2 listing, distReset scope, flat-counter definition, descriptive labels) and the asymmetry sentence are applied. Wording: "full-resolution distance basis", "basis difference (selection and distance definition), not a correction", "logged / app-calculated"; never corrected, true or more accurate. Not cleared for the article (needs the Opus audit and Andrii's sign-off).
