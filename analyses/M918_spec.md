# M918 spec (Rev 1): audit of every `project_paths.resolve_raw` caller after the M917 finding

Status: written before any M918 result exists. Free milestone id checked on origin/main (CHANGELOG head M917, `gh pr list` latest PR 586).

## 1. Question and kind of milestone
M917 showed that `resolve_raw` returns None for 367 of the 878 master keys (compact key `YYYYMMDD_HHMMSS.csv` against on-disk `YYYY-MM-DD HH-MM-SS.csv`). This milestone is an audit of the other callers. It estimates nothing new and adds no figure: it is a defect audit with a tooling fix.

## 2. Population and callers (static inventory, then script-counted)
Population: the 878 `file` keys of `drive_master.csv` (MD5 recorded by the script). Callers found by grep over all `*.py` outside `audit/tmp` and `.claude`: `tools/fuel_states_decimation.py` (cadence), `tools/fuel_warmup_decimation.py` (cadence), `tools/interdrive_carryover_decimation.py` (`frame_vs_raw_rpm`), `tools/start_hazard_feasibility.py` (local digits fallback), `tools/m883_frame_check_all.py` (documentation only), `tools/m917_hp_tally_reconcile.py` and `analyses/M847_audit/audit_extract.py` (audit scripts), plus any further caller the script finds.

## 3. Measurements (all script-written to `analyses/M918_resolver_audit.json`)
For each caller: (a) number of the 878 keys the lookup it uses fails to resolve (`resolve_raw`, caller-local fallback where present, `resolve_raw_any`); (b) whether the failure is silent (no count written, no stop); (c) which stored result or payload block the caller feeds, by key; (d) before/after of each output the caller writes, computed on the current master with the old and the corrected lookup (old = `resolve_raw`, new = `resolve_raw_any`): sample counts, the per-stratum shares and the other numbers the tool writes; for a check, the number of drives it examined and its pass flag. Support status, verdict words and intervals of every payload block are compared only where a payload block consumes the output (script-checked by key search of the payload and the stored result files; expected: none, because the stored bracket results are produced by the thinned runs, which locate raw files by the digits index of `heatsoak_delta_decimation._raw_paths`).

## 4. Proposed fix (decision rules)
1. Every caller that loses drives switches to `resolve_raw_any`.
2. Each such caller writes `nRawUnresolved` (and the number examined) into its output and stops (`SystemExit` or assert) when it is not 0, as in M917.
3. `resolve_raw` itself stays unchanged (M917 decision; other tools rely on it). A synthetic test pins, for the 878 keys of the master, that each fixed tool's lookup resolves all of them (skipped when `raw/` is absent), plus a static test that no tool outside an allow-list calls `resolve_raw` without a count guard.
4. Stored outputs whose numbers change are refreshed by the additive-splice pattern only where a stored artefact is consumed downstream; a descriptive pre-run measurement file keeps its original basis and is re-issued under a new name or labelled, never overwritten silently. If no payload key changes, the result is a recorded "no payload drop" and `summary_arrays.json` is untouched (isolation diff empty).

## 5. Acceptance and falsification
Accept the "no payload drop" claim for a tool only if the script shows that no payload key or released bracket leaf derives from the dropped drives. Falsified for a tool if any displayed or stored leaf changes by the corrected lookup; then the block is refreshed and escalated to the Director (support status, verdict word, interval flip).
Escalation triggers: a payload key that consumes a caller output; a status or verdict flip; an interval change beyond the previous interval.

## 6. Out of scope
No new estimator, no figure, no wording change, no raw or master write, no change of `resolve_raw`, no edit of the M886/M888/M889 bracket results. Other raw-file lookups that do not use `resolve_raw` (digits-index mappings) are reported only as an inventory line with their own unresolved count if the script can compute it without running the tool.

## 6b. Rev 2 (Director review of Rev 1, verdict revise; all changes adopted, nothing computed yet)
- R1: the stored `analyses/M886_premechanism.json` and `M888_premechanism.json` stay byte-unchanged (sha256 recorded in `M918_resolver_audit.json`) and are labelled historic there, not inside the file. A corrected copy under a new name (`analyses/M918_premechanism_*_corrected.json`) is issued only if the premechanism was used in a pre-registered design choice (factor, stratum, mechanism call) AND that choice would flip under the corrected lookup on the same master; otherwise the record says "historic, choice unaffected".
- S3(d): the fuel_states cadence guard (result master MD5 == current master) is not weakened. The before/after runs on the M886-basis master (git 2ff7f4a9, MD5 ce842f32d43aa213a46a3d45bb0b0248, verified by the script) with the tool guard intact. The current-master run is reported separately, its guard bypass is stated as a deviation and exists only in the audit script.
- S4.2 widened: each fixed caller writes `nRawUnresolved`, `nAmbiguous` (more than one on-disk match), `nNonCanonical` (resolved file not a canonical raw_manifest entry), `nSkippedMissingChannel` and `nExamined`, and stops when any of the first three is non-zero; `nExamined` must equal the expected eligible n. Known-answer test pins all 878 keys and one deliberately unresolvable key (the stop fires).
- S3/S6: the unresolved count of the digits index `heatsoak_delta_decimation._raw_paths` for the 878 keys is computed (the no-drop expectation depends on it).
- S5 widened: "no payload drop" additionally needs an empty isolation diff of `summary_arrays.json` / `cohort_arrays.json`, no stage of `tools/ingest_stages.json` invoking an affected tool, and the stored M886/M888/M889 bracket files tracing to the digits index with the same `nExamined` as the master; and a check whether any decision (factor, stratum, mechanism call) changes (R1b). Any failure follows the falsification path and escalates.
- Language (R4): the old outputs are an undeclared deviation (silent drop) of the pre-registered population; wording "lookup defect, population restored", never "corrected results".

## 7. Process
Spec Rev 1 reviewed by `research-director` (scope: eligibility and decision rules only); blind audit by `analytical-auditor` on claim + master + raw path only (reproduce per-tool unresolved counts and the before/after of the cadence outputs); Director decision on results and deviations recorded in the CHANGELOG entry.
