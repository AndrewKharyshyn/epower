# M850 spec (spec E), Rev 1 (2026-12-06): continuous SoC episodes across adjacent OBD drives

Status: DRAFT, pre-registered before any result. Additive keys only; per-drive SoC columns (`soc_start`, `soc_end`, `soc_min`, `soc_max`, `soc_band`) are unchanged.

## 1. Owner statements (chat 2026-12-06, verified:false)
- A SoC cycle can span adjacent drives (discharging at the end of drive 1, engine-off start of drive 2 and further discharge); per-drive swing cuts it.
- Engine on at the stop (end of drive 1): only the next drive's swing is counted (no link).
- An unlogged drive in between: not analysable; such pairs are excluded.
- Gap length is NOT a filter, but only OBD-paired drives count.
- The analysed channel is the BMS SoC `[BMS] HV State of charge (%)` (resolution 0.5 pp), not the dash display.
- Logging stops 10-15 s before key-off and starts 20-30 s after key-on; the pack keeps discharging while parked (rate unknown to the owner); the manual says drive >= 30 min after 2-3 months parked (Li-ion pack, owner rechecked).

## 2. Estimand
Per episode (a maximal chain of linked consecutive drives): SoC swing (max - min over the logged seconds), net change, throughput and duration; per-drive swing is reported beside it. The cycle-count and swing statistics currently computed per drive get an episode-level sibling.

## 3. Linking rule (pre-registered)
Consecutive drives i, i+1 are linked iff ALL hold: (a) no unlogged movement between them (odometer continuity <= 0.2 km, plus no MyNISSAN speed-supported movement outside the logs in the gap; days without cloud rows are standstill days); (b) engine off at both boundaries (no rpm > 400, M845 rule, in the last 10 s of i or the first 10 s of i+1); (c) SoC continuity on the RESIDUAL: observed step (SoC start of i+1 minus SoC end of i) minus the parked-drift expectation `-(0.96 + 0.105 x gap_h)` from `S.carOffStandby` (M458: jump per key cycle plus Sen slope, SoC points); drop limit grid 1 / 2 / 3 pp, rise limit fixed at 0.5 pp (the BMS resolution). Gap length is reported as a stratum, never a cutoff; gaps over 3 days are flagged outside the support of the drift model (4 valid pairs in the corpus).

## 4. Descriptive read already made (not payload; scratch analysis, 792 pairs)
784 pairs odometer-continuous, 626 engine-off at both boundaries, 619 valid. SoC step median -1.0 (middle half -2.5 to -0.5), 5 % rise; by gap: <= 0.5 h median -1.0 (88 % within 2 pp), 12-24 h median -2.0 (52 %), 1-3 d -3.5 (33 %). 58 valid pairs drop by more than 5 pp (median -9.5), 4 of them within 30 min: reported as their own stratum by ambient class and gap, never silently kept or dropped. Excluded engine-on-boundary pairs rise in 23 % of cases, supporting rule (b).

## 5. Diagnostics and limits
Boundary diagnostic: speed and pack current in the last and first logged samples, and whether the SoC step tracks them. Parked-drift model not validated beyond days. The 20-30 s unlogged head also means first-logged-sample times (cold-start clock, first onset in a file) trail key-on by that much; disclosed in the thermal methods text, no figure changed.

## 6. Accept / falsify, process
Falsified if the linked-episode swing distribution is indistinguishable from the per-drive one at the matched drive count (links add nothing), or if the large-drop tail is concentrated in a single day or ambient class so the continuity rule is not the cause. Resampling unit: calendar day, percentile bootstrap seed 42, 4000 draws, n episodes, drives and days with every estimate. Director review, blind audit (episode counts and three swing values), Director decision.
