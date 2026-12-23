# M949 pre-registered spec (Rev 0): cell-spread rest and load parts, frozen warm and cold references, one reversal test in spring 2027

Status: Rev 1 (Director review of Rev 0: revise, changes 1-9 applied; no second review needed), before any project code for this estimator fitted a spread value. Basis: master 878 drives, MD5 `9a77e3e105f98f5d389be104f2c580a1`, data to 2026-12-14 (**development set**). No payload key, no dashboard change. Origin: self-audit 2026-12-22 (action 6; science F2, N3). Sister of M948; `cellSpreadStep` stays at its frozen final evaluation.

Wording: cell spread is the difference between the logged maximum and minimum cell voltage (two readings, not simultaneous). No result is "imbalance is growing", ageing, or a temperature gradient inside the pack; the last is not measured.

## 0. What has been seen (disclosure)
The self-audit fitted this split on the development set: the load part rose from May to December at matched pack temperature, the low-current part stayed near 9-10 mV, part of the rise went away with pack-minus-ambient temperature. Exploratory, not reused. Before this spec the agent counted **coverage only** (samples and drives per temperature cell and month; `audit/tmp/m949_cov.py`), which set the reference windows and the sample floors. The first count split the warm window at 2026-08-31, not 09-30. Recount with the final windows and the stricter steady rule: 777 eligible drives on 160 days (warm 416, cold 254), an ambient reading for every one; per cell (drives, days) warm 15 C 46/29, 20 C 83/52, 25 C 94/56; cold 15 C 55/26, 20 C 29/16, 25 C 10/4; fewer than 5 charge samples in 8 drives. The sample floors did not change. No drive after 2026-12-14 has been opened.

## 1. Question
The load-dependent part of cell spread was higher in Nov-Dec 2026 than in May-Sep 2026. In Mar-May 2027, at matched pack temperature and current, is it back at the warm-season level, or still at the cold-season level? A return fits an explanation tied to cold weather (an unlogged gradient is one); staying fits a lasting cell difference. Winter data alone cannot separate the two.

## 2. Per-drive quantities
- Raw CSVs through the shared quarantine (`sample_bounds.py`, `soc_spike.py`); the reader functions of `tools/m948_r_map.py`.
- One sample per maximum-cell-voltage time stamp: spread = 1000 x (Vmax - nearest Vmin within 1 s); current interpolated to that time (both bracketing current samples within 2 s); pack temperature = mean of four probes (each within 60 s); SoC nearest within 5 s.
- **Steady samples only:** the two current samples bracketing the maximum-cell time differ by less than 5 A (when a current sample coincides with that time, it and the previous one are the bracket), and the current interpolated at the paired minimum-cell time differs by less than 5 A from that at the maximum-cell time.
- Fit per drive by least squares: spread = rest + bd x max(-I, 0) + bc x max(I, 0) (logged current negative on discharge). **bd** (mV/A, i.e. mOhm) is the primary endpoint; **rest**, the zero-current intercept (low-current part; the cells are not at rest), is secondary; bc is reported only. If fewer than 5 steady samples have charge above 5 A, samples with I > 0 are dropped and bc is omitted. Negative spreads are kept and counted.
- Eligible drive: `ens_outlier_v2` False (missing = not eligible); >= 60 steady samples, of which >= 5 with discharge above 20 A. Exclusions counted by reason. A drive missing any candidate covariate is not eligible.
- Covariates: mean T, mean SoC, ln RMS current, median dt of the max-cell channel, mean pack-minus-ambient; all computed over the fitted samples.

## 3. Frozen references
- **Warm reference:** development drives 2026-05-11 to 2026-09-30. **Cold reference:** 2026-11-01 to 2026-12-14. October is in neither.
- One model form for both references and both endpoints: linear T, plus terms chosen from {T squared, SoC, ln RMS current, dt} by day-blocked 10-fold CV (seed 42) on **all** development drives with a month term present during the choice; smallest set within one SE of the best (SE = SD of the paired fold differences / sqrt(10)), ties to the lower error. The month coefficient is not looked at. Chosen separately for rest and bd. The reference fits have no month term.
- Weights: 1/(eligible drives that day within the reference). Reference fits use all eligible drives in the window; the support set is fixed across bootstrap draws; the CV error is the day-weighted RMSE.
- Frozen: `analyses/M949_freeze.json` and `analyses/M949_dev_drives.csv` (per-drive table with reasons), with hashes of script, imported modules, table, raw files, master MD5, support limits, CV folds, package versions.

## 4. Scoring
- **Freeze time** = committer time of the M949 merge commit on `main`. Scoring set: eligible drives from 2027-03-01 to 2027-05-11 that start after it. Scoring uses the frozen code and modules (the M948 section 3 rule).
- **Matched support:** drive T in a 5 C cell (edges at multiples of 5) holding >= 10 drives on >= 5 days in **both** references; SoC, ln RMS current and dt within the 1st-99th percentiles of **both** references; **pack-minus-ambient within the 1st-99th percentiles of the warm reference** (a March drive can still be a cold-weather drive; missing ambient = not supported). Others excluded and counted.
- For each supported scoring drive: w = warm-reference prediction, c = cold-reference prediction at its covariates. **G** = mean over scoring days of the day-mean of (c - w): the development rise re-evaluated at these drives. **H** = mean over scoring days of the day-mean of (observed - (w + c) / 2).
- Interval: day-clustered percentile bootstrap, seed 42, 4000 draws, resampling warm-reference days, cold-reference days and scoring days independently (both maps refitted each draw).
- Two endpoints (bd, rest): intervals at 97.5 % each.
- **Decision rule**, in each draw A = H + G/4 and B = H - G/4, applied in this order: "not attainable"; "no development rise to test" (the G interval is not above 0); "mostly returned" (the A interval is entirely below 0: at least three quarters of the rise is gone); "mostly retained" (the B interval is entirely above 0: at least three quarters remains); otherwise "not resolved". If observed - w lies entirely below 0, add "below the warm reference"; if observed - c lies entirely above 0, add "above the cold reference". G, H, observed - w and observed - c are reported with intervals in every case.
- Floor: >= 30 supported scoring drives on >= 15 days, else "not attainable".
- One formal scoring on data to 2027-05-11 (or at the project's last ingestion if earlier, then on whatever of the window exists). The winter ingestion brings no interim spread figure: the window has not started. No refit; a later refit is a new version.

## 5. Sensitivities (frozen, reported, never replace the primary)
S1 pack-minus-ambient added to both references (if a cold-weather gradient is the cause, G should shrink). S2 all samples, not only steady ones. S3 soak starts: first 240 s of drives that begin more than 6 h after the previous drive ended (expected to be nearer uniform; not measured), own floor >= 20 steady samples, >= 3 of them above 20 A discharge, otherwise "not supported". S4 fast and slow cadence separately (split at 1.1 s), or "not supported". S5 inverse-variance weights. S6 the primary without the pack-minus-ambient support condition. S7 reference fits restricted to the common temperature cells. S8 calendar-week clusters.
If S2, S7 or S8 gives a different outcome, the primary is printed with "depends on the model form" in the same sentence. S1 and S3 are diagnostics of the cause and do not qualify the outcome.

## 6. Development-set outputs (descriptive, post hoc, not for display)
Per endpoint: G evaluated at the supported development drives with its interval, counts per cell, chosen terms, S1's G, and the projected half-widths of A and B against G/4 (a forecast, no decision weight). Nothing in this spec changes after G is seen, including if its interval includes 0.

## 7. What would falsify or void it
For bd only: "mostly returned" counts against a lasting cell difference as the main cause of the rise; "mostly retained" counts against a cold-weather explanation. Neither proves a cause. The intercept can also change through cell balancing and supports no cause. Void: known-answer test fails; blind reproduction differs (per-drive bd or rest differs by more than 0.5 % on more than 1 % of drives, eligible set differs without a stated reason, or a coefficient differs by more than 0.05 bootstrap SE); the logger's cell-voltage or current PID definition or polling profile changes (then "not attainable"); any drive after 2026-12-14 opened before the freeze.

## 8. Limits
One vehicle; one spring; only the two extreme cells are logged; pack temperature support is narrow (development counts give 15-25 C); season, software and logger changes are not separated; "not resolved" includes a true partial return; a return does not exclude a smaller lasting change; pack-minus-ambient is a proxy and the pack gradient is unobserved; the hypothesis came from the same development data, so only the spring drives are independent.

## 9. Implementation
`tools/m949_spread.py` (`freeze`, `score`), `tests/synthetic/test_m949_spread.py` (synthetic drive with known rest and bd; synthetic panels where the spring set returns, stays, returns by half (must be "not resolved"), overshoots each reference, where there is no rise, and where a cold-driven spread meets a cold March (must not be "mostly retained")), outputs as in section 3 plus `analyses/M949_dev_result.json`. Blind audit, Director decision. `score` mode written and audited before the merge.

## 10. Addendum (after G and the audit were seen; no rule, term, window or threshold changed)
- Replaces the section 7 reading: "mostly retained" means only that most of the rise remains at matched pack temperature within the warm-reference pack-minus-ambient range. That range (to 24.1 C) overlaps the cold reference, so this does not count against a cold-weather explanation.
- S1 extrapolates the cold reference; its G, including the negative development value, supports no cause. S3 cannot be computed (no common temperature cell). S4 slow is unsupported; its floors (30 drives per reference, 10 after S7 restriction) were not in this spec.
- Development G (269 drives) omits the pack-minus-ambient support condition.
- The cold 25 C cell has 11 drives on 5 days (section 0: 10 on 4), exactly at the day floor.
- In 9 drives the 60-sample floor was counted before charge samples were dropped; eligibility is unchanged.
- bd forecast: half-widths 0.024 (A) and 0.029 (B) against G/4 = 0.023 mV/A, so even a full return or full retention may read "not resolved". Rest: development G is below 0; "no development rise to test" is expected.
