# M993 spec Rev 1: use of the assumed battery window across linked drives (pre-registered, before any computation)

Owner request (2026-12-30): keep the linked-SoC-episodes section (M850) as the evidence that adjacent logged drives continue one SoC
trajectory, and use it for a window-use method on linked drives. Thesis: the HV battery is a power buffer, not an energy reservoir.
This extends M553 (window use per drive) from one drive to a linked chain. No capacity or SOH statement. CAP_KWH = 2.1 stays verified:false.

## Unit
Episode = maximal chain of >= 2 drives joined by the M850 Rev 3 link rule, imported unchanged from tools/m850_soc_episodes.py
(primary L = 2.0 pp; L = 1.0 and 3.0 sensitivities). Every drive needs an M553 pair stream; a chain containing one without is dropped and counted.
Resampling cluster = calendar day of the first drive of the episode.

## Trace
Per drive: the M553 pair stream, segments split at raw steps > 5 s, trapezoid integrals Q (Ah) and E (kWh, terminal). The episode trace
concatenates all segments in time order, each starting where the previous one ended: no charge is assumed to move in any gap, within a drive
or while parked (an assumption, stated on screen).
- E1 primary: excursion = max - min of the concatenated trace.
- Brackets: lower = the largest single-segment excursion in the episode; upper = the sum of all segment excursions (the M553 convention).
- Parked-step sensitivity: add at each drive boundary an offset of step_pp / 100 x CAP_KWH (assumes one reported point = 1 % of the assumed window).

## Estimands (per episode, equal weight; day-clustered percentile bootstrap, seed 42, 4000 draws; CI only if n(1-q) >= 5 and days >= 5)
- p50, p90, p95, max of episode excursion (Ah; terminal kWh), and of reported SoC swing (points).
- Share of the assumed window (kWh / CAP, CAP in {1.5, 2.1, 3.0}); share of episodes with share >= 1.0.
- R = sum of gross_throughput_kwh over the episode / episode terminal-energy excursion (primary trace); median with CI.
- Paired with the same episodes' largest single-drive excursion (M553 per-drive upper bracket): median ratio episode / largest drive.
- Strata: all episodes (default), and by cadence composition (all fast, all slow, mixed). No contrast between strata.

## Falsifiable rule (M553 R6, unchanged, applied to episodes)
"consistent with buffer use" iff the lower 95 % bound of median R > 2 AND the share of episodes with share >= 1.0 at 2.1 kWh is <= 5 %;
otherwise "not supported". Reported also at 1.5 kWh and for the upper bracket; a different verdict in any of these is shown, not resolved.
Exploratory label below 10 episodes or 5 days.

## Known answers (STOP on a miss)
K1 a one-drive chain reproduces the M553 per-drive net charge; K2 synthetic two-segment chain: concatenated range equals the analytic value;
K3 lower <= primary <= upper for every episode; K4 |sum of segment nets| <= primary <= sum of gross_throughput_kwh + 1e-4 (energy);
K5 episode count and membership equal M850 at L = 2.0.

## Payload and display
Additive key `windowUseEpisodes` (no existing value changes); tool tools/window_use_episodes.py, ingestion stage after soc_episodes and window_use.
Display: its own section on the Records tab after the window-use section. Words: "integrated, estimated", "terminal energy"; never capacity,
depth of discharge, cycles, state of health, measured, proves. Not an article figure.

## Rev 2 (2026-12-30): Director review (verdict revise), adopted in full; FROZEN before code. Where this differs from Rev 1, this governs.
1. Rule basis = the UPPER bracket (the M553 additive convention): median R lower 95 % bound > 2 AND share >= 1.0 <= 5 %. The concatenated trace is the
   displayed estimate only. If the verdict differs between upper bracket, concatenated trace, 1.5 kWh, the parked-step case or the current-offset case:
   "assumption-dependent", never "consistent".
2. Parked step: discharge-positive offset at each boundary = -step_pp / 100 x CAP (kWh), for each grid CAP; Ah = kWh / median pack voltage of the episode.
   Also report upper bracket + sum of |offsets|; that value enters the rule.
3. Current-offset sensitivity (M553 R7: I - I_offset_A_applied and - I_offset_2p_A_applied, accumulating along the chain) and the gap time share are reported.
4. R rises mechanically with chain length (one full cycle already gives 2): R is shown by number of drives per episode and beside the same drives'
   single-drive R; "R > 2 alone is weak evidence" is stated.
5. Verdict per cadence composition. All episodes are labelled "Both cadences (compiled)" and are never the default view (M856); mixed chains shown separately.
6. Headline episodes use links in the informative gap strata only (M850 R2 / 8.3); all strata as sensitivity. The verdict must hold at L = 1.0 and 3.0,
   otherwise "limit-dependent".
7. Paired ratio: the same trace convention on both sides; it is >= 1 by construction and is not a finding.
8. Share >= 1.0 is given as count / n with a one-sided upper 95 % bound; 0 / n is not proof of <= 5 %. If the upper bound exceeds 5 % this is stated.
9. K5 is checked before any drop; drops by reason and chain length are reported. K1 also reproduces both M553 brackets. K4 tolerance 1e-9 kWh on the trace
   identity; the gross-throughput bound uses 1e-4 kWh because the master column is stored rounded (M553 TOL_GROSS_KWH).
10. Blind audit: scope fixed now = all headline episodes; the auditor recomputes episode count, the upper-bracket and trace excursion percentiles, R median
    and share >= 1.0 independently from raw. Then Director decision.
Language: "consistent with continuation of the SoC trajectory" (never "evidence that"); "linked episode"; "integrated, estimated"; banned also "pooled", "comparable".

## After the computation (2026-12-30): audit and Director ruling; the frozen rule is unchanged
- Blind audit (analytical-auditor): episode count, medians, R with CI and the counts at or above 2.1 kWh reproduced exactly from raw (analyses/M993_audit.json).
  Method finding: the sum of segment excursions grows with the number of segments and is not a bound on window use for chains.
- Code-to-spec correction: the first code downgraded only a "consistent" basis verdict; Rev 2 change 1 says any disagreement is "assumption-dependent". Fixed, tested.
- Rev 2 change 3 completed: current-offset cases also on the concatenated trace.
- Director ruling: publish "assumption-dependent" with both quantities; the summed one is named "sum of segment excursions", never an upper bound or window use;
  reported-SoC swing in points only (span x 2.1 kWh rejected); single-cadence default; no article use. A rule on the trace needs a new spec.
