# M797 spec: next-start minus previous-end pack temperature by gap length, three pair sets (audit Wave C item 10)

Rev 2 (section 8 overrides sections 1 to 7 where they differ; Director review of Rev 1: revise). Committed BEFORE any tool is written or run. Author: main session (Sonnet). Number taken after the CHANGELOG head (M796). Spec only: no code until the Director has reviewed it.

## 0. Verified state (read from the repository)
- `S.heatSoakCarryover` (`compute_summary_arrays._heat_soak_carryover`): every consecutive chronological pair of logged drives with pack temperature at both ends; 706 pairs; per gap bin (6 bins) only `medShedC`, `medTEnd`, `medTStart`, `nAmb`, `medRetainedFrac`. The per-pair `shedC` (= T_end(prev) - T_start(next)) exists transiently in the pair frame `pf`; its quartiles are not published.
- `S.heatSoakGapSensitivity` (M751, carried, report-only): per bin the median retained fraction on set A (all pairs), set C (no definite unlogged movement) and set B (stationary-consistent, cloud-based), with shift, interval and MDE. The audit's "35 % versus 27 % at 6-12 h" is `allPairs.med` 0.3537 versus `C.med` 0.2817 (set B 0.2727). Pair classes: `analyses/M751_heatsoak_pair_classes.csv` (S 504, D 93, U 103, X 6).
- The audit's three switch labels map to: All gaps = set A; No cloud movement detected = set C; Parking consistent = set B. Set B also selects on cloud coverage, so B and C do not bracket the truth (M751 note).

## 1. Estimand and nature of the block
Descriptive. Per gap bin and per pair set: the median and the 25th to 75th percentile of the signed per-pair temperature change `T_start(next) - T_end(prev)` in degrees C (negative = cooling, positive = warmer start), and the pair count. For the dumbbell: the median retained above-ambient fraction on set A and on the parking-consistent set, taken from the existing M751 cells, unchanged. No new test, no new interval on the retained fraction; the quartiles are a spread, not a confidence interval. Wording: "pack temperature at the end of one logged drive and at the start of the next"; "gaps consistent with parking" is a cloud-odometer class, not proof that the car stood still; never "typical battery heat retained" without the set label; the retained fraction is model-derived from the manual driving-time ambient field.

## 2. Population
Exactly the pairs of `_heat_soak_carryover` (706) with the M751 class of each pair joined by the pair key (previous file, next file). Bins: the six published gap bins, unchanged. No pair is dropped beyond the existing pairing rule; pairs without a cloud class (X, 6) appear in set A only.

## 3. Method
1. A report-only tool writes a sidecar of per-pair rows (gap hours, T_end, T_start, delta, class, set flags, arrival day), keyed by the raw sha256 of both files; no file name enters the payload.
2. Per bin and set: n, median, p25, p75 of delta with linear percentiles (as `_csg_med_iqr`); a bin with n < 10 prints its count and the list of deltas is not summarised (count-list rule of M796).
3. Dumbbell values are read from `S.heatSoakGapSensitivity` bins (A median and B/C medians), not recomputed.
4. Identity gate: set A counts per bin equal `heatSoakCarryover.gapBins[].n`; the A median delta equals `-medShedC` per bin.

## 4. Decision rules and gates (frozen before any result)
- G1: A counts and medians reproduce the published bins exactly (identity).
- G2: set C and B counts per bin reproduce M751 `pairsInBin` splits.
- G3: payload carries no drive file name or exact date; a block under 20 kB.
- G4: blind audit reproduces every cell from the raw drive files and the pair-class CSV within rounding.
- Display rule: a bin x set cell with fewer than 10 pairs prints n and no quartiles; set B with fewer than 30 pairs in a bin is marked "few pairs".

## 5. Display (only after the Director decision and the blind audit)
Zero-centred chart of the delta against the six gap bins (median dot, bar for the middle half, count under each bin), with a switch All gaps / No cloud movement detected / Parking consistent and the coverage (pairs of the set over all pairs) printed beside the switch. Dumbbell of the retained fraction, A versus parking-consistent, for bins where both are supported (M751 `supported`), with the 6-12 h annotation bound to `S.*` values, not typed. The cooling time constant and alternative fits stay in the Methods (existing block). Placement: the existing Heat-soak section of the Thermal tab; no new tab.

## 6. Out of scope
New cloud classification, any change of `heatSoakCarryover`, `CAP_KWH`, a battery-life statement, a T1-only probe rebuild (the audit's "compare T1 only with T1" is checked against the pack temperature channel already used; no new channel).

## 7. Questions for the Director
1. Is the quartile spread of a signed delta acceptable without a day-clustered interval, given pairs share days (125 arrival-day clusters)? If not, a day-clustered bootstrap of the median delta is added (seed 42, 4000 draws).
2. Should set C and B both appear, or only the audit's two (A and B)? Recommendation: both, since B also selects on cloud coverage.
3. Is the 10-pair print floor right?

## 8. Director review (Rev 1: revise) and applied changes (Rev 2)
1. Set C = A minus D (M751 definition; U and X stay in C; totals A 706, C 613, B 504). Section 2 "X in A only" is withdrawn.
2. G2 is defined as: B n per bin = `pairsStationaryConsistent`; C n per bin = `pairsInBin` minus D-in-bin from `analyses/M751_heatsoak_pair_classes.csv`; totals 504, 613, 706.
3. Every median delta carries a day-clustered percentile bootstrap interval (cluster = calendar day of the next drive's start, as `soakTauCiMethod`; seed 42, 4000 draws), with n pairs and n days per cell. The middle 50% is labelled spread, not an interval.
4. No A-versus-B or A-versus-C contrast of the delta (nested sets, not pre-registered). The dumbbell prints M751 `shiftPp`, `ci95Pp` and `verdict` beside the two medians; B and C do not bracket the truth (M751 9.1).
5. Two n's are printed and labelled: pairs (delta) and nAmb (retained fraction, e.g. 73 and 66 at 6-12 h). Each floor applies to the n of the quantity shown ("few pairs" mark included).
6. Label for set B: "Stationary-consistent by cloud odometer (set B)", coverage beside the switch; set C: "No definite unlogged movement (set C)". Language-gate rules against bare "parked", "parking consistent" and "car stood still". B also excludes U (no cloud coverage), so B versus C mixes movement with coverage; stated on the page.
7. State the 1 C pack-temperature resolution (integer quartiles, ties); median(delta) is not medTStart minus medTEnd.
8. Basis: the chart is frozen to the M751 registered pairs (706 pairs, 717 drives) with a basis label; pairs added by later ingestions are not classified and are not drawn until the M751 block is refreshed. G1 compares against the registered pairs, not the live `heatSoakCarryover`, and `--check` fails loudly on a mismatch of the registered counts.
9. The per-pair sidecar is committed, keyed by sha256 only; no file name or exact date in the payload.
Q3: the interval prints only where the M751 `supported` rule holds (cells with `supported` false, e.g. 24 h+ set C with 14 pairs, show "exploratory, no interval").
