# M833 spec (Rev 2): script-written window sensitivities of the powerFade cadence-covariate readings

Status: pre-registered, frozen by commit BEFORE the producer is run. Rev 1 was returned "revise" by the research-director (ten required changes, all applied here). Question owner: CHANGELOG M827 (powerFade) Director ruling I2: the reading change of A0, A1, A3, A4, A5, E0 from withinSeedNoiseOfZero to excludesZero on the 796-drive master was downgraded to a sensitivity (blind audit `analyses/M827_audit_powerfade`: reproduced, ARTIFACT_SUSPECTED). The two sensitivities behind that ruling exist only as auditor files. This milestone makes them script-written payload leaves that rerun at every ingestion. New analysis: spec, blind audit, Director ruling. No article figure.

## 0. Disclosure of everything seen before this spec
The auditor files `analyses/M827_audit_powerfade/sensitivity.json` were read before this spec: leave-last-N (N = 0, 1, 2, 3, 4, 5, 7, 9, 10, 12, 15, 20; all cells for E0, A0, A1, A3, A4, A5), leave-one-new-day-out, drop-new-days (the first 717 drives), all-drive pack-temperature thresholds 12, 15, 18 and 20 C, four temperature forms on 796 and 717 drives, leverage and influence diagnostics. Known from them: at T_pack_mean_avg >= 18 C all six intervals include zero; at N in {10, 12, 15, 20} three to five of six specifications change their reading relative to N = 0. So the expected outcome on the current corpus is W0 and L1 (section 5), and the producer numbers on this corpus reproduce numbers already seen; only later ingestions add information. The threshold 18 C and the headline shifts were chosen from that grid and are not independent of it. The registered estimator differs from the auditor's (months scale 30.44, not 30.4375; M723 code), so third-decimal differences are expected. Section 7 falsification applies to ingestions after M833 only. Pack temperature and calendar time are correlated (corr(months, T) about -0.6): the pack-temperature subset cannot separate cold drives from late drives, and the leave-last-N cells remove the coldest and the latest drives together.

## 1. Estimand and estimator
Estimand: months coefficient (mOhm per month) of `vreg_R_pack_mohm` in the registered S1 design, for E0, A0, A1, A3, A4, A5 (M723 definitions; A2 not used, as in the audit). Estimated resistance-proxy trend inside the logged window; an association; not a fade, degradation or ageing rate.

Estimator: identical to M723 (`tools/powerfade_covariates.fit_spec`, `three_state`): design const, months, T_pack_mean_avg, vreg_I_p95_A and the specification's covariates; OLS; calendar-day clustered percentile bootstrap (`tools/day_bootstrap.ols_boot_slopes`), seed 42 for the reading, seeds 43-50 for the endpoint spread, 4000 draws per seed; three-state reading (floor 0.1). Population: the M723 common set (all density covariates and the fast-regime flag finite; canonical-clean eligibility via `powerfade_equivalence.s1_rows`). Months = days / 30.44 from the minimum date of the unrestricted clean set.

Cell diagnostics written for every cell: months span (max - min of months), corr(months, T_pack_mean_avg), variance inflation factor of the months column, n drives, n days.

## 2. Sensitivity W (pack-temperature subset)
Restrict the common set to `T_pack_mean_avg >= 18.0` C (registered threshold) and refit the six specifications. Descriptive companions (not part of the ladder): thresholds 12, 15 and 20 C. Support floor per cell: n >= 100 drives and >= 30 days, else `notEstimable` with no interval. The ratio of the subset slope to the full-window slope is null when |full-window slope| <= the full-window seed-noise band of that specification.

## 3. Sensitivity L (leave-last-N-days)
Remove the last N distinct calendar days carrying at least one common-set drive, N in {0, 1, 2, 3, 4, 5, 7, 9, 10, 12, 15, 20}. N = 0 is the reference and must reproduce the published M723 common-set reading (fidelity stop, section 8). Headline shifts N in {10, 12, 15, 20}; the others are descriptive. The cells are nested and correlated; removing days also removes power, so a changed reading is not by itself evidence of an artifact.

## 4. Resampling unit, inference, multiplicity
Calendar day is the cluster. No multiplicity adjustment: the intervals are correlated descriptive sensitivities of one published reading (12 L cells and 4 W cells per specification), not 78 independent tests. An interval that includes zero is "trend not established", never "no change"; this window cannot establish equivalence (TOST not established is not no degradation); the subset has fewer days and a narrower temperature range, so a wider interval there is a power effect, not a refutation.

## 5. Reading rules (frozen) and complete wording ladder
Reading keyed on the registered THREE-STATE reading: a cell "excludes zero" iff its three-state reading is excludesZero (withinSeedNoiseOfZero and includesZero both count as not excluding). The plain percentile reading is written beside it as a descriptive field only.
Let kF = number of the six full-window (N = 0) specifications that exclude zero; kW, nW = number excluding and number estimable in the W subset.

Both ladders are evaluated in the order listed; the FIRST rule that matches sets the id (so Wp precedes WF0 and LF0 precedes Ln).

W ladder (exactly one id):
- Wn: nW = 0: "In the pack-temperature subset (T_pack_mean_avg at or above 18 C) no specification is estimable at the support floor."
- Wp: 0 < nW < 6: "... only nW of 6 specifications are estimable at the support floor; kW of them exclude zero; no verdict."
- WF0: nW = 6 and kF = 0: "The full-window readings do not exclude zero; in the pack-temperature subset kW of 6 specifications exclude zero (descriptive)."
- W0: nW = 6, kF > 0, kW = 0: "... the interval of every specification includes zero or lies within seed noise of zero; the exclusion of zero of the full window is not reproduced there (fewer days, wider interval; trend not established)."
- W1: nW = 6, kF > 0, 0 < kW < 6: "... kW of 6 specifications exclude zero."
- W2: nW = 6, kF > 0, kW = 6: "... every specification excludes zero; the full-window reading is reproduced in the pack-temperature subset."

L ladder (exactly one id), over the 24 headline cells (4 shifts x 6 specifications), a cell "differs" iff its exclude-zero status differs from the N = 0 status of the same specification:
- LF0: kF = 0: "The full-window readings do not exclude zero; shifts of 10, 12, 15 and 20 days are descriptive (k of 24 cells exclude zero)."
- Ln: any headline cell notEstimable: "... some shifted cells are not estimable at the support floor; no verdict."
- L0: kF > 0 and no cell differs: "At the tested shifts of 10, 12, 15 and 20 days the reading of no specification changes."
- L1: kF > 0 and d >= 1 cells differ: "At the tested shifts of 10, 12, 15 and 20 days the reading changes in d of 24 cells; removing days also lowers power."
Appended to both: "Estimated resistance-proxy trend, model-derived; an interval that includes zero means the trend is not established, not that there is no degradation; not a fade or degradation rate."

## 6. Consistency with ruling I2 and escalation
W0 and L1 are compatible with I2 (the exclusion is sensitive to the pack-temperature range and to the last days); they do not show that cold drives carry it, because cold and late drives cannot be separated here, and they are not evidence of an artifact by themselves. Escalation to the Director: (a) W2 on any ingestion; (b) a change of the W or L ladder id between ingestions: delta_report flag, and the payload keeps displaying the last accepted id and sentence (`displayed`, marked `pending: true`) until the Director rules and `analyses/M833_ladder_ack.json` records the new id; the newly computed id and sentence stay visible in the payload as `computed`; (c) a failed N = 0 fidelity check (the stage stops). The ruling is not edited by this milestone.

## 7. Falsification and known-answer tests
The statement "the full-window exclusion depends on the pack-temperature range and the last days" is falsified, at ingestions after M833, by W2 together with L0. Tests (`tests/synthetic/test_powerfade_window_sens.py`): (a) planted trend recovered, excludes zero in full and subset; (b) negative control: exclusion rate of 10 independent null frames at most 15 %; (c) planted cold-only artifact: the subset does not read as a trend; (d) leave-last-N removes exactly the N newest eligible days; (e) support floor gives notEstimable; (f) every possible input of the W and L ladders selects exactly one sentence, with no forbidden words; (g) a notEstimable cell is handled by both ladders and by the ratio rule.

## 8. Payload, stage, fidelity, provenance
Additive payload block `powerFadeWindowSensitivity` with its own `_artifactStamps` entry (the stamp pattern is copied, not the entry; upstream hashes = drive_master MD5 and both density sidecars). Fidelity target: `powerFade.cadenceCovariates.specificationSensitivity.specs` (slope, interval, the nine-seed lower and upper endpoints and the reading of each of the six specifications on the common set), not the E0 own-set row; mismatch stops the stage. Stage `powerfade_window_sensitivity` after `powerfade_temperature_specs`: reads `drive_master.csv`, `powerfade_density.csv`, `powerfade_density_alt.csv`, `arrays:powerFade`, `arrays:powerFadeEquivalence`; writes `arrays:powerFadeWindowSensitivity`; tool `tools/powerfade_window_sens.py`. Dashboard: plain script-written text beside the M723 sentence and the M827 caveat leaf, bound to `S.powerFadeWindowSensitivity`.
