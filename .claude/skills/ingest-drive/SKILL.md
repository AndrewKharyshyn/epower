---
name: ingest-drive
description: Routine ingestion of new drive CSVs into the corpus with the full validation chain. Use when new raw drive files are added to raw/.
---

Trigger (M508): this skill starts automatically when the SessionStart hook `.claude/hooks/new-drives-check.sh` (`tools/new_raw_files.py`) reports raw CSVs that are not in `raw_manifest.json`; you can also run `python tools/new_raw_files.py` yourself. The ambient temperatures of the new drives are needed before `run_ingest.py` (see the protocol below); ask Andrii for them if they are missing.

Preconditions: new CSVs are in `raw/` (do not modify existing files). Run every command with `PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw XT_INGEST_LABEL=M### XT_ALLOW_STALE_CARRY=1` (M### = next number after the CHANGELOG head). M119-v2 is recomputed on demand only, so the stale-carry waiver is standing (owner 2026-11-20): never ask about it, disclose the carry in the CHANGELOG entry and the report. The ODO Andrii gives is as of the newest drive in the batch (CLAUDE.md, ODO reading date).

1. Dispatch `data-worker`: `python tools/state.py` then `python tools/run_ingest.py --dry-run`; confirm the list of new
   files vs `raw_manifest.json` (typed roles; comparison/e4ORCE files are never canonical).
2. Dispatch `data-worker`: `python tools/run_ingest.py` (stages in `tools/ingest_stages.json`). It stops on the first
   failed gate and writes `runs/<ts>/failure.json`. Do not retry with changed parameters. Since M609 a plain rerun resumes from the stage checkpoints (`--fresh` forces a full run): fix the cause, write any Director-ruled ack file, rerun. Do not redirect output to a file inside the repo other than `*.log` / `*.out` at the root, and make every data edit (ambients, ODO) before the first run. The first stage `static_preflight` checks ambients, the ODO as-of date, the language gate on config/jsx, the ack files, the staging list of `release_check.py` (`staging_imports`, M939: a module imported by the post-step chain must be in its REQUIRED list) and the environment in seconds: fix what it reports before anything else. While a run holds `runs/.release.lock` the guard blocks EVERY write inside the repository (also `audit/tmp`): keep scratch and watcher scripts in the session scratchpad and commit code before the run. After each batch run `python tools/ingest_cost_report.py` and report the repeated share and the stop classes.
   Since M416 the run is a journaled release: a failed gate or an interrupted run rolls every file outside `raw/` back to its pre-run bytes (`runs/<ts>/journal/`);
   if a run was killed the next start is refused (exit 5) until `python tools/run_ingest.py --recover`. `--keep-on-failure` leaves the mixed state for inspection.
3. All stages are implemented (`tools/ingest_core.py` and the stages of `tools/ingest_stages.json`). A stage reporting `not_implemented` is a defect: do not
   re-implement it here; stop and report it. Typical cost: the stage list is about 143 stages; a full run at 878 drives took about 4 h to the release gate (M939, run 20261222T060209Z: 08:02 to about 11:55), of which the release gate alone is about 75 min (4,534 s, mostly `validate_jsdom.js` 3,969 s) and `regen_v2` about 6 min. A gate failure at the end rolls the tree back; the next plain run restores the passed stages from checkpoints and repeats only the failed gate. `--collect-stops` (discovery pass) never commits; when it collects acknowledgements bound to the master MD5 (GTR reading flip, urban week block), re-bind them only under a Director ruling that states the content is unchanged (M930c, M939: `tools/rebind_acks.py`, `tools/m939_rebind_acks.py`) and pass them with `XT_ACK_GTR_FLIP` / `XT_ACK_URBAN_WEEK_BLOCK`.
4. `python tools/data_health.py` and `python tools/delta_report.py` (Haiku). Read `delta_report.json`.
5. If `delta_report.json` has flags (KPI outside previous CI, effect-size or cumulative drift, changed method, new gate
   failure): dispatch `analytical-auditor` (blind) then `research-director` with the JSON briefs. Otherwise no audit.
6. `python tools/changelog_draft.py --id M### --title "..." --rationale "..."` (prepends by concatenation). Then
   `python tools/state.py`, `python release_check.py` and `python tools/ci_local.py` (release_check does not run the CI unit list; it copies only git-TRACKED files, so `git add` every new file first, or tests fail on missing modules), then commit on the milestone branch (tag only after the merge, see step 9).
7. Report to Andrii: what changed (files), gate results, flags. No number is quoted unless taken from a script output.
   FIRST LINE of the report (M396, owner request 2026-10-09): the logger PID polling cadence. Read `delta_report.json` -> `cadenceMonitor` (and `analyses/cadence_monitor.json`): state plainly whether
   fast polling is confirmed on the new drives or a `cadence_slow_while_fast_expected` FLAG was raised (first slow drive and time, how many new drives are slow, the median interval, and whether it is slower
   than the earlier slow regime). Also report any `dissipationMonitor` flags (M394) right after it. These monitors are report-only: they never stop an ingestion, so the agent must read and report them.
7b. Session ledgers (standing rule, M313): the new drives must be in "Sessions (grouped by phase)". Stage `extend_session_ledgers` adds one
   `sessionGroups` + `sessions` row per new day from the master and regenerates `sessionLedgerAudit`; `release_check.py` fails if the newest
   drive date is uncovered. Confirm the new days render in the dashboard before reporting done.
8. Dashboard: if `xtrail_dashboard.html` changed in content, follow the "Dashboard change rule" in `CLAUDE.md`: show it here
   (the session's file-display tool, `SendUserFile` with `display: "render"` where available) with a one-line list of what changed, and commit + push it to GitHub with its sources.
9. Pull request and merge (CLAUDE.md, Version control): push the milestone branch, open the PR yourself, wait for every CI check including `release-gate` to be green on the PR head, merge with a merge commit (`expectedHeadSha`), tag `M###` on the merged `main`, then `git fetch origin main && git checkout -B <branch> origin/main`. Never merge on red or pending CI.

## What changes at the first ingestion after the audit follow-up (M496-M507)
- Caches: the raw-frame cache (`raw_cache/`), `regen_cache/` and the three per-drive sidecars are keyed by the code that builds them (M498); the first run rebuilds them once (about 70 s for the frames, more for `regen_v2`); this is expected, not a failure.
- Stage `urban_contrast_balance` (M504) exits 3 when the overall verdict of the Warm-vs-Shoulder balance block changes: report it to Andrii, dispatch `research-director` with the JSON brief, and rerun with `--ack-verdict-change` only after that ruling. The same stage-level rule applies to any stage that prints ESCALATE.
- Dated snapshots (`signalResolution` M503, `vregAlignmentSensitivity` M505) and the static `fewClusterCoverage` (M507) are restamped as carried forward by `tools/restamp_ingest.py`; `semantic_gate.py` prints a WARN when the live `powerFade` slope no longer equals the M505 snapshot's A0 slope: report it, a re-run of M505 on the new corpus is a new milestone, not part of the ingestion.
- `powerFadeTemperatureSpecs` (M499) is regenerated by its stage; read its `decision.outcome` and report a change.
- New drives are recorded in `signal_representation.json` (M324); check that no new drive shows a coarse HV current grid (M503 record) and report the current and voltage grid steps of the new files.
- Report the new `fewClusterCoverage`-style low-cluster flags only if a block prints them; the per-block flags are unchanged.

## Ambient temperature protocol (standard, Andrii 2026-09-30)
Ambients come from the driver (per drive, in start-time order per day: D1, D2, ...) and are stored in
`summary_config.json -> ambientByDrive[<file>]` as a list `[start, *interim, end]`, always len >= 2:
- 1 value  -> start = end (`+10` -> `[10, 10]`)
- 2 values -> `[start, end]` (`+12->+13` -> `[12, 13]`)
- 3+ values -> `[start, interim..., end]`, chronological (`+17->+19->+17` -> `[17, 19, 17]`)
Consumers read start = `a[0]`, end = `a[-1]`, drive mean = equal-spacing trapezoidal mean for 3+ readings (`seasonal_core.ambient_derived_fields`; `[21, 24, 21]` -> 22.5, not the arithmetic 22); never `a[1]` as "end".
Before `run_ingest.py` (ingest_core has no ambient logic): write the day-keyed spec JSON
(`{"YYYY-MM-DD": ["+10", "+12->+13", ...]}`), then
`python tools/ambient_protocol.py add --spec spec.json` (dry-run; fails on drive-count mismatch per day or duplicates),
rerun with `--write`, and `python tools/ambient_protocol.py check` must exit 0 for new entries. Ambients are
driver-recorded (`vehicle_sensor`), never from the raw PID.
