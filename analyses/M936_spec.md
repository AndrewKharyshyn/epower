# M936 spec Rev 1: the cold-cohort later-versus-earlier comparison of the generator-feasibility shares, separated by fuel-rate channel family (pre-registered)

Origin: M928 Director follow-up ("the later-versus-earlier comparison within the cold cohort separated by fuel-rate channel family"), `docs/open_items.md` section 0.0 item 2 (Fuel-PID epoch comparability: season, route, PID epoch and length are confounded) and item 10(c). Type: new analysis (descriptive stratified comparison; no new estimator beyond M928's day-clustered share and two-sample day-clustered difference). Needs this spec, Director review, a blind audit and a Director decision; not an article figure (an Opus audit and Andrii's sign-off would be needed).

## 0. Disclosure: a probe preceded this spec

Before writing the spec I ran a one-off cell count (no interval, no contrast) to see whether the design is feasible at all. It showed, in the PE population of M928 (578 drives with dual > 0 and E_gen > 0), in the cold thermal regime: EARLY with the primary fuel-rate column 69 drives (9 outside), EARLY with the alias-only column 69 (11 outside), LATE (all alias-only) 71 (26 outside). The cells were fixed after seeing per-cell drive and outside counts (the outcome); the comparison is exploratory and outcome-informed, and every verdict sentence carries this label (Rev 2, R1). The interval estimates and the verdict wording below were fixed before any interval was computed. Counts in the result are recounted by the script, never typed.

## 1. Question and estimand

M928 found, in the whole PE population, a larger share of drives outside the feasible generator-allocation interval in the frozen later set (LATE = start key from 20261201195500) than in the earlier files, and labelled it confounded with season, trip length and the fuel-rate channel family. Question: inside the cold cohort only (which removes the warm/shoulder-versus-winter season contrast, because every LATE drive is cold), is the later-versus-earlier difference present when the channel family is held fixed?

Estimand per cell: share of PE drives whose strict feasibility test fails by more than the file's rounding (`out_res` of M928), among cold drives (`seasonal_drive_master.csv` thermal_regime = cold, the M928 definition).

Channel family (per drive, from `analyses/M908_fuel_channel_map.json` `perDrive`): `primary` = the file carries the primary fuel-rate column (the closure reads it); `alias-only` = the file carries only the app-calculated alias column (the new-style PID; the closure reads the alias). Where both exist the two columns are equal (491 of 491 files, M908), so the family is a property of the logger PID set, not of the numbers read. The result stops if any closure drive has no family or if the closure drive count differs from the M928 population.

## 2. Cells and contrasts (fixed)

Cells within cold PE: A = EARLY and primary; B = EARLY and alias-only; C = LATE (alias-only by construction; the script asserts it).
- K1 (family, earlier files): B minus A.
- K2 (period, same family): C minus B.
- K3 (reference, the M928 cold analogue): C minus (A and B pooled).
Method per cell: share with day-clustered percentile bootstrap (seed 42, 4000 draws); per contrast: two-sample day-clustered bootstrap of the difference of shares, days resampled within each cell separately (as `generator_feasibility.two_sample_diff`); one calendar day (2026-12-01) can fall in both B and C: it is reported and the contrast is labelled accordingly. Support rule as M928 (an interval needs at least 7 days and at least 10 drives per cell; below that points only, no contrast sentence). Every figure carries n drives, n days and the interval.

## 3. Covariates and standardised sensitivity (descriptive, never a gate)

Per cell: median trip km and the share under 2 km, median `ambient_start_c` (seasonal master), median `I_sample_period_s` (logger cadence, master), first and last day, outside-share with the strict test (including drives at resolution), median and sum of |gap| of the outside drives (Wh).
Standardised sensitivity: post-stratify K1, K2 and K3 on (a) trip length (under 2 km, 2 km and longer) and (b) start ambient (below or at the pooled cold-PE median, above); each cell is reweighted to the pooled cold-PE stratum mix; a standardised contrast is reported only if every stratum holds at least 5 drives in both cells compared, otherwise "not estimable at this support" (never imputed). These are adjustments for two measured covariates, not a removal of confounding.

## 4. Verdict ladder (fixed before any interval is computed)

1. K2 interval excludes 0 and K1 interval includes 0: "inside the cold cohort the later set is higher than earlier alias-only files; no difference between the earlier alias-only and primary files is established (interval and minimum detectable difference stated)": the later excess is then not attributed to the channel family; it stays confounded with date, temperature and trip length and is not labelled a batch effect.
2. K1 interval excludes 0 and K2 interval includes 0: "earlier alias-only files differ from earlier primary files (higher or lower, with the interval); the difference is a step at the 2026-11-21 family switch, which coincides with the date, so family and date are not separable".
3. Both exclude 0: both contrasts are stated separately, no attribution to either.
4. Neither excludes 0: "no contrast supported at this support"; the minimum detectable difference (2.8 times the bootstrap standard error of each contrast, script-computed) is stated; "not established" is not "no difference".
If a support rule fails for a cell, the verdict is "points only" and no contrast sentence is written. The standardised versions can only weaken or confirm a sentence (a standardised interval that includes 0 where the raw one excludes it is reported beside it and the sentence says "not robust to the adjustment").

## 5. Display and wiring (for the Director to rule)

RULED (Director, Rev 2): payload and registered result only, not rendered on the Fuel tab (the cells are post hoc and outcome-informed and the winter corpus will change them); revisit with the Director after the winter re-read. A registered result `analyses/M936_cold_channel_family.json` (`--run`, `--check`, `--splice`, as M927), a payload block `coldChannelFamily` spliced additively (new key plus stamp copied from `fuelContract`, isolation asserts nothing else changes), an ingestion stage after `generator_feasibility` so it is recomputed at every ingestion (never carried). Rule `M936-cold-channel-family-wording` in `language_gate.py` (kept).

## 6. Wording (fixed)

"Cold cohort only; cells are post hoc (earlier files with the primary fuel-rate column, earlier files with the alias-only column, the later set). The fuel-rate channel family is a property of the logger PID set; it moves with the date, so it cannot be separated from the date, temperature and trip length by this comparison. Descriptive, not a batch effect and not a cause." Never: caused, explained away, corrected, batch effect, proven.

## 7. Falsifiers and checks

- The recounted cells equal the probe counts at the current corpus (if not, the difference is explained before anything else).
- Cells A, B, C partition the cold PE drives exactly (n adds up); family and period are exhaustive.
- Known-answer test: toy data with known shares and a planted day structure reproduce the cell shares and the contrast point estimate exactly, and the bootstrap interval brackets the planted difference; the standardiser reproduces a hand-computed value; "not estimable" triggers under a stratum below 5.
- Blind audit (claim and data paths only): recount the cells from the closure file, the channel map and the seasonal master; reproduce K1-K3 point estimates and the support classification.
- At the winter ingestion the block is recomputed and the verdict re-read (`docs/open_items.md` 0.1 item 10(c)).

## 8. Rev 2 (Director spec review 2026-12-21: go-with-changes, decision revise; applied)

What the design identifies (Director reading of `M908_fuel_channel_map.json`): alias-only files run continuously from 2026-11-21 (one warm stray file on 2026-07-23), so B and C are one contiguous family regime split at an ingestion-batch key; K2 is therefore a pure date / temperature / trip-length contrast within the family, and K1 is a step at the family switch that is perfectly collinear with date. Neither contrast identifies a family effect. Limits recorded: the family switch and the date are perfectly collinear; cold support is about 10 days per cell.

- R1 applied in section 0 (outcome-informed, exploratory label on every verdict sentence).
- R2, R3 applied in section 4 items 1 and 2; all verdict sentences are sign-specific ("higher" or "lower", with the interval).
- R4 Added outcomes to the ladder: (5) one contrast supported and the other points only: only the supported contrast gets a sentence; (6) a low-cluster interval (5 to 6 days): reported as "low-cluster interval" and no verdict sentence; (7) a negative sign: stated as "lower" with the interval. K3 is a reference only and gets no verdict sentence. The intervals are unadjusted 95 % intervals over three contrasts (no multiplicity correction), stated in the caption.
- R5 K2 is labelled "later ingestion batch versus earlier alias-only files (same family, contiguous dates): a date contrast". Sensitivity added: drop the shared day 2026-12-01 from both B and C and recompute K2.
- R6 Added a third one-way post-stratification on `I_sample_period_s`, cut at the pooled cold-PE median (fixed once), and the per-cell cadence distribution (quartiles) is reported, because a change of the PID set can move the polling.
- R7 Standardisation: each covariate is one-way (not crossed); the reference mix and the ambient and cadence medians are fixed once on the pooled cold PE; in the bootstrap, days are resampled within cell and the stratum shares are reweighted to the fixed reference mix in every draw; drives with a missing covariate are counted and excluded from that sensitivity only.
- R8 The minimum detectable difference is 2.8 times the bootstrap standard error (normal approximation, 80 % power, two-sided 5 %). The stop condition compares the closure drive count and the PE count with the values `generator_feasibility.py` writes at run time (not a typed number). The script asserts that C is entirely cold and reports the first and last day of A.
- R9 The caption (section 6) adds: "E_gen is reconstructed from the app-calculated fuel rate".
- Display ruled in section 5. Blind audit REQUIRED (analytical-auditor, Sonnet, high): claim and data paths only; scope: recount A, B and C from the closure file, the M908 map and the seasonal master; reproduce the shares, the K1 to K3 point estimates and intervals (seed 42) and the support classes; handle the shared day; reproduce one standardised contrast.

## 9. Result and decisions (script-written figures in `analyses/M936_cold_channel_family.json`; payload block `coldChannelFamily`)

Cells (cold PE): A 9 of 69 outside (18 days), B 11 of 69 (11 days), C 26 of 71 (14 days); K1 +0.029, K2 +0.207 (interval bound nearest 0 about 0.007), K3 +0.221 (reference); K2 is not robust to the trip-length adjustment and the start-ambient adjustment is not estimable (the later set is almost entirely at or below 0 C). Ladder rule 1. Blind audit (`analyses/M936_audit.json`): reproduced; its first run differed on one drive because the author's brief stated the wrong rounding threshold (0.0005 instead of the code's 0.00015 kWh), corrected and re-run. Director decision (`analyses/M936_director_decision.json`): accept-with-changes, applied (the caveats and numbers stand in the sentences; no new ladder rung); payload only; article: not cleared.
