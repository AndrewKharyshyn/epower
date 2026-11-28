# M798 spec: weekly adjusted cell-spread series with a linear and a level-shift fit, and the "Early fit" / "Later check" cards (audit Wave C item 14)

Rev 1. Committed BEFORE any tool is written or run. Author: main session (Sonnet). Number taken after the CHANGELOG head (M797). Spec only; no code until the Director has reviewed it.

## 0. Verified state (read from the repository)
- Adjusted series: master column `cell_spread_loaded_p95_adj_mv` (684 non-null drives, 2026-05-15 to 2026-11-20, 27 ISO weeks, median 23 drives per week, minimum 2). Defined in `compute_drive_summary_v6.py` (M15): `spread_p95 ~ b0 + bT * T_pack_mean_avg + bI * peak_I_discharge` fitted ONCE across the whole master; the adjusted value is the prediction at the reference (T_ref = 25 C, I_ref = master median peak discharge) plus the drive's residual. The trend coefficients are therefore pooled over the same period that is then trended (disclosed on the page).
- `S.cellHealthTrend` (n 683, "olsSlopeMvPerMo" 0.67, day-clustered bootstrap, not the authoritative object) trends this series; `S.cellSpreadStep` (M573/M574, collapsed Methods-style section "How the cell-spread trend changes with the choice of step date (exploratory)") holds the covariate models: M0 linear 0.9341 mV/month, M3 step (date 2026-10-01, chosen post hoc, fixed, never re-picked) 0.2818 mV/month, the week-cluster and week-block bootstrap, and the confirmatory block (cutoff 2026-10-17, postStepSlope 2.0983 on n 216 / 37 days, terminal evaluation through 2026-11-10: n 59, 10 days, outcome "continued rise"). Those covariate-model slopes are NOT the slopes of a fit to the adjusted series and must not be mixed with the new ones on the page without labels.
- Nothing draws a weekly series of the adjusted spread; the existing views are tables and a collapsed section.

## 1. Estimand and nature of the block
Descriptive display plus two simple fits. (a) The ISO-week median of the adjusted series per week (reference: the stated T_ref and I_ref), with the number of drives and of days per week. (b) Two fits to the PER-DRIVE adjusted series (not to the weekly medians): L = `y ~ months` and S = `y ~ months + step`, step = 1 for drives dated on or after 2026-10-01 (the post hoc date, fixed), months = fractional months from the first drive. Slope in mV per month, day-clustered percentile bootstrap interval (seed 42, 4000 draws, cluster = calendar day), n drives and n days. The fitted lines are drawn at the weeks; the weekly medians are the display, never the data of the fit. (c) Two cards bound to existing blocks only: "Early fit" (the level-shift model result: M0 against M3 of `cellSpreadStep`, estimates and intervals as published) and "Later check" (the terminal evaluation and the post-step slope of `cellSpreadStep.confirmatory`, as published). No new estimate enters (c).
Wording: "adjusted loaded p95 cell-voltage spread (logged cell voltages, adjusted to 25 C and the median peak discharge current)"; "a level shift around October (date chosen after viewing the data, fixed)"; "increase in the spread signal", never "degradation proven", "ageing" or a battery-life statement; the card captions state that the post-step slope includes observations after the step that precede the validation cutoff, so it is not the strictly later residual comparison (cutoff 2026-10-17); the step date is post hoc and the terminal look is the third evaluation.

## 2. Population
All drives of the frame of `cellHealthTrend` (n 683; the 684 vs 683 difference is reconciled in the implementation by reading the rows it uses, not by a new exclusion). Weeks: ISO weeks of the drive date. A week with fewer than 10 drives or fewer than 5 days is drawn with an open marker and labelled "thin"; it stays in the fits (the fits are per drive).

## 3. Method
1. Report-only tool writes the sidecar `cell_spread_weekly.csv` (week index, n drives, n days, median) and the payload block `cellSpreadWeekly` additively (stamp copied from `fuelContract`, isolation diff), carried at the registered master (MD5 d514d600) and re-run at ingestion only if a stage is added (decided in the Director review; recommendation: an ingestion stage, since the series grows with the corpus, while the step date and the terminal-look date stay frozen).
2. L and S by OLS on the per-drive series; interval by a day-clustered percentile bootstrap (resample whole days, 4000 draws, seed 42); both fits use the same days; the bootstrap refits the model on every draw.
3. Identity gates: G1 weekly medians recomputed from the master equal the sidecar; G2 the L slope equals `cellHealthTrend.olsSlopeMvPerMo` (0.67) within 0.01 and its interval within 0.05 (same frame; a mismatch means a different frame and STOPs); G3 the cards read `cellSpreadStep` values and the check compares printed strings with payload values.
4. Not computed: model-fit scores, temperature overlap and change-point variants stay in the existing M574 section ("Methods").

## 4. Decision rules and gates (frozen before any result)
- No verdict wording: the two slopes are printed with their intervals; if the S slope interval includes zero the page says "the interval includes zero" and nothing more; if it excludes zero, the same plain statement. No statement that the shift "explains" the rise.
- The step and L fits are not compared by a test; AIC and cross-validated errors are not shown outside Methods.
- Display floor: the weekly series is drawn only if at least 10 weeks have at least 5 drives; otherwise the two estimate rows only.
- G4 blind audit reproduces the weekly medians, the two slopes and their intervals from the master and the stated rules (frozen: bins by ISO week of the drive date, OLS with an intercept, months = days since the first drive date / 30.4375).

## 5. Display (only after the Director decision and the blind audit)
Location: the tab that hosts the existing cell-spread blocks, above the collapsed step-sensitivity section. First two large estimate rows with intervals (L slope, S slope, each with n and days); then the weekly chart: weekly median dots, a support strip (drives per week as bars under the axis, thin weeks open), the straight fit and the level-shift fit as two lines, a pale band for September to October and a line at the fixed step date labelled "date chosen after viewing the data", the two slopes annotated; then the two cards "Early fit" and "Later check" side by side. A small note names the reference (T_ref 25 C, I_ref) and that the adjustment coefficients were fitted on the whole master.

## 6. Out of scope
Changing the adjusted column, the M573/M574 results, `CAP_KWH`, a new change-point search, any claim about battery health or life, comparison with the cloud or tyre data.

## 7. Questions for the Director
1. Is a day-clustered bootstrap of an OLS slope on the per-drive adjusted series acceptable here given the pooled adjustment (coefficients fitted on the whole period)? If not, what disclosure or sensitivity (for example refitting the adjustment on September only) is required?
2. May the weekly chart be shown at the same time as the two estimate rows (the audit asks to verify first), given the series is built from a column already in the master and the fits are two terms?
3. Ingestion stage or carried block?
4. Are the card captions (post-step slope includes observations before the validation cutoff; the terminal look is the third evaluation) sufficient?
