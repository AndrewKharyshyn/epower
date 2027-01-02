# M1035: two precision figures for net battery energy (audit 2026-12-31, section 3.2; frozen before the run)

Known before writing: the audit reports about 20 kWh of a 75 kWh net total for a 0.2 A current offset, and 17.6 kWh for the choice of current channel. These are targets to reproduce, not inputs.

- Population: every `drive_master.csv` drive with a `net_draw_kwh` value. Raw file by the project loader.
- Rule: exactly the pipeline's energy rule (current `I`, voltage aligned within `V_ALIGN_TOL`, trapezoid on the current time base, step capped at `DT_CAP_S`, plausible-range quarantine of `sample_bounds.py`), net = discharge minus charge.
- Gate: the recomputed main-channel net equals `net_draw_kwh` within 0.001 kWh on every drive; otherwise STOP.
- Offset figure: 0.2 A x the sum of V x dt over the integrated intervals (the size of the shift of net energy under a constant current offset of 0.2 A; 0.2 A is a stated example, not a measured or estimated offset).
- Channel figure: the same rule with `[BMS] HV Battery Current (High)` in place of the main current, same quarantine bound; drives without that channel are counted and excluded from BOTH sides of the comparison. Reported: net and gross throughput per channel and their differences.
- No interval: these are deterministic sensitivities on this corpus. No correction is applied to any published figure.
- Display: one limitation line. Wording: "sensitivity", never error, bias, drift or corrected.
