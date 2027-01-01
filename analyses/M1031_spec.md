# M1031 (audit 2026-12-31, item A4 / N08, N09): monthly residuals of the closure term; weeks and timing flags on the SoC-speed power maps

Rev 0, 2027-01-01, before any monthly, weekly or shifted value. Scope set by a Director review: M998-15 (spread step and cadence) is closed as covered (M1005 state slopes and cadence strata, cell-spread step; another look would overlap M949); M998-14 is wording only; the BMS power map and the recovery maps are not touched (register polling; B6 failed).

## N08: month-implied residual of the closure term (`S.additiveCompanions.netEnergy.monthly`)
Estimand per calendar month: `r_m = 1000 x sum(energy_residual_kwh_corr2p) / sum(integr_time_h x V_pack_median)`, in A: what that month alone would add to the applied term to close its SoC ledger. Population as the offset solve (`energy_residual_kwh`, `duration_s`, `V_pack_median` present, not `f_domain_2p`). Also per month: residual kWh, net SoC change (points), drives, days. Interval: days resampled within the month, seed 42, 4000, applied term held fixed. Floor: 10 drives on 7 days, else counts only. Gate: the pooled implied term from `energy_residual_kwh` reproduces `offsetUncertainty.pointEstimateA` to its rounding, else stop. Not a trend test, not a forward residual, not a monthly re-correction; the adjusted net is unchanged. The residual mixes sensor offset, SoC re-estimation, the assumed 2.1 kWh (unverified) and temperature, and roughly cancels over the corpus by construction.

## N09: weeks and timing on `S.socControlSurface.netPowerContour`
Per shown cell, additive leaves only:
- `nWeeks`: ISO weeks among the contributing days; "few weeks" if below 4.
- week-block interval (ISO weeks resampled, per-day means kept, 4000, seed 42); "week-sensitive" if the day interval excludes 0 and the week interval includes it.
- timing: net power shifted by -1 s and by +1 s against SoC, speed and rpm within each drive (time-based shift on the 1 Hz grid; seconds without a partner dropped), the cell recomputed at the same floors. "Timing-sensitive" if either shift flips the sign or changes the value by more than half the width of the day interval; a cell that loses support is "not comparable".
Existing values, intervals, thin/exploratory marks and acceptance stay identical (checked leaf by leaf). Flag counts per map are reported; no cell is hidden. The flags are unadjusted for multiplicity; an unflagged cell is not "robust"; +-1 s is an assumed shift, not a known lag.

## Display
N08: a small table in the net-energy companion card. N09: tooltip lines and one count line under each map; HTML text at 11 px or more. Wording: "month-implied residual of the closure term" (never sensor drift, measured offset or corrected); "timing-sensitive under a 1 s shift" (never wrong or timing error).

## Checks
Known-answer tests; leaf-level equality of the existing values; blind audit of both; Director decision.

## Rev 1 (2027-01-01, before any result): Director check applied
1. N08 gate: the pooled solve sums residual and hours over drives not in `f_domain_2p`, with the pack-voltage weight taken over ALL drives with residual, duration and voltage; the gate uses exactly that. `r_m` uses sum(h x V). Hours are `integr_time_h`, falling back to `duration_s`/3600 in `r_m` (as the removal does); the gate sums skip a missing value.
2. N09 shift: only the net power is shifted, on the full 1 Hz grid before rows are dropped; SoC, speed, rpm stay.
3. N09 sign flip counts only where the day interval excludes 0 (an interval touching 0 includes it). Half width = (hi - lo)/2, on the stored 4-decimal values. Either shift triggering gives timing-sensitive; else either unsupported gives not comparable.
4. N09 weeks: ISO year-week over days with at least 10 s; a draw is the mean over all days of the drawn weeks. Below 4 weeks no week interval: not assessed. Intervals from few weeks can be too narrow.
5. M998-14, wording only: the dashboard sentence calling the ratio an estimate of internal resistance conflicts with the statement that it is not; it becomes 'a resistance proxy, not the internal resistance of the pack', and the old wording is added to `language_gate.py`.
