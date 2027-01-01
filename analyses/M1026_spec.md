# M1026 (audit 2026-12-31, new analysis 2): the circuit-model resistance map

Rev 0, 2027-01-01, before any map value is computed. Descriptive. The estimator is the one registered as secondary in M1020 (`analyses/M1020_spec.md`, frozen in `analyses/M1020_freeze.json`); this adds no estimator and changes nothing frozen. No payload or dashboard change in this milestone.

## What is shown
Model-derived circuit-model R0 (one 10 s RC term; never measured resistance or DCIR) as a function of pack temperature and state of charge, from the frozen development fit only.

- Data: the frozen development table `analyses/M1020_dev_drives.csv` (eligible rows; sha256 checked against the freeze). No drive after 2026-12-14 is read. No raw file is read.
- Model: the frozen terms (month, voltage-step dt, 1/T, its square, SoC) and the frozen weights (1 / eligible drives that day), refit on that table; the refit must reproduce the frozen coefficients to 1e-9, otherwise stop.
- Evaluation point: temperature 5, 10, ..., 40 C; SoC 60, 65, 70 %; dt = development median; month = the frozen held month (mean of development). The month coefficient is not reported, and no trend, contrast over time or scoring quantity (D) is computed.
- Cell support: a cell is the drives within +-2.5 C of the temperature and +-2.5 % of the SoC. Shown only with at least 10 drives on at least 5 days; otherwise "not supported". Temperatures outside the development range are not evaluated.
- Interval: calendar-day clustered percentile bootstrap of the refit, 4000 draws, seed 42 (same terms each draw).
- Beside each supported cell: the weighted median of the per-drive R0 in the cell (a model check, not a second estimate), and the ratio model/observed.
- Sensitivities, reported: dt at the fast-logger and slow-logger medians (split at 1.1 s); the static and two-RC R0 columns through the same map.

## Reading limits
Longer trips only (447 of 878 source drives are eligible); one vehicle; cold cells have little development support; SoC and temperature were not varied on purpose; R0 from interpolated current depends on logger cadence. No statement about ageing, health or change over time. The registered scoring (to 2027-05-11) is untouched.

## Checks
Known-answer test on a synthetic table (planted coefficients recovered at the evaluation points; unsupported cell masked; stop on a changed input). Blind audit of the values; Director decision.

## Rev 1 (2027-01-01, before any value): Director review, applied as written
1. The refit must reproduce the frozen coefficients within rtol 1e-6, atol 1e-8 (replaces 1e-9; the development table holds 12 digits).
2. New script only; it imports `tools/m1020_ecm.py` and `tools/m948_r_map.py` (hash-locked), checks the freeze, table, script and module hashes, and writes no `M1020_*` file.
3. Model check: predict at each drive's own T, SoC, dt and month; report the frozen-weight median of observed / predicted per cell (replaces the cell-centre comparison).
4. Cells are half-open [-2.5, +2.5); print drives, days, mean T, SoC, dt and month. No extrapolation outside the cell rule.
5. Added sensitivities: a map without the month term; separate fast and slow refits (split 1.1 s, own cell support, else not supported). All at the same T, SoC and held month.
6. A cell where a sensitivity leaves the primary 95 % interval is flagged "depends on the model form".
7. exp(ln R0) is a typical (geometric) level; intervals are pointwise, for the fitted surface, not for single drives.
8. The coefficients were visible in the freeze already; these results cannot alter M1020. The result is **not for display**: dashboard use needs its own decision.
