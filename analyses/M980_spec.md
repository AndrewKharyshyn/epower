# M980 spec (Rev 1): four calculation fixes

**Status.** Rev 1, revised as the Director asked (ruling relayed by the coordinator on 2026-12-26: GO; no second pass unless a stop condition fires). Written before any code was changed.
Changes from Rev 0: interval-cluster intervals for all five windows; the display rule needs both cluster choices; exact month adjustment with 4000 draws; line 644 sized; Records note corrected at its source; `legacyComparison` refreshed; `bufferPowerBand` rebuilt; winter extractors checked; line 4498 sized read-only and left as an open item.

Source: `docs/open_items.md` lines "from M970" and "from M961"; self-audit `code/findings.md` A8; `docs/next_steps_plan.md` stage A / B.
Basis: 878 drives, `drive_master.csv` MD5 `9a77e3e105f98f5d389be104f2c580a1`, tree at `90401297` (M979 merged).

**Order of work, stated openly.** This spec is written before implementation but AFTER a read-only sizing run (scratch `audit/tmp/m980/`, local). The numbers below were seen before the rules were fixed. The primary choice in item 2 follows the standing project rule (calendar day, seed 42, 4000 draws), not the result. **The display rule of item 2 (both cluster choices) was set after the sizing.** It is stricter than the day rule alone and gives the same words for all five windows.

## Summary

| Item | Present on the current tree? | Effect today | Action |
|---|---|---|---|
| 1 Engine starts 0 for missing data | Yes, in code | None: every drive is served and has rpm | Guard and test |
| 2 `socBandReset` treats drives as independent | Yes | Displayed statements change | Method change, two cluster choices |
| 3 130+ km/h run across a logging gap | Yes, in the master column code; the Records headline was replaced in M976 | None: no run on this corpus crosses a gap | Code guard, no master write |
| 4 Missing rpm counted as engine off | Yes, in two places | One drive in the older regeneration charts; 0.055 kWh of 1101.5 kWh pack charge | Fix the charts; disclose the master part with one visible note |

## Item 1. Engine starts shown as 0 where the data are missing

**Code.** `compute_summary_arrays.py:12268-12282` (`_daily_fingerprints_starts_by_file`): a `None` frame gives `trig = []` and then 0. `_engine_start_triggers` (6561) also returns `[]` when the rpm column is absent or has fewer than 2 samples. `:12427-12439`: the day rate divides the remaining starts by the engine-on hours of ALL drives of the day.
Same pattern in a displayed block: `_RawAccum.add` (4571-4581, `engineStartsByType`). An absent rpm channel becomes an all-NaN column, so the drive is appended with 0 starts per 100 km. `tools/engine_start_rate.py:55-65` repeats it and is compared with it for exact equality.

**Definition.** The start count of a drive is MISSING when its frame is not served, the rpm column is absent, or it has fewer than 2 finite rpm samples. Otherwise it is the detector's count, 0 included.

**Fix.**
1. A master drive that the frame loader does not serve is recorded with `_drive_err`, so the build fails (as it already does for a read error, `_raise_drive_errors`).
2. A served drive without rpm gets a missing count. It leaves both the starts and the engine-on hours of its day. A day with no counted drive has a missing rate and is not a complete day.
3. `_RawAccum.add` and `tools/engine_start_rate.py` do not append such a drive.
4. The return value of `_engine_start_triggers` is unchanged (its other callers use it as a set).

**Sizing.** 0 drives not served, 0 drives with fewer than 2 rpm samples. Known-answer demonstration: removing the frame of `20260621_164617.csv` moves that day's rate from 95.8 to 10.1 starts per engine-on hour with the present code, and to 59.7 with the rule above.

**Not a defect.** 72 drives have 0 triggers with rpm present; 11 of them have engine-on time. The trigger needs a logged stop before the start, so an engine already running, or a sparsely logged start, is not counted. That is the detector's definition and is not changed.

**Expected changed leaves.** None.

## Item 2. `socBandReset` with the calendar day as the resampling cluster

**Code.** `compute_summary_arrays.py:8567-8688`, called at 18061. Mann-Whitney p per window (`_mwu`) and Spearman p treat 748 urban drives on 147 days as independent. The docstring states rho -0.10, p 0.27; the block gives rho 0.18.

**Population.** Unchanged: urban drives with `soc_max`. Baseline: no earlier highway or mixed-highway drive, or more than 168 h since its end (437 drives, 84 days). Windows: 0 to 6, 12, 24, 44 and 72 h; they are nested, not independent.

**Estimands.** (a) Median ceiling in the window minus median baseline ceiling, percentage points. (b) Spearman rho between hours since highway driving and the ceiling.

**Clusters.** (i) Primary: the calendar day of the drive. (ii) Co-reported: the highway interval, that is all urban drives whose most recent earlier highway or mixed-highway drive (with an end time) is the same drive; they share one clock. Urban drives with no earlier highway drive (27) form ONE further interval. An interval can hold drives of a window and of the baseline.
The baseline (437 drives) lies on 84 days but in only 8 intervals, so the interval-clustered limits rest on few baseline clusters and are approximate.

**Method.** Percentile bootstrap, seed 42, 4000 draws. For (a) and for the rank effect ALL urban clusters (154 days or 35 intervals) are resampled together, with the same draws for both statistics; a draw without drives of both groups is dropped and counted. For (b) the clusters that hold a drive with a clock are resampled (147 days or 34 intervals).
p values are two-sided from the same draws, `min(1, 2 * min((n<=0 + 1), (n>=0 + 1)) / (B + 1))`. They are stored and NOT displayed. The windows are nested and nothing is adjusted for multiplicity; the display says so.

**Decision words, fixed here (rule set after the sizing).** "raised" only if the day interval AND the highway-interval limits of the median difference are both above 0; "lower" only if both are below 0; otherwise "not resolved". `elevated` is true only for "raised".

**Month adjustment, exact.** In the sample and in every draw: rank hours and ceiling over the drives of that draw (mid-ranks), subtract the mean rank of each calendar month (year and month of the drive date) from both, take the Pearson correlation of the two residuals. 4000 draws, both cluster choices.

**Sensitivities, stored whatever they show.** Rank effect (AUC - 0.5) with both cluster choices; rho adjusted for month; rho within 168 h; canonical-clean drives (differences and rho).

**Sizing (seen before the display rule).**

| Window | n | Difference, pp | 95 % limits, day | Clusters in window: days, intervals | 95 % limits, highway interval | Rank effect | Word |
|---|---|---|---|---|---|---|---|
| 6 h | 48 | -0.75 | -4.00 to 1.76 | 18, 22 | -6.50 to 4.50 | -0.036; day -0.146 to 0.075; interval -0.211 to 0.184 | not resolved |
| 12 h | 61 | -0.5 | -3.50 to 2.00 | 22, 25 | -6.50 to 5.00 | -0.033; day -0.133 to 0.071; interval -0.209 to 0.191 | not resolved |
| 24 h | 110 | -1 | -4.00 to 1.50 | 32, 30 | -6.50 to 4.50 | -0.049; day -0.136 to 0.039; interval -0.193 to 0.133 | not resolved |
| 44 h | 151 | -2 | -5.00 to 1.50 | 43, 31 | -7.50 to 4.00 | -0.072; day -0.152 to 0.005; interval -0.207 to 0.104 | not resolved |
| 72 h | 210 | -2.5 | -5.00 to 0.75 | 54, 33 | -7.50 to 3.00 | -0.082; day -0.155 to -0.010; interval -0.209 to 0.084 | not resolved |

Former words: 44 h and 72 h "lower" (drive-level p 0.008 and 0.001), the others "not raised".

| Rho, hours against ceiling | Estimate | 95 % limits, day | 95 % limits, highway interval |
|---|---|---|---|
| All drives with a clock (748) | 0.181 | 0.069 to 0.286 (147 days) | -0.159 to 0.366 (34 intervals) |
| Adjusted for calendar month | -0.060 | -0.146 to 0.030 (147 days) | -0.146 to 0.158 (34 intervals) |
| Within 168 h (338) | -0.082 | -0.249 to 0.089 (79 days) | -0.304 to 0.122 (33 intervals) |

Method disagreement to report: at 72 h the day-clustered rank effect is below 0 while the median difference is not resolved, and with highway-interval clusters neither is resolved. For rho the day limits exclude 0, but the interval-clustered and the month-adjusted limits include it. No time course is established.

**Expected changed leaves, all under `S.socBandReset`.**
- Added per window: `nDays`, `nIntervals`, `diffPp`, `diffCi95`, `diffCi95Interval`, `pDayCluster`, `pIntervalCluster`, `verdict`, `rankEffect`, `rankEffectCi95`, `rankEffectCi95Interval`.
- Added at block level: `baselineNDays`, `baselineNIntervals`, `rhoCi95`, `rhoN`, `rhoNDays`, `rhoCi95Interval`, `rhoNIntervals`, `rhoSensitivity`, `canonicalClean`, `method`.
- Changed: `pHoursVsCeiling` (6.4e-07 to the day-clustered value; stored, not displayed); `retracted.reason` (wording). `elevated` and `persistenceH` are recomputed and keep their values (false, null).
- Unchanged: medians, `n`, `decay`, `rhoHoursVsCeiling`. `pVsBaseline` stays as the unadjusted, drive-level value and is no longer displayed.

**Displayed text** (`xtrail_summary.jsx`):
- 15777: the "lower" clause is dropped.
- 15898: the difference with its day interval, n and days for 6 h and 24 h; no p.
- 15899: rho with the day, interval and month-adjusted limits; "No time course is established"; one sentence on the rank against median disagreement; "windows are nested and unadjusted".
- `M294`: `lowerH` reads `verdict`; `socFirstNsP` (unused) is removed.
- `retracted.reason` no longer says that hours since highway "does not predict urban ceiling monotonically".
- The replaced sentences go into `language_gate.py` with id M980. The conclusion title and the retraction of the 44 h claim stay.

Also: the docstring is rewritten without typed statistics. `time_end` has no midnight wrap here; no drive needs it today. Adding the wrap changes nothing (checked) and is included with a test.

## Item 3. High-speed run counted across a logging gap

**Code.** `compute_drive_summary_v6.py:844-860` (`highspeed_discharge_longest_run_s_130p`): the step is capped at 5 s, but a gap does not end the run. The comment calls it "gap-aware". Copy of the rule: `tools/buffer_power_band.py:177` (`capped_run`), checked against the master (`reproduction.R3_capped130`).
**Already changed.** Since M976 the Records row shows the strict run (18.0 s, no interval longer than 2.5 s, `S.bufferPowerBand.strictRecord`). The master value 19.2 s is only the "former value" in that row's note.

**Definition.** A run is a block of consecutive qualifying samples with no interval longer than `DT_CAP_S` (5 s). A sample that follows a longer interval starts a new run at 0 s.

**Fix.** Break the run at the gap in both places; correct the comment. No master row is written. `bufferPowerBand` is REBUILT from raw after its code edit (no hash-only re-stamp).

**Sizing.** 33 drives on 27 days have a run. No step longer than 5 s lies inside or at the start of any of them; the column is identical under the new rule at 5 s and also at 2.5 s, for all 864 drives. The difference between 19.2 s and 18.0 s is therefore not caused by a gap; it comes from the stricter rule of M925 (both ends of each interval must qualify, readings must be fresh).

**Expected changed leaves.** No value; the source hash and times of `bufferPowerBand` and of `recordsSupport`.
**Wording.** The Records note says the former value "sums time steps across log gaps". On this corpus no gap is involved. Corrected at the source (`tools/records_support.py:575`) and in its copies (the builder row in `compute_summary_arrays.py`, `records_disclosure.py`, the Records text in `xtrail_summary.jsx`): the former rule asks the state only at the end of each time step and counts steps of up to 5 s.
Cumulative exposure (`highspeed_discharge_s_130p`) keeps its definition.

## Item 4. Missing rpm counted as engine off

Project rule (`tools/engine_on_rule.py`, `NAN_POLICY`): a missing second is neither engine-on nor engine-off. `ev_*`, `_high_soc_regen_covariates` and the related passes (13820, 14119) already follow it.

### 4a. Older regeneration charts (payload): fix
**Code.** `compute_summary_arrays.py:4501`, `rq['eng_rpm'].fillna(0)`, then `eng_off = rp <= off_proxy_rpm` (4503).
**Fix.** A 1 s sample without rpm is not engine-off and does not qualify as a regeneration step.
**Sizing.** 5 of 169,979 steps, all in one drive (`20260813_144601.csv`, 57 rpm samples). The control build equals the stored payload in all four blocks.

**Expected changed leaves** (All, and the Warm cohort through `seasonalCharts`; Shoulder and Cold do not move):

| Block | All | Warm |
|---|---|---|
| `regenByZone` 0-30 | n 88809 -> 88807; mass range 48.7-50.0 -> 48.8-50.1 | n 48311 -> 48309; range 47.1-48.3 -> 47.2-48.3 |
| `regenByZone` 30-60 | value 68.5 -> 68.6; n 51521 -> 51518; range 67.9-69.2 -> 67.9-69.3 | n 32113 -> 32110; range 67.8-69.0 -> 67.8-69.1 |
| `regenCaptureMeasured` 5 / 15 / 45 km/h | n -1 / -1 / -3; values 9.7 (same) / 43.8 -> 43.9 / 69.4 -> 69.5 | n -1 / -1 / -3; 9.2 (same) / 41.7 (same) / 69.5 -> 69.6 |
| `regenByTempMeasured` 20-30 C | n 44871 -> 44866; range 60.4-62.0 -> 60.5-62.0 | value 60.8 -> 61.0; n 24118 -> 24113; range 60.1-61.6 -> 60.2-61.7 |

Also: `regenCaptureMeasuredMassUncertainty` at the same speeds; `seasonalCharts.charts.Regen*` (`all`, `warm`); any contrast row computed from them; stamps. `regenCaptureV2.legacyComparison` is REFRESHED by its own stage (`tools/regen_v2_stage.py`), not relabelled. `regenCaptureMeta` follows from the same bins. The primary bars (`regenDisplayV2`) use another builder and are not expected to change; the implementer verifies this in the build diff.

### 4b. Master columns: disclose, do not rewrite
**Code.** `compute_drive_summary_v6.py:729-749` (charge split), 764 (engine-off current peak), 863 (standstill draw). Lines 644 (sign check) and 1051 (intake pressure) use the same `fillna(0)`. Line 644 sized for Rev 1: over all 878 drives no sample with target torque above 50 N m lacks rpm, so `sign_check` is the same on every drive with and without the rule (control: 0 mismatches with the master). The second is an engine-ON test and is not affected.
Replicas that must stay equal to the master: `tools/throughput_c1.py`, `throughput_c1.csv`, `tools/grade_energy_flows.py:123`, `tools/power_peak_temp.py:93`, `c1_joint_temp_crate.py:117`.

**Sizing.** 21 of 864 drives have time without rpm within 3 s (157 s of 1,007,750 s); 8 drives on 8 days have charge in it: 0.0548 kWh of 1101.5 kWh (0.005 %). The self-audit's "68 drives, maximum 4.0 %" was a 70-drive random sample measured as a share of charging TIME; this is energy over all drives, maximum 1.63 % (`20260620_090055.csv`).
If the columns were rewritten: `charge_eng_off_kwh` 7 drives, `charge_lowtq_engoff_kwh` 6, `regen_share_of_charge` 7 (at most -1.6 points), `standstill_draw_kw` 1 (0.90 -> 0.91), `n_standstill_samples` 3; `charge_pure_regen_kwh` and `regen_peak_A` 0. Displayed: `energyPath` engine-off residual 62.63 -> 62.58 kWh, still 5.7 %; engine-off share still 31.5 %.

**Decision (Director).** The columns keep their definition. Reasons: no displayed percentage moves; `drive_master.csv` is the corpus anchor and the R0 basis listed in `analyses/M951_r0_frozen.md`; a change only for new drives would mix two definitions in one column.
**Fix.** Additive leaf `energyPath.rpmUnknown` {`kwh`, `pct`, `nDrives`, `nDays`, `inResidualKwh`, `inBrakingKwh`, `note`}, script-written from raw (`tools/rpm_unknown_charge.py`, an ingestion stage), with ONE visible note under the pack-charge bar. The quantity is calculated from logged current, voltage and rpm timing, not measured. Self-check: the same pass reproduces `charge_eng_off_kwh` of every drive. Any later master rebuild takes the "unknown" class as one versioned change with all replicas.
### Out of scope, listed
- `compute_summary_arrays.py:4498` (rows are dropped before the speed difference, so a difference across missing seconds is treated as 1 s): sized read-only, open item in `docs/open_items.md`, no change here.
- Onset detectors where a missing second ends a run by definition (`compute_summary_arrays.py:4573`, `engine_start_rate.py`, `soc_bands_linked.py`, `start_hazard.py`; `docs/conventions_of_record.md` line 27) and engine-ON tests, where a missing value is correctly not "on".

## Pinned, frozen and registry files

| File | Needed? |
|---|---|
| Winter extractors, `tools/winter_score.py`, `analyses/M717*`, `M726`-`M736` registries, `M731_frozen_engine`, `M831`, `M948`, `M949` | No edit |
| `sample_bounds.py`, `soc_spike.py`, `clock_unwrap.py`, `project_paths.py` (M948 / M949) | No edit |
| `tools/scenario_frame.py` (M832 freeze) | Same pattern at line 190 (`~on`). It WOULD need an edit, so it is excluded; open item after the predictions are scored |
| `summary_config.json` (M832 freeze) | No edit |
| `drive_master.csv` (R0 list, `M951_r0_frozen.md`) | Not written |
| `compute_drive_summary_v6.py`, `compute_summary_arrays.py`, `tools/buffer_power_band.py`, `tools/engine_start_rate.py` | Edited; not named in any freeze or registry file above |
| `analyses/M539_site_registry.json` | A list of rpm-threshold sites, not a freeze. Update an anchor only if `tools/engine_on_sites.py` reports an unregistered line |

Before and after: sha256 of every file named in the freeze and registry files must be identical.

**Winter extractors.** The import closure of all 22 `tools/winter*.py` files, `tools/scenario_frame.py`, `tools/m948_r_map.py`, `tools/m949_spread.py` and the frozen engine contains none of the edited files (checked with `cache_keys.module_closure`), so their outputs cannot depend on the edited functions.

## Implementation
Additive splice only (`tools/m980_splice.py`), no `run_pipeline()`. Control first: the unchanged code must reproduce `socBandReset`, `dailyFingerprints`, `engineStartsByType` and the four regeneration blocks exactly. The cohort copies use the pipeline's own seasonal builder.
Tests (`tests/synthetic/test_m980_*.py`, one CI line each): unserved frame stops the build; drive without rpm leaves both sides of the day rate and is not appended to `engineStartsByType`; true zero stays 0; day bootstrap on data with repeated drives per day gives a wider interval than drive resampling; midnight wrap; run broken by a 6 s gap and not by a 4 s step; deceleration step without rpm not counted.

## Accept
1. Master MD5, row count, raw files and pinned files unchanged.
2. Controls equal the stored blocks before any change.
3. Every changed leaf is listed above; values equal the tables (tolerance: last stored digit; bootstrap limits 0.25 pp and 0.01 for rho).
4. Items 1 and 3 change no value.
5. The list of leaves allowed to change (`analyses/M980_allow_list.json`) is written BEFORE the patched build; a value leaf outside it is a stop.
6. Tests, language gate, semantic gate and CI green. Blind audit and Director decision recorded.

## Stop (Director first)
- An unlisted leaf changes, or a leaf in Shoulder or Cold regeneration changes.
- A regeneration value moves by more than 0.2 points, or leaves its former assumed-mass range (a range, not a confidence interval).
- A window verdict or the primary rho interval differs from the sizing in its relation to 0.
- The master run column differs under the gap rule for any drive.
- A pinned file would need an edit.

## Blind audit
Claim and data paths only; no author code and no `audit/tmp/m980/`.
1. Item 2: from `drive_master.csv` (`date`, `time_start`, `time_end`, `drive_type`, `soc_max`) rebuild hours since the end of the last highway or mixed-highway drive in UTC, the window differences, rho, both cluster choices and the month adjustment.
2. Item 4a: from raw, count the 1 s deceleration steps without rpm and recompute the zone, speed and temperature values with and without them.
3. Item 4b: from raw, charge with no rpm reading within 3 s: kWh, drives, days.
4. Item 3: from raw, longest 130+ km/h engine-on discharge run with and without the gap rule for all drives.
5. Item 1: number of master drives without a frame or without rpm; one knock-out day.

The auditor also reviews the choice of cluster in item 2.

## Limits and wording
The item 4a drive raises a separate question that was not investigated: its 5 steps carry 0.16 kWh of kinetic energy, which suggests speed differences taken across missing seconds as if they were 1 s apart (rows are dropped before the difference, line 4498). Record as an open item.
Use "not resolved", never "no effect" or "reset". No causal statement for item 2: calendar month and highway use are confounded. No article use without the Opus audit and the owner's sign-off.

## Outcome (2026-12-27, added after the build)
- 127 value leaves changed, all on the allow-list; no stop condition fired. Largest move of a regeneration value: 0.2 points (Warm, 20-30 C); Shoulder and Cold do not move. All five SoC windows are "not resolved".
- `bufferPowerBand` was rebuilt from raw for all 878 drives: 0 mismatches with the master run column. Master and pinned files are unchanged.
- Not run here: the blind audit, and the full release gate (CI). Values: `analyses/M980_result.json`.
