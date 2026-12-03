# M828 spec (Rev 1): ingestion tooling, phase 0 of the process-improvement roadmap

Status: implemented on branch `claude/m827-next` in the same pull request as M827 (the next M827 run must use it; owner instruction 2026-12-03: "I do not want the run to fail and restart again").
Type: tooling milestone. No analysis, no payload change, no article figure, no gate threshold, rule or accepted pattern edited.
Source of the plan: the Opus roadmap of 2026-12-03 (scratch `ingest_roadmap/ROADMAP.md`, R1-R10); this spec implements its Phase 0 and records what was left out.

## 1. Evidence
- M827 needed about 16 runs: 1819.7 min executed, 232.4 min unique, 1587.4 min repeated (cost report); 8 of 15 reruns restored 0 stages.
- The first stage `static_preflight` writes nothing but its key was link 1 of the chain and its closure had 247 files, so any code, rule or document fix restarted the whole chain (3.5-4.5 h).
- A fix of a shared module still restarts at the first stage whose closure contains it (e.g. `tools/stamp_common.py`: stage 14).

## 2. Scope (implemented)
| Id | Change | Files |
|---|---|---|
| R1a | Gate stages (`"gate": true`: static_preflight, preflight, semantic_gate, jsdom, release_check) contribute a constant to the chain key; their own code hash is stored in the entry (`gateCode`). A changed gate re-runs at its own position: the restore stops before it (a gate that always re-runs on resume, `static_preflight`, needs no check; the earlier in-place re-execution of other pre-data gates was removed: it decided on the post-restore tree). A gate stage that writes any file ends the chain (fail closed). | `tools/ingest_checkpoint.py`, `tools/run_ingest.py`, `tools/ingest_stages.json` |
| R1b | (revised after the blind review) Code hashes stay byte-exact: a stage may write its own source text or docstring into the payload (`powerfade_covariates`, `dep_hash` sidecars), so comment-insensitive hashing could restore stale bytes. `CLAUDE.md` is no part of any code hash. | `tools/ingest_checkpoint.py` |
| R1c | The closure walk is memoised per file (a pure speed-up: 240 s -> 21 s for the 122 stage hashes; same closure). | `tools/ingest_checkpoint.py` |
| R3b | Declared stage inputs (`STAGE_INPUTS`): `analyses/M713/accepted_failure_pattern.json` (read by `scenario_refresh` through a path built at run time, so the closure walk missed it) and the leaf-guard rules (`leaf_guard_early`) are hashed raw into that stage's code term; a test requires every `ack_inputs.json` file to be covered by some stage. | `tools/ingest_checkpoint.py` |
| R3a | Explicit list of human decision files (`tools/ack_inputs.json`): they are outside the data state, a rollback does not delete one written after the snapshot; the stage that reads one tracks it through its code hash. Adds `analyses/M713/accepted_failure_pattern.json`. | `tools/release_journal.py`, `tools/ack_inputs.json` |
| R1d | Two pre-existing gaps found by the review: `.jsx` files are followed by the closure walk (`build_html`, `dump_tabs`, `jsdom` read `xtrail_summary.jsx`; a dashboard fix could be restored over by a stale `xtrail_dashboard.html`), and `dump_tabs` re-runs on every resume (its `tabtext/` output is outside the data state). | `tools/ingest_checkpoint.py`, `tools/ingest_stages.json` |
| R4 | Cross-gate contract test: carried blocks must satisfy `stamp_basis.check` and the M513 `verify_declared` at the same time (they contradicted each other until `tools/stamp_common.py` was fixed in 07b68f72). | `tests/synthetic/test_stamp_dependencies.py` |
| R6 | A discovery pass (`--collect-stops`) keeps the checkpoints of its clean prefix (stages before its first recorded stop or collected failure). | `tools/run_ingest.py` |
| R7 | The PreToolUse hook blocks Edit/Write on repository files while `runs/.release.lock` belongs to a living process (ack inputs and files outside the repository stay editable). | `tools/guard_paths.py` |
| R10 | `tools/run_tail.py`: re-run the gate stages (semantic_gate, jsdom, release_check) on the current tree outside a release run; refuses while a run is live; reports exit 4 if a gate changed the data state. | `tools/run_tail.py` |

## 3. Out of scope / open
- R2 raw pre-flight scan, R4 hoisted stages, R5 weak-point register and dry tail, R3 part 2 (propose-then-ack, `--finalize`), R8 sub-checkpoint of `ingest_core`, R9 checkpoint keys on declared reads: later milestones (owner approved the tooling milestone and asked that discovery cover every historical failure class).
- `leaf_guard` stays a hard gate in a discovery pass: `analyses/M610_gate_table.json` records it "hard gate by design (M608 Director ruling)"; the roadmap proposal to collect it needs a Director ruling.
- The Bash-command matcher of R7 (git checkout/stash/commit and a second `run_ingest.py` during a live run) needs a `.claude/settings` change and is not done here.
- Latent, no real gate does it today: a gate stage that writes into an excluded directory (runs/, tabtext/, caches) is not seen by the fail-closed check, and the live-run lock is written after the journal snapshot (edits during the snapshot are not blocked). `tools/run_tail.py` and the check use the same data-state scan.
- Residual coupling: a fix of a shared module still restarts at the first stage whose import closure contains it (`tools/stamp_common.py`: stage 14; `tools/leaf_guard.py`: stage 3). Only R9 removes that.

## 4. Invariants
Raw files read-only; `drive_master.csv` MD5 anchor unchanged by the tooling; ML16 0/16 diffs unaffected (`ingest_core` untouched); no gate weakened (the late gates still run on every real run and a restored gate is re-decided when its own code changed); a restored state is byte-identical to the executed state (the existing `post` hash check).

## 5. Acceptance tests (each with a negative control), `tests/synthetic/test_ingest_tooling_m828.py`
0. Blind review (analytical-auditor, Opus, 2026-12-03): 6 claims attacked, 4 FAIL, all four fixed above (R1b revised, R3b, R1d, removal of the in-place gate rerun, guard path forms), re-tested in `part_audit_regressions`; the other findings are listed under out of scope.
1. A gate edit restores the data prefix before it and re-runs the gate and what follows; a data-stage edit restores through the gate; an edit of an earlier data stage still re-runs everything after it (control).
2. A comment-only edit re-runs the stage (byte-exact hash); a code change of a shared module re-runs its dependants only.
3. A gate that always re-runs on resume keeps the whole restored prefix; a pattern or rule edit changes the code term of its reading stage only; every ack-input file is covered by a stage; `.jsx` and `dump_tabs` as above.
4. A gate that writes a file ends the chain (control).
5. A discovery pass keeps the clean prefix; nothing at or after its first failure is restored.
6. `is_ack_input` accepts the listed decision files and rejects other files (control); the lock guard blocks with a living pid, not with a dead pid or none, not for ack inputs or outside the repository.
7. `run_tail.py`: green, a failing gate, a gate changing the data state, a non-gate stage and a live lock give exit 0, 1, 4, 2 and 5.
8. Existing chain tests updated: their "code edit" was a comment (now ignored by design), it is a statement.

## 6. Measurement
After the next ingestion run `tools/ingest_cost_report.py`: success is repeatedMin / uniqueMin below 1.0 (M827: 6.83) and no rerun that restores 0 stages for a reason other than a data or raw change.

## 7. Review
Blind analytical-auditor review of the chain-key change (risk: a data-writing stage treated as a gate). Mitigation in the code: a flagged gate that writes ends the chain and `run_tail.py` reports a changed data state. The owner is informed in the CHANGELOG entry.
