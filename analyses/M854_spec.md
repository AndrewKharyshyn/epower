# M854 spec (N-12 C3), Rev 2 (2026-12-08; Director review of Rev 1 applied): within-vehicle ordering of the engine-start hazard between 20-40 and 40-60 km/h

Status: frozen on commit, with its sha256 (`analyses/M854_spec.sha256`) committed before any C3 number is read. Parents: `analyses/M703_spec.md` (C3: "only the within-vehicle ordering of the M701 at-risk hazard between 20-40 and 40-60 km/h at fixed other covariates ... never the between-vehicle clause; SoC-confounded at low speed; labelled not established while the pedal term is epoch-confounded"; each of C1 to C4 needs its own implementation milestone, blind audit and Director decision) and `analyses/M701_spec.md` (frozen model). Owner 2026-12-08: "Yes, start C3".

## 0. Declared deviation from M703
M703 section 6 item 7 and section 10 item 9 describe C3 as a read of the CARRIED M701 speed term ("wording only"; no new fit). The carried block stores no speed coefficients and rests on the 665-drive, 300 rpm basis. C3 therefore REFITS the frozen M701 code (formula, df 4/4/4, lag, seed, cloglog link unchanged; winsorisation bounds and spline knots recomputed from the data, disclosed) on the live corpus with the unified onset rule of M845 (rpm > 400, run >= 2 s). The carried block is untouched; M701's own re-run condition is not invoked. Reproduction gate (section 3) must pass BEFORE any C3 number is read. The carried-basis estimate (thr300, first 665 master rows) is a sensitivity.

## 1. Question and non-claims
Within this vehicle, at fixed values of the other covariates, is the fitted hazard of an RPM onset (> 400 rpm, run >= 2 s, estimated from logged channels) higher at 40-60 km/h than at 20-40 km/h? Non-claims: no between-vehicle comparison; no OEM figure, SoC or acceleration threshold; not a control-law threshold; no causal statement; no article figure. Forbidden wording: "consistent with the OEM statement", "confirms", "explains", "threshold", "control law", "engine starts above".

## 2. Estimands
Model: M1 = cloglog hazard f(SoC)+g(speed)+h(pedal 2 s maximum)+duration spline+thermal class (natural cubic splines df 4) on pedal-eligible drives; M0-all = the same without the pedal term on ALL clean drives with finite SoC, speed and duration. M0-all is CO-REQUIRED, not a substitute: a different estimand (marginal over demand) that removes the pedal-logging epoch but not season, firmware or logging cadence. Other covariates at their UNWEIGHTED medians (as `hr_scalar` of `tools/start_hazard.py`, which uses `np.nanmedian`), thermal class warm.
- E1 (primary, linear contrast): log hazard ratio between 50 and 30 km/h (band midpoints), same mechanics as `hr_scalar`.
- E2 (secondary): ratio of the mean fitted hazard over 40 to 60 km/h to the mean over 20 to 38 km/h (step 2 km/h; 40 belongs to the upper band); interval by the score bootstrap per draw, plus a delta-method sandwich interval (stated).
- E3 (descriptive): share of increasing 2 km/h steps over 20 to 60 km/h and the speed at the maximum of the fitted curve (labelled "not a threshold").

## 3. Population, support and the reproduction gate
Canonical-clean drives; engine-off spells and onsets as in M701 with the M845 constant; first 60 s after key-on excluded; reverse mask; winsorised covariates. Floors: a model is shown only with >= 10 drives on >= 5 days; EACH speed band (20-40 and 40-60 km/h) must carry >= 10 drives on >= 5 days, otherwise E1 is "not estimable". Per band the output reports at-risk seconds, onsets, drives, days and the SoC distribution (quartiles).
Reproduction gate (runs first; stops the run on failure, nothing else is read): the frozen code with `thr=300` on the first 665 rows of the current master (the carried basis, 665 drives, 651 clean) must reproduce the carried block's fingerprint exactly (427 pedal-eligible drives, 73 days, 119,663 blocks, 2,822 onsets) and its pedal log hazard ratio (0.0033 within 0.002).

## 4. Inference
Day-cluster sandwich and day-cluster Rademacher score bootstrap (seed 42, 4000 draws), the calendar day is the cluster; a direction statement needs BOTH intervals to exclude 1 on the same side; disagreement is reported, not tuned. Multiplicity: the direction rule is a conjunction of conditions (an intersection-union test); no correction; only E1 and E2 are claimed; strata, variants and tertiles are robustness only.

## 5. Sensitivities (all reported)
- M701 variants for M1 (8 non-primary): lag 0 s, lag 5 s, onset 300 rpm (the carried basis), cool60, drive-start starts included, reverse included, age <= 5, every second.
- Cadence strata, fast-polled and slow-polled (the `cadence_regime.csv` classifier of `I_sample_period_s`), each with its own floor; no pooled contrast across strata (B6 check stays FAILED and shown). When both strata are not estimable the strata condition is vacuous and is flagged, never counted as agreement.
- SoC tertiles: the model is REFITTED within the three day-weighted SoC tertiles of the at-risk rows (an additive f(SoC) makes a SoC-held contrast of one fit identical by construction, so this replaces it); falsifier (b) applies to these.
- Carry-forward alternative: `build_grid(lim=1)`, the shortest carry the frozen code accepts (a limit of 0 is not accepted by the resampling forward-fill); it keeps only the one-second grid fill. It is outside the variant count.

## 6. Reading ladder (registered before any result)
- Direction observed (descriptive) iff ALL of: E1 and E2 of M1 have HR > 1 with both intervals above 1; M0-all E1 has HR > 1 with both intervals above 1; at least one stratum is estimable and every estimable stratum has HR > 1 (not vacuous); at least 6 of the 8 non-primary variants have the same point sign (HR > 1); no SoC tertile with HR < 1 and an interval excluding 1.
- Mixed / disagreement (no direction): M1 and M0-all disagree in sign or in the interval rule; or a sign reverses across strata or SoC tertiles.
- Ordering not observed: HR <= 1 or an interval including 1 in BOTH M1 and M0-all.
- STATUS stays "not established" for every model (M703 pre-label: the pedal term is epoch-confounded); `direction` is a separate descriptive field.

## 7. Falsifiers
(a) HR <= 1 or an interval including 1 in both M1 and M0-all (ordering not observed); (b) a sign that depends on the SoC tertile (the low-SoC confound): the direction is not stated; (c) a sign reversal under the carry-forward alternative is reported as construction-dependent (the M701 audit moved the pedal log hazard ratio by about 0.2 with the construction).

## 8. Output, payload and display
`analyses/M854_c3.json`; one additive leaf `engineStartHazard.speedBandContrast` (no new top-level key). Leaf provenance: basis (live corpus), onsetRule, per model nDrives, nDays, spells (at-risk seconds), onsets, date range, masterMd5, script and spec sha256, `carriedBlockBasis` "665 drives, rpm > 300, masterMd5 77bbe275...", the reproduction-gate result, and an on-demand stamp ("computed at N drives, M854"; carried by the restamp, never recomputed by it). Display after the audit: ONE labelled sentence bound to the leaf, named "RPM onset (> 400 rpm, run >= 2 s), estimated from logged channels"; never an article figure. Language rule `M854-c3-wording` in `language_gate.py` with the forbidden phrases of section 1.

## 9. Known-answer tests
Planted speed effect and null recovered (size <= 0.075 and coverage >= 0.90 of the planted log hazard ratio over >= 500 replicates, run as an on-demand simulation `--sim`, result in `analyses/M854_sim.json`); a planted SoC-speed confound (SoC falls as speed rises) must not bias E1 (additive model); the ladder, the band floors, the carry-forward alternative and the gate comparison have unit tests (fast, in CI).

## 10. Gates
Isolation diff (leaf and stamp only), blind audit (claim and data path only: E1/E2 of M1 and M0-all, counts, both intervals, the reproduction gate, ONSET constant, the SoC-tertile and carry-forward implementation, status and direction fields, wording), Director decision, CHANGELOG via `tools/changelog_draft.py`, `release_check`, `ci_local`, UTF-8 on every `open()`.
