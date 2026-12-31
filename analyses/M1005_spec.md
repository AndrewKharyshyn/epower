# M1005 spec (M998 audit W3): additive figures from existing data

Status: Rev 2 (Director review of Rev 1: revise; all required changes taken), written before any result. No master, raw or ML column change. No existing figure changes; every item is a companion beside the current one. Nothing here is article-bound.

Common: raw files via the pipeline's staged view; engine on = rpm > 400 (tools/engine_on_rule.py); samples outside `sample_bounds.py` set to missing; resampling unit = calendar day; percentile bootstrap, seed 42, 4000 draws; interval only with >= 7 days (5-6 low-cluster, < 5 point only). Every result carries n drives, n days.

## S1 Cell spread by current state
Question: does the logged cell-voltage spread trend differ between discharge, charge and low current?
- Pairs: as the master column (Vmax-Vmin, nearest within 300 ms), current as-of as the master does.
- Known-answer gate (stop on failure): per drive, P95 at |I| > 50 A reproduces cell_spread_loaded_p95_mv within 0.1 mV; current sign asserted (raw charge-positive: the integral of I over charge-state seconds is charge).
- States: discharge I < -50 A; charge I > +50 A; low current |I| <= 3 A (never called rest or relaxed).
- Per drive and state: P95 of spread; a drive enters a state with >= 20 samples. Population: the drives of the existing loaded-spread trend (canonical-clean, adjusted column non-null).
- Model per state: OLS of P95 on elapsed months, drive mean pack temperature, median |I| of the state's samples (low current: no |I| term, so its adjustment differs from the other two, and the page says so). Estimate: months slope, mV/month, day-clustered CI.
- Contrasts (discharge minus charge, discharge minus low current): both states refitted on the same paired drives, same bootstrap draws. Both are exploratory, no multiplicity adjustment.
- Cadence strata (tools/cadence_regime.py) are contiguous date blocks: report drives, days and month span of each; under 7 days or not estimable = "not established". No cadence-effect claim; months are confounded with season.
- Reading rule: a difference is stated only if the paired contrast CI excludes 0 pooled AND has the same sign in both strata; otherwise "no difference between states is established". Never imbalance, degradation or health wording.

## S2 Driving hours without a temperature band (no new analysis)
The existing driving hours are already assigned per I/V interval to the nearest T1 sample within 10 s (tools/exposure_vector.py). Only the existing keys parkedTimeBudget.B1.drivingUnbandedCleanHours and drivingExcludedDrivesHours are shown as an "unknown" line under the table. No computation.

## S3 Engine-start rate with a supported off interval
- Companion to `engineStartRate` (detector, denominator and record figure unchanged): an onset is supported only if each of the 3 grid seconds before it has a raw rpm sample at most 2 s old, all <= 400. Sample age comes from the raw rpm timestamps, not the forward-filled grid.
- Failures are split: observed rpm > 400 in the window / no fresh sample / window starts before the log.
- Report: "onsets with a supported off interval" per 100 km (all, warm, shoulder, cold) with CI, the failure shares, and the same by cadence stratum. Never "corrected" or "true" rate. Sensitivity: 5 s window.

## S4 Counting methods in one table (new script-written per-km leaves, no new estimator)
| Method | Value source | km |
|---|---|---|
| Charge throughput / 2x5 Ah (record rule c1; r0 beside) | throughputRule.c1.fceRated, .r0.fceRated | drives with sidecar pairs |
| Energy / 2x2.1 kWh (CAP_KWH verified:false) | sum of master `fce` (= gtc/2) | drives with that value |
| SoC rainflow, depth-weighted | meta.rfEfcSum | drives with rf_efc |
| Standard EFC (discharge) | metricConvention.efcStandard | its own drive set |
Each value is divided by the km of its own drive set. FCE, standard EFC and rainflow-EFC stay separate and named. No rounded literal, no forecast or remaining budget.

## S5 Net energy with the closure term
- Sign as the master `net_draw_kwh`: discharge minus charge. Raw net and closure-term-adjusted net on drives with paired V and I.
- The term is solved to close the SoC ledger, so the adjusted net equals about 2.1 kWh x SoC change by construction: the page says so, and that it is not independent evidence, not a round-trip efficiency; CAP_KWH is verified:false.
- Band: the day-clustered 95 % CI of the term propagated through the integral of V dt (sampling uncertainty of the term only); the existing capacitySensitivity range is shown beside it.
- Accept (arithmetic only, not validity): |adjusted net at the point term - sum of master net_draw_kwh_corr2p| <= 1 % of the sum of |offset_2p_kwh_removed|; otherwise stop.

## Drop rule
An item that fails its accept test or its blind audit is left out with the reason recorded; the others proceed.

## Ingestion
S1, S3, S4 and S5 are produced by scripts registered as ingestion stages so they refresh with new drives; S2 binds to existing keys.

## Deviations (recorded after the result, Director decision)
- S1: the premise that the cadence strata are contiguous date blocks is false (they overlap); the page says so.
- S1: the reading rule is met for discharge minus low current, but the slow-stratum interval includes zero; the page prints both strata.
- S3: warm, shoulder and cold companion rates are in the payload and are not printed in the text.
