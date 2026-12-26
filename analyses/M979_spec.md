# M979 spec Rev 1: the sample quarantine reaches the arrays loader

Status: Rev 1, revised as the Director asked, before build A. Part A only. The coolant / oil excursion rule is held in `analyses/M979b_excursion_rule_held.md` (owner 2026-12-21: leave in range, flag only).

## Already seen before this spec
- A test on 27 affected drives (raw against cleaned frames). It showed direction and size, including `cycleBySpeed` zone 0-20: 56.0 to 37.4 Ah in those drives, so about 18.6 of the displayed 941.8 Ah is expected to go. No full-corpus build with the change had been run.

## Finding
`compute_summary_arrays.py` was listed as routed in M939, but only its Records text uses the table. Its frame loader applies the SoC rule only, so 1049.9 A samples enter the 1 s grids. M943 compared readers that HAVE a limit; it could not see a reader with none.

## Change
- `drive_raw_cache.make_frame_loader`: after `despike_frame`, `quarantine_frame` sets to missing every sample that `sample_bounds.quarantine_mask` rejects. The map uses raw headers, because the short name `T_coolant` means engine coolant in the arrays script and HV coolant in the builder.
- Same call in `tools/m560_window_keys.py`, `tools/engine_context_fields.py` and `tools/dissipation_events.py`.
- Result caches whose key did not reach the loader get `drive_raw_cache.quarantine_key()` (code, map and bounds table).
- Not edited: `sample_bounds.py`, `soc_spike.py`, `tools/scenario_frame.py`, every freeze-pinned file, the builder, raw files.

## Fill-order effect (stated before the build)
`_RawAccum.add` `col()` fills forward up to 15 rows BEFORE it applies its limit. Before M979 an out-of-range sample was copied into the following empty rows and the whole run was then dropped. Now the sample is missing before the fill, so the last valid value is carried over it (up to 15 rows). This adds rows; it does not only remove them. It reaches T1-T4 and pack voltage (own limits), battery intake air (-100 code, 29,034 samples in 354 drives) and soc_vcm (255 in one drive). `tools/probe_ranking.py` repeats the same order. Tested on known answers.

## Allow-list
`analyses/M979_allow_list.json` (reasons) and `analyses/M979_allow_leaves.txt.gz` (exact leaves), written BEFORE the build. Checked channels: current, pack voltage, T1-T4, cell voltage, battery intake air, soc_vcm, and `regenDisplayV2` (tools/regen_v2.py has no current limit). Blocks with their own limit on the raw sample are listed as expected zero. A changed leaf that is not listed is a STOP; the list is never appended.

## Raw readers of `compute_summary_arrays.py` that do not use the loader
Listed with the channels they read in `analyses/M979_result.json`. The other `make_frame_loader` stages are rebuilt, or labelled as carried with their former basis.

## Accept
1. Master MD5 unchanged, 878 rows, raw files and raw manifest unchanged.
2. Control build (present loader) against build A on identical inputs. The published payload is not the comparator.
3. Every differing leaf is on the allow-list.
4. Sample counts equal `data_health.json` for the columns the loader serves. Columns outside the loader (HV coolant, absolute load) are not compared.
5. Known-answer tests in `tests/synthetic/test_m979_loader_quarantine.py`: 1049.9 A in a 1 s grid, a bad sample between valid ones for T1-T4, V and T_intake -100, and a guard that no loader frame holds a rejected sample.
6. Hashes of all freeze-pinned files identical.
7. Result caches miss after the change (old and new keys recorded).
8. Blind audit and Director decision on the delta.

## Stop
A master value, canonical exclusion or pinned file would change; an unlisted leaf changes; a TOST or decision outcome flips or a figure leaves its published interval (Director first).

## Wording
"quarantined at the source as an out-of-range sample", never "corrected".

## Limits
The 27-drive test preceded this spec. Study blocks that are run once and locked are carried on their former basis. No article use without the Opus audit and the owner's sign-off.

## Outcome (2026-12-26, added after the build)
- Stops raised before the splice: unlisted leaves (times and hashes only), two regeneration step labels that flip, five leaves outside their assumed-mass range (not a confidence interval).
- Director ruling (relayed by the coordinator): GO. Unlisted leaves are a recorded deviation and the allow-list is not appended. Both flips are accepted and decimation stays as is: label sensitive to decimation phase. For the mass-range shifts the value and its range are published together.
- Why labels flip: decimation keeps every k-th native sample by index, so one missing sample shifts the rest of that drive. The native estimates are identical.
- Blind audit: cycleBySpeed, regenByZone and the number of rest windows are reproduced before and after the change (`audit/tmp/m979_blind/`, local).
- Splice: `tools/m979_splice.py`. Values, checks and the displayed changes: `analyses/M979_result.json`.
- OPEN: four values in `exposureBasis.legacy.cycleBySpeed` (not displayed) follow from `cycleBySpeed` and were missed by the allow-list. They are not spliced; the Director has to rule (`openStop` in the result file).
