# M903 spec Rev 1: does driver-recorded ambient add out-of-sample information about pack warm-up once the starting temperature is known?

Status: PRE-REGISTERED before any M903 result exists. Follow-up of M902 (Director ruling: the ambient versus initial-state split cannot be answered by Shapley decomposition because T_amb = T_start - gap0; the answerable form is a conditional increment of T_amb given T_start WITHOUT gap0). Auxiliary analysis: no dashboard change, no article figure (an article figure would need an Opus audit and Andrii's sign-off).

## 1. Estimand
DeltaR2_amb = R2_oos(base + T_amb) - R2_oos(base), where R2_oos is the day-blocked 5-fold out-of-sample R^2 of OLS on the warm-up change dT = T_end - T_start (mean of 4 pack sensors; T_start = median of first 3 readings, T_end = median of last 3), on the M902 population (381 drives, 139 calendar days, same eligibility and Rev 3.1 channel screening: |I| < 500 A, range screens, canonical-clean, duration >= 600 s).
- base = discharge I^2 rate, charge I^2 rate engine-off, charge I^2 rate engine-on, engine proxy (engine-on share, coolant mean/max, minutes to first engine-on), other (duration, speed mean, SoC mean, I sample period), T_start, park gap and its missing flag. NOT gap0 (it aliases T_amb with T_start).
- T_amb = driver-recorded ambient (mean of [start, end], or the scalar), the M902 definition.
- The T_end response is the same OLS evaluated against another total variance (M902 audit): DeltaR2 is reported for dT only; the identical out-of-sample error is stated, not re-estimated.
The estimate is model-derived and conditional on the linear specification; a positive result is a "predictive increment", never an effect, coupling or heat.
NOT BLIND to direction: the M902 results were seen (Shapley share of ambient on dT 0.006, unique 0.000 under the aliased partition). This spec is registered before any M903 number exists, but the author knows the M902 outcome; the blind audit must reproduce independently.

## 2. Method
- Path A (primary): OLS (standardised in-fold), day-blocked 5-fold CV. Point estimate = median DeltaR2 over 30 fold-assignment seeds (spread reported). CI = day-clustered percentile bootstrap (seed 42, 4000 draws; each draw resamples calendar days, refits both models on a fresh day-blocked 5-fold split of the resample).
- Path B (check, no CI): HistGradientBoosting (max_depth 3, 150 iterations, learning rate 0.05, min leaf 15), 20 fold-seed repeats, median and range of DeltaR2. Method disagreement is reported, not tuned.
- Pairing and leakage: both models (base, base + T_amb) use the SAME fold assignment in every repeat and every bootstrap draw; R2_oos is the pooled out-of-fold R2 (sum of squared out-of-fold residuals over the total sum of squares of the evaluated sample); a calendar day duplicated by the bootstrap stays in one fold (folds are assigned to resampled day labels); standardisation, imputation (median of park gap) and any clipping use training-fold statistics only.
- In-sample companion: coefficient of T_amb (dT per degC, cluster-robust by calendar day, HC1 within clusters) with 95 % CI and sign.
- Identifiability (reported beside the estimate): VIF of T_amb in the base + T_amb design, corr(T_amb, T_start), and the residual SD of T_amb given the base (degC) against the 1 degC logger quantisation. If VIF > 10 or the residual SD < 1 degC the result is labelled "weakly identified" and no coefficient reading is made (the out-of-sample increment is still reported).
- Power: bootstrap SD of DeltaR2 and the implied minimum detectable DeltaR2 (2.8 x SD) are reported, together with the equivalent change in out-of-sample RMSE (degC). If the MDE exceeds the margin (section 3), "negligible" is unattainable and the script says so before the decision line.

## 3. Decision rule (registered)
Equivalence margin delta = 0.01 R^2, anchored as one fifth of the M902 materiality threshold (0.05 R^2); fixed here, not tuned. A 95 % interval inside the margin is stricter than a TOST at alpha 0.05 (which uses a 90 % interval). Ordered rules (first that applies):
1. "predictive increment detectable, below the margin": the lower end of the 95 % CI of DeltaR2 is above 0 and its upper end is at most +delta, Path B median of the same sign.
2. "predictive increment detectable": the 95 % CI lies above 0, its upper end exceeds delta, and the Path B median has the same sign.
3. "negligible at the registered margin": the whole 95 % CI lies inside [-delta, +delta] and rule 1 did not apply (needs MDE <= delta).
4. otherwise "not established at this support" (never "no effect", never "ambient does not matter").
Strata and sensitivities below are exploratory unless they contain >= 10 days; a primary decision that flips under S1, S2, S7, S11, S12 or S13 is reported as "specification-dependent" (the primary decision is then not used on its own).

## 4. Sensitivities (all with the same CI machinery, Path A; point + CI)
S1 T_amb at start only; S2 T_start = max of 4 sensors at both ends (dT recomputed with the same definition); S3 drop I sample period; S4 duration >= 1200 s; S5 T_amb x T_start interaction added to the +T_amb model (DeltaR2 of the pair vs base); S6 cooling-air subset (the 179 drives with intake air at start): base + intake air versus base + intake air + T_amb (does ambient add beyond the logged air temperature); S7 week-blocked CV instead of day-blocked; S8 1/99 percentile clipping of the features (clip inside folds); S9 the 200 A sentinel screen; S10 exclude the warmest and coldest 10 % of T_amb (S3 and S10 exploratory, low value); S11 false-positive guard: the base uses a natural spline of T_start (4 df) and of the park gap before T_amb is added (a correlated T_amb can otherwise absorb nonlinearity in T_start); S12 false-negative guard: drop the coolant mean/max from the base (coolant is an in-drive mediator of ambient); S13 physics form: the base includes duration x T_start and the increment is T_amb + duration x T_amb (not aliased without gap0); S14 placebo falsifier: T_amb permuted within T_start quintiles (500 permutations, seed 42): the DeltaR2 must be <= 0 on average; a positive placebo mean larger than the primary point estimate invalidates a "detectable" reading.

## 5. What would falsify the claim
- "ambient adds information": CI of DeltaR2 including 0, or Path B opposite sign, or a flip under S1/S2/S7/S11/S12/S13, or a placebo (S14) result at or above the primary estimate.
- "negligible": CI crossing +/- delta.

## 6. Language
"estimated, model-derived conditional increment in out-of-sample R^2"; "driver-recorded ambient"; "not established at this support" instead of "no effect". T_amb is a drive-level mean recorded by the driver, not a logged sensor; sensor and ambient quantisation (integer degC, about 10 s sensors) and regression to the mean in dT are limits. Wording gate (`language_gate.py`) applies to any later dashboard text; none is planned.

## 7. Outputs and provenance
`analyses/M903_ambient_given_start.json` with master MD5, spec sha256, script sha256, n drives, n days, all estimates and CIs, sensitivities, decision string (written by the script from section 3). Script `tools/m903_ambient_given_start.py` (all file I/O with encoding utf-8, no BOM); known-answer test `tests/synthetic/test_m903_conditional_increment.py` (planted ambient effect of known size recovered; planted null gives a CI containing 0); blind Opus audit (claim and data path only); Director review; CHANGELOG M903.


## 8. Post-run amendments (written AFTER the first run and its blind audit; the first-run JSON is archived unchanged outside the repo)
Run 1 read: primary "negligible at the registered margin"; S7, S12, S13 and others "not established". Blind Opus audit reproduced it (within 0.001 R^2; verdict revise on wording). Director ruling (Opus): GO as auxiliary record only after revision; the final decision must follow section 3.
- A1 Correction of the script to the spec: the flip rule of section 3 compares the four decision labels, but run 1 collapsed them to two (adds / not-adds), so a change from "negligible" to "not established" was never flagged. The script now compares the labels (explanatory parenthesis removed). This is a correction to the spec text, disclosed; not a method change.
- A2 Determinism: week-blocked bootstrap labels no longer use the process-randomised hash(); integer codes from pd.factorize. The rerun may differ from run 1 in S7 only by Monte Carlo noise.
- A3 Post-hoc extras (blind-audit findings, recomputed by the script with the same machinery): X1 no T_start term in the base; X2 no coolant and no engine-proxy in the base. Labelled "post-hoc, not registered, no decision"; not part of the flip rule.
- A4 Language (Director): every statement is conditional on "T_start, park gap, the current terms and the coolant-based engine proxy"; never "ambient does not matter", "no effect", "no ambient influence", "measured", "causal"; S12 is "not established at this support".
- Deviations to record in the CHANGELOG: binary flip classification in run 1 (corrected, A1); the author knew the M902 direction (section 1); post-hoc extras (A3).
