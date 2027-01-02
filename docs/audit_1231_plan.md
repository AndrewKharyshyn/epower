# General audit of 2026-12-31: implementation ledger

Source: `GENERAL_REPORT.md` of 2026-12-31 (local copy `audit/self_audit_2026-12-31/`, detail files beside it; `audit/` is not tracked).
Audited head `6943b7ef` (M1008), 948 drives. Owner request 2027-01-01: "Implement all items ... Do not miss any items."

**After a context compaction read this file, then `git log origin/main`, `gh pr list` and the Status column. Disk is ground truth.**

Status values: `todo`, `doing`, `done (M###)`, `dropped (reason)`, `waits (what)`.

## Owner decisions (2027-01-01, asked in chat)
1. M495 engine start/stop held-out look: **run once**, in M1012, after the registrations are frozen. Owner accepted that it is irreversible.
2. Fuel headline: **6.123** L/100 km (full-precision 2 km gate), old value noted.
3. Resistance card: **lead with the registered quadratic** temperature form.
4. Start support: **end-of-second age clock** (the count changes).
5. **Amend M852**: one annual cutoff and consistent month weighting.
6. Logging to mid-June 2027 with frozen logger settings: owner's own action, not asked; remind at ingestion.
7. Fallback mass: **keep frozen class means, versioned**.

## Closing deliverables (owner 2027-01-01)
 1. Post-audit report: every item the audit requested mapped to its actual status.
 2. Every incomplete or pending item saved on GitHub and in memory for later.

## Order and merge rules
M1009 (turnover per km, N03) is built by the session "Hidden studies and analyses" in worktree `m997-bms-review`: do not touch it.
Then M1010, M1011, M1012, M1013, M1014. One payload branch at a time. Milestone numbers are re-checked when each PR opens.

## Precondition
| Item | Content | Status |
|---|---|---|
| M1009 | N03: 207.2 km without Ah leave the turnover-per-km denominators (550.5/urban etc.) | done (PR 675) |

## M1010: ingestion and recovery safety (tooling only; no published number changes)
Merged as PR 677 (merge d33e12e3). The work package below headed M1011 carries CHANGELOG number M1012, because a parallel session took M1011 (PR 676, small cleanups); later packages shift the same way.
| Item | Content | Status |
|---|---|---|
| E1 | `tools/m1008_w5.py` re-stamps when the master hash differs; changed-MD5 test | done |
| E2 | `compute_drive_summary_v6.py` `except Exception: pass` raises or records the drive error | done |
| E3 | Coverage stage runs after the cloud-coverage writers; declares reads | done |
| E4 | Seven arrays-builder readers and five stage tools route read errors to `_drive_err` | done |
| E5 | Stage declarations (reads/writes) from recorded I/O; a new stage without them fails | partly: ratchet (test_stage_declarations.py); full declarations need an XT_IO_TRACE=keys ingestion |
| E6 | `release_check.py`: "gate did not run" is a failure | done |
| E7 | Cache only "channel absent"; raise other read errors | done |
| E8 | Failed M119-v2 fit sets a status field that is gated | done (a failed fit now raises) |
| E9 | `run_ingest.py` writes status.json in `finally` | done |
| E10 | Two cloud clock tools localise wall-clock time (DST) | done |
| E11 | `carried` flag derived from the basis hash (changes 4 payload flags, not displayed) | done |
| E12 | Carried blocks keep `computedAt`; add `restampedAt` | done (re-stamp time stays in includedInReleaseAt) |
| E13 | Standalone restore list gains `drive_mass.csv`, `drive_mass_meta.json`, `signal_representation.json` | done |
| E14 | 4 orphan test files added to CI or retired; guard that every test is listed | done |
| E15 | `open()` calls pass utf-8 | done |
| N01 | Provisional registration is checked before the no-op return | done (the report asks: check provisional first) |
| Trial | `cloud_refresh.py` stages all writes (`--out`); trials and rejected refreshes leave `summary_arrays.json` byte-identical | done |
| M998-04 | No-op requires the same store digest, not only the same end date | done |
| N04 | Deleted month, deleted verdict, full-to-partial are detected (union of keys) | done |
| Collision | Result folder keyed on master plus store digest | done |
| Mass | Changed evidence on a frozen belt row is flagged; late-coverage warning uses timestamps | done |
| Parked | Parked block computed once, not twice | done |
| N06 / dec. 7 | Fallback class means versioned | done |
| M998-18 | Per-analysis profile; cold, warm, one-trip, 70-drive, cloud-only, resume timing record (timings recorded at the next ingestion) | partly: XT_TIMINGS on in run_ingest; table in docs/ingest_recovery_m1010.md filled at the next ingestions |
| Opt 1 | Rehearse stamp and post-step checks before the long stages | partly: stage stamp_rehearsal rehearses the re-stamp plan; post-step checks are not rehearsed |
| Opt 2 | Vectorise the bootstrap in `m639_fgen_mix.py` | done |
| Opt 3 | Scenario leave-one-day-out in parallel | done (parallel equals serial: 1,671 s to 605 s at 4 draws, 181 days; wired into scenario_refresh.py) |
| Opt 4 | `fast_time` parser, equality test per tool | done: one shared parser with its own equality test; outputs not compared tool by tool |
| Opt 5 | Per-drive caches: `data_health`, hot-tail occupancy | done (data_health.json and the hot-tail occupancy block equal the committed ones; data_health 302 s cold, 34 s warm) |
| Opt 6 | Profile the arrays step, then parallelise independent analyses | waits for the next ingestion (profile is now recorded) |
| Opt 7 | Checkpoints keyed on real inputs (needs E5) | waits for E5 declarations |
| Opt 8 | Hash only declared outputs; sparse checkout in CI | waits for E5 declarations |
| Accept | Tests: no-change run rebuilds nothing numeric; label change does not reread raw; cloud-only addition refreshes only coverage-dependent blocks; editing one old drive rebuilds neighbours and dependent fits; kill between staging and publishing leaves the last release intact | partly: table in docs/ingest_recovery_m1010.md (label change and neighbour rebuild need the target design) |
| Target design | EXT design (event partitions, one time ledger, per-drive feature cache, staged publish) adopted as direction only, not a rewrite | done (recorded in docs/ingest_recovery_m1010.md) |

Done when: changed-MD5 rehearsal passes; fault injection leaves the accepted bundle byte-identical; each speed change gives equal outputs. Not yet shown for the whole branch: fault injection end to end. Rule from section 6: do not run ingestion stages in parallel (most rewrite summary_arrays.json). Ordinary ingestions continue between milestones under their own numbers, after M1010.

## M1011: published figures and text (one payload build; light blind audit on N02, F1, N07; one Director round)
Done when: every High row of report section 5 is gone from the rendered page and each new gate fails on the old wording.

| Item | Content | Status |
|---|---|---|
| F1 | Peak charge table `idxmin()`; test against Records | done (M1012) |
| D1 | Resistance wording bound to the interval | done (M1014) |
| F2 | "Both ends moved" (floor +5.5, ceiling +6) | done (M1012) |
| F3 | Saved fit bound to the frozen count (606 drives to 10-17); criteria status shown | done (M1022, M1024): evaluation run once and shown on the dashboard |
| F4 | Cloud cutoff stated on the bar | done (M1012) |
| F5 | Logged km and odometer both labelled | partly (M1012): logged km and odometer labelled in the Health row; other mentions not swept |
| F6 | Per-block "as of date, N drives" | partly (M1012): sentence limited to the stamped blocks; per-block date tags not built |
| F7 | "Autumn and early winter; January and February missing" | done (M1012) |
| N02 | Cycle table energy row on C1: 572.7 and 45.13 per 1,000 km; 50.19, 51.50 | done (M1012) |
| F8 | Debt recovery as cumulative incidence with n | partly (M1012): text corrected; cumulative-incidence estimate and n per horizon not built |
| F9 | Engine-start validation table: bind demand/torque; label pending | done (M1012): labelled not validated, dash explained |
| F10 | One set of engine-start model scores, current key | done (M1012): ledger rebuilt; the ingestion order that let it go stale is not fixed |
| F11 | 213 A: one C-rate basis; trace or remove "-59 kW burst at 84C" | done (M1012): hand-typed 36.4C and the -59 kW sentence removed |
| F12 | Exceedance sentence from the value | done (M1012) |
| N07 | End-of-second age clock (decision 4) | done (M1012) |
| N10 | Observed maximum; hypothesis wording; language-gate rules | done (M1012): observed-maximum and hypothesis wording, gate rules |
| M998-22 | 1,927.6 / 1,927.5: sum before rounding | done (M1013) |
| Gen. share | Generator share stays a range, "about half"; a majority is unresolved (check the wording on the page) | done (Fuel tab states neither majority is established) |
| Precision | Disclose where absent: 0.2 A current offset moves net energy about 20 kWh of 75; current-channel choice 17.6 kWh | done (M1035): limitation line with computed figures |
| F13 | Conclusions wording on "conservative" in both places | done (M1012) |
| F14 | Bands: keep the true one of "hand-set" / "computed" | done (M1012) |
| F15 | Low-speed bins: urban about 78 %, reverse the sentence | done (M1012): wording without the 78 % figure |
| F16 | "Drained steadily above 90 km/h" corrected | done (M1012) |
| F17 | Warm-up chart caption rewritten | done (M1012): caption; the 707 / 538 cold-start counts are not yet explained |
| F18 | 550.5 / 572.7 name the rule | done (M1012) |
| F19 | Fuel tab self-contradiction, stale 259, dead section references | partly (M1012): contradiction, dead references and stale count worded; one provenance line per card not done |
| F20 | Untested claim on holds above 140 km/h marked or deleted | done (M1012) |
| F21 | "Buffer worked hardest at high load": specify metric or delete | done (M1012) |
| F22 | Five cooling time constants in one table | todo |
| F23 | "Hottest or tied in 74 %" | done (M1012): wording without the 74 % figure |
| F24 | Each coldest-pack statistic named | partly: statistics are named on the page where checked; not swept tab by tab |
| F25 | One resistance sentence everywhere | partly (M1014): aside bound to the interval; one identical sentence on all tabs not built |
| F26 | Spread-slope specification table | partly: the Health card already lists the step and no-step specifications with their intervals; one specification table not built |
| F27 | "Gross kWh/100 km": throughput against discharge | done (labels on the page already read gross throughput / gross discharge) |
| F28 | Envelope wording describes values | done (M1014) |
| F29 | Drop the 150 C motor class limit | done (M1012) |
| F30 | "Range 41.5 points in fast-polled drives" | done (M1012) |
| F31 | Methods ledger "text as written on each date" banner | done (M1012) |
| Low a | Annual-distance and GTC bases labelled | done (M1025): no edit needed |
| Low b | Capacity and resistance definitions unified | done (M1025): two glossary entries |
| Low c | Five start counts labelled | done (M1025): start counts labelled |
| Low d | Reference to a non-existent "Comparison tab" removed | done (M1012) |
| Low e | "Peak load 216.5 %" says "absolute" | done (M1012) |
| Low f | Developer language removed (also milestone codes in payload text) | todo |
| Low g | `cloud_monthly_payload.py` no longer names the M930a run | done (M1013) |
| Low h | `throughput_c1.csv` `gtc` / `fce` columns labelled by basis | done (M1025): docstring of tools/throughput_c1.py states the basis |
| Dist | GPS distance scale (-1.4 to -1.7 %) as a limitation line | done (M1025): limitation line, no number |
| Torque | Alignment sensitivity beside the charge split | partly (M1025): wording line; no sensitivity figure |
| D2 / dec. 3 | Registered quadratic slope first, others beside it (Director) | done (M1017): the resistance card opens with the quadratic slopes; director go-with-changes applied |
| D8 | `mde*` keys renamed or recomputed (true detectable effect 1.43x) | done (M1036): keys renamed, window recomputed at 80 % power |
| D11 | Start-rate ratio shown by SoC bin | done (M1018) |
| dec. 2 | Fuel headline 6.123, old value noted | done (M1013) |
| M998-01 | Interrupted-parking wording, heading above the total | partly (M1018): heading says uninterrupted-stop scenario; a parked-state model across interrupted gaps is not built |
| M998-14 | Resistance presentation wording | done (M1031): ratio called a proxy, not the pack's internal resistance; paired estimates not added (Director) |
| Intervals | Say which intervals cover day sampling only (L/100 km, engine hours per 10,000 km, starts per 100 km incl. debounce, resistance and spread slopes) | done (M1016: one statement on the Methods tab) |
| Channels | Verify nothing reads "[VCM] Motor RPM" as speed (it is 64 x torque) or the raw ambient channel | done (checked: the motor RPM column is read only by tools/torque_decoder.py, never as speed; the raw ambient column is rejected) |
| Unused keys | `engineRpmUnification`, `regenCaptureV2/V2H`, `crossVehicle`, `_retractedLifeEol`, `fullCellCaseStudy` out of the page payload after checking other readers | done (M1014: not embedded in the page; kept in the payload) |
| Gates | Per-type max equals Records max; no live corpus count inside a frozen-study sentence; direction words from the sign; no all-empty column; one definition, interval and ID set per displayed number; each fails on the old wording | partly (M1015): highway-band direction words derived from the signs; test that the ledger matches the model block; the other listed gates not built |
| Docs | `m998_audit_plan.md` W2-W5 status; two stale lines in `open_items.md`; open_items block list and M980 / M957 lines | partly (M1014): m998 plan closed; open_items already carries the M1011 closures |

## Follow-ups from the M1012 reviews (2027-01-01)

| Item | Content | Status |
|---|---|---|
| R1 | Onset trigger definition: the blind reproduction counts 10,283 onsets against 10,257 (supported share agrees, 72.7 %); find the 26-onset difference and write the definition into the payload | done (M1015): detector agrees on every drive (10,283); the published set is canonical-clean drives with distance and class, which leaves out 24 starts (excluded drives) and 2 (no distance or class) |
| R2 | Derive the highway SoC band direction words from the sign of the differences (they are fixed text; 23 highway drives, no interval) | done (M1015) |
| R3 | Evidence ledger is built before the ladder refresh in an ingestion, so it can go stale: order the stages and test it | done (M1015): CI test compares the ledger with the model block, so a stale ledger fails whatever the stage order |

## M1012: registrations first (freeze before winter data are seen; hard date 2027-02-11), then new analyses
One pre-registered spec set and audit round (blind audit, Director). Split into two PRs only if the registrations would miss February.

| Item | Content | Status |
|---|---|---|
| Reg 1 | Circuit-model resistance (one 10 s RC term) as registered secondary estimator with margin and estimator freeze date; a simpler mixed model before any Kalman / Gaussian-process version; fast-logger drives alone give -0.95 %/month, so register an estimator, not a trend; consider a pair estimator (equivalence test looks attainable by May 2027 with it, unlikely with the registered design) | done (M1020): one-RC R0 frozen as secondary, 447 drives, blind audit and Director; no second pair-proxy equivalence reading (Director) |
| D4 / alpha | Alpha plan reserved for 2027-05-11; earlier looks labelled interim | done (M1020): one confirmatory test (M622 month 12), others secondary; page already labels between-look verdicts as not a formal test |
| D7 | Claims registry: claim, primary estimator, alternatives, looks | done (M1020): docs/claims_registry.md, checked in CI |
| D5, D6 | State at scoring that post-freeze drives already feed displayed resistance and hazard fits | done (M1016: stated on the Methods tab) |
| M495 | One-shot held-out look (decision 1), after the above is frozen | done (M1022): run once; not established on both sides |
| A1 | Buffer by time scale (1 s to 30 min) and required buffer size; uses the torque decoder | done (M1023): computed and audited; verdict not established (fast stratum below floor); dashboard card not built |
| A2 | Resistance map from the circuit model (secondary) | done (M1020 registration, M1026 map): descriptive, not for display |
| A3 | Censored (Tobit) input-limit map and utilisation by temperature (M998-16); BMS limits as a smooth map in coldest probe and SoC; register values, never delivered power | done (M1027): descriptive, not for display; Tobit model dropped (recorded deviation) |
| A4 | Uncertainty displays: monthly closure residuals (N08), weeks and timing flags on the power map (N09), paired resistance estimates (M998-14), spread step/cadence sensitivity (M998-15) | done (M1031): monthly residuals and map flags shown; spread test closed as covered (M1005); resistance wording fixed |
| A5 | Within-trip temperature hours with an unknown row (M998-17) | done (M1028): descriptive; not in the All-year model or dashboard |
| Exposure | Calendar and cycling exposure: joint distributions, resampling whole weeks or journey chains; no split into two ageing rates | todo |
| Imbalance | M949 scored as frozen; quiet, loaded and relaxation spread kept separate; no "imbalance growing" | todo |
| Rotation help | Battery help during engine rotation (one of the three reader results of section 9) | done (M1040): discharge share of engine-turning time by speed zone, from M925 values; not on the Overview (reviewer advice) |
| M852 amend | One cutoff with shown tail (M998-02, -05), consistent month normalisation (N05) (decision 5); report on the equal-month headline too (class clipping moves 43.3 % to 46.4-48.4 % urban) | done (M1034): common cut-off, full-month km weights; equal-month urban 43.3 to 46.4 % |
| Starts | Start rates per supported off-hour | done (M1037): shown with interval beside starts per 100 km |
| Neg. control | For each trend a quantity that cannot age, through the same model | done (M1037): atmospheric pressure through the resistance and cell-spread models |
| D3 | Matched-condition comparisons | done (M1030): closed without computing (not identifiable by matching); limits sentence added |
| Capacity | State non-identifiability with its number | partly (M1016): non-identifiability stated; no number attached |
| D9, D10 | One car, one driver as a limit; about 2,000 km of cloud movement outside the logs (bounded) | done (M1016: one car and driver; distance outside the logs bound to the cloud block) |
| Emulator prereq | Cloud clock lag per channel and journey (+16 s on speed); cloud conflict log (27 long pauses, 26 negative odometer steps) | todo |
| Limits text | Belt state cannot count occupants; wiper state cannot measure rain; cloud RPM, cruise setting, passenger presence empty | done (M1016) |

## M1013: laptop readability and charts (no chart removed; no intro boxes; laptop only)
| Item | Content | Status |
|---|---|---|
| Cards | Title, one-sentence result, chart, n and interval line; provenance and history into collapsed blocks; order existing cards as the first reading path | todo |
| Type | 11 px minimum | partly (M1029): HTML text only; SVG text left |
| a11y | `th scope`; SVG labels (59 of 157 missing); keyboard path for the 10 hover handlers (M998-19) | dropped: owner decision, as reported by the session doing the readability rows |
| Overview | Cutoff and supported / unresolved / later km on one line; sign legend; month-end labels | todo |
| Charts | Weeks of support and masked bins on the power map; duration-weighted view; hours per bin; "4s / 4.88s" and risk-map overlaps | todo |
| Fuel | Margins on 14-day and interval labels; mark n = 6 highway and 32.6 km 120+ bin; row names; round ticks; fixed trip set for warm-up; common 714-drive toggle and inferred-flow line style on the energy diagram | todo |
| Distribution | Weight in every title; debt-recovery n; larger hazard labels; dots for n 4-10 | todo |
| Highway vs City | Full width for Warm/Shoulder; neutral red text; intervals on the generator split; joint beside conditional shares; pin all-data panels under a cohort filter | todo |
| Thermal | Three subsections; drop empty ladder rows; common label size; end warm-up line at 10 drives; intervals on heat-soak dots; note unequal x scales | todo |
| Records | Wrap labels; "highest observed"; sustained 5 / 10 s values with date and support | todo |
| Health | Wrap cut text; half-bin margin; acquisition timeline and quiet comparison | todo |
| Methods | Metric index (unit, sign, age rule, denominator, revision); collapse history | todo |
| Shared | One tick function; Conclusions summary figure | todo |
| Checks | 1366x768, 1440x900, 125 % and 150 % zoom, back/forward, direct links; default word count drops materially | todo |
| Hidden items | `capacityAnchors`, `changePoints`: methods row or history strip at most; `dailyFingerprints` stays hidden; `regenNetEnergyV2` appendix only when alignment is stable; `socBandsLinked` as negative result; `coldChannelFamily` quality note | todo |
| Owner look | Owner reviews the result | waits (owner) |

## M1014: studies that wait for data (spring 2027); cannot be completed before the data exist
| Item | Content | Status |
|---|---|---|
| A6 | Controller emulator against the hazard model | waits (spec may be written earlier) |
| A7 | Cold-departure cost on matched repeat routes (2, 5, 10 km); cold-penalty stratification | waits (winter) |
| A8 | Hide logged trip chains and test the reconstruction | waits (cloud store) |
| A9 | Parked-state model across interrupted gaps (M998-01) | waits (winter) |
| A10 | Highway battery packets; matched regeneration episodes with mass bounds (M998-12); cadence replay; air-flow fuel check (first confirm the app does not derive one from the other); counterfactual buffer size; turbo operating map | waits |
| M848 | Stationary warming rerun with 300 s support | waits (winter) |
| M979b | Coolant / oil rule test (M998-23), flag only | waits (winter) |
| M928, M936 | Frozen generator calibration, channel-epoch check | waits |
| M739/752/754/762/768/771/772 | Check support before rerunning (pinned to 717 drives) | waits |
| Scoring | 2027-02-11 descriptive look only; 2027-05-11 formal looks: M948, M949, winter P1-P7, frozen P1 thermal then two parked time constants | waits (dates) |
| Season | Spring-against-autumn matching | waits (spring) |
| Clean room | Raw-to-master rebuild, once before submission | todo |
| Public package | Code, schema, derived per-drive table; no coordinates, identifiers or identifiable times; one EFC definition in the main text | todo |
| Nissan ref | 5 Ah, 66.0 kW at 80 % SoC, 0.210 Ohm: verify pack and test conditions; never compare field values as a percentage of fade | todo |
| Paper | One paper (section 9 of the report): outline only on request; readiness items above | waits (owner) |

## Kept closed or out of scope (no action, recorded so nobody reopens them)
M495/M456/M747/PCL-1/second vehicle other than decision 1: parked or dropped by the owner. `reverseInference`, M702 trend, M862, M893 level: closed. Decimation brackets: stop extending. Not proposed: physical SoH or fade figures, years of life, parking logger, per-cell logging, full-to-full or workshop reference, road-load parameters, chart removal, intro boxes, second vehicle, full pipeline rewrite.

## Coverage check (2027-01-01)
Sections 1 to 11 of the report were compared row by row with this ledger. The detail files (numeric/, code/, dashboard/, science/, external/) were NOT compared item by item:
read the relevant one before starting each milestone and add any finding that has no row.

## Report section 11 (limits of the audit)
E1 was shown by simulation only; EXT cloud re-derivations were not rechecked; exploratory numbers (circuit model, detectable effects, GPS scale) are post hoc and must not be typed into the dashboard: each is recomputed by a script under a spec before display; the dashboard auditor did not view 5 chart montages (view them in M1013).
