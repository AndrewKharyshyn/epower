# M982 spec (Rev 0): speed and upkeep (tooling)

Written before any code was changed, after a read-only survey of the tree and of `runs/`. Source: `docs/next_steps_plan.md` (stage M982), former M966.
Basis: tree at `017c54b9`, `drive_master.csv` 878 rows. No dashboard value, master column, raw file or payload leaf may change.

## 0. Survey: does each problem still exist?

| Claim | Found on 2026-12-27 |
|---|---|
| Per-drive caches missing from `EXCLUDE_TOP` | Yes: 15 git-ignored cache folders, 22,626 files, are hashed and copied by every journal snapshot, and hashed again by every checkpoint scan (one scan per stage) |
| Matching checkpoint code | `ingest_checkpoint.scan` and `ingest_preflight` read `release_journal.EXCLUDE_TOP`, so one list serves all three; no second list to edit |
| Scenario step is serial | Yes: `engine_production` about 620 s, `engine_projectrule` 58 s, `validation` about 2500 s, `sensitivity` 60 s, one after another |
| Checkpoints about 7.5 GB | No longer: `runs/.checkpoints` holds only an empty `core_sub/`. The code that lets old chains pile up is unchanged (a green run removes only its own chain) |
| Journals | 10 journals, all closed, 46 MB of `journal.json`; no file copies left |
| `ingest_core` backups | 2 of the folders still hold `backup/` and `candidate_*` (37 MB); the older ones were already emptied by hand |
| CRLF from the post step on Windows | Yes: `test_post_step_idempotent.py` fails locally. `run_ingest.py` is not affected (its stages run under `tools/eol_shim`) |

## 1. Cache exclusions

A folder is added to `EXCLUDE_TOP` only when ALL hold:
(a) git-ignored, no tracked file; (b) every entry is reused only if the sha256 of the raw input AND an automatic hash of the extractor code match (in the file name, or stored and compared on load);
(c) no ingestion stage reads its entries by any other rule. Then an entry left behind by a rolled-back run cannot be used for other inputs or other code, and a missing entry is rebuilt.

Added (12 folders, 16,894 files): `bms_regen_cache`, `cnc_cache`, `exposure_vector_cache`, `m588_cache`, `records_cache`, `reverse_tau0_cache`, `reverse_tau0_cache_obd`, `rpm_window_cache`, `scenario_cache`, `soc_events_cache`, `torque_decoder_cache`, `tp_cache`.

NOT added (3 folders, 5,732 files):
- `bms_map_cache`, `seasonal_fits_cache`: the key holds a hand-set version (`n06-r3`, `n02-r1`), not a code hash. If a failed run used a wrong extractor, only the rollback removes its entries.
- `reverse_mask_cache`: `tools/start_hazard.py` takes any entry of a drive, whatever its code tag.

Known residual, same as for the folders already excluded: most extractors write the entry in place, so a process killed during the write can leave a cut-off file that a rollback no longer removes. The next read then stops with a parse error; the remedy is to delete that file. It cannot give a wrong number silently.

## 2. Scenario refresh in parallel

After `state`, the steps `engine_production`, `engine_projectrule`, `validation` and `sensitivity` read only the frame, the odometer check and the state parameters. They do not read each other's output.
`validation` is one command that writes three separate files; it is called as three commands (`consistency,holdout` / `lodo` / `expected`) with the existing `--what` switch. The scenario tools are hash-recorded (`refresh_state.json`, `M832/freeze.json`, winter registries) and are NOT edited; only `tools/scenario_refresh.py` changes, which no record pins.

- The tasks run in a private temporary folder that holds only the four input files. Outputs are copied into `analyses/M713` only after all tasks are green. So a hidden dependence fails loudly, and a child that outlives a killed run cannot write into the tree after a rollback.
- `--workers N` (default: half the processors, at most 6); `--workers 1` keeps the former serial path.
- Threading variables are not changed (they could change the last bits).
- Any failure: nothing is published, the first failed step in the serial order is reported, exit code 1 as before. `gates`, `splice`, `check` stay serial.

Acceptance: the six files from a full parallel run on the live inputs are byte-identical to those of the serial run. No tolerance.

## 3. Pruning (`tools/prune_runs.py`)

| Kind | What can be deleted | Kept |
|---|---|---|
| Checkpoint chains | `runs/.checkpoints/<16 hex>/` | newest 2; `core_sub/` is never touched (it prunes itself) |
| Release journals | the `journal/` folder of a run whose state is `committed` or `rolled_back` | newest 5; any other or unreadable state is never touched |
| `ingest_core` items | `backup/` and `candidate_*` in `runs/ingest_core_<ts>/` | newest 2, everything younger than 24 h, and the backup named in `tools/ingest_core_report.json` |

Never deleted: a `runs/<ts>/` folder itself, `status.json`, logs, `failure.json`, `recalibration.json`, `phases.json` (stage medians, cost report and leaf guard read them), and any name that does not match the patterns.

Guards. The tool refuses to do anything when `runs/.release.lock` exists (live, or interrupted and waiting for `--recover`), when a journal is open or unreadable, or when a journal folder younger than 24 h has no `journal.json` (a snapshot is being taken; the lock is written only after it). The guard is checked again before every deletion. A path must lie inside `runs/` and must not be a link. Each folder is renamed first, so a chain is never half deleted under its own name.

Use. Dry run by default; `--apply` deletes. `run_ingest.py` lists after a full, journaled, green, non-collect run (`runs/<ts>/prune.json`) and deletes only with `--prune`: automatic deletion and the keep limits await the owner. An error in it never changes the result of the run.

## 4. LF in the post step

The writers of `patch_m284_data.py`, `refresh_seasonal_kpis.py`, `records_resistance.py`, `records_rainflow.py`, `cohort_distributions.py` and `f03_provenance_flag.py` get `newline="\n"` (and `encoding="utf-8"` where missing). On Linux and under the shim the bytes are the same as before.

## 5. Tests

`tests/synthetic/test_m982_upkeep.py` (added to `ci.yml`): exclusion list and its three exceptions; a rollback leaves cache entries alone and still restores data; parallel equals serial on toy steps, hidden dependence and failure publish nothing; pruning known answers on a temporary tree, dry run changes nothing, negative controls (lock, open journal, fresh snapshot, link, unknown names); no post-step writer without an explicit newline. `test_post_step_idempotent.py` must pass on Windows.

## 6. Results (2026-12-27, added after the work)

- Scenario: a full parallel run (6 workers, live inputs, scratch output folder) reproduced all six committed files of the last serial run byte for byte. Wall time 2390 s, with tests running at the same time;
  the same steps took 3188 s and 4481 s in the last two serial runs. The rest is one command (`lodo`), which cannot be split without editing a hash-recorded tool.
- Tree hash: 30,022 files before, 13,128 after; 26.6 s and 12.1 s with a warm disk cache.
- Pruning dry run on the real `runs/`: 5 closed journals, 23.2 MB; no chain and no backup. Nothing was deleted.
