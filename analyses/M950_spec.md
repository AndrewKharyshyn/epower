# M950: throughput integration rule (pre-registered spec, Rev 0)

Status: Rev 1 (Director review of Rev 0: revise, nine changes applied; no second review needed), written before any M950 code computed a value. The owner decides the headline rule.

## 0. Disclosure
Not blind. The self-audit of 2026-12-22 (item N1) already showed: the released rule falls when logger samples are thinned and a sample sum of |P| dt does not (every 4th drive: 501.2 / 485.4 / 464.8 against 521.6 / 521.8 / 516.8 kWh at stride 1 / 2 / 4); full corpus about 2,222 against 2,133 kWh. `integrationScenarios` B1 (M420) already shows the left-hold value. No threshold below was chosen from an M950 result.

## 1. Question and estimand
Estimand: gross battery throughput, the time integral of |P(t)|, P = terminal current times voltage, over logged intervals (step cap 5 s), from samples about 0.8-1.5 s apart. The signal between samples is not observed, so no rule is "true"; the question is which rule has the smaller bias under stated conditions. Net energy is not in question.

## 2. Rules (same I/V alignment, 1500 ms, and same 5 s cap for all)
- **R0** (released): P linear between samples, sign-changing intervals split at the zero crossing.
- **C1** (candidate): trapezoid of each direction separately, discharge = d(max(p0,0)+max(p1,0))/2, charge likewise; gross = trapezoid of |P|. Differs from R0 only on sign-changing intervals. Net = discharge - charge is identical to R0 by construction (checked per drive to 1e-6 kWh).
- **H** (sensitivity, = M420 B1): left hold.
- **D** (sensitivity): C1 with a current deadband |I| < 0.5 A, 1 A, 2 A set to zero.
C1 >= R0 on every interval. If samples are instantaneous, noise-free and taken at times unrelated to the signal, C1 and H are unbiased by construction for any signal shape. Clean T1 cells and C1 in T2 therefore check the code and are not evidence for C1. The evidence is the size of R0's bias, the noise bound, and the behaviour when the assumptions fail.

## 3. Tests
**T1 synthetic known answer** (truth = integral of |P| on a 10 ms grid; 200 seeded repetitions of 30 min each; sampling interval 0.8, 1.1, 1.5 s with uniform jitter of 20 %):
signals: Ornstein-Uhlenbeck power with correlation time 1, 3, 10 s; random step pulses (holding time exponential, mean 2 and 8 s). Each: clean; with Gaussian current noise and quantisation measured in T3; with a first-order sensor filter of 0.5 s. Signed mean and SD of P, and the share of sign-changing intervals, are matched to the corpus by cadence stratum; the achieved share is reported. Added signals: smooth ramps (knots 5 and 15 s) and a band-limited signal. Added non-gating cells: samples that are averages over the preceding 0.5 s and 1 s; sampling interval correlated with |P|. Truth is always the unfiltered, noise-free signal. Report bias, its Monte Carlo standard error (repetitions increased until <= 0.05 percentage points) and per-repetition RMSE.
**T2 thinning** on fast-cadence drives (median sample interval <= 1.1 s): keep every k-th sample, k = 2, 3, all phases averaged; report rule(k)/rule(1) pooled (ratio of sums) with a day-clustered bootstrap 95 % interval (seed 42, 4000 draws). Thinning tests cadence invariance, not truth. A thinned step has the sum of its original capped steps as duration; the 5 s cap is not applied again. Averaged over all phases, C1 is then invariant apart from end effects, for noisy data too. The outcome was largely known (section 0).
**T3 noise**: q = current quantisation step (smallest frequent nonzero difference); sigma = max(1.4826 x median |successive difference| / sqrt(2), q / sqrt(12)), from consecutive samples <= 2 s apart, both with engine off (rpm <= 400) and speed 0. Report the share of zero differences and repeated values. Sigma is a standstill estimate, not an upper bound: noise under load may be larger. Rectification = sum over observed samples of E|x+e| - |x|, e ~ N(0, sigma), evaluated at |x| = max(|x_obs| - 2 sigma, 0) because observed values already contain noise, and repeated with 2 x sigma. Reported in kWh and in % of C1 throughput.
**T4 corpus**: per drive R0, C1, H, D on raw/ (M366), same drive set as the energy Monte Carlo; totals of throughput, discharge, charge, GTC, FCE; share of the C1-R0 difference; share of intervals that change sign; C1/R0 by cadence stratum (split 1.1 s), by month and by thermal class. R0 must reproduce the master per drive within 0.0005 kWh, otherwise stop. Totals and ratios carry day-clustered 95 % intervals and n (drives, days).

## 4. Recommendation rule (advice to the owner; the owner decides)
Recommend C1 as headline only if all hold:
1. T1, clean and noisy cells at 0.8, 1.1 and 1.5 s: |bias(C1)| <= |bias(R0)| + 0.1 percentage points everywhere, and smaller by more than 2 Monte Carlo standard errors of the paired difference in every OU and step-pulse cell;
2. T2: code check, |C1(k)/C1(1) - 1| <= 0.5 %; a failure stops the run. R0's departure is reported, not gating;
3. T3: the bound at 2 x sigma is <= 1 % of throughput and below half of the corpus C1 - R0 difference (break-even: above half, R0 may be the closer rule);
4. T4: R0 reproduction passes and net is unchanged.
If only 3 fails, recommend keeping R0 with both shown. D is never a headline candidate: a deadband also removes real low-power throughput, and choosing its width after the result is tuning. Otherwise recommend keeping R0 and showing C1 beside it. In every case the wording is "rule-dependent under the instantaneous-sampling assumption"; both values are stated with their rules; neither is called measured, true or corrected, and R0 is not called a defect.

## 5. Dependent keys
A script lists every master column and payload key computed from gross throughput, gross discharge or gross charge (GTC, FCE and its aliases, per-distance throughput, Monte Carlo, `integrationScenarios`, capacity-reference tables, records), and every other script that integrates with the R0 split (`energy_mc_precompute.py`, `tools/integration_scenarios.py`, `tools/common_support.py`), as `analyses/M950_dependents.json`; including charge by engine and torque state, charge fraction, the regeneration share of charge, and any ML feature or `ens_outlier_v2` input derived from throughput. This is the scope of a later switch.

## 6. What M950 does not do
No change to `drive_master.csv`, payload, dashboard or ML columns; no `run_pipeline()`; `ens_outlier_v2` unchanged. Per-drive parallel values go to `analyses/M950_drives.csv`. A switch of headline is a separate milestone after the owner's decision, never shared with an ingestion.

## 7. Limits
Instantaneous sampling is an assumption about the logger and BMS that cannot be verified here; if the BMS reports averaged current, every rule is biased low. The logs cannot distinguish instantaneous from averaged current. A pass supports C1 only conditionally on instantaneous sampling; under averaging both rules are expected to be biased low, R0 more so. Synthetic signals do not reproduce the pack's true spectrum. Current offset is not addressed (M960). One vehicle, one logger.

Outputs: `tools/m950_integration.py`, `tests/synthetic/test_m950_integration.py`, `analyses/M950_result.json`, `M950_drives.csv`, `M950_dependents.json`, audit, Director decision.
