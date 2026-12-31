# M1000: battery net power by charge level and speed (revision of the M224 block `socControlSurface`)

Pre-registered before any new result is computed. Status: Rev 2 (Director: revise, all points adopted, no second round).
The M224 values (rpm > 800, 3-day floor) had already been seen when this was written.

## Question
At a given pack state of charge (SoC) and vehicle speed, what is the average net battery power (charge positive),
with the engine on and with the engine off? Descriptive map of one vehicle; not the control law, not causal.

## Data and eligibility
- 1 Hz grid of `m119v2_model.build_grid` (unchanged), per drive, from raw/ = sha256-verified originals (M366).
- Canonical-clean drives only (`ens_outlier_v2` false). New: the M224 block used all drives.
- A second needs SoC, speed, rpm, pack voltage and current. Engine on: rpm > 400 (`tools/engine_on_rule.py`). New: was > 800.
- Cells: SoC centres 40..85 step 5 (half-width 2.5), speed centres 0..130 step 10 (half-width 5), as in M224.
  Seconds outside the grid are counted and reported, not clipped into edge cells.
- Net power = grid `chg_kw - dis_kw` (kW). 1 Hz values with voltage and current carried up to 5 s; no integration, so the M999 rule does not apply.

## Estimand and interval
- Primary: per cell, the mean over calendar days of each day's mean net power (each day counts equally).
  A day counts in a cell only with >= 10 s there; seconds dropped by this are reported. Not a time average or energy balance.
- 95 % percentile bootstrap over the cell's contributing days, seed 42, 4000 draws, per cell.
- Secondary (tooltip only): the same construction for the share of seconds with net power > 0.
- Support floor: a cell is shown only with >= 10 distinct days (was 3). Below it: blank, value null. 10-19 days: shown, marked exploratory.
- A shown cell is "sign not established" when its interval includes zero, or when its sign differs in S1 or S4;
  drawn visibly differently.
- No multiplicity adjustment: intervals are per cell and labelled so. No contrast between cells or between the
  engine-on and engine-off maps is tested or worded.

## Sensitivities (payload, not drawn)
S1 time-weighted pooled mean (sum of power / sum of seconds) with the same day bootstrap: count of shown cells
whose sign differs from the primary, listed. S2 floors of 5 and 20 days: number of shown cells.
S3 engine threshold: number of seconds whose engine state differs between > 400 and > 800.
S4 only seconds with native (not carried) voltage and current; same sign comparison as S1.
`zeroCrossing*` and `conditionSensitivity` are recomputed with the same eligibility and engine rule, so the block has one definition.

## Accept / reject
The map is shown if: the engine-on and engine-off maps each have >= 20 shown cells; S1 and S4 sign differences, each per map,
among cells whose primary interval excludes zero, are <= 5 % of those cells; the blind audit reproduces values, intervals, day counts and mask.
Otherwise it stays payload-only and the reason is recorded. A cell whose interval includes zero has its sign not established.

## Display
- Charts tab, own section directly after `soc-by-speed`, titled 'Average net battery power by charge level and speed
  (descriptive)', labelled 'all clean drives, every mode', 'each day counts equally', 'charge positive'. Edge cells are
  labelled by their true range (first speed cell 0-5 km/h). Engine on = rpm > 400 and may include motoring.
- Two heat maps (engine on, engine off), diverging colour centred at 0 kW, one common scale. Tooltip: kW, interval,
  days, seconds, charging share. Blank cells below the floor.
- The zero-crossing SoC line and `conditionSensitivity` are NOT drawn (several sign changes per speed column).
- One corpus-wide view in every cohort mode, labelled as such. No cohort split in this milestone.
- Wording: "average net battery power calculated from logged pack voltage and current"; never "control map",
  "control strategy", "target SoC", "measured", "neutral line", "typical"; no on-versus-off comparison. Note beside it: cells also differ in load, acceleration and grade,
  so a cell is not the effect of SoC or speed.

## Limits (stated beside the maps)
Engine state itself depends on SoC, speed and load; up to 280 unadjusted intervals, so some exclude zero by chance;
current-sensor offset is not in the interval and matters near 0 kW; two logger cadences and the corpus season mix are
pooled.

## Owner request
`docs/open_items.md` allows showing this block only on the owner's request: given in chat 2026-12-31 ("Go with the
charge-level × speed map").

## Out of scope
The hazard surface (`socHysteresisV2.surfaces`), cohort maps, regression or smoothing across cells.
