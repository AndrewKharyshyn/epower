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

## 8. Rev 2 (2026-12-07), written before any M850 result; supersedes Rev 1 where it differs. Status: DRAFT for Director review
Roadmap gate: primary drop limit, day-blocked drift fit, null of random pairs. Everything below is pre-registered; Section 4 of Rev 1 is a scratch descriptive read and chooses nothing.

### 8.1 Primary drop limit
- PRIMARY residual drop limit = **2.0 pp** (rise limit 0.5 pp, the BMS resolution). Basis: it is the middle of the Rev 1 grid and equals four times the BMS resolution, a wording-free engineering choice fixed before the episode build; it is NOT tuned on the episode swing outcome. Grid 1.0 and 3.0 pp are labelled sensitivities. No other limit is ever promoted to primary after seeing results; a different primary needs a new spec revision.
- A pair whose residual drop exceeds the limit is `broken` (no link). The count of pairs by outcome (linked / broken-drop / broken-rise / engine-on boundary / odometer discontinuity / missing SoC) is reported beside every episode statistic, with the large-drop stratum (> 5 pp, Rev 1 section 4) listed by gap and ambient class, never silently dropped.

### 8.2 Day-blocked drift fit (no in-sample circularity)
- The parked-drift expectation `-(jump + slope x gap_h)` is the M458 Sen-slope fit (`carOffStandby`) estimated on ALL pairs. Using it to link pairs and then judging the linked pairs against it is circular. Rev 2 therefore uses a **day-blocked leave-one-arrival-day-out** refit: for the pair whose successor starts on day d, the jump and the Sen slope are refit on every pair whose arrival day is not d (same estimator, same unit as `tools/standby_ci.py`). The residual and the link decision use that out-of-day expectation. The in-sample (all-pairs, released) expectation is the labelled sensitivity.
- Report: the distribution of out-of-day versus in-sample residuals, the share of pairs whose link decision differs between the two, and the stability of the refit (min / max of jump and slope over the left-out days).

### 8.3 Null of random pairs
- Purpose: show the continuity rule links adjacent drives because the SoC trajectory continues, not because most SoC steps are small anyway.
- Null: for every adjacent engine-off pair, replace the successor by a drive drawn at random from the eligible drives of OTHER calendar days (with the same engine-off start condition and the same gap-length stratum edges: <= 0.5 h, 0.5-12 h, 12-24 h, 1-3 d, > 3 d), compute its residual against the same out-of-day expectation, and record the share passing the primary limit. 4000 draws, seed 42. The null pass share is reported with the observed adjacent pass share per gap stratum, day-clustered percentile interval on the observed share (calendar day of the successor).
- Reading rule (pre-registered): the continuity rule is **informative** in a stratum only if the observed pass share exceeds the null pass share by more than the larger of the two interval half-widths; where it is not informative (expected for long gaps) the stratum is reported but episodes through it are labelled `not distinguishable from chance`, and the headline episode statistics are shown for the informative strata only plus all strata as a sensitivity.

### 8.4 Estimand, unchanged parts, support
- Episode statistics as in section 2 (swing, net change, throughput, duration, drives per episode) with a per-drive sibling at the matched drive count. Calendar day is the cluster; seed 42, 4000 draws; n episodes, drives and days with every estimate. Support floors as the repository rule (>= 200 logged s, >= 10 drives on >= 5 days for a displayed cell; fewer = exploratory or not shown).
- Eligibility: canonical-clean drives (`ens_outlier_v2` false), engine boundary test = rpm > 400 in the last 10 s of i or the first 10 s of i+1 (`tools/engine_on_rule.py`; no new literal), odometer continuity <= 0.2 km, MyNISSAN movement check as auxiliary only (days without cloud rows are standstill days).
- Added falsifier (with Rev 1 section 6): the episode build is falsified as a method if the null pass share is within the interval of the observed pass share in the short-gap stratum (<= 0.5 h), where continuity should be strongest.

### 8.5 Process and language
Payload: one additive key `socEpisodes` (cells by stratum and limit, episode statistics, null, drift-fit stability, pair-outcome counts, coverage); arrays-only splice with isolation diff and a known-answer control (the per-drive swing sibling reproduces `soc_max - soc_min` of the master). Display: a section in the existing SoC/battery area, descriptive, no new tab, no intro box. Wording: "linked episode", "continuity rule", never "proven continuous"; the unlogged 20-30 s head and 10-15 s tail disclosed; parked drift model not validated beyond days. No article figure without the Opus audit and Andrii's sign-off. Blind audit: episode counts for the primary limit, the null pass share in the short-gap stratum, three episode swing values. Director decision after audit.
