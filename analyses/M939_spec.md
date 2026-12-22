# M939 spec Rev 1: sample-level quarantine for the other channels (roadmap 5c; pre-registered, bounds table awaiting owner approval)

Origin: `docs/roadmap_m916_audit.md` section 5c; standing rule in `CLAUDE.md` (owner 2026-12-18, M919: an out-of-range value of any PID is isolated as a single sample, never by dropping the drive). M919 did this for SoC only (`soc_spike.py`). Type: new analysis (changes how per-drive extrema of some channels are computed). Path: this spec, Director review, owner approval of the bounds table (section 2), implementation, known-answer tests, blind audit, Director decision, CHANGELOG, PR.

## 1. What the inventory found (read-only; `tools/m939_inventory.py` -> `analyses/M939_inventory.json`, master MD5 `eb7eeecf78689b4a041193e5feb4f7f6`, 878 canonical drives)

1. Most channels are ALREADY filtered at sample level, silently: the builder (`compute_drive_summary_v6._series` and the line near 562) drops samples outside hard-coded limits (|I| < 900 A, pack voltage 200-450 V, BMS temperatures -40..90 C, liquid temperatures -40..200 C, cell voltage 2-5 V, speed 0-260 km/h, rpm >= 0). There is no reason code, no `data_health.json` entry and one limit per call site. These rows change nothing in the master when formalised.
2. Only two channels have out-of-range samples that are NOT dropped today: the OBD absolute engine load (13 samples in 10 drives above 300 %, up to 1712.5 %) and the VCM available-charge display `soc_vcm` (7 samples in 1 drive at 255). The legacy whole-drive caps of the Records (`records_disclosure.CAPPED`, `sane_max` / `sane_min` / `abs_min`) drop those 10 drives from the Peak engine load record entirely; the other capped records exclude no drive today.
3. The artefacts are isolated single-channel rows (a row carries one PID read, the other columns are empty): 1049.95 A, 529.96 V, 107 C (temperature sensors and intake air), 547.5 C (HV coolant), 52.997 V (cell voltage), 1204.7 / 1319.2 / 1712.5 % (engine load), 255 (soc_vcm). In the two drives inspected they occur within a few minutes of each other, never on the same row, so a rule keyed to a co-timed row would never fire. Section 4 Q3 follows from this.
4. Two things a plain range does not catch and this milestone does not claim to: the engine-coolant and oil readings of -36 C in May and June drives (inside -40..200; physically impossible against the ambient of those days, but a bound that rejected them needs ambient context), and the intake-air value -100 C that fills 29,054 samples in 354 drives (a not-available code, not an outlier; the builder drops it through the -40 lower bound).

## 2. The bounds table (PROPOSED; every row is a judgement the owner approves or edits before it takes effect)

| Channel (column) | Lower | Upper | Kind | Today | Outside the bound (script) |
|---|---|---|---|---|---|
| State of charge (`soc`) | 0 | 100 | physical | M919 | 1 sample, 1 drive; already quarantined; APPROVED 2026-12-18 |
| Pack current (`I`) | -500 A | 500 A | policy | \|I\| < 900 | 17 samples, 10 drives; all already dropped |
| Pack voltage (`V`) | 200 V | 450 V | existing | same | 7, 5; already dropped |
| BMS temperature sensors 1-4 | -40 C | 90 C | existing | same | 10 to 18 per sensor; already dropped |
| Intake air (`T_intake`) | -40 C | 90 C | existing | same | 29,054 samples, 354 drives (mostly the -100 code); already dropped |
| HV coolant, motor, engine coolant, oil | -40 C | 200 C | existing | same | HV coolant 12 samples, 5 drives; already dropped |
| Cell voltage max / min | 2.0 V | 5.0 V | existing | same | 13 and 18 samples; already dropped |
| VCM vehicle speed (`speed`) | 0 | 260 km/h | existing | same | none |
| OBD vehicle speed (`speed_obd`) | 0 | 260 km/h | policy | none | none |
| Engine speed (`eng_rpm`) | 0 | 7000 rpm | policy | lower only | none |
| Boost (`boost`) | -1.0 bar | 3.0 bar | policy | none | none |
| Absolute engine load (`eng_load_abs`) | 0 % | 300 % | policy | none | 13 samples, 10 drives: NEW |
| Calculated engine load (`eng_load_calc`) | 0 % | 100 % | physical | none | none |
| Intake manifold pressure (`map_kpa`) | 0 | 400 kPa | policy | none | none |
| Target motor torque (`target_torque`) | -400 Nm | 400 Nm | policy | none | none |
| Available charge display (`soc_vcm`) | 0 % | 100 % | physical | none | 7 samples, 1 drive: NEW |

Not bounded (no record or estimate reads them; class stays open as the owner decided on 2026-12-18): acceleration, the logged actual-torque register, odometer and trip counters.
Why these numbers: "existing" rows keep the builder's limit, so the master does not move; "physical" rows are limits of the quantity itself; "policy" rows are limits chosen from the observed range of legitimate values (the highest value that is not a repeated sentinel: current about 213 A, load about 216 %, torque 330 Nm, boost 1.56 bar, manifold 255 kPa, rpm 4634) with wide headroom, and the 300 % load limit is the one the Records already use. The engine-load PID can legitimately report much more than 300 % (the standard allows a far larger range), so that row is a policy limit and is worded as one.

## 3. Method

1. One shared entry point `sample_bounds.py` (module and table in one place, same pattern as `soc_spike.soc_quarantine_mask`): `quarantine_mask(channel, values)` returns a boolean mask and a reason code (`below_range` / `above_range`; the not-available code -100 on intake air gets reason `not_available_code`). The builder's `_series` calls it instead of its hard-coded `lo` / `hi` (and the |I| < 900 line). The SoC rule keeps its order: range first, then the spike rule.
2. Every quarantined sample is written to `data_health.json` (block `sample_quarantine`: channel, reason, file, timestamp, value; counts per channel), raw files untouched.
3. Per-drive columns of the affected drives are re-issued by the additive splice pattern, not by `run_pipeline()`: only the drives with samples newly outside a bound (10 drives for engine load: `eng_load_abs_max`, `_mean`, `_p95`; 1 drive for `soc_vcm` consumers), ML16 0/16 diffs, 0 other-row diffs, a no-new-drive control. Everything else in the master is byte-identical (acceptance 1).
4. Records: the whole-drive caps are retired for every channel in the table. A record is computed from the retained samples, its `disclosure` reports `quarantinedAtSource` counts (as the SoC record does since M919), and `excludedByCap` becomes 0 for all. The Records `sane_*` caps that stay are only those for quantities with no per-sample bound (gross throughput per drive, SoC band share, moving-average speed), listed as such.
5. The sidecar `battery_temp_extremes.csv` (native intake-air maximum, 13 drives at 107 C today) is recomputed with the same bounds so the Intake air record is the maximum of retained samples.
6. Consumers inventory before any change: every key that reads a per-drive value of an affected channel is listed by script (intake-air block and warm-up tools, `socVcmMapping`, the engine-load percentile columns); the dashboard is measured before and after, and a record whose winner changes goes to the Director.

## 4. Questions for the owner (answers recorded in the CHANGELOG entry)

- Q1. Approve or edit each row of the table in section 2 (the policy rows above all: current +-500 A, engine load 300 %, torque +-400 Nm, boost -1..3 bar, manifold 0..400 kPa, rpm 7000, OBD speed 260 km/h).
- Q2. Intake air -100 C: treat as a not-available code (reason `not_available_code`, counted separately from out-of-range) rather than an out-of-range value. Recommended.
- Q3. Co-timed samples (the question left open in M919): quarantine only the sample that is out of range. Recommended, because the inventory shows the artefacts are single-channel rows, so no co-timed sample exists on the same row, and a time-window rule would invent a second criterion. The Dec 11 co-timed implausible event of M919 stays as it is.
- Q4. The -36 C engine-coolant and oil readings: leave inside the range, flagged in the inventory (a physical lower bound cannot reject them without ambient context). Recommended; a context rule would be a separate analysis.

## 5. Language and gates

Wording: "quarantined at the source as an out-of-range sample", never "corrected"; the engine-load limit is "a policy limit", the others per the Kind column. Old wording of the capped-records disclosure text goes into `language_gate.py` with `M939-` rule ids. Semantic gate, `release_check`, `recordsContract` updated, CHANGELOG.

## 6. Acceptance (known-answer) and falsifiers

1. Master: every column of every drive other than the 11 listed drives is byte-identical to HEAD; the 11 drives change only in the columns derived from eng_load_abs and soc_vcm. `drive_master.csv` is written by the splice only.
2. For the 10 engine-load drives: new `eng_load_abs_max` equals the maximum of the retained samples (the raw maximum below 300 %), checked against `analyses/M939_inventory.json` and an independent blind reproduction.
3. Formalising the existing limits changes nothing: the builder run with the table gives the same per-drive columns as the hard-coded limits on a sample of drives of every channel (the full-corpus byte comparison is the clean-room audit and is not re-run).
4. No record reports a value above its bound; every record that excludes a drive today (Peak engine load, 10 drives) is listed with old and new winner; a changed winner goes to the Director.
5. Falsifiers: any master leaf change outside the listed columns of the listed drives; a retained sample outside its bound anywhere; a record winner change not escalated; the table changing between spec and implementation without a recorded owner answer.

## 7. Scope limits

No spike rules for any channel but SoC (a glitch inside its bound is out of scope). No dashboard intro text. The legacy payload keys are not renamed. The clean-room raw to master rebuild stays an open item. Not an article figure.

## 8. Rev 2 (Director review 2026-12-21: go-with-changes; applied, bounds table still awaiting the owner)

1. Method: the entry point must cover every raw reader of a bounded channel, not only the builder's `_series`. A script lists each reader (`recon_engine` / `fuel_recon`, `regen_v2`, the warm-up tools, `battery_temp_extremes`, `socVcmMapping`) and each is routed through the entry point or declared out of scope with a reason; a GTR or regen headline that moves goes to the Director.
2. Bound semantics are pinned: inclusive at both ends (a value equal to a bound is valid). Samples exactly on a bound, counted by script: 0 at +-500 A, 0 at 300 % load, 0 at boost -1 and 3 bar. Any bound from 216.5 % to 401.5 % classifies the engine-load samples the same way (stated, not tuned).
3. Confirm by script that no ML16 column derives from `eng_load_abs` or `soc_vcm`. A whole-drive cap is retired only where the new bound is at least as tight as the old `sane_*`; otherwise the record is listed as a table row, not retired.
4. 255 is the ceiling of a one-byte PID, not a plausible value: `soc_vcm` has 7 samples at 255 (reason `saturation_code`, the same mask as range, only the reason differs) and `map_kpa` has 1 sample at 255 (1.56 bar boost is about 255 kPa minus barometric pressure, so the maximum may be saturation). Rows that can never fire are removed from the table: the 400 kPa manifold upper bound and the 260 km/h OBD speed bound lie above 255 and above any observed value; they are replaced by Q5 below.
5. Reason codes are pre-registered per channel: `below_range`, `above_range`, `not_available_code` (intake air -100), `saturation_code` (255 on `soc_vcm`; and on `map_kpa` if Q5 is answered yes).
6. Added to section 1: the intake-air record changes too (the sidecar holds 13 drives at 107 C); acceptance gets its old and new winner and a sidecar diff limited to those drives; named columns of the `soc_vcm` drive; a falsifier that no record sits below its lower bound; a control-versus-patched deep diff of `summary_arrays.json` and `cohort_arrays.json` (any unexpected leaf falsifies); the SHA-256 of the approved bounds table in the CHANGELOG; data_health known counts (engine load 13 samples in 10 drives, `soc_vcm` 7 in 1, intake air -100 versus 107 split); a per-file event-window table (the artefacts cluster in about 6 files); the -36 C engine-coolant and oil readings counted by month with a list of consumers of the coolant and oil minimum and start values (M902 / M903 warm-up), and a minimum record won by -36 C disclosed or held.
7. Audit: blind audit required (method change, record winners move), Sonnet high; the auditor recomputes the counts and the extrema of the 10 engine-load drives and the 13 intake-air drives from raw with the approved table and checks bound semantics and byte-identity elsewhere. The builder code changes, so later refit drift is attributed separately; `regen_cache` invalidation is expected. The clean-room rebuild stays open.
8. New owner questions: Q5. `map_kpa` 255: treat the single sample at 255 as a saturation code (quarantine) or keep it as the physical maximum (no upper bound below 255). Q6. OBD vehicle speed: no bound (observed maximum 169 km/h) or a policy limit below 255, for example 200 km/h (the Records' own cap).

## 9. Rev 3 (owner answers 2026-12-21, in chat)

Owner: Q2 intake air -100 as `not_available_code`: YES. Q3 per-sample only, no co-timed rule: YES. Q4 the -36 C coolant and oil readings stay in range but are compared "with the season, ambient temperature and adjacent values from the same sensor": YES (flag-only, section 9.2). Q5 manifold 255 kPa: "I do not know ... you should decide yourself". Q6 OBD vehicle speed: maximum speed on this vehicle set to 180 km/h (official specification: 170 km/h limit for the FWD vehicle; 200 km/h "could not be reached"). No other row of the section 2 table was edited; the table is treated as approved with the Q6 edit (the owner answered every question put with it and changed no other row). Table hash recorded at implementation.

1. Q6 applies to both speed channels: `speed` (VCM, was 0..260 existing) and `speed_obd` (new) become 0..180 km/h, kind policy, owner-set. Observed maxima are 170 and 169 km/h, so no sample moves and the master is unchanged by this edit.
2. Q4 evidence (script, `audit/tmp/m939_cold.py`, driver-recorded ambient from `ambient_samples.json`, adjacent valid samples of the same sensor): in November and December the negative engine-coolant and oil readings are gradual and agree with the ambient (not flagged). 14 flagged samples in 12 spring and summer drives (`data_health.json` `sample_quarantine.implausibleContextFlags`, script-written: more than 8 C below the drive ambient and more than 20 C from an adjacent valid sample of the same sensor) lie 45 to 124 C away from the adjacent valid values of the same sensor and more than 39 C below the drive ambient: isolated single readings that the data do not support as coolant or oil temperatures. They are NOT quarantined (the owner kept them in range and a range bound cannot separate them from a cold-start reading); the implementation writes them to `data_health.json` as a flag-only list (`implausible_context`: file, channel, value, ambient, neighbour values), lists the consumers of the coolant and oil minimum and start values, and discloses any record or warm-up start value that one of them sets. A spike rule for these would be a separate analysis (out of scope here, section 7).
3. Q5 decision (main session, Director to confirm in the decision step): `map_kpa` has ONE sample at 255 (drive 2026-09-13) and the values below it form a continuous tail (242, 243, ..., 250, 252, 254, 255 over many drives), so it is not an isolated sentinel; the drive's calculated boost maximum (1.56 bar) equals 255 kPa minus about 99 kPa barometric pressure, so the two channels agree. The sample is KEPT, not quarantined. Because a one-byte reading cannot exceed 255, the table bound is 0..255 (inclusive; never fires) and the Records row carries a disclosure `atPidCeiling` (the maximum may be clipped by the PID range, so it is a lower bound of the true peak). Wording: "reached the PID ceiling", never "the peak manifold pressure was 255 kPa" without the qualifier.
