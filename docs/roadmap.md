# Dashboard and follow-up roadmap (written 2026-11-29, after M802; M803 in review)

Scope: the independent-audit implementation (reader-facing `xtrail_dashboard.html`) and the follow-ups filed by Director reviews. Milestone numbers are proposals: renumber from the CHANGELOG head. Every milestone follows the `new-analysis` chain where it adds a figure or method (spec, Director review, implementation, blind audit where needed, CHANGELOG, release check, local CI mirror, PR, "green", merge, tag). Wording-only and structure-only milestones need a spec and a Director wording review, no blind audit. Disk is ground truth (`STATE.md`, CHANGELOG head, `git log`); `docs/open_items.md` holds the ingestion-gated backlog.

## 1. Scheduled sequence
| Order | Milestone | Type | Content | Gate |
|---|---|---|---|---|
| 0 | M803 (in review) | wording | Conclusions W1-W4: regime tier, bound cold sentence, second-vehicle entry removed | CI green, owner "green" |
| 1 | M804 (done) | wording | Cold wording: `M294.coldNote` follows `cohortMeta.cold.inferenceAvailable` (about 8 uses); replace the false "no cold-pack thermal behaviour observed" (coldest probe 1 C, Nov 08); bound urban share (`cohortMeta.cold.routeMix` are rounded percentages of Cold drives, the earlier "99 vs 77" note was a rounding misreading); check "all six indicators are warm-season baselines" | Director wording review |
| 2 | M805 (done) | structure | Discontinue the second vehicle and the Cross-vehicle tab (owner 2026-11-29): tab, nav, tab-list tests (M774), remaining text; record in `CLAUDE.md` Owner decisions; Director decides whether `crossVehicle` and its stage stay dormant or go | Director review |
| 3 | M806 (done) | Wave D | Battery & driving: Charts, Distribution (battery part), Highway vs city | Director wording review per tab |
| 4 | M807 (done) | structure | Remove the M806 reader guide (owner 2026-11-29: no "What this tab answers", no "Jump to" on any tab; none added to later tabs) | owner "green" |
| 5 | M808 (done; no guide) | Wave D | Temperature (includes the heat-soak fit-quality disclosure decision, item F1) | same |
| 6 | M809 (done) | Wave D | Battery health (keeps "not established" visible; no degradation or life wording) | same |
| 7 | M810 (done) | Wave D | Data & methods: new tab "methods" (restores the glossary button hidden since M805), Sessions and eight validity / cell-channel sections moved there, sessions filter; Records rename dropped and filed as F16 | same |
| 8 | M811 (done) | Wave D closeout | Per-statement evidence links (17 of 22 statements, 21 links, label "evidence"), final navigation and digit-masked text guard, FullHD and laptop screenshots | same |

## 2. Follow-ups, each scheduled
| Id | Item | Origin | Scheduled as | Needs |
|---|---|---|---|---|
| F1 | Disclosure line next to the heat-soak fit-quality block, bound to a script-written key (the held-out statements depend on the start-sample convention) | M799 Director | inside M808 | owner decision, Director review |
| F2 | Fuel finding on the Summary lead: a pooled at-least-2-km fuel-logged-trip figure with a day-clustered interval, wording "logged / app-calculated", never "typical" | M801 | M812 after M807 | new spec, blind audit, Director |
| F3 | One-drive illustration of pack power changing sign while the engine rotates (not a worked example of buffering) on the Summary lead | M801 | M814 (done) | spec, Director |
| F4 | `pm_peak` / `pm_min` diagnostic (drives whose peak or minimum pack mean changes under all-four-sensor seconds) and the bin-phase (whole-second versus offset bins) convention axis | M799 | M814, report-only | spec, Director |
| F5 | Refresh the M751 heat-soak gap sensitivity block (carried at the registered basis, 706 pairs) | M799 | next ingestion | ingestion |
| F6 | Verify the `stopgo_per_drive` and `cell_spread_weekly` ingestion stages in a full ingestion | M798 and earlier | next ingestion | ingestion |
| F7 | T9 trace rests on 4 drives: re-check support at the next ingestion | M797 | next ingestion | ingestion |
| F8 | Regime-persistence permutation test: confirm it is day-blocked, add a day-blocked version if not | M803 Director | M813 (done) | spec, blind audit, Director |
| F9 | "Pack-temperature" claims check: the same stale cold wording may exist in other tabs (grep for winter, cold-pack, unmeasured) | M803 | inside M804 | Director |
| F10 | Rounding-rule observation: pack-mean `pm_start`/`pm_end` use integer rounding with ties to even | M799 audit | M815 (done: half-up changes 50 to 85 drives per quantity, always +1 C; the audit-prose 107/132 not reproduced) | spec |
| F11 | Owner question closed by M805 (Cross-vehicle tab) | M803 | M805 | done on merge |

## 3. Ingestion-gated and parked (unchanged, see `CLAUDE.md` and `docs/open_items.md`)
M119 refit and the clean-room raw-to-master rebuild; regeneration stage MF; PCL-1 (not run); road-load versus fuel cross-validation (no vehicle road-load data); Wave E (BMS limits versus pack temperature: ALREADY BUILT as `bmsPowerMap` and `BmsPowerMapView`, M658/M779; merged with stage MF into one chart by M823, spec `analyses/M823_spec.md`) and the queued owner chart items of 2026-11-27 (status after M787 to be re-verified before work starts); the winter-engine-ambient spec (revisit at the 2027-02-11 look); M747 Stage 1 compute.

## 4. Rules that apply to every milestone
Numbers from `S.*` keys only; wording ladder (no "typical", no "measured" for logged, app-calculated or model-derived quantities, "at least" for cloud movement, "not established" is not "no degradation", no battery-life conclusion); old wordings added to `language_gate.py` with the milestone id; the dashboard change rule (send the rendered file, commit with sources); one PR per milestone, merge commit, tag `M###`.

## 5. Follow-ups filed by the M806 Director review
F12 reorder the Battery & driving sections by reader question and move the thermal and fuel sections (with M807/M808); F13 representative-drive buffering figure (with F3); F14 shared speed-band scales and above-130 km/h coverage (new figures, own specs).

Owner decision 2026-11-29: no tab guide, intro box or "Jump to" list on any tab (M807 removes the M806 guide). M808 to M811 change content (findings, wording, section order, disclosures), not navigation aids; F12 (reordering) stays valid as a content change.

## 6. Follow-ups filed by M810 and M811 (2026-11-30)
F16 Records as "Selected drives": recordings that explain a result, with trace, coverage and date (new figures; own spec; the extremes ledger stays). F17 Statement wording pass on the Conclusions tab: the engine-runtime association (the register item restates "demand not speed" without a statistic), "large relative to net discharge" (no register item quantifies it), and badge mismatches between a statement and its register item (restart: derived against measured; soak: measured against modelled). F18 Give the spread-trend and resistance register items stable keys so their statements can carry per-statement links (their titles are dynamic). F19 The `NaN` prose in the moved Distribution sections is legitimate text; the jsdom leaked-token check reads the last rendered tab (kept as Conclusions); a text-aware check would be a tooling change.
F20 (filed by M815) Propagation spec for the all-four-sensor pack mean on `pm_peak` and `pm_min` (variant A; the registered peak is lower in 346 drives and the minimum higher in 283; 148 and 76 drives by 2 C or more): consumers `prevPeakBatteryC` (linked adjacent-drive table) and `deltaPeak` (`batteryVsAmbient`); needs its own spec, a targeted blind audit and a Director decision; nothing is changed until then. F21 (filed by M815) the M799 audit-prose half-up counts (107 and 132) are not reproduced by the R-versus-H comparison (85 and 66 for pm_start and pm_end); if the prose came from a different comparison it should be re-derived from a script before it is cited.
F20 done (M817, in review): disclose and keep; new carried block `batteryVsAmbientPeakConvention`; a convention-wide redefinition (start, end, peak, minimum) stays an owner and Director decision with its own spec (expected to flip the 17 F2 `soakFitQuality` entries and to change the `heatsoak_delta` method hash). F22 (filed by M817) bind the hand-typed "~4 to 6 C" in the Sensor-1 note (~line 14179) and the master `T_pack_mean_max` fewer-than-four exposure (unquantified; never touched, ML16).
F17 done (M818, in review): statement wording pass (engine runtime association dropped, gross-throughput ratio bound, restart entry retitled after the 47.9 % gate share, every Measured on the Conclusions tab relabelled Derived or Modelled, speed-band SoC median binding fixed, legend definitions).
F18 and F22 done (M819, in review): stable `rid` ids for the spread and resistance register items (23 links on 19 statements); the typed Sensor-1 gap bound to `eolBaselines.s1Delta` and the adjacent mislabels corrected. Follow-ups: F23 a day-clustered interval for `eolBaselines.s1Delta` (pooled rows today; file set 709 against 717).
F19 done (M820, in review): one text-aware leaked-token pattern (`leak_tokens.json`) shared by the semantic gate and `validate_jsdom.js`, which now checks every tab and cohort mode. F24 (filed by M820) a leaf-level own-text leaked-token check (exact NaN, undefined, Infinity, `[object Object]`, `Invalid Date` as a whole text node) to close the documented gap (a leak preceded by a word and a space).

F21 done (M821): scripted recount of the candidate half-up comparisons; the M799 audit-prose counts are not reproduced and must not be cited (`analyses/M821_halfup_counts.json`); the script-written counts (85 and 66) stand. M813 follow-up done (M821): the null mean, SD, 2.5 / 97.5 % quantiles and the tie and exceedance counts of the day-block permutation statistic are in `regimeTransition.permutationTestDayBlocks` (additive leaves, not displayed).

F16 discarded by the owner (2026-12-01: "will not be useful for me"); not to be built. F23 done (M822, in review): `eolBaselines.s1Delta.dayClustered` (day-clustered interval for the pooled-row median and 90th percentile; the day-weighted median of per-day medians is outside the pooled interval and is shown); the 709 against 717 file accounting closes (709 files with all four probes, 8 without an all-four row).

Owner decisions 2026-12-01: Stage MF (BMS possible input/output power) is wanted and is merged with Wave E (BMS charge and discharge limits versus pack temperature, Thermal tab) into ONE chart: next new analysis after M822 (new spec through the `new-analysis` chain; reuse `analyses/M457_inventory/`); PCL-1 is dropped (the polling rate is the logger app setting, no switching to slow without an app reset); M747 Stage 1 stays parked (long compute); F16 discarded (above).

F24 done (M826, in review): leaf-level own-text leaked-token rules (`leak_tokens.json` "leaf": L1 exact whole text or any single text node, including the Python-origin tokens nan, None, inf, -inf (zero inventory hits); L2 short leaf of at most 60 code points with NaN, undefined or Infinity as a whole word), applied by `validate_jsdom.js` (every tab and the cohort loop) and, in Python, by the semantic gate to the candidates `dump_tabs.js` writes (`tabtext/_leaf_candidates.json`); inventory `analyses/M826_inventory.json`. Limits: glued tokens ("Valueundefined"), jsdom SVG and chart ticks, long leaves (the M820 pattern only). F25 (filed by M826) `title` and `aria-label` attribute values: L1-exact only, with its own inventory.

## 7. Added 2026-12-07 (after M845 merged; Director review of specs A-E; owner request to include the unanswered and unverified items of the 2026-12-06 dashboard review)
Source: owner review of 2026-12-06 (25 items and 4 extra questions); answers in `analyses/dashboard_review_2026-12-06_answers.md`; item status matched against the repo on 2026-12-07. Milestone numbers are proposals; renumber from the CHANGELOG head. One payload branch at a time.

### 7.1 Scheduled sequence (Director order, `analyses/M846_spec.md` to `M850_spec.md`)
| Order | Milestone | Type | Content | Gate |
|---|---|---|---|---|
| 0 | M845 (done, PR 522, tag M845) | method | One engine On/Off rule, rpm > 400 everywhere | done |
| 1 | M849 (spec Rev 2 written, not frozen) | payload + display | D1 sub-zero bins in the aux/climate view, D2 grey the thin regen cells, D4 starts wording; D3 moved to M847 | Director freeze, blind audit D1, owner answers (D2 grey vs hide) |
| 2 | M847 (spec Rev 2 written, not frozen) | new analysis | Charge acceptance near the upper SoC limit plus the cold-versus-warm motoring split (from M849 D3) | Director freeze, blind audit on the headline cells, owner answer received 2026-12-07 (yes) |
| 3 | M850 (done, PR 525, tag M850) | new analysis | Linked SoC episodes (primary drop limit 2 pp, day-blocked drift fit, null of random pairs); spec Rev 3 frozen, blind audit reproduced, Director accept with changes | done |
| 4 | M848 (spec needs Rev 2) | new analysis | Cold pack heating at standstill (engine-off control, resolution check) | after the winter data; blind audit if displayed |
| 5 | M846 (spec needs Rev 2) | new analysis | Inferred reverse movement; frozen now, validated only after the owner's annotated drives arrive; the shift-position PID is absent and will not be provided (owner 2026-12-07) | blind audit, Director, owner sign-off if the regen display primary changes |

### 7.2 Display batch 2 (open items of the 2026-12-06 review; display-only unless stated)
M851 (done, PR 526, tag M851: F26 answered, F27, F28, F30, F31, F32, F33 closed; F29 closed: verified, no change (owner delegated, 2026-12-07)), run in sequence with the payload milestones (never in parallel with another payload branch); each line is its own commit and may be dropped separately.
| Id | Review item | Content | Needs |
|---|---|---|---|
| F26 | 16 Q | Answer: is the Generator->Traction section fully covered by charts, or does some data still lack a chart (inventory of the block keys against the drawn views) | read-only answer, then a spec if a chart is missing |
| F27 | 22 Q | Answer and, if confirmed, remove the outdated M28 prior assumptions from the seasonal-fit view (list what is still displayed beside the fitted quantities and which assumptions are superseded) | Director wording review |
| F28 | 19 A2 | Verify and shorten the heat-soak Y-axis labels to the gap range only ("0-1 h"); the pair counts stay in the table | display, text pin |
| F29 | 9 A1, 12 | Verify the value labels on the ten-minute chart (item 9) and the detector-sensitivity range (item 12, no explicit request: confirm with the owner whether anything is wanted) | display |
| F30 | 4 Q1 | Bind the hand-typed "696 km" SVG label (`xtrail_summary.jsx` ~2206) to a payload key (anti-pattern: hardcoded literal) | display, S.* binding |
| F31 | 24 Q3 | One plain-words sentence defining `maxShare` beside the 0.0 % in the BMS possible-power view | Director wording review |
| F32 | extra: BMS Headroom | Chart of the share of input samples at the 63.75 kW ceiling by era (the forest of median and p95 utilisation was added in M843) | display from `S.headroomUtilization`, no new estimate |
| F33 | 10 | Decide whether the hard-coded `'thin': True` flag of `highSocRegen` (`compute_summary_arrays.py` ~13712) gets a payload label change; the displayed title is already "descriptive, confounded" (M843) | Director ruling; payload change only if approved |

### 7.3 Answered, no work
Items 1, 2 Q2 (wording in M849 D4), 4, 5 (display in M849 D2), 6 (section removed), 7 Q1 and Q3, 20, 23 Q2, 24 Q1 and Q2 (a single pooled value across the two logger eras needs its own spec and is not planned: era coincides with season), and the DEM-use question are answered in `analyses/dashboard_review_2026-12-06_answers.md`.

### 7.4 Added 2026-12-08
| Order | Milestone | Type | Content | Gate |
|---|---|---|---|---|
| 6 | M852 (done, PR 527, tag M852; spec `analyses/M852_spec.md`) | new analysis | "All-year model" rebuilt from logged real-use data (estimated mix by month and season, Kyiv 1991-2025 monthly means, stage-0 factor selection, exposure and a relative stress index); replaces the display of the assumption-based all-year block; rolling: recomputed at each ingestion | remaining parts (Y1-Y4, stage 0, stress index, display), blind audit, Director decision, Andrii sign-off for any article use |
| 7 | M853 (done, PR 528, tag M853; spec `analyses/M853_spec.md` Rev 3) | execution | Registered All-year model sensitivities (V0, V2 to V8; V1 withdrawn by the owner): one table, headline invariant to the season assignment; one move flag (V4 FCE +15.6 %, reference rescale) | done |
| 8 | M854 (done, PR 529, tag M854; spec `analyses/M854_spec.md` Rev 2) | new analysis | N-12 C3: within-vehicle ordering of the engine-start hazard between 20-40 and 40-60 km/h (a view of the frozen M701 model, refitted on the live corpus; reproduction gate exact): direction MIXED (the pedal-model high-SoC tertile reverses), status not established; additive leaf `engineStartHazard.speedBandContrast`, one sentence in the Engine cycling view | done |
| 9 | M863 (done, PR 530, tag M863; spec `analyses/M863_spec.md`) | inventory | N-11 step 1: read-only inventory of cadence handling per displayed block (240 blocks: 144 none, 44 text only, 33 strata, 12 key names only, 6 emulation, 1 decimation bracket); draft `analyses/M864_spec_draft.md` for the Director (decimation runs, one family per run; the M379b energy keys need a refresh) | M864 needs Director review and decisions |
| - | M862 (STOPPED, records merged in PR 530) | new analysis | N-12 C4 stopped under its pre-registered rule: two failed blind audits; not accepted, not displayed; resume conditions in `docs/open_items.md` | owner decision for any third audit |
| 10 | M864 (done, PR 532, tag M864; spec `analyses/M864_spec.md` Rev 1) | new analysis | N-11 step 2: decimation resolution bracket b for the powerDuration percentiles (additive leaf `powerDuration.decimationBracket`; identity and native-equals-stored gates; blind audit pass; only the 5 s discharge cell resolution-limited; NOT displayed yet) | display needs a rendered-text check and a narrow reproduction of the non-p95 cells; next families, the M379b refresh and powerPeakTemperature (Rev 2) are later milestones |
| 11 | M866 (done, PR 533, tag M866; spec `analyses/M866_spec.md`) | display | Display of the M864 p95 decimation bracket (fast-polled group) in the Observed Power Demand section | none |
| 12 | M867 (done, PR 535, tag M867; spec `analyses/M867_spec.md` Rev 2) | refresh | N-11: refresh of the M379b emulated sampling sensitivity on 357 fast drives, stratified by PID set by the raw header; additive leaf `loggerCadence.sensitivityRefresh` and one paragraph; net keys never called insensitive | full-sample check of net_draw_kwh_corr only if an insensitive class is wanted |
| 13 | M868 (done, PR 537, tag M868; spec `analyses/M868_spec.md` Rev 2) | new analysis | N-11: decimation resolution bracket for `powerPeakTemperature` (leaf `decimationBracket`, NOT displayed); S8 variant counts not independently reproduced (spec gap) | display needs a rendered-text check; next spec defines the channel-gated current-peak sample under thinning |
| 14 | M862 (ENDED under RC8, 2026-12-09; spec `analyses/M862_spec.md` Rev 4.1) | closed | N-12 C4: third blind audit did not reproduce the author run to the registered tolerance; result not accepted, not displayed; record committed (tooling only) | none (no reopening) |
| 15 | M846 (record only, 2026-12-09; spec `analyses/M846_spec.md` Rev 2.1 frozen, Rev 2.2 addendum) | closed as not evaluable | Inferred reverse-consistent low-speed episodes (R-LOW), unvalidated: support floors unmet in every stratum, primary stratum 1 drive; no mask, no payload key, no display; regen-to-stop positive control does not show the expected charging | owner annotated drives are the only validation set; a new spec must pin a symmetric standstill rule and the plateau rule |
