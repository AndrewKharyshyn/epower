# Blind audit pre-registration: Ah per 100 BMS-SoC points (written 2026-10-11, before any result)

Claim under audit: ~5.0 Ah / 100 SoC pts (95 % CI ~4.75-5.25), ~1.8 kWh / 100 pts at ~353 V; not 2.1 kWh.

## Data
- `raw/*.csv` listed in `drive_master.csv` (file name mapped `YYYYMMDD_HHMMSS.csv` <-> `YYYY-MM-DD HH-MM-SS.csv`).
- Exclude `ens_outlier_v2 == True`. Rows with NaN flag are kept (sensitivity: drop them).
- Channels: `[BMS] HV Battery Current (A)`, `[BMS] HV Battery voltage (V)`, `[BMS] HV State of charge (%)`.
  Time = date from file name + clock time, unwrap midnight (add 24 h when clock goes backwards > 12 h).
- Sign convention determined from data: sign s such that s*I correlates positively with dSoC/dt.
  Q(t) = cumulative trapezoid integral of s*I over the current sample times (Ah). Integration gaps > 10 s:
  the drive is split at the gap (no integration across it).

## Estimator A (drive/segment-level, coulomb counting with offset)
Per contiguous segment (drive split at gaps): dSoC = median of last 5 SoC readings - median of first 5,
dQ = Q(end) - Q(start), T = duration (h). Pooled OLS through origin: dQ = C*dSoC + c*T (c = constant current
offset, A). C*100 = Ah/100 pts. Variant A0 without offset term. Segments with < 10 min duration dropped.
Errors-in-variables: dSoC noise (0.5-pt quantisation + flicker) attenuates C; reported alongside reverse
regression (dSoC on dQ, T) whose inverse brackets from above.

## Estimator B (SoC-transition events, within-drive)
SoC "boundary events": each time the SoC reading changes between consecutive SoC samples from x to y
(|y-x| = 0.5), event level = (x+y)/2 and charge Q at the interpolated time midpoint. Within each segment
regress Q_event on level with segment fixed effects and a segment-specific linear time drift term
(absorbs constant current offset): Q = a_seg + C*level + c*t (c pooled). X is near error-free (boundary
level known) so OLS of Q on level has no EIV attenuation; residual flicker handled by the fixed effects.
Asymmetry: separate fits on rising vs falling events (C_up, C_down; via level*direction interaction).

## Energy
- E1 = C * median pack voltage (kWh/100 pts, "terminal-voltage-equivalent").
- E2 = same as B with Q replaced by terminal energy integral of s*I*V (V paired to nearest-in-time current
  sample, max 2 s gap) -> terminal-energy slope (includes I^2R on charge/discharge).
- E3 = OCV energy: integrate s*I*(V - R_int*(s*I)) ... i.e. V_ocv = V_term - R*I_charge-positive;
  R_int estimated by OLS of V on s*I within short windows (pack-level, drive fixed effects).
## Inference
Calendar day = cluster; percentile bootstrap, seed 42, 4000 draws, resampling days with replacement and
refitting. Report n drives, n days for each estimator.
## Decision rule
Primary = Estimator B. Claim "supported" if B CI overlaps [4.75,5.25] and point within +/-5 % of 5.0 and A
agrees within 10 %; "partly" if direction (well below 2.1 kWh-equivalent ~5.95 Ah at 353 V) holds but point
or CI differ > 5 %; "refuted" if CI includes 5.95 Ah or excludes 5.0 by > 10 %. Disagreement A vs B > 10 %
is reported, not tuned away.

## Addendum (post-hoc, written after first results, before running it)
First run showed forward B (Q on level) = 4.89 vs reverse (level on Q) = 5.43 Ah/100. Diagnostic C: re-define the
fixed-effect unit as consecutive time windows of W in {2, 5, 10, 20, 60} min inside each segment, refit forward and
reverse. If Q random-walk integration noise drives the gap, reverse -> forward as W shrinks and forward is stable;
if SoC (level) itself carries error relative to charge, forward rises as W shrinks. Also Deming/geometric-mean
slope (sqrt(forward*reverse)) reported as a symmetric-error midpoint. This is labelled post-hoc in all outputs.
