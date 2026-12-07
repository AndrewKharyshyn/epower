# M847 spec (spec B), Rev 3 (2026-12-07): charge acceptance near the upper SoC limit

Status: DRAFT Rev 3, pre-registered before any result; applies the Director review of 2026-12-07 (order: M849, then M847). Mostly assembles existing blocks; one new cohort split. Rev 2 adds D3 from M849 and the owner answer below. Engine On/Off everywhere is the unified rule (rpm > 400, `tools/engine_on_rule.py`, M845, merged); motored constructs (rpm > 2000 with boost < -0.70 and load < 8 %; boost-verified rpm > 1400 sidecar) are exempt and both are reported, neither is chosen from.

## 1. Question
How does the pack's charge acceptance behave as SoC approaches its ceiling, and how do the vehicle's own responses (regen taper, BMS possible input power, unfuelled motoring at the SoC ceiling) depend on SoC band and temperature class?

## 2. Estimand
Per SoC band (owner display bands 40, 50, 55, 60, 63, 66, 69, 72, 100) and thermal class (warm / shoulder / cold, M314 definition): (a) share of time the BMS-reported possible input power is at the logged maximum (`bmsPowerMap`), (b) regen power percentiles in the demand-controlled subset (`highSocRegen`), (c) motored seconds per 100 km and per engine-second (`lowSpeedDissipation`, rpm > 2000 definition unchanged). Day-clustered percentile bootstrap (seed 42, 4000), n in drives and days with every estimate.

## 3. Method and population
Eligibility: canonical-clean drives (`ens_outlier_v2`), engine state by the unified rule of M845, merged (M845). Support floors n >= 200 and >= 10 drives on >= 5 days per cell. Cells below the floors are drawn exploratory, never zero. SoC-ceiling confounding is explicit: cold drives reach higher SoC ceilings (median soc_max 79.0 vs 69.5 warm), so thermal class and SoC band are analysed jointly and the contrast is labelled a difference between classes, never a temperature effect.

## 4. Sensitivity
BMS logger eras (hp until 2026-09-30, kW after) are kept side by side and never pooled (owner M781). Regen proxies at the M845 threshold. SoC band edges +-1 point.

## 5. Accept / falsify
The assembled view is descriptive. A claim of "taper" requires the band-to-band decline to survive the decel-tercile stratification (as in `highSocRegen.declineByStratum`). Falsified if the decline vanishes inside matched bands. Language: "BMS-reported possible input power (logged / app-calculated)", never "charge acceptance measured".

## 6. Output
Additive payload key `socCeilingView`; one dashboard section replacing the separate text-only descriptions. Director review, blind audit of the three headline cells, Director decision.

## 7. Rev 2 additions
7.1 Cold-versus-warm motoring split (moved from M849 D3): `lowSpeedDissipation` motored seconds per 100 km and per engine-second, by thermal class (warm / shoulder / cold) and by SoC band, at matched SoC bands only (cold drives reach higher SoC ceilings). Day-clustered percentile bootstrap (seed 42, 4000 draws), n in drives and days, contrast Cold / Shoulder minus Warm (disjoint days: bootstrap stratified by class, calendar days as clusters; not paired) with its interval, raw and SoC-band-standardised (one fixed reference mix, as in M439 programme decision c).
7.2 Owner decision (2026-12-07, verbatim "Yes, allow it", `docs/owner_decisions.md`): the contrast may be shown outside the Compare charts, in the SoC-ceiling section. Labelled a difference between thermal classes, never a temperature effect; Cold exploratory below the floors (fewer than 10 effective days: no verdict wording); no article figure without the Opus audit and Andrii's sign-off.
7.3 Known-answer control: the new split builder, run unsplit, must reproduce the stored `lowSpeedDissipation` totals before any contrast is spliced; additive key `socCeilingView`, leaf-level isolation diff.
7.4 Pre-registered falsifiers added: the motoring contrast is dropped from display if it does not survive SoC-band matching (interval spans zero in matched bands) or flips sign between the two motored definitions.
7.5 Open before freeze: Director freeze of Rev 3; blind audit on the three headline cells and the motoring contrast; Director decision.

## 8. Rev 3 (Director review 2026-12-07: revise, definitional; applied)
8.1 Disclosed priors (not findings; seen before this spec, `analyses/dashboard_review_2026-12-06_answers.md` Q6/s7): the motoring split by thermal class (sidecar rpm > 1400: 2.68 / 1.17 / 0.88 % of engine-seconds, cold / shoulder / warm), soc_max 79.0 vs 69.5, `highSocRegen.declineByStratum` (decline in all terciles). They set expectations and are not evidence for this milestone.
8.2 Headline cells, named before freeze: H1 = share of time at the BMS possible-input-power maximum, SoC band 72-100, warm class, post-2026-09-30 (kW) era; H2 = regen power P50 in the demand-controlled subset, SoC band 69-72 versus 72-100, all classes pooled; H3 = motored seconds per engine-second (primary definition), cold minus warm, SoC-standardised.
8.3 Estimand (a): the "logged maximum" is a per-era constant fixed from the logger channel definition (hp era, kW era), plus a stated plateau tolerance, set before any result; never taken from the data being judged.
8.4 Estimand (c): denominators are distance and engine-seconds spent INSIDE each SoC band; the counting unit for n >= 200 is logged samples (seconds); cell grid = band x class x era; the floor of >= 10 drives on >= 5 days applies per cell.
8.5 Standardisation runs over bands with support in BOTH classes only, weights = distance (or engine-seconds for the per-engine-second measure), not the KE-weighted regen mix; the reference mass covered is reported.
8.6 Route-mix sensitivity: urban/non-urban as in M646 and grade class; SoC matching alone leaves descents confounded (mountain pattern). SoC band is a mediator: matching estimates the difference at a given SoC, not the total difference; stated in the label.
8.7 Falsifiers (7.4 replaced): a null or sign-flipping contrast stays in the payload and on the dashboard with no-verdict wording (hiding it would be a false-optimistic selection). The taper falsifier is quantitative: the band-to-band decline interval must exclude zero in each decel tercile, else "taper" wording is not used.
8.8 Known-answer control runs on both motoring definitions (primary and sidecar). Coverage is stated (727 of 796 drives have the motoring channels at the time of writing; recomputed by the script). The stage / STAMP_POLICY entry for `socCeilingView` is specified in the implementation (M716 pattern). The highSocRegen thin flag is hard-coded, not a support rule: the new view applies the support floors explicitly.
8.9 Clerical residuals of the Director confirmation (2026-12-07): 7.1 reference mix is replaced by 8.5 (distance / engine-second weights over jointly supported bands); 8.7 replaces the section 5 falsifier wording ("vanishes inside matched bands"); 8.3 numeric constants, pre-registered here and reused from the released BMS map (`tools/n06_bms_power_map.py` MAX_FLAG_KW): logged maximum flag = input possible power >= 63.70 kW in both eras (kW era 63.75, hp era 63.8 after conversion; quantisation 0.05 kW), no additional plateau tolerance; hold 15 s, nearest-valid 5 s as in the released map.
Status after the Director confirmation: FROZEN (Rev 3 + 8.9).
