# M813 spec: day-blocked permutation test of regime persistence across days (roadmap F8; M803 Director follow-up)

Rev 1. Committed BEFORE the new statistic is computed. Author: main session (Sonnet). Analysis milestone: needs a Director review of this spec, a blind audit of the result and a Director decision before any dashboard or statement wording changes. No article use.

## 0. Verified state (read from `compute_summary_arrays.py` and the payload)
- Two permutation tests exist for the regime sequence (`regimeTransition`, M142 and its M-hardening block):
  1. `persistence.permutationP` (`_regime_persistence`, about line 7060): pools ALL drive-type labels of all runs, shuffles them globally and refills the same run lengths; statistic = same-state share. It is NOT day-blocked: it treats drives as exchangeable although drives of one calendar day resemble each other (one commute day, one trip day). The G-test beside it counts 712 transitions as independent observations (no day clustering). This test is cited on the Methods card ("G-test & label-permutation test") and in the register entry "Operating-regime sequencing is not memoryless".
  2. `permutationTest` (`_regime_transition_hardening`, about line 7390; shown on the Distribution tab): shuffles labels WITHIN each calendar day inside a run and keeps the day structure; statistic = G of the transition matrix. It tests whether the within-day ORDER matters given each day's composition; it cannot say whether persistence exists ACROSS days, because every day's composition is preserved by construction.
- Consequence: no existing test answers "do consecutive days resemble each other more than a random ordering of the same days would produce". The synthesis statement ("same-type drives cluster together above the independence baseline across the logged period") claims exactly that kind of persistence.
- `regimeTransition.nDays` = 140 calendar days (payload), `nTransitions` = 712; the day-clustered intervals of the transition probabilities exist (`dayClusteredCI`). No new statistic has been computed for this spec (no peeking); the counts above are public payload values.

## 1. Estimand and population
- Population: the same classified drive sequence as `regimeTransition` (drive types urban, mixed, mixed_highway, highway; chain breaks at unknown-type drives and over-threshold gaps; the runs ("segments") are the existing ones).
- Units: calendar day = block (the resampling cluster, as everywhere in the study). Each run is a sequence of day-blocks, each block the in-order list of that day's drive types.
- Transition pairs are classified as within-day (both drives on the same calendar day) or across-day (consecutive drives on different days, no chain break between them).
- E1 (primary): across-day same-state share T = (number of across-day pairs with the same type) / (number of across-day pairs), over all runs. Companion: across-day Cohen's kappa (agreement of the from-type and to-type of across-day pairs above chance) and the across-day G statistic.
- E2 (descriptive, no test): the within-day same-state share, the across-day same-state share and the numbers of each kind of pair.
- Null (day-block permutation): within each run, shuffle the ORDER of the day-blocks (keep every day's internal sequence, composition and length), recompute T from the new boundaries. 5000 draws, seed 42, one-sided p = (1 + count(T* >= T)) / (5000 + 1). Within-day pairs do not change under this null; only the across-day boundaries do. Runs with a single day-block contribute no change.
- Stratified variants (sensitivities, pre-registered):
  - S1 permute day-blocks only within the same ISO calendar week (controls week-scale drift such as one trip week).
  - S2 permute day-blocks only within the same calendar month (controls season-scale drift).
  - S3 the same statistic with kappa and the across-day G statistic.
  - S4 the global-shuffle p already published (`persistence.permutationP`) and the within-day p (`permutationTest`) restated beside the new p, so the three tests are shown together with what each null preserves.
- Every estimate reports n across-day pairs, n runs with at least two day-blocks, n days and the permutation count.

## 2. Decision rule (pre-registered, written before the result)
- The statement "same-type drives cluster together across the logged period" is kept as written only if the primary test and S1 both give p < 0.05. If the primary test gives p >= 0.05 or S1 gives p >= 0.05, the Director decides a rewording to within-day persistence (with the across-day result stated as "not established at this support") and the register entry and Methods card are re-worded in a separate wording milestone; no figure is silently dropped.
- Report disagreement between the tests; do not tune the null so that the tests agree. A p below 1/5001 is reported as "< 0.0002".
- An M803-style escalation applies: a result that moves the published statement flips the decision and goes to the Director.

## 3. Method and delivery
- A function `_regime_transition_daypermute(...)` next to `_regime_transition_hardening` in `compute_summary_arrays.py` (same segment and day inputs; utf-8 IO; deterministic seed), writing `regimeTransition.permutationTestDayBlocks` (additive key). Delivered by the additive-splice pattern (compute only the changed key, deep diff, leaf splice), as the hardening block was; the function runs at every ingestion with the other regime blocks (`docs/open_items.md` lists the stage).
- Known-answer tests (`tests/synthetic/`): (a) a hand-built sequence of 6 days where every day is one type and consecutive days alternate: T = 0 exactly and the permutation p is large; (b) a sequence of long runs of the same type across days: T = 1 and p minimal; (c) a sequence where each day is internally mixed but day order is random: the within-day share is high, T near the marginal, p large (the within-day test would reject while the day-block test must not); (d) determinism (same seed, same p) and invariance to the order in which the day-blocks are listed.
- Blind audit (`analytical-auditor`, Sonnet, high): given the claim, the data path (`drive_master.csv`, the regime labels' definition and the chain-break rules) and not the author's code, reproduce the across-day pair counts, T and the primary p (tolerance for p: within 3 standard errors of the permutation estimate; counts and T exact).

## 4. Out of scope
Wording changes of the statement or register (separate milestone after the Director decision), the Sankey/GTR items, second-order models, the cohort strata, any change to the existing `persistence` or `permutationTest` values, the Ukrainian companion.

## 5. Questions for the Director
1. Is the across-day estimand and the day-block-order permutation the right null for "persistence beyond day-level clustering", and is the primary version (whole run) or the week-stratified version (S1) the one that governs the decision rule?
2. Should the G-test p (independent transitions) be flagged as not day-clustered on the Methods card now (a wording item), independent of the result?
3. Is the decision rule (keep the statement only if primary and S1 both p < 0.05) right, or should S2 (month) also be required?
4. Is the evidence status ("derived") to stay on the statement while the day-blocked result is pending, with the disclosure on the Methods card?
