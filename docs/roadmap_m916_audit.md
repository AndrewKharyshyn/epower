# Roadmap: implementation of the independent M916 audit (written 2026-12-17)

Source: `epower_M916_integrated_audit.md` (17 Dec 2026, snapshot `epower-main(20261217-111904).zip`, master MD5 `68d1189870cf86c8155ce248af29a465`). Feasibility triage by the main session plus a Director ruling (research-director, Opus, 2026-12-17). Owner sign-off on this roadmap is still pending: nothing below is started.

## 0. Preconditions and ground rules

1. **The working tree was behind `origin/main` when this was written.** Local `claude/dashboard-next` sat at M908; `origin/main` was at M918 (M909-M918 merged). Before any step: `git fetch origin main && git checkout -B <new-branch> origin/main`, then `python tools/state.py`. Re-verify every defect below on the fresh tree (the audit and the 2026-12-17 spot checks agree that the following still exist on `origin/main`: hardcoded M739 path, stale scenario text, `bk[0]`, the ambient `represented` denominator; no physical SoC range check). Do not trust this file's line numbers: they come from the audit and the M908 tree.
2. **Milestone numbers are proposals.** M919 was the next free number on 2026-12-17. Check `origin/main`, open PRs and `analyses/M9*` before every spec (M902 collided once).
3. **One payload branch at a time** (`drive_master.csv` / `summary_*.json` conflict). Milestones below are sequential on the payload path; the pure-doc or pure-tooling ones may run beside them only if they touch no payload file.
4. **Audit numbers are known-answer targets, never typed into the repo** (owner decision 2026-10-01/02). They appear below only as acceptance targets for a test or a blind audit; every shipped figure comes from a script-written JSON.
5. **Standing constraints that cut the audit's recommendations** (Director ruling): M807 (no intro box, "Jump to" or section index on any tab), M360 (Sankey shown by default, residual explicit, alpha* never drawn), day-cluster bootstrap is the primary resampling unit, M456 road-load cross-validation stays parked, no change to `CAP_KWH`, "re-issued after range filter" (never "corrected"), generator flows "estimated / reconstructed", never "measured". The +0.3867 A offset is a stress test, not a correction.
6. **Every milestone** follows: spec (`analyses/M###_spec.md`, hash recorded in the CHANGELOG before the first run) -> Director review -> implementation (Sonnet, medium) -> blind audit where marked (`analytical-auditor`, claim + data path only) -> Director decision -> `tools/changelog_draft.py` entry (old -> new figures, cause, provenance) -> `python tools/ci_local.py` + `python release_check.py` + `python tests/synthetic/test_encoding_guard.py` -> dashboard change rule (SendUserFile render + commit with sources) -> PR (merge commit) -> tag `M###` -> restart branch from `main`. Python I/O passes `encoding="utf-8"`. Corpus anchor: MD5 verified before and after.

## 1. Sequence at a glance

| Order | Id (proposed) | Track | Type | Blind audit | Depends on |
|---|---|---|---|---|---|
| 1 | M919 | A | fix, payload | yes | fresh branch |
| 2 | M920 | A | fix, payload + tooling | conditional | M919 merged |
| 3 | M921 | A | wording | no (Director wording review) | M920 |
| 4 | M922 | A | CANCELLED (owner 2026-12-17: no accessibility, no navigation aids) | - | - |
| 5 | M923 | B | new analysis: four-probe temperature record | yes | M919 |
| 6 | M924 | B | new analysis: cell-spread support floors and diagnostics | yes | M919 |
| 7 | M925 | B | new analysis: strict records and buffer power views | yes | M919 |
| 8 | M926 | B | new analysis: fuel-trip eligibility on full-resolution distance | yes | M920 |
| 9 | M927 | B | new analysis: cloud signal-clock sensitivity (+16 s) and X1-X4 refresh | yes | M920 |
| 10 | M928 | B | new analysis: bounded-interval generator companion | yes | M926 |
| 11 | M929 | C | tooling: content-hash resume, cloud-only invalidation, import-first check | no (isolation diff) | any quiet slot, before the winter ingestion |
| 12 | later | D | deferred / waits (section 6) | - | winter corpus or owner decision |

Track A = fixes (correct what is wrong), B = new analyses (spec first), C = tooling, D = deferred. A items ship before any B item is displayed.

## 2. Track A: fixes

### M919: SoC physical-range quarantine (first, highest priority)

**Why.** Raw `2026-12-11 20-57-47.csv` carries SoC 80.0 -> 103.5 -> 79.5 (the 103.5 sample is in the raw file; gaps 10.3 s and 26.9 s). `soc_spike.py` flags a spike only if one neighbour interval is <= 5 s, and there is no range check, so the sample reached cycle counts, the SoC-swing record, the SoC-ceiling views and captions. The 13,254.75 kW sample 0.173 s earlier is already known (M914 held six composite BMS cells): the whole interval needs channel-level quarantine.

**Scope.**
- `soc_spike.py`: add a physical-range mask (SoC outside [0, 100] -> invalid) applied BEFORE the time-gated spike rule; record a reason code and timestamp for every excluded sample (reuse the M907 plausibility-acknowledgement mechanism where it fits; do not loosen the 5 s gap rule: that is a method change and out of scope).
- Call sites to patch and then grep for others (a text search alone does not find every dependent calculation): `compute_drive_summary_v6.py` (SoC reversal stack, about lines 865-905), `compute_summary_arrays.py` (span cap near line 1501; the cap clips the maximum at 100 but the span at 100 points, so a 54-point span passes), `drive_raw_cache.py`, `tools/data_health.py` and `data_health.json -> soc_spike`, raw readers behind `eolBaselines.socWindow`, `socVcmMapping.window`, `dissipationCensus.record`, `socCeilingView`, `crossVehicle` (dormant: check only).
- Break the reversal stack at long holes (after dropping invalid samples), and test the October isolated-zero exclusion separately from the December event.
- Same mechanism for the open-items 0.0 item 9 reader audit (Max/Min Cell Voltage not range-filtered in `tools/cell_observability.py`, `tools/m560_window_keys.py`, `_csr_grid`; check `drive_raw_cache`, `regen_v2`, `signal_resolution`): do as step 2 of this milestone or a sibling milestone, same reason-code scheme.
- Preserve raw data. Never edit `drive_master.csv` by hand. Per-drive master columns that depend on the SoC stack (rainflow EFC, squared-depth, span) change through a pipeline-script path: additive splice for the affected drive(s) only, never `run_pipeline()`. ML16 freeze/restore 0/16, 0 pre-existing-row diffs except the intended drive(s), MD5 before/after recorded (the MD5 will legitimately change: record the new anchor).
- Rule: no value above 100 % may reach an ordinary measure, record or caption; permitted only in a clearly labelled audit disclosure.

**Known-answer targets for the test and the blind audit** (from the audit; to be re-derived by script, not typed): Dec 11 D4 range 49.5-80.0 %; drive span and largest counted range 30.5 points; drive rainflow EFC about 1.2125; squared-depth about 0.164; widest single-drive range 42 points (Nov 25, 07:44:56, 42-84 %); overall sampled extrema 42-88 %; rainflow EFC corpus total about 536.85 (previously 537.08; check the shift against the previous CI); both December and October events tested during ingestion with individual exclusion reasons.

**Re-issued figures** (cause stated in CHANGELOG, wording "re-issued after range filter"): rainflow EFC, squared-depth stress index, SoC-swing record, "42-103.5 %" captions on Charts, Highway vs city, Records and Conclusions, any span-ratio that uses the invalid ceiling (recompute with the same paired points for both ranges; the SoC mapping has only 84 pairs spanning 44-87.5 % BMS and 21-100 % display), the regenerative-headroom explanation.

**Gates.** Blind audit (mandatory: touches master and arrays), Director on the re-issued headline wording, escalate if a KPI leaves its previous CI or a displayed support status changes. Article use of any re-issued figure needs the Opus audit and Andrii's sign-off.

**Out of scope.** Loosening the spike gap; any change to how SoC is mapped to display SoC.

### M930 (was M920; M920 was used for the checkpoint resume-order fix, 2026-12-18): lineage, coverage and denominator defects (payload + tooling). Spec: analyses/M930_spec.md

Each item is independent; ship together in one payload branch.
1. **M739 lineage.** `tools/cloud_monthly_coverage.py` (about line 290) reads `analyses/M739_unlogged_exposure.json` unconditionally; the M909 producer writes `analyses/M909_cloud_monthly/`. Pass the selected M739 path in; at assembly (`tools/cloud_monthly_payload.py`) verify master and cloud digests, study boundaries, timezone, log roles (the two comparison captures count as recorded movement) and window timestamps; reject mismatched populations. Keep step rule (M776) and episode rule (M739) separate. Targets: original 361 episodes / 1,997.73 km preserved; aligned 339 episodes, 1,835.36 km vs 1,873.88 km, +2.10 %; the eight monthly rows sum to the unrounded totals before display rounding. The dashboard's -3.9 % comparison must disappear or be relabelled as a different-population comparison. Use actual first and last raw timestamps for the M776 windows (median first-sample offset 19.18 s; 12 drives over a minute).
2. **Scenario text from gate objects.** `tools/exposure_scenarios_block.py` (about lines 44-45, 95) still encodes G-S2 +28 % / G-S2b +32 % and a 3.5 % integration gap. Bind to `exposureScenarios.gates.detail` / `analyses/M713/scenario_validation.json`: targets G-S2 +17.81 % (fails 15 % rule), G-S2b 0 % (count check passes; independent validation still needed, cold projections stay unsupported), integration gap about 3.38 %. Keep `accepted_failure_pattern.json` explicitly historical. Require HTML and JSON to agree on direction, unit, basis and pass state (new test). Separate the 64-observed-cold-start diagnostic variant from the 219-start validation frame with a sample digest each.
3. **Ambient coverage denominator** (`tools/mynissan_thermal.py`, about lines 59-62). Integrate only the intersection of valid adjacent intervals with the declared analysis window; count seconds once; assert represented <= eligible; keep a separate "observation outside the drive" flag. Spot check on disk: 78 `represented_180` values > 1.0 (max 1.318) in `analyses/M734_ambient_drives.csv`. Targets: eligible 623 -> about 615 under the in-window rule; median absolute difference unchanged (0.10 C); band switches 12 -> 11. Blind audit only if a displayed KPI leaves its previous CI.
4. **Export breaks.** `tools/mynissan_coverage.py` (about line 131) takes `bk[0]` only; attach ALL breaks > 24 h to every overlapping gap (Jul 30-Aug 1 about 43.18 h, 0 km; Nov 19-21 about 39.05 h, +13.38 km, five OBD gaps, four uncertain). Add a separate coverage flag; keep movement classification (877 gaps reproduce exactly). Targets: none of the 362 fitted M734 parking pairs intersects a break; 247 of 362 have zero odometer observations inside the gap: label parking as endpoint-inferred, never "continuously observed". Censor the 82 movement-evidence intervals from primary cooling fits; keep as a model-failure test.
5. **Field and comment hygiene.** Rename or split `positions_outside_box_or_zero_rows` (report 9 zero pairs and 322 out-of-box separately); correct the 130 km/h clipping comment in `tools/mynissan_coverage.py` (value 131.2 retained under the 180 km/h rule); tie tolerance before best-offset tie-breaking (14 vs 15 s tie differs by < 1e-12 km/h).
6. **Duplicate handling.** Do not deduplicate cloud rows on timestamp alone; classify exact repeats / complementary rows / substantive conflicts with a declared numeric precision (37 geographic and two odometer conflicts, Jun 19 20:55:44 and Aug 26 21:40:47); resolve or document the four-pair low-current difference (225,351 vs 225,355).
7. **`distance_source`** is missing in 468 master rows: derive it per row by pipeline path and flag unresolved cases (never hand-edit the master).
8. **Cloud snapshot stamp.** X1, X2 and X4 panels still name the 796-drive population in the audit (X3 updated): check on the fresh tree whether M909 already refreshed them; if not, refresh the four together and show source digest, capture roles, support rule and eligible count on each.

Gates: unit tests (new), `release_check.py`, blind audit only on the trigger above.

### M921: wording and caption pass (Director wording review; no navigation aids)

Rules: add each OLD wording as a `language_gate.py` rule with its ledger id; never rename payload keys; bind every number to an `S.*` key.
- Charts: one engine On/Off threshold everywhere (rpm > 400, M845); the starts legend footer near `xtrail_summary.jsx:1877` still says 300 while the detector line (about 1761) says 400. Disclose the fill horizon and sensitivity to sparse RPM.
- Winter claims: `xtrail_summary.jsx` near 15926, scenario limitations, `tools/parked_time_budget.py` (about lines 317, 465: "May-November") must stop implying that subzero pack starts are unlogged; state the script-counted number of independent cold mornings and separate cold pack / cold engine / uninterrupted soak. Do not claim a cold-tail response curve.
- Health tab: replace "NONE / CONFIRMED" beside a positive conditional slope with "Loaded spread rising under measured conditions" and "Battery deterioration unresolved"; put the time-step (October) and week-resample sensitivities beside the slope; keep "not established" language; remove the universal 80 % end-of-life statement and deterministic "driver-perceived power loss" wording; keep OEM Article-10 figures as documentary anchors (never compare 135.66 mOhm with 210 mOhm).
- Records: July 14 discharge record titled "capped timeline" or lead with the strict value (audit: 18.004 s strict, 19.2 s published; same winner); coolant chart "99 subzero starts on 19 dates" (from `ambientTable`) and the nearby 22 C class-median figure get explicit labels (lines about 405 and 4882).
- Distribution: Urban printed twice at 89 % of trips and 35.3 % of km (about line 7849): print a shared winner once.
- Cell spread: the "865" denominator is the union of loaded-or-low-current drives; the loaded-pair pool is 827 drives / 95,700 pairs; fix the "28 mV the same as 27 mV" sentence; do not call `|I| < 5 A` electrochemical rest.
- Population words: separate "retained", "explicitly clean" and "measurable" (876 vs 862 vs 864 populated energy rows; 14 drives / 207.2 km without integrated energy); Fuel tab names the exact supported population (650 / 648 / 646 rows) instead of "whole corpus" or "fleet", with a small exclusion-ID flow table; archive the frozen M280 82-drive comparison with the method history.
- Energy labels: publish gross terminal throughput as about 2.13 MWh with more digits only in downloads; keep uncorrected gross, corrected net and any offset assumption in separate fields; every cycle count states its basis (rated-Ah FCE 587.76, SoC-variation 601.57, screened rainflow 536.85, energy-convention 507.94); the 5 Ah vs 2.1 kWh question stays a lead, `CAP_KWH` unchanged.
- Scenarios: distinguish year-to-year variation (4,000 single-year draws), uncertainty of the mean (500 pools of eight-year means) and assumption uncertainty; never average the S2 replay and the all-year model; the owner-distance replay already imposes annual distance, so adding the unlogged-km estimate on top double-counts (state it).
- Unlogged distance: "at least" wording; the two estimates (about 1,835 and 1,874 km) reflect different movement definitions, no interval or bound for all missing distance.
- Thermal: HV coolant sensor does not identify the pack cooling circuit; remove "pack and motor share a low-temperature loop"; show partial means only as a separate availability series (complete-set rule itself is M923).
- Stage-list note ("46 flags remain false", November 10 run) is generated from the latest run, not typed.

### M922: CANCELLED (owner decision 2026-12-17: no accessibility adjustments, no "Jump to", no index or section navigation)

The text below is kept only as a record of what the audit proposed and is NOT to be implemented. Typography, contrast, SVG names, focus indicators and zoom work are out of scope; nothing in M922 remains scheduled. Any single item (for example the serif font fallback) returns only if Andrii asks for it by name.

Original proposal (not scheduled): Allowed: 14-16 px body, 12-13 px ticks and legends where practical, contrast on secondary text, no tint-only encoding, SVG accessible names with unit and linked table (87 of 148 wide SVGs had a naming hook at 1366 x 768), local system font stack (offline render fell back to serif), visible keyboard focus, 125 % zoom test on the target Windows browser, filter and scroll persistence, explicit mark on panels that ignore the cohort selector, consistent denominator / days / effective-n / data-version placement, sparse regions drawn as gaps. NOT allowed: intro box, "Jump to", local section index, a default view that hides the Sankey (all declined by the Director). Gate: jsdom plus a screenshot set (FullHD and laptop); no blind audit.

## 3. Track B: new analyses (each: spec, Director review, blind audit, Director decision, CHANGELOG)

Dependencies are on A items so that new analyses start from range-filtered inputs.

| Id | Question | Method summary (pre-register) | Decisive checks / known-answer targets | Display rule |
|---|---|---|---|---|
| M923 | Temperature record: require all four probes | Complete-set mean within a declared probe tolerance (1, 3, 10 s all tested); report age, count, complete-time share; partial means as a separate availability series; one producer for Records, Thermal and model inputs; diff the input populations of every dependent function before refitting | Aug 16 D4 (one probe 46 C at 225.665 s) becomes a partial; July 20 16:53:07 wins at 45.75 C (highest complete mean on Aug 16 is 42.75 C); 157 of 870 drives differ >= 0.5 C and 43 >= 2 C; fixed 9 C gradient claim replaced (largest hottest-probe-minus-mean 6 C; median of per-drive max differences 1.375 C) | Labelled sensitivity beside the old record (Director) |
| M924 | Cell spread support, timing diagnostics, week sensitivity | Declare floors (20 and 50 loaded pairs) before looking; maximum kept as an inspectable transient; show count, distinct load events, max skew, uncertainty flag; inverted extrema (1,843 of 95,700 loaded pairs) as timing diagnostics; day-cluster only (owner decision 2026-12-17: week clustering is not wanted, neither primary nor sensitivity) | Dec 2 D1 (35, 31, 173 mV, three pairs) cannot win a ranked p95; with floor 20 the largest p95 is 43.0 mV (Nov 28 15:25:13, 51 pairs), same at 50; pooled loaded p95 stays 28 mV after removing inversions; published slope +1.4626 mV/month [1.1333, 1.7919] reproduces; matched-model slopes in the audit table as comparison only; disagreements between day and week clustering reported, not tuned | Week clustering dropped by the owner; the audit's week-interval wording on the Health tab is not reproduced |
| M925 | Strict records and buffer power | 80-120 km/h share with three denominators (drive-level mean 48.36 %, pooled all-band 50.72 %, pooled rotating-band 56.28 %) plus a >5 A current threshold (36.79 %); show how often, how much power, how much energy (integrate sign-aware kW with current thresholds 0, 5, 10 A; fuel-positive / fuel-zero / uninstrumented separate; one-sample alignment perturbation; unclassified time); July 14 record strict (18.004 s) beside capped (19.2 s), gap cutoff 1.6-5 s | Project 48.49 % must sit within the independent interval 46.78-49.83 %; rule-based 54.4 % transient label retained, no claim about controller intent or saturation | Add beside, never replace, existing views |
| M926 | Fuel and distance eligibility on full-resolution distance | Store distances in metres or finer before the 2 km filter; positive counter, usable rate, full-resolution threshold; flat-counter cases (two) as a sensitivity only; keep the one authentic Sep 6 counter reset as a regression case | 16 drives change sides of 2 km (median absolute difference 30 m, p95 78 m); 416 qualify, 6.005 L/100 km vs project 430 trips, 6.02179; 5 s cap on interval energy vs alternatives table kept as sensitivity | Method change: escalate, article use needs Andrii sign-off |
| M927 | Cloud signal clocks (speed +16 s) and cloud-panel refresh | Signal-specific lookup layers (speed, pedal, coolant, position, odometer) with native clocks preserved; selection on earlier files, applied unchanged to later files (46 / 1,046 observations: 7.29 -> 2.75 km/h; pedal 6.31 -> 3.44 points); pooled best +16 s on 619 drives / 161 dates; GPS position offset has no independent December validation: say so; transient analyses stay on OBD; speed clustering at 90 / 110 / 125 / 130 documented | Never shift every signal by 16 s; tie-break tolerance (M920); OBD for peak speed and high-speed time | Auxiliary only, labelled sensitivity (Director) |
| M928 | Bounded-interval generator allocation (companion). OWNER DECISION 2026-12-17: the existing Sankey (M360 point allocation, explicit residual) stays intact and unchanged; this analysis is added beside it, never replaces or redraws it | Native-window flows with torque x angular velocity where defensible; plausible ranges for efficiencies, warm-up fuel, auxiliaries; explicit residual (Wh per minute); feasible-allocation intervals; winter vs frozen summer fit; no forced closure; report ten generator residuals over 50 Wh with alternative explanations | Feasibility test: 68 / 580 positive-ambiguous drives outside the interval (December 27 / 71 = 38.0 %, earlier 41 / 509 = 8.1 %); sum of absolute minimum gaps 1.596 kWh; allocation fraction 64.59 % solves the aggregate identity but is circular; project 646-drive 50.76 % generator-to-traction share unchanged | Companion only. Replacing the M360 Sankey needs a NEW owner decision. M456 does not block (no road-load data needed) |

Language for all B milestones: estimated / reconstructed / model-derived, never "measured"; TOST "not established" is not "no degradation"; every estimate carries CI, n (drives, days); report method disagreement instead of tuning.

## 4. Track C: tooling (M929, isolation diff, owner-visible)

1. **Content-hash resume.** `tools/ingest_checkpoint.py` keys on `(st_size, st_mtime_ns)` near lines 183 and 237; the audit reproduced a same-size, preserved-timestamp replacement (12 -> 34) that restored the old value. Make the raw-content digest authoritative for resume, no-change decisions and release identity. Tests: byte replacement, preserved metadata, interrupted restore. Merge with open-items 0.0 item 7(b) (an edit of any data JSON discards the checkpoint chain).
2. **Cloud-only invalidation.** `tools/run_fingerprint.py` (about lines 72-97, 123): a changed `XT_CLOUD_STORE` manifest skipped 129 of 135 stages including tab dump, semantic gate and identity. Give the cloud store a content key and an explicit eligible-for-promotion status; a rebuilt HTML always gets semantic and identity checks.
3. **Import-first environment check** in preflight (statsmodels is present here, 0.15.0, but the audit's environment lacked it; `tests/synthetic/test_ingest_grown_corpus.py` imports it): disk, permissions, browser availability, imports before the long run.
4. **Earlier physical and contradiction checks:** an impossible-value, missing-data-dependence and text-versus-value check before array work (complements M919); caption generation from typed values; no restamping of a carried block as newly computed.
5. **Acceptance matrix** (from the audit): no change, one new drive (decode one CSV), the 82-drive replay, an inserted historical drive, preserved-time replacement, cloud-only change, editorial-only change (reads zero raw drives), interruption at each major boundary; cold vs resumed outputs equal except documented runtime metadata; log median / p95 wall time, peak memory, bytes read, repeated minutes, invalidation reasons.
6. **Declared read-before-write dependencies:** trace opened files in a disposable run (stages 58, 65, 83 RPM references; `ingest_core.py` around 496-501); declare only true dependencies; keep the seven baselined findings until traced. Optional later: array construction is 89.9 % of core time (2,682.8 of 2,985.5 s): benchmark before adding workers. A full per-drive columnar cache is a larger redesign: only with the owner's consent.
7. Tests for `tools/m908_state_diff.py` and `tools/m908_fuel_channel_check.py` (open-items 0.0 item 7d) can ride along.

## 5. Mapping: every audit section to a roadmap line

| Audit section | Disposition |
|---|---|
| Executive decision, keep / qualify / withdraw table | M919, M921, M923, M920 (withdrawals); qualify items in M921 wording |
| Scope and verification, limits | Context; the audit's environment limits are why M929 item 3 exists |
| Numerical precision (accounting, integration choices, coverage, rounding) | M921 (labels, 2.13 MWh, populations), M926 (metres before filtering), M920 item 7 (distance_source) |
| Highway result under a different estimator | M925 |
| A. December SoC event | M919 |
| B. Bulk temperature record | M923 (definition), M921 (label) |
| C. Cell-spread record | M924 (floors, diagnostics), M921 (denominators) |
| D. Scenario verdicts | M920 item 2, M921 |
| E. Winter evidence | M921 (claims), M924/M920 item 4 (support counts), D1 (prospective scoring) |
| Battery health trends (spread, resistance, capacity, prediction test, seasonal reversal) | M921 (wording, sensitivities beside slopes), M924 (week sensitivity), D3 (rolling-origin prediction, observed vs standardised seasonal view with excluded km) |
| Generator accounting | M928, M921 (population names), D2 (M280 archive, crossval stays carried) |
| MyNISSAN intake and coverage | M920 items 1, 4, 6, 8 |
| Missing distance and odometer checks | M920 items 1, 5, 7; M921 (wording); Oct 17 / Oct 18 / Oct 25 / Nov 20 rows become regression cases for the cloud tests |
| Signal timing and position quality | M927; M920 item 5; GPS / grade limits in M921 (grade effects "conditional on retained routes", excluded distance by month table) |
| Ambient and parked cooling | M920 items 3 and 4; keep 180 s primary with 300 s sensitivity; drift flag; movement-gap screening before cooling fits; no forecast claim from the start-only model beyond tested conditions |
| Missing battery workload | M921 (separate columns: measured / reconstructed / unknown; never add inferred cycles to 587.76 FCE); masked-day test in D2 |
| Drive ingestion and recovery | M929 |
| Laptop dashboard and chart review | M921 (tab-by-tab captions), M922 (legibility); two-level view and section index DECLINED |
| Scenarios and predictions | M921 (scenario wording); new capacity / resistance / power-fade / regeneration / imbalance / thermal scenario models are D2 or declined where data are missing |
| Project quality and progress | Information; no code |
| Release priorities and evidence | Release checklist below |

### 5b. Audit sub-items that had no line of their own (added 2026-12-17 after the owner asked whether everything was covered)
The section map above is by section. These sub-items of the dashboard review ("Laptop dashboard and chart review", tab table, cloud-evidence table, redesign) and of the analyses tables were not yet a roadmap line. Disposition per the owner decisions of 2026-12-17 (no navigation aids, no accessibility work, Sankey untouched, no week clustering):

| Audit sub-item | Disposition | Where |
|---|---|---|
| Overview: study window, single-car scope and covered km beside the headline | Content (not navigation): allowed as wording/figure binding to `S.*` | M921 |
| Overview: "direct links to the three most useful conclusions and their evidence" | DECLINED (a link list is a jump aid, M807) | - |
| Charts: conflicting starts legend (300 vs 400); fill-horizon disclosure; sparse-RPM sensitivity | Wording + a script-written sensitivity key | M921 (wording), sensitivity only if cheap, else D2 |
| Fuel: residual plot, fraction of infeasible drives next to the flow diagram; line style for reconstruction vs observation; cold 2 km trip separate from long-run rates | New figures beside the untouched Sankey | M928 (residual plot and infeasible fraction), M921 (labels) |
| Distribution: Urban winner printed once; split the tab into episodes, trip mix, uncertainty | Printed-once fix = M921; the tab split is NOT wanted (owner 2026-12-17) | M921 |
| Highway vs city: expose the later 272-drive evaluation beside the frozen 606-drive M119-v2 fit; label SoC comparisons by session class vs instantaneous speed | New display of an existing result + labels (frozen fit stays frozen; the carried M119-v2 waiver applies) | new small spec after M925 |
| Thermal: lead with first temperature, peak and cooling by confirmed gap type; move validation matrices and annual assumptions into expandable sections | Reordering and collapsing: owner asked what value it brings (answer given in chat 2026-12-17: reading order only, no new result); NOT scheduled unless the owner asks for it; complete/partial mean separation stays in M923 | held, M923 |
| Records: each record opens the contributing raw interval with time skew, missingness and runner-up; uninterrupted vs gap-capped duration | New figure per record (data-heavy): own spec; runner-up and capped/strict pair are cheap and can ride with M925 | M925 (part), later spec (rest) |
| Health: put the time-step sensitivity beside the slope | Wording + existing key; the week-interval part is dropped (week clustering not wanted) | M921 |
| Conclusions: lead with observations, then hypotheses and tests; remove the universal 80 % end of life and deterministic power-loss wording; replace the missing-winter claim | Wording | M921 |
| Methods: searchable method cards instead of the long milestone narrative; appendix with deep links | Searchable cards declined (navigation aid). Owner proposal 2026-12-17: REMOVE the milestone history from the dashboard (history lives in CHANGELOG.md). Needs a scoping look first (which Methods text is history vs metric definitions, provenance and exclusions, which the audit says to keep), a spec and a Director wording review; `language_gate.py` rules for removed text; no payload key renamed | new small structure/wording milestone, after M921. DONE (M933, 2026-12-21): the owner scoped it to the "Revision tags (M-numbers)" list of the Methods & Glossary panel (removed entirely); the Sessions ledger notes stay (standing rule) |
| "Reader-facing redesign": two-level view, persistent tab navigation, local section index, back-to-chart links, preserve filter and scroll | DECLINED (owner 2026-12-17 and M807) | - |
| "Suggested opening story" (80-120 km/h about half the time; above 5 A 37 %; one annotated event, distribution, pooled power integral) | Content: Overview/Summary lead text and one chart; depends on M925; needs its own wording spec | after M925 |
| Cloud-evidence table: parallel monthly panels of OBD km, both outside-movement estimates and unsupported gaps; cloud-minus-OBD vs trip length with median and day intervals; timeline rows for movement classification and both export breaks; thermal chart with represented seconds and settling time; native vs aligned speed traces with error-vs-offset plot | DECLINED by the owner 2026-12-17: no monthly parallel panels (a similar view already exists) and no export-break timeline. M920 stays fixes only (the break flag lives in the data, not in a chart). Speed-offset plot: only as the labelled sensitivity in M927 if that milestone is run | declined |
| Records caption: July 14 strict 18.004 s vs capped 19.2 s | M921 title, M925 value | M921, M925 |
| Coolant chart: label the 99 subzero starts and the 22 C class-median figure | Wording | M921 |
| Seasonal contrast: observed and standardised side by side with excluded km | M646 Compare charts already show both; adding excluded km and the residual-imbalance check is small | D3 |
| Cloud thermal: keep 180 s primary, show 300 s sensitivity, drift flag, mark short drives unsupported | Check on the fresh tree whether present; if not, small payload addition | M920 item 3 (check first) |
| Parked-cooling model: screen movement before scoring, applicability note (24 later gaps with driving: 5.30 C vs persistence 4.93 C) | Wording + censoring flag | M920 item 4, M921 |
| Priority analyses 1-6 (route-level spread, buffer power, cold-start fuel, missing-logging masked days, charge-acceptance map, auxiliary conditions) and the "evaluation protocol for the next year" | 2 = M925; 1, 3, 4, 5, 6 = D2 (new analyses, later); protocol = D1 (freeze inputs, exclusions and predictions before each new calendar block) | M925, D1, D2 |
| Extra data collection (recurrent normal journeys, faster synchronised logging on a subset, qualified-facility capacity test) | Owner actions, not code; record in `docs/open_items.md` | owner |
| Non-code items: score table and "what changed since M882" | Information only | - |

### 5c. Added 2026-12-17/18 at the owner's request: sample-level quarantine for the other capped records (new analysis, after M919 merges)
Standing rule (owner 2026-12-18, now in `CLAUDE.md` Integrity rules): an out-of-range value of ANY PID, in every drive added from now on, is isolated as a single sample, never by dropping the whole drive. Only SoC is enforced today (M919, `soc_spike.py`); this milestone extends the rule to the other channels and retires the legacy whole-drive caps.
Background. The Records tab still has whole-drive caps (`records_disclosure.py` CAPPED and the matching `sane_max` / `sane_min` / `abs_min` in `compute_summary_arrays._records`). Measured on the M918 payload (script, 2026-12-18): only 3 of 42 records exclude any drive today: battery intake air temperature max (13 drives, raw 107 C, kept 36 C), peak engine load (10 drives, raw 1712.5 %, kept 216.5 %) and Maximum SoC (1 drive, fixed by M919). The other capped channels (speed, torque, currents, powers, rpm, boost, manifold pressure, coolant, motor and oil temperatures, pack mean, Deepest 80-120, moving-average speed) exclude none today but carry the same whole-drive logic. As far as the code read shows, a dropped drive stays in every other count, mean and fit; whether other keys read the same per-drive maxima (intake air feeds the intake-air block and the warm-up tools) is part of the inventory below.
Proposed milestone (id from the CHANGELOG head; type: new analysis; spec, Director review, blind audit, CHANGELOG):
0. (proposed, awaiting the owner) A per-PID plausible-bounds list (one reviewed table: channel, unit, physical bound, source of the bound, physical versus policy limit). Each bound is a judgement and is approved by the owner or the Director before it takes effect; without it the standing rule cannot be applied automatically to a new ingestion.
1. Inventory per capped channel: raw column, bound, drives excluded today (script-written), and every other key that reads the same per-drive maximum (so the change does not leak sideways); measure how much the dashboard would move before changing anything.
2. Sample-level rule per channel: a sample outside its bound is set to missing at the source (same pattern as `soc_spike.py`: one shared entry point, reason code, timestamp, data_health entry, raw files untouched); the per-drive maximum is recomputed from the remaining samples; the drive stays in the corpus. Spike-style glitches inside the bound are out of scope (no new spike rules).
3. Decide per channel whether co-timed implausible samples of other channels at the same event (e.g. the 13,254.75 kW output possible power and the 53 V cell voltage at the Dec 11 event, recorded in data_health with reason `co_timed_implausible`) are quarantined together: the channel-level question left open in M919 (Q3); M914 already holds six composite BMS cells.
4. Re-issue only what moves: master columns per drive (additive splice with the M388c / M919 pattern, ML16 0/16, 0 other-row diffs), record values and winners, the `excludedByCap` counts and disclosure text; control-versus-patched deep diff so provenance drift is not mixed in.
5. Known-answer checks: every record that excludes a drive today is listed with its old and new winner; a record whose winner changes goes to the Director; no record may report a value above its bound.
6. Language: "quarantined at the source as an out-of-range sample", never "corrected"; update the capped-records disclosure text and `recordsContract`; add the old wording to `language_gate.py`.
Dependencies: M919 merged (soc_spike pattern, data_health `range_excluded` block); independent of M923-M928.
Status (2026-12-22): DONE as M939 (shared table `sample_bounds.py`; engine load re-derived for 10 drives; Records disclose counts). The remaining raw readers are a follow-up (`docs/open_items.md` 0.0b item 1).

## 6. Deferred, waiting or declined

**D1 (WAITS: winter corpus or owner decision).** Score frozen predictions before each new cold spell; independent-cold-morning count with time and Ah by temperature bin; (week clustering: DROPPED by owner 2026-12-17); winter vs frozen summer generator fit; same-season repeat of cell-spread (needs identical logger settings).
**D2 (WAITS: tooling milestone or new analysis later).** Route-ID partial pooling for cell spread (private coarse route IDs; keep location data out of public material); masked-day cloud-reconstruction test (mask whole OBD days, compare distance, Ah, time, temperature; reconstruction models gave 995-1,331 Ah on the 339 outside episodes with monthly aggregate errors from -37.5 % to +22.4 %: exploratory, never added to the observed ledger); cold-start fuel / time-to-80 C analysis; charge-acceptance SoC-by-temperature map after hp/kW harmonisation; auxiliary-condition residuals; capacity / resistance / power-fade / imbalance scenario simulator (illustrative factors 1.0 / 0.9 / 0.8 and 1.0 / 1.25 / 1.5); archive the M280 comparison; refit the winter scenario freeze (open-items 0.0 item 1).
**D3 (WAITS).** Rolling-origin prediction of the next whole month against seasonal and no-change baselines; observed vs route-standardised seasonal contrast with excluded kilometres and residual imbalance checks (the M646 Compare charts already carry a standardised contrast: extend, do not duplicate).
**Declined** (standing owner decisions or unavailable data): two-level reader view, intro box, section index (M807, M360); road-load (Path A) cross-validation, capacity reference test, cell identity, charging-source identification (no data; M456 stays parked); applying the +0.3867 A offset as a correction; adding inferred cycles to FCE; deterministic remaining-life or percent-health statements (M114).

## 7. Release checklist (audit section 16, mapped to acceptance tests)

| When | Change | Acceptance test (known-answer target) | Milestone |
|---|---|---|---|
| Before publication | Quarantine invalid channel readings | D4 49.5-80.0 %, EFC about 1.2125; overall extrema 42-88 %; widest single drive 42 points; October exclusion validated separately | M919 |
| Before publication | Probe and cell-pair support | July 20 at 45.75 C wins as complete record, Aug 16 shown partial; Dec 2 three-pair record cannot win a supported ranking; four-pair low-current discrepancy resolved or documented | M923, M924 |
| Before publication | Scenario verdicts and chart text from the same inputs | G-S2 +17.81 % fails, G-S2b 0 % passes count check; RPM thresholds, cold-start statements, repeated Urban label and loaded-spread denominator aligned | M920, M921 |
| Before publication | Pin M739 / M776 inputs, enforce matching populations | 361 original, 339 aligned episodes; 1,835.36 vs 1,873.88 km; +2.10 %; monthly rows sum to unrounded totals | M920 |
| Before publication | Source breaks separate from movement; ambient coverage bounded | Two breaks intersecting six OBD gaps (Nov 20 drives included); 0 of 362 parking pairs intersect; represented <= eligible; eligibility change reported | M920 |
| Before next ingestion | Content hashes for full and resumed builds; cloud changes in the plan; imports first | `cache_test` replacement case and cloud-only plan case fail before, pass after; identical replays stable; recovered output equals a clean build | M929 |
| Next cloud refresh | X1, X2, X4 regenerated with X3; clocks and GPS quality distinct | Rule P recovers 501 drives on the present snapshot; zero and out-of-box positions reported separately; recheck alignment on unchanged rows and on another month | M920 item 8, M927 |
| Next analysis cycle | Generator residuals, signal timing, link each headline to denominator and support | Ten residuals over 50 Wh published with alternatives; 125 % zoom and keyboard checks | M928, M927, M922 |
| Winter and same-season return | Score frozen predictions, masked days, reference observations | Month-level errors and interval coverage; observed / modelled / unknown exposure kept separate; degradation stays exploratory | D1-D3 |

## 8. Per-milestone checklist (copy into each spec)

1. `git fetch`, free milestone number, branch from `origin/main`, `python tools/state.py`, MD5 recorded.
2. Spec with scope, files, known-answer targets, stop conditions, language rules; hash in CHANGELOG; Director review (JSON brief < 2 KB).
3. Implement (encoding="utf-8"; additive splice, never `run_pipeline()`; ML16 0/16; no-new-drive control build where arrays move).
4. Unit and known-answer tests; `python tools/ci_local.py`; `python release_check.py`; encoding guard.
5. Blind audit when marked (claim + data path only, `analytical-auditor`); Director decision; escalation triggers: KPI outside previous CI, support status change, TOST or decision flip, delta_report flag.
6. CHANGELOG entry (`tools/changelog_draft.py`; old -> new values, cause, provenance, ledger of re-issued figures); `language_gate.py` rules for retired wording.
7. Dashboard change rule if content changed (render + same-commit sources); PR with merge commit; merge only on green `release-gate` and the CHANGELOG entry; tag `M###`; restart branch from `main`.
8. Close the line in `docs/open_items.md` section 0 (add an index line there for this roadmap once the branch is rebased on `origin/main`).
