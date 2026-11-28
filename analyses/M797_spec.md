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

## 9. Blind audit, Director decision and applied changes (recorded after implementation)
- First blind audit (brief without the class-join gap rule and the grid rule): 706 pairs, set sizes A 706 / C 612 / B 504, n and days equal in 17 of 18 cells; the one miss was a pair whose M729 gap differs from its own gap by more than 0.01 h (class X by the M751 join rule), stated to the auditor afterwards. With the class rule and the stated grid rule: counts and days 18/18, but 14 of 18 cells differed in median, quartile or interval (largest 1.0 C on a median or quartile, 1.5 C on an interval end).
- Cause, traced drive by drive (709 drives with a value): `compute_summary_arrays._battery_temp_traj` takes the pack mean as the mean over the sensors that have a value at each 1 s grid second (ffill limit 3), so the FIRST grid second can average fewer than four sensors (example: two of four sensors, 40.0 against 37.25 C with all four). 120 drives differ in `pm_start` (range -5 to +4 C) and 57 in `pm_end` against a rule that needs all four sensors. M797 inherits the registered function unchanged (A-set median delta equals the published `medShedC` exactly, G1); the convention is the same one behind the published heat-soak block, which is not changed here.
- Director ruling (revise): G4 as frozen (every cell within rounding) is not met under the registered convention alone; recorded as a deviation explained by the start-sample convention, not as a pass. R1: the tool computes a sensitivity with start and end taken only at grid seconds where all four sensors have a value, stored as `heatSoakDelta.sensitivityAllSensors` and shown beside the primary, labelled "sensitivity", never "corrected", "true" or "more accurate", the primary never called an error. R2: the number of pairs whose delta changes is printed per bin (`pairsChangedVsPrimary`). R3: the blind auditor re-runs with the registered first-second convention stated as the rule and must match the primary 18/18, and separately must match the sensitivity 18/18; G4 closes only on both. R4: the CHANGELOG records the deviation and this ruling. R5 (separate later milestone, not started): assess the convention's effect on the published `heatSoakCarryover` and the soak time constant as a provenance-style sensitivity; no silent change.
- Re-audit round 3: the sensitivity reproduced 18/18 (n, days, median, quartiles, interval; 215 changed pairs). The primary did not reproduce from the brief because the grid alignment was not stated: the registered function resamples on a datetime index, so 1 s bins start at whole clock seconds, while the auditor's timedelta index puts bin edges at the first sample's sub-second offset (drive 2026-05-23 22:21:03: first bin holds 2 of 4 sensors, 40.0 C, under whole-second bins and all four, 37.25 C, under the offset bins). The alignment is now part of the stated convention (`primaryConvention`); a convention that depends on bin phase is itself part of the sensitivity finding. Round 4 (blind) re-runs the primary with the alignment stated.
- Language: name the convention ("start = first logged second, mean of the pack sensors reporting at that second, may be fewer than four"); positive deltas in the 0-6 h bins are not read as physical warming of the pack, they are within the start-sample convention sensitivity.
- Round 4 (blind, grid alignment stated): the primary reproduces 18/18 and the sensitivity 18/18 (n and days exact, medians and quartiles within 0.01, intervals within 0.5 in all 36 cells), changed pairs per bin [120, 38, 13, 22, 16, 6] (215 of 706) equal; auditor verdict accept. G4 closes on both conventions per the Director's R3. The deviation of the first rounds (14/18 cells) is recorded above and explained by two undefined parts of the brief (the class-join gap rule, then the grid alignment), not by a difference in the result.

## 10. Erratum (recorded in M799)
Section 9 quotes "120 drives differ in `pm_start` (range -5 to +4 C) and 57 in `pm_end`". Those counts came from the auditor's earlier per-drive file, which M799's second blind audit found stale. The tool's own counts (`tools/pm_convention_sensitivity.py`, controls V1 and V2, confirmed by the audit) are 114 `pm_start` and 128 `pm_end` changes on 709 drives. The pair-level figure used on the M797 page, 215 of 706 pairs with a different delta (by bin 120, 38, 13, 22, 16, 6), is unaffected and was reproduced. No payload or page text of M797 quotes the per-drive counts.
