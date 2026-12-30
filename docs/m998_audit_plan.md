# M998 audit: implementation plan

Written 2026-12-31 (audited release M998, `23bf4d10`). Owner delegated the implementation chain on 2026-12-31 ("I am going to sleep so I delegate the implementation chain to you"). The assessment behind this plan is `audit/audit_M998_feasibility/feasibility.md` (local, not committed; item ids A1-A13 refer to it).

**After a context compaction: read this file, then `git log origin/main`, `git branch -a` and the status column below. Disk is ground truth.**

## Rules for the chain
1. A parallel session ("Hidden studies and analyses", worktree `.claude/worktrees/m997-bms-review`, branch `claude/m999-throughput-switch`) builds M999. Never touch its worktree or branch. It rewrites the payload, `compute_summary_arrays.py`, `ci.yml`, `release_check.py`, `ingest_core.py`, `ingest_stages.json` and `gtr_*` tools.
2. Nothing from this plan is merged before M999 is in `main`. Then rebase on `main`, and only then touch the payload, CHANGELOG and release identity. One payload branch at a time.
3. Milestone numbers are taken when the PR is opened (check `origin/main`, all remote branches, open PRs). Labels W1-W5 until then.
4. One PR per work package, so one CI cycle each. Fast checks locally, CI is the full gate. A failed gate: diagnose, fix, resume; no automatic full rerun.
5. No ingestion, no `run_pipeline()`, no scoring of any held-out or pre-registered test. Method changes need spec, blind audit and Director decision. An item that fails its audit is dropped from the package with the reason recorded; it does not block the others.
6. No article-bound figure without the owner.

## Owner decisions (2026-12-31)
1. Parked hours: MyNISSAN may separate gaps with unlogged movement (not every drive was logged).
2. An OBD log is always a real drive; MyNISSAN may be silent (server outage possible).
3. Leave 15 May 07:52 and 3 June 12:20 out of the generator figures.
4. Per-drive mass: the average is only a fallback while there is no cloud data; replace it when data arrive.

## W1: text, labels and ingestion guards (no computed number changes) - first PR
| Item | Content | Status |
|---|---|---|
| A1 | Hash the export ZIP inventory and the default cloud store in the run fingerprint and checkpoint identity; `cloud_refresh` no-op needs matching store digest, not only the master; test add / change / delete | source done |
| A2 | Safe trial registration (restore on any error, atomic write); acknowledgement bound to the change it approves | source done |
| mass | Decision 4: a `class-mean` mass row is replaced once the cloud store covers the drive, with the change listed; per-drive coverage warning. No row changes now (no newer export) | source done |
| A3 | Resistance row: verdict derived from the stored interval, not hard-coded "null" (wording review by Director; language-gate rule) | source done |
| A4 | Stale month/window text (`jsx` cold season and all-year lines, `allyear_payload.py`, parked label); language-gate rules | source done |
| A5 | 20 November shown as driven with no MyNISSAN rows; days outside the export span not drawn as covered (decision 2) | source done |
| A6 | Cloud total from the unrounded sum | source done |
| A7 | STATE.md check in the release gate; `docs/open_items.md` lines on hidden blocks and first-start caveat | source done |
| A11 (A12 already on screen) | Cold cohort distance share | source done |
| timers | Per-analysis timing inside `build_summary_arrays` (report only) | after rebase |

### W1 state (2026-12-31)
Sources committed on `claude/audit-w1`. Remaining, all after M999 is in main: rebase; splice the changed payload keys (`officialDisclosureCorrelation`, `allYearModel`, `cloudMonthlyCoverage`, `parkedTimeBudget`, `cohortMeta`, one `changePoints` string) with the deep-diff guard; add `drive_mass_meta.json` to the ingest_core outputs; timers; wording review by the Director; `semantic_gate.py` (11 expected fails before the splice), `test_cloud_monthly_payload`, `tools/state.py`; CHANGELOG; PR.

## W2: corrections that change numbers (one spec, one audit round, one payload build) - second PR
| Item | Content | Status |
|---|---|---|
| A8 | Fuel-support rule: generation missing, not zero, when fuel logging does not cover engine-on time (decision 3) | to do |
| A10 | All-year sensitivity: one dated population for class shares and km weights, show the cutoff, define two-year month pooling (M852 amendment) | to do |
| A9 | Parked hours split: no movement seen / movement seen / unknown; total labelled an uninterrupted-stop scenario (decision 1). No restart model | to do |
| A13 | Legacy regeneration bins: reject non-adjacent pairs | to do |

## W3: additive figures from existing data (new analyses, one PR)
Cell spread by polarity and quiet current; time-resolved temperature hours as a second row; engine-start rate requiring a supported engine-off interval; counting-methods table and "about 50 FCE per 1,000 km" (after M999); net energy offset band. Status: to do, after W2.

## W4: laptop readability (one PR)
Real-browser check at 1366x768 and 1440x900 first; then label collisions, font floor for reading text and primary axes, denominators in chart titles, support strip on the warm-up tail, count axis on Health, weekly km/days, cohort in the address. No chart removed, no intro or answer boxes. Status: to do, after W3.

## W5: new analyses (each its own spec; after W1-W4)
OBD coverage selectivity (bounds only); cadence bias table consolidating the decimation studies. Status: to do.

## Not started without the owner
- M495 held-out look: one-shot and irreversible; ask first.
- Showing any hidden block (`socControlSurface`, change points, capacity anchors).
- Record counterparts on the Records tab.

## Waits for data or dates (not in this chain)
Winter ingestion (takes precedence when files arrive); then cold-departure study, stratified cold penalty, M848, M928/M936, coolant/oil rule; 2027-02-11 descriptive look; 2027-05-11 formal look.

## Not doing
Physical state of health or fade (no instruments), parking logger, two-panel flow diagram, display of net regeneration or reverse inference, ingestion redesign (event store, per-analysis result files, selective refits).
