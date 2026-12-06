# M847 spec (spec B), Rev 1 (2026-12-06): charge acceptance near the upper SoC limit

Status: DRAFT, pre-registered before any result. Mostly assembles existing blocks; one new cohort split.

## 1. Question
How does the pack's charge acceptance behave as SoC approaches its ceiling, and how do the vehicle's own responses (regen taper, BMS possible input power, unfuelled motoring at the SoC ceiling) depend on SoC band and temperature class?

## 2. Estimand
Per SoC band (owner display bands 40, 50, 55, 60, 63, 66, 69, 72, 100) and thermal class (warm / shoulder / cold, M314 definition): (a) share of time the BMS-reported possible input power is at the logged maximum (`bmsPowerMap`), (b) regen power percentiles in the demand-controlled subset (`highSocRegen`), (c) motored seconds per 100 km and per engine-second (`lowSpeedDissipation`, rpm > 2000 definition unchanged). Day-clustered percentile bootstrap (seed 42, 4000), n in drives and days with every estimate.

## 3. Method and population
Eligibility: canonical-clean drives (`ens_outlier_v2`), engine state by the unified rule of M845 once merged (until then, the current rule is stated). Support floors n >= 200 and >= 10 drives on >= 5 days per cell. Cells below the floors are drawn exploratory, never zero. SoC-ceiling confounding is explicit: cold drives reach higher SoC ceilings (median soc_max 79.0 vs 69.5 warm), so thermal class and SoC band are analysed jointly and the contrast is labelled a difference between classes, never a temperature effect.

## 4. Sensitivity
BMS logger eras (hp until 2026-09-30, kW after) are kept side by side and never pooled (owner M781). Regen proxies at the M845 threshold. SoC band edges +-1 point.

## 5. Accept / falsify
The assembled view is descriptive. A claim of "taper" requires the band-to-band decline to survive the decel-tercile stratification (as in `highSocRegen.declineByStratum`). Falsified if the decline vanishes inside matched bands. Language: "BMS-reported possible input power (logged / app-calculated)", never "charge acceptance measured".

## 6. Output
Additive payload key `socCeilingView`; one dashboard section replacing the separate text-only descriptions. Director review, blind audit of the three headline cells, Director decision.
