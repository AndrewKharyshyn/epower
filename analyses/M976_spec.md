# M976 spec Rev 1 (Director review applied): which value each Records row shows

Owner decision 2026-12-26: "You should review specific items and decide which record to show. Do not need to hide any item. Need to decide the correct item." This supersedes the M924 / M969 "beside" layout for HEADLINES only; their floors, values and limits stay. No row is removed; a replaced value stays in the row note as context. Review: audit/tmp/records_review.md (all 43 rows).
The rule is POST HOC (set 2026-12-26 after seeing the data) and is labelled so: "support rule set 2026-12-26 after seeing the data". Frozen here before pipeline code; later ingestions apply it unchanged.

## Rule
1. Single-channel peak: a neighbouring reading within 3 s within 5 % (1 unit for temperature and SoC), or another calendar day within that margin.
2. Two-channel value: the second channel supports it at that moment. Power (I x V): voltage gap to the current reading <= 0.25 s (report the holder at 0.10, 0.20, 0.30, 0.35 s; say at which limit the former value returns). State condition (engine + regen): both sides within 3 s, engine 400 rpm, torque -15 Nm; 1 s sensitivity.
3. Acceleration / braking: mean over 1.0-2.5 s with at least 3 monotone speed samples in the window; otherwise the next drive.
4. Per-drive statistics and rates meet the declared floor: cell spread 20 loaded pairs, distance 1 km, duration 120 s, 741 as in the review. Where a higher floor changes the holder, the note says so.
5. The label says what the number is (target torque, app-calculated, "at least", per-drive median, "below 3 km/h", "engine on", "steady-current pairs").
Code picks the winners over all drives; ties, the runner-up on another day and the former value are stored; a holder change at an ingestion is flagged in delta_report.

## Expected rows (from the review; the code's result wins and differences are reported)
2: 45.75 C. 10: 71.1 kW. 11: keep, note the 0.20 s value. 12: 209 A (next day within 5 %). 20: braking -0.61 g; acceleration +0.42 g only if rule 3 holds. 30/31: the 1 km row is the headline; the 0.3 km row stays below it, labelled under the 1 km minimum. 37: 43.0 mV (lead not resolved). 38: 95 mV. 35: 18.0 s. Relabels: 15, 18, 19, 36, 40, 41.
Also align compute_summary_arrays.py measuredPeakKw (about line 3165), which uses the former 73.3 kW.

## Audit (blind)
Rebuild rows 10, 11, 12, 20 from raw; the rule run by code on all 43 rows; prove that no candidate preselection misses a winner; raw trace of May31 D2 at 0-15 km/h; master MD5 unchanged.

## Wording
"better-supported", never "true" or "corrected"; power is calculated from logged current and voltage. Sampled extrema, no interval. No article use without sign-off. The 5 Ah re-basing is a separate milestone.

## Rev 2 (post hoc, after audit)
Director decision after the first audit; Rev 1 above is unchanged. Both changes were set after seeing the Rev 1 result and are labelled so.
- Rule 1, temperature channels only: a reading with no other reading of the same channel within 3 s is compared with the previous and the next reading of the SAME channel, at most 30 s away, margin 1 C. The 30 s limit is a choice, not derived from the data. Other channels are unchanged.
- Rule 3: the window needs at least 3 different speed readings (no reversal). Braking is therefore -0.55 g; the -0.61 g window holds 2 readings.
- Expected effect: only Battery temp min moves, back to -7 C (Dec01 D1, a probe reading, not a cell temperature). Counts: kept 29, better-supported 7, relabelled 7. Any other moved value or holder: STOP and report.
- Acceleration +0.42 g is at 17 to 38 km/h (the review said 0 to 15 km/h).
