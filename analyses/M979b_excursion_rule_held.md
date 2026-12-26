# M979b: isolated coolant / oil excursion rule (HELD, not implemented)

Status: HELD. The owner decision of 2026-12-21 stands: these readings stay in range, flagged only, never quarantined. This file freezes the rule as written so that it can be tested on drives that did not shape it.

Frozen 2026-12-26. Do not change the thresholds, the run length or the channels before the test.

## Rule as frozen (engine coolant and oil only)
- A run of 1 to 5 consecutive valid samples is quarantined when every sample in it lies more than 20 C below BOTH the last valid sample before the run and the first valid sample after it. Reason code `isolated_excursion`.
- No ambient input. A step that does not return (restart, long gap) is never touched. First and last samples cannot be tested and stay.
- Selects 18 samples in 12 drives: the 14 flagged, 2 more -36 C samples of a flagged run, and 2 oil readings of 27 C between 67 and 85 C. The selection is the same for thresholds 10 to 30 C and run limits 5 to 20.
- Downward only: no upward excursion of this kind was found above 10 C, so an upward rule would be untested.
- NEW module (for example `temp_excursion.py`). `sample_bounds.py` and `soc_spike.py` are hash-pinned by the M948 and M949 freezes and must stay byte-identical until those are scored.
- Applied in the loader, `raw_temp_pass.py`, `tools/engine_context_fields.py` and the data-health scan. The builder is unchanged: the two master columns are maxima and do not move (M940).

## Known before the freeze (the rule is post hoc)
- It was written after looking at every coolant and oil excursion above 20 C in the 878 drives. The cause is not known.
- On the current corpus it selects 18 samples in 12 drives. The two master columns are maxima and do not move (M940).

## Test on winter drives
- Data: drives logged after 2026-12-26 only. Apply the frozen rule read-only and list every selected sample with its neighbours.
- Report: samples and drives selected, how many are also flagged by the data-health context rule, and every selected sample that is not a single-direction return to the previous level.
- Then ask the owner. Until he agrees, the data-health flag list is the only output.

## Would change if adopted (not now)
`warmupCurve`, `thermalWarmupLag`, `departureArrival` coolant leaves, `engineContextFields`, `ambientTable`, `raw_temperature_triplets.csv`, oil and coolant columns of `seasonal_drive_master.csv`, `cohort_arrays.json` WarmupCurve, session-ledger notes.
