# M853 spec, Rev 3 (2026-12-08; owner removed V1; Director review of Rev 2 applied): execution of the registered All-year model sensitivities (no new method, no new estimand)

Parent: `analyses/M852_spec.md` (frozen). Owner instruction 2026-12-08: "Continue with the roadmap items that don't need new data". All inputs exist on disk. This text and its sha256 (`analyses/M853_spec.sha256`) are committed before the variants are (re)run. Rev 3 (owner, chat 2026-12-08: "I have provided you the temperature data that is up to 2025 year. Why you still use up to 2020 here?" then "Remove V1 and continue"): V1 (the printed 1991-2020 official normal) is WITHDRAWN: the temperature basis stays the 1991-2025 series of the owner's table everywhere; no 1991-2020 variant is run or shown; the variant ids V2 to V8 are unchanged (V1 stays unused so that audit and result references remain unambiguous). A first run under Rev 2 (V1 included) was not published; its result files are replaced.

## 1. Question
Do the displayed All-year model quantities change when the registered alternatives to the season assignment, the A1 temperatures and the exposure reference are used instead of the primary choices?

## 2. Variants (all registered in M852; none chosen after seeing a result)
Season rule (inclusivity as the primary): cold if t <= cold threshold, warm if t >= warm threshold, shoulder in between. Primary thresholds 5 and 15 C; calendar season days are recomputed per variant from its own month assignment (non-leap).
- V0 reference: 1991-2025 Kyiv monthly means (M852 section 19), thresholds 5 / 15 C, legacy 2.1 kWh FCE column.
- V1: withdrawn by the owner (Rev 3); nothing is run or shown under this id.
- V2 alternative thresholds: 1991-2025 means, cold <= 7 C, warm >= 18 C (shoulder 7 < t < 18; May and September become shoulder).
- V3 logged ambient: the season of each SUPPORTED month from the day-clustered mean of the driver-recorded ambient of that month (unrounded point, same inclusivity, thresholds 5 / 15 C, no hysteresis, no second assignment); an unsupported month keeps its 1991-2025 mean. A month is flagged `boundaryAmbiguous` when its 95 % day-clustered interval includes 5 or 15 C. Disclosed: the driver-recorded ambient is a drive-time reading, not a 24 h mean, and V3 is a hybrid with the 1991-2025 means for unsupported months.
- V4 rated-basis FCE: exposure columns re-based by `tools/exposure_frame.py` (rated 5 Ah reference; the repository default since M415), everything else as V0. The stress index uses drive time and is unchanged by construction (confirmed by a test). Reported with the ratio of summed rated to summed legacy FCE and the `ah_throughput.csv` coverage on the same eligible drives; a near-constant rescale is a reference change, not a disagreement. CAP_KWH is unchanged.
- V5 and V6 A1 shifted by -1.1 and +1.1 C in every month (the documented divergence between the two earlier Kyiv tables, M852 section 4); thresholds 5 / 15 C.
- V7 Rainflow-EFC for Y3 (M852 section 14: "Rainflow-EFC a sensitivity"): the master column `rf_efc` replaces `fce` in the FCE quantity; labelled a different EFC quantity, never mixed with FCE on the display.
- V8 the earlier user-supplied monthly table (`summary_config.json` `seasonal.assumptions.monthlyTempC`, source and period undeclared), thresholds 5 / 15 C (M852 section 18).
Dispositions of the other registered items: the "floor at n >= 100" sensitivity of M852 section 5.6 belonged to the superseded cell design and is superseded by the frozen month support floors (M852 section 16.4); the bootstrap inclusion frequency of the stage-0 selection and the 1 Hz sample occupancy for Y4 are not run here (hundreds of nested reruns / a new extractor): open items.

## 3. Estimands read (fixed now)
Per variant: the composition point of the all-year mix (urban, mixed, highway; exact and rounded) and its bracket; annual distance, gross throughput, FCE (or Rainflow-EFC in V7) and drive hours (point and bracket); the stress index (low, mid, high); the month-to-season table; supported months per season.

## 4. Reading rule (registered before any result)
A variant MOVES a quantity when its point differs from V0 by more than 5 percentage points (mix class; the M852 Q-W rule), more than 10 % (annual quantity), or more than 0.05 absolute (stress index mid). A move is reported with its size and its cause, ESCALATED to the Director, and the headline is never swapped. When any move flag fires, a scoped blind reproduction of that variant becomes required before merge. With the same supported months the headline bracket (minimum and maximum of the supported months' class shares) cannot depend on the season assignment; this invariance across V2, V3, V5, V6 and V8 is checked by a known-answer test, and the comparison therefore reads the composition point. Variants V2, V3, V5, V6 and V8 change only which months share a season mean and the season calendar weights.

## 5. Display and payload
Additive block `allYearModel.sensitivities` (`tools/allyear_sensitivity.py`; assembled by `tools/allyear_payload.py`; rerun by the stage `allyear_model`). ONE table in the All-year model section shows EVERY variant, moved or not (no selective display): variant, season assignment (months per season), composition point, annual distance and FCE (or Rainflow-EFC), stress index mid, moved flags. Wording: "estimated", "sensitivity to the season assignment, the temperatures and the exposure reference"; never corrected, true, more accurate, typical, a seasonal or temperature effect, or a life figure. Not an article figure; no sign-off by Andrii is needed for the sensitivity table.

## 6. Gates
Known-answer tests (season tables per rule, V0 unchanged, bracket invariance, move rule including the stress threshold, V4 ratio and coverage, boundary flag), isolation diff (only `allYearModel` and its stamp), `release_check`, `ci_local`. Director review applied (no blind audit unless a move flag fires).
