# Ingestion and recovery: state after M1010 (audit 2026-12-31)

## Target design (from the external audit, adopted as direction, not as a rewrite now)

Preflight with content hashes; normalise each drive once into typed event partitions with observation age; one time ledger joining OBD and cloud; per-drive features cached; global fits invalidated by consumed columns and population identity; results assembled by analysis ID; staged publish with an atomic release pointer.

## Acceptance tests of section 6

| Acceptance | State | Where |
|---|---|---|
| No-change run rebuilds nothing numeric | covered (opt-in skip) | `test_run_fingerprint.py` |
| Label change does not reread raw | not met: needs the per-drive partitions of the target design | |
| Cloud-only addition refreshes only coverage-dependent blocks | covered for the cloud refresh stage | `test_m994_auto_refresh.py`, `test_m998_cloud_guards.py` |
| Editing one old drive rebuilds its neighbours and dependent fits | partly: per-drive caches recompute the edited drive; neighbour invalidation needs the target design | `test_drive_cache.py` |
| Kill between staging and publishing leaves the last release intact | covered by the run journal | `test_release_journal.py` |
| Cold, warm, one-trip, 70-drive, cloud-only and resume timings | recorded at the next ingestions (below) | |

## Timing record (M998-18)

`runs/<ts>/status.json` holds the seconds of every stage; `run_ingest.py` now sets `XT_TIMINGS=1`, so the arrays step writes the wall time of each analysis into its stage log. Record here after each run.

| Run | Kind (cold / warm / one-trip / 70-drive / cloud-only / resume) | Total | Arrays step | Note |
|---|---|---|---|---|

## Waiting for the first ingestion after M1010

- Declare `reads`/`writes` for the stages in `tools/stage_declarations_baseline.json` from an `XT_IO_TRACE=keys` run (E5; the ratchet `test_stage_declarations.py` stops new undeclared stages).
- Opt 6: read the per-analysis profile, then decide which independent analyses run in a process pool.
- Opt 7: checkpoints keyed on declared inputs (needs the declarations above).
- Opt 8: hash only declared outputs (needs the declarations above); CI sparse checkout without `raw/` for shards that do not read it.
