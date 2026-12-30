---
name: ingest-drive
description: Routine ingestion of new drive CSVs into the corpus with the full validation chain, and the standing rules for ingestions (session ledgers, ODO reading date, seasonal and recompute flags, MyNISSAN cloud and grade shares, CI and release gate). Use when new raw drive files are added to raw/, when running or checking tools/run_ingest.py, or when asked about ledgers, ODO or the release gate.
---

Trigger (M508): this skill starts automatically when the SessionStart hook `.claude/hooks/new-drives-check.sh` (`tools/new_raw_files.py`) reports raw CSVs that are not in `raw_manifest.json`; you can also run `python tools/new_raw_files.py` yourself. The ambient temperatures of the new drives are needed before `run_ingest.py` (see the protocol below); ask Andrii for them if they are missing.

Preconditions: new CSVs are in `raw/` (do not modify existing files). Run every command with `PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw XT_INGEST_LABEL=M### XT_ALLOW_STALE_CARRY=1` (M### = next number after the CHANGELOG head). M119-v2 is recomputed on demand only, so the stale-carry waiver is standing (owner 2026-11-20): never ask about it, disclose the carry in the CHANGELOG entry and the report. The ODO Andrii gives is as of the newest drive in the batch (section "ODO reading date" below).

1. Dispatch `data-worker`: `python tools/state.py` then `python tools/run_ingest.py --dry-run`; confirm the list of new
   files vs `raw_manifest.json` (typed roles; comparison/e4ORCE files are never canonical).
2. Dispatch `data-worker`. First pass of every ingestion (M952a): `python tools/run_ingest.py --collect-stops --continue-on-gate-failure`, which records all decision stops and gate failures in one pass and always rolls back (exit 6, or 7 with failures; a full run's duration, and the cached `ingest_core` build is reused). Rule on all of them, then run `python tools/run_ingest.py` (stages in `tools/ingest_stages.json`). It stops on the first
   failed gate and writes `runs/<ts>/failure.json`. Do not retry with changed parameters. Since M609 a plain rerun resumes from the stage checkpoints (`--fresh` forces a full run): fix the cause, write any Director-ruled ack file, rerun. Do not redirect output to a file inside the repo other than `*.log` / `*.out` at the root, and make every data edit (ambients, ODO) before the first run. The first stage `static_preflight` checks ambients, the ODO as-of date, the language gate on config/jsx, the ack files, the staging list of `release_check.py` (`staging_imports`, M939: a module imported by the post-step chain must be in its REQUIRED list) and the environment in seconds: fix what it reports before anything else. While a run holds `runs/.release.lock` the guard blocks EVERY write inside the repository (also `audit/tmp`): keep scratch and watcher scripts in the session scratchpad and commit code before the run. After each batch run `python tools/ingest_cost_report.py` and report the repeated share and the stop classes.
   Since M416 the run is a journaled release: a failed gate or an interrupted run rolls every file outside `raw/` back to its pre-run bytes (`runs/<ts>/journal/`);
   if a run was killed the next start is refused (exit 5) until `python tools/run_ingest.py --recover`. `--keep-on-failure` leaves the mixed state for inspection.
3. All stages are implemented (`tools/ingest_core.py` and the stages of `tools/ingest_stages.json`). A stage reporting `not_implemented` is a defect: do not
   re-implement it here; stop and report it. Typical cost: the stage list is about 145 stages; a full run at 878 drives took about 4 h to the release gate (M939, run 20261222T060209Z: 08:02 to about 11:55), of which the release gate alone is about 75 min (4,534 s, mostly `validate_jsdom.js` 3,969 s) and `regen_v2` about 6 min. A gate failure at the end rolls the tree back; the next plain run restores the passed stages from checkpoints and repeats only the failed gate. `--collect-stops` (discovery pass) never commits; when it collects acknowledgements bound to the master MD5 (GTR reading flip, urban week block), re-bind them only under a Director ruling that states the content is unchanged (M930c, M939: `tools/rebind_acks.py`, `tools/m939_rebind_acks.py`) and pass them with `XT_ACK_GTR_FLIP` / `XT_ACK_URBAN_WEEK_BLOCK`.
4. `data_health.json` is written by the `data_health` stage of `run_ingest.py` (M952); then `python tools/delta_report.py` (Haiku). Read `delta_report.json`. A `DriveReadError` from the arrays build lists drives a reader could not read: fix the cause, never suppress it. A run that warns `ALARM stage ...` may be stalled.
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
8. Dashboard: if `xtrail_dashboard.html` changed in content, follow the Dashboard change rule in the `dashboard-change` skill: show it here
   (the session's file-display tool, `SendUserFile` with `display: "render"` where available) with a one-line list of what changed, and commit + push it to GitHub with its sources.
9. Pull request and merge (CLAUDE.md, Version control): push the milestone branch, open the PR yourself, wait for every CI check including `release-gate` to be green on the PR head, merge with a merge commit (`expectedHeadSha`), tag `M###` on the merged `main`, then `git fetch origin main && git checkout -B <branch> origin/main`. Never merge on red or pending CI.

## A failed value or gate: resume from the failure point (standing, owner 2026-12-29, M983)

1. Diagnose the reason from the stage log, fix it, and trace what references the value or file.
2. Before restarting, check where the checkpoint chain would resume (`tools/ingest_checkpoint.py`: each stage key chains the previous one). Prefer a fix in a stage at or after the failure.
3. If the chain would fall back further than the fix really affects, prove it: recompute the keys with the previous file content, which must reproduce every stored key; show the edited content cannot change those stages' outputs; then write the new keys, keep a copy of the old `entry.json` files outside the repository, and record the re-key in the CHANGELOG. Gates from the failure point on always run.
4. A full rerun only when an earlier stage's output really changes; say so, with the reason, before starting it.
Known trap: any edit of `analyses/leaf_guard_rules.json` changes the `ingest_core` key. Edits under `_artifactStamps` cannot change its output (`carry_lost_leaves` skips that section).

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

## Cloud-derived blocks: refresh rule (owner 2026-11-24 for the grade shares, extended 2026-12-22, M946)

`gradeClassShares`, `heatSoakDelta` and `heatSoakGapSensitivity` are refreshed at an ingestion where a MyNISSAN cloud export is available; otherwise they stay carried and are labelled with their corpus basis (the CHANGELOG entry says so). The refresh is a new analysis (spec, blind audit, Director) following the M909 recipe: rebuild the pair table `heatsoak_pair_delta.csv` (`tools/heatsoak_delta.py --rebuild`), then `heatsoak_gap_payload` and `heatsoak_delta_payload`; the grade-shares retest goes through `tools/cloud_stage.py` and its promotion. Days without cloud rows are standstill days, never reporting gaps.

## Standing rules moved from CLAUDE.md

Moved verbatim from `CLAUDE.md` (M945, 2026-12-22; the complete previous file is `docs/rules/CLAUDE_md_before_M945.md`).

- `recompute_m119v2=False` by default (~11 min); `recompute_energy_mc=True` every ingestion.

- Seasonal data (`compute_seasonal.py`, `cohort_arrays.py`, `refresh_seasonal_kpis.py`, `speed_split.py`,
  `battery_temp_extremes.py`, `refresh_gtr_headline.py`) is recomputed on every ingestion.

### Session ledgers (standing, owner decision 2026-09-30)
On EVERY ingestion the new drives must appear in the dashboard section "Sessions (grouped by phase)": `summary_config.json`
`sessionGroups` (that section) and `sessions` (the detailed per-day panel) get one row per new calendar day. They are hand-curated
ledgers that nothing else extends, so this is enforced: stage `extend_session_ledgers` (`tools/extend_session_ledgers.py`, numbers
computed from the master, never typed) runs in `tools/ingest_stages.json`, and `release_check.py` fails if the newest drive date is
not covered or a ledger row disagrees with the master (`sessionLedgerAudit`). An ingestion is not complete until the new days show in
that section (verify in the rebuilt dashboard). The historical Sep 04-11 gap was backfilled in M313 (`--from-date` backfills any uncovered window).

### ODO reading date (standing, owner decision 2026-11-03)
The dash ODO that Andrii gives with an ingestion ("ODO: <km>") is always as of the END of the last ingested drive, i.e. the date of the newest
drive in the batch. Set `summary_config.json` `vehicle.odometerKm` to the value and `vehicle.odometerAsOf` to that newest drive date; do not
infer the date from a parenthetical such as an unlogged-driving window, and do not ask.

### Workflow entry points
- Ingestion standing facts: run with `PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw XT_INGEST_LABEL=M### XT_ALLOW_STALE_CARRY=1` (M119-v2 is recomputed on demand only, so its carried block lags the corpus at every ingestion: never ask about the waiver, disclose the carry in the CHANGELOG/report, recompute only when Andrii asks; owner 2026-11-20). MyNISSAN cloud data are auxiliary and complementary: days without cloud rows are standstill days, never "reporting gaps" (owner 2026-11-25); the M767 grade-class shares are refreshed when a cloud export is available at the ingestion, otherwise they stay carried and labelled with their corpus basis (owner 2026-11-24).
- Routine ingestion: skill `ingest-drive` (runs `python tools/run_ingest.py`; stops on any failed gate). Automatic trigger (M508, owner 2026-10-25): the SessionStart hook `.claude/hooks/new-drives-check.sh` (`tools/new_raw_files.py`) reports raw CSVs in `raw/` that are not in `raw_manifest.json`; when it does, start the `ingest-drive` skill before any other work (it needs the driver-recorded ambients first; ask Andrii if they are missing). The hook is silent when nothing is new and never blocks a session.
- New analysis / method change: skill `new-analysis` (pre-registered spec, blind audit, Director decision).
- Article claims: no register (retired M301). A figure entering the article needs an Opus audit and Andrii's explicit sign-off, recorded in the CHANGELOG entry.
- Release gate (authoritative, clean environment): `python release_check.py`.
- CI (M368, Actions-minutes budget): `.github/workflows/ci.yml` runs on `pull_request` and manual `workflow_dispatch` only, as parallel jobs `python-tests` (a 3-shard matrix over the python test list, round-robin by line: add a new python test as one line in the list, M563), `js-tests` and `release-check` plus the aggregator `release-gate` (needs all three; M562, owner 2026-11-02: repository public, minutes no longer critical), cancelled per ref when a newer push arrives. There is no push trigger: a branch without a PR is not checked by CI, so run `python tools/ci_local.py` (local mirror of the CI list; runs in a temporary copy so tests cannot clobber tracked files, M628) and `python release_check.py` (which does not run the unit list) locally before pushing. A PR run took about 25 minutes serial with the M562 split a median of 18 minutes (range 14 to 20, last 30 green first-attempt PR runs, 2026-12-24; re-measure from `gh run list`). The merge condition below applies to the PR run's checks; `release-gate` is green only if all three jobs are.
- jsdom validation needs `node_modules` (`npm ci`); wait a full 300 ms per tab before targeting content.

- Ingesting new drives (new phone exports) is allowed under: sha256/normHash of each new file recorded at ingestion and an
  off-chat backup kept; 0/16 ML diffs and 0 pre-existing-row diffs gates; arrays step attributed via a no-new-drive control build
  (or splice) so provenance drift is not mixed into new-data changes; post-ingest arrays labelled "not M299-reproducible".

- Do not modify raw files or `raw_manifest.json` records; `tools/verify_import.py` (full mode) keeps reporting the mismatch.

### Open items (verify against CHANGELOG/disk before acting; history in `docs/owner_decisions.md`)
- Backlog follow-ups and the next-ingestion checklist (owner decision 2026-11-16: the remaining items continue with the next ingestion): `docs/open_items.md`; read it when starting an ingestion or when asked what is still open. Start from its section 0, the hand-over index of ALL pending items (M905, owner request 2026-12-14; each line tagged OPEN / WAITS / CLOSED / CHECK); re-verify a line against the CHANGELOG head before acting and update the section when an item closes.
- Clean-room raw->master rebuild is an OPEN item (published master differs from a fresh rebuild in ML columns).
- F03 is resolved at the raw-file level (M366). Four of the five GTR blocks left carried are re-run at every ingestion (`gtrClosure`, `sensitivity`, `simultaneity`, `speedSplit`); only `crossval` stays a labelled carried block (`generatorTractionRecon.staleBlocks`: pre-M366 basis, 82 drives, not recomputable, not a validation of the current headline). Remaining: a new cross-validation (new analysis: spec, blind audit, Director) and the clean-room rebuild. F02: the originals of the 333 re-exported files exist outside `raw/`; the 156 hash-passing files already match. Audit v3 follow-up plan: `analyses/audit_v3_triage/HANDOFF.md` (milestone numbers there are proposals).
- `recon_engine.py` battery-current sign convention: confirm resolution in CHANGELOG (M258+); GTR headline must
  match `fuel_recon_master.csv` regenerated by `fuel_recon.py --all`.
- Regeneration programme (M439-M451): stage ME is DONE (M446-M451, merged as PR 140): the dashboard binds to `regenDisplayV2` (see Owner decisions 2026-10-19); every ingestion refreshes it through the `regen_v2` stage (about 320-350 s (runs/20261110T232013Z: 316 s; runs/20261105T173024Z: 353 s); the decimated variants d2p0 d2p1 d3p0 d3p1 d3p2 are extended for new drives). Open: stage MF (BMS charge-limit channel, corroboration only); the displayed rows change with new drives, so check `analyses/regen_std_state.json` flags and escalate to the Director if a displayed cell changes support status, if S* changes in a displayed view or if a point leaves its previous day interval (M446 Rev 1.1 O7). PCL-1 (`analyses/PCL1_spec.md`, `tools/pcl_*.py`) is NOT RUN: Andrii delegated the decision (chat, 2026-10-15) and the agent decided not to start it (`analyses/PCL1_sizing.json`: resolves about +-2.6 pp at 100 paired days against a cadence effect of about 1 pp; G2 pass probability 0; about five months of switching the logger polling setting); Andrii can start it by choosing a START DATE (spec hashes in the CHANGELOG before the first trip).
- Parked on purpose (2026-10-19, Andrii in chat): (1) the road-load (Path A) versus fuel (Path B) cross-validation, spec `analyses/M456_spec.md`: Andrii has NO vehicle road-load data (CoC / WLTP F0 F1 F2, Cd x A, mass in running order) and cannot provide it; the carried `generatorTractionRecon.crossval` block stays labelled historic; resume only if such data appear. (2) stage MF (BMS possible input power), spec `analyses/M457_spec.md` Rev 1.1: shelved, not frozen, not built. (3) the M119 refit waits for the next ingestions; the clean-room raw -> master rebuild follows it.
- Article: three-way EFC disambiguation; the stationary-vs-high-speed start ratio is the SoC-standardised, day-clustered M497 estimate (`socHysteresis.startRatioClustered`: counts, days, intervals and wording ladder are script-written there; the former "7 events" referred to one SoC-60 cell and is stale). No article figure from it without the Opus audit and Andrii's sign-off.
