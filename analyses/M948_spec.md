# M948 pre-registered spec (Rev 0): frozen resistance-proxy map, scored only on drives after the freeze

Status: Rev 1 (Director review of Rev 0: revise, changes 1-10 applied; no second review needed), before any project code for this estimator was run. Basis: master 878 drives, MD5 `9a77e3e105f98f5d389be104f2c580a1`, data to 2026-12-14 (the **development set**). No payload key, no dashboard change, no display. Origin: self-audit 2026-12-22 (action 5; science 1.1, N4).

Wording: a roughly 1 s resistance **proxy**, never measured resistance or DCIR; "not established" is not "no degradation".

## Rev 2 (2026-12-22, after a first run, before any freeze)
The first run, with a 1.0 s bracket limit, kept 472 of 878 drives: 392 had too few pairs, and no drive with a current sampling period of 1.3 s or more had any. The limit was changed to 2.0 s from **coverage counts only** (drives with >= 30 pairs in every 8th drive: 1.0 s 59 of 110, 1.5 s 100, 2.0 s 105). The first run's output, including its development month coefficients (all four intervals spanned zero), was seen by the agent, was deleted, and is not used. Also fixed before this run: the sign of R (logged pack current is negative on discharge).

## 0. What has been seen (disclosure)
The self-audit computed this kind of estimator and its monthly trend on the development set under several temperature forms (`audit/self_audit_2026-12-22/science/`). Those figures are exploratory, are not reused as results, and decide nothing here. No drive after 2026-12-14 has been ingested or opened (`raw/` holds 889 files, all to 2026-12-14). Season, temperature, logger cadence and time are confounded in the development set.

## 1. Question
At matched pack temperature, state of charge and sampling, is the resistance proxy of drives recorded after the freeze different from what a map fitted on the development set predicts?

## 2. Per-drive quantity
- Source: raw CSVs through the shared quarantine (`sample_bounds.py`; SoC via `soc_spike.py`). Never a whole-drive cap.
- Current is linearly interpolated to each voltage time stamp from the two bracketing current samples; no value if either is more than 2.0 s away (Rev 2; the same as the longest allowed pair step).
- Pairs: consecutive voltage samples with 0.3 < dt < 2.0 s, |dSoC| <= 1 point, |dI| > 5 A, pack temperature (mean of the four probes) present.
- Fit dV = -R dI + c by least squares, one trimming pass (keep |residual| < 3 x 1.4826 x MAD), refit. R in mOhm.
- Eligible drive: `ens_outlier_v2` False; >= 30 pairs after trimming; 20 < R < 600 mOhm. A missing `ens_outlier_v2` flag counts as not eligible. Exclusions are counted by reason.
- Drive covariates: mean pack temperature T over the used pairs; mean SoC; ln RMS(dI); median dt; median width of the two-sample current bracket; pack-minus-ambient (driver-recorded ambient).

## 3. Frozen map
- Response ln R; least squares with weight 1/(eligible drives that day), so each day counts once.
- Always in: 1000/T_K - 1000/298.15, and a linear month term (days since 2026-05-11 / 30.44). The month term is there so the temperature coefficient does not absorb a time trend.
- Candidate terms: the squared temperature term, SoC, ln RMS(dI), median dt (16 subsets). Choice by day-blocked 10-fold CV only (days assigned to folds with seed 42), the error is the day-weighted RMSE in mOhm after Duan smearing (smearing from training folds only): the model with the fewest terms within one standard error of the best; SE = SD of the 10 paired fold differences / sqrt(10); ties in term count go to the lowest CV error. The month coefficient is never looked at in the choice. The interval is conditional on the chosen terms.
- Prediction for a later drive: the map evaluated at the drive's own covariates with month **held at the development day-weighted mean month** ("no change since the development period"). The held month stays at its original development value in every bootstrap draw.
- Frozen artefacts, `analyses/M948_freeze.json`: chosen terms, coefficients, smearing factor, all support limits, the held month and the reference date of M, development file list with raw sha256, the per-drive development table (R, pairs, covariates, eligibility, reason; `analyses/M948_dev_drives.csv`) with its sha256, master MD5, script sha256, hashes of `sample_bounds.py`, `soc_spike.py` and the reader modules, package versions, fold assignment.
- Scoring uses the frozen code and bounds. If either has changed, the development table is recomputed, the difference reported, and the frozen version stays primary.

## 4. Scoring
- **Freeze time** = committer time of the merge commit of M948 on `main`, converted to local time, read from git at scoring. `score` mode is written, tested on synthetic data and blind-audited before that merge.
- **Development set** = the drives in the frozen list. **Primary set** = eligible drives that start after the freeze time. **Secondary set** = later drives that start before the freeze time (reported apart).
- **Matched support:** only drives whose T falls in a 5 C cell (edges at multiples of 5 C) with >= 10 development drives on >= 5 days, and whose median dt, mean SoC, ln RMS(dI) and median current-bracket width each lie within the development 1st-99th percentiles. Others are reported as extrapolation and enter no verdict. The excluded share of drives and D by temperature cell (descriptive) are reported.
- **Estimand:** D = mean over scoring days of the day-mean of (ln R observed - ln R predicted). D and its limits are reported as 100 (exp(x) - 1), and M is compared on that scale.
- **Interval:** day-clustered percentile bootstrap, seed 42, 4000 draws, resampling development days (refit, same terms) and scoring days independently in each draw.
- **One formal scoring:** data to 2027-05-11, scored once, at the first ingestion that contains that date, or at the last ingestion of the project if earlier. The winter ingestion may print D as "interim, no verdict"; interim output changes nothing in this spec. No refit of the map before the formal scoring; a later refit is a new version and this one is kept. The same drives also feed the M622 looks, so the two results are not independent evidence.
- **Floor:** >= 30 supported primary drives on >= 20 days, else "not attainable".
- **Margin:** M = 0.446 % per month x (months between the day-weighted mean dates of the development and scoring sets); 0.446 %/month is the released equivalence bound (0.5439 mOhm/month) over its reference level 121.825 mOhm, fixed here. The margin is borrowed from another estimator (vreg, S0/S1 design) and assumes that a relative change transfers. "Within the margin" is not the M622 equivalence test and is never worded "equivalence established" (M622 R1 forbids converting its delta for its own test).
- **Outcomes** (exactly one): "higher than the frozen map" (95 % interval above 0); "lower" (below 0); "within the margin" (90 % interval inside +-M, and neither of the former); "not resolved"; "not attainable". If D is "higher" or "lower" and its 90 % interval is also inside +-M, both facts are printed. None is attributed to ageing: season, software and logger changes are not separated.
- **Qualification:** if S1 or S7 gives a different outcome class, the primary outcome is printed with "depends on the model form" in the same sentence.

## 5. Sensitivities (all frozen now, all reported, none can replace the primary)
S1 map without the month term. S2 map plus pack-minus-ambient term. S3 linear temperature in place of 1/T (response stays ln R). S4 natural cubic spline in T, knots 10, 20, 30 C. S5 fast and slow cadence drives separately (split at median dt 1.1 s), the map refitted within each group with its own support, or "not supported". S6 the project's `vreg_R_pack_mohm` through the same map form with vreg's own eligibility, in percent. S7 all four candidate terms, month included. S8 the primary with calendar-week clusters in the bootstrap (serial dependence between days).

## 6. Development-set outputs (descriptive, post hoc, not for display)
Specification curve of the month coefficient for the primary form and S2 to S4, day-clustered intervals, n drives and days; written by the script, computed after the term choice is fixed. Also: the month-temperature correlation, the variance inflation of the month and temperature coefficients, and a projected 90 % half-width of D against M (a forecast with no decision weight).

## 7. Relation to registered work
Beside, not replacing: the M622 month-9 and month-12 looks, its locked bound, and prediction P3 (M717). Nothing released changes. A disagreement with them is reported, not tuned.

## 8. What would falsify or void it
Known-answer test fails; in the blind reproduction per-drive R differs by more than 0.5 % on more than 1 % of drives, the eligible set differs without a stated reason, or a coefficient differs by more than 0.05 bootstrap SE; the logger's current or voltage PID definition or polling profile changes (then the primary is "not attainable" for drives after the change); any drive after 2026-12-14 found to have been opened before the freeze (then the secondary set is dropped and the fact is recorded).

## 9. Implementation
`tools/m948_r_map.py` (modes `freeze` and `score`), `tests/synthetic/test_m948_r_map.py` (synthetic panel with known activation energy, day effects, sample skew, a planted level change in the scoring period, and a planted development trend with temperature confounded with time: the primary must recover the planted change and S1 must show the expected bias), outputs `analyses/M948_freeze.json` and `analyses/M948_dev_result.json`. Blind audit (`analytical-auditor`), then Director decision.

## 10. Limits
One vehicle; a linear time control; season, software and logger changes not separated; the candidate terms were chosen after the self-audit had seen the development data.
