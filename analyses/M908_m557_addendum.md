# M557 spec, Rev 3 addendum (M908): declarations for six payload controls

Status: declaration-only change. No estimator, payload value or figure changes. Director ruling: `analyses/M908_m557_director_ruling.json`. No blind audit (Director: a declaration closes a coverage gap and `analyses/M557_audit_result.json` is untouched).

## Why

Stage `dependency_audit` (M557, KA4 coverage) stopped the M908 ingestion: payload keys matched by the deterministic scan had no control claim. The committed `main` payload already has the gap: 13 scan hits, 7 claims, **6 uncovered** (HEAD `summary_arrays.json` sha256 `930c9f7924f0ea4b065b2fcd9c684d7473d724321aff799c08e9b6eea705094c`, graph `059190e90a217b03fd41d3b1610c2ecf2bba61fb0a49298f4a8f4c45fd9986fd`, claims `d7d4545f17c634b6c4e03f6796f99d02afc916bc07cd7ff0d561ad57f5e05c29`). The controls were added by milestones after M557; this stage only runs at ingestion. The gap is not caused by the 82 new drives.

The ingestion run itself saw 5 of the 6: `tools/cadence_regime.py` rebuilt `loggerCadence` from scratch and dropped the M867 leaf `sensitivityRefresh` (the sixth control lives inside it). That is a defect fixed in the same milestone (see below).

## Declarations added (graph 53 -> 60 nodes; claims 13 -> 19)

Parents were taken from the columns each producer reads (grep of the producers, Director condition 1). The graph has no timestamp node and the new nodes do not model sample timing.

| Claim | Payload path | Target | Validator | Expected | Computed relation |
|---|---|---|---|---|---|
| C8 | `/interDriveCarryover/firstStartCandidates/gates/d0PositiveControl` | `firststart_d0` | `firststart_d0_m890_recount` | null | coding_check_only |
| C9 | `/socBandsLinked/eventsByPosition/negativeControl` | `soc_bands_event_shift` | `soc_bands_later_event_control` | null | circular |
| C10 | `/socEpisodes/decimationBracket/strata/fast/unreachableControl` | `soc_episodes_decimation_bracket` | `soc_episodes_unreachable_control` | null | circular |
| C11 | same, `slow` | same | same | null | circular |
| C12 | `/socEpisodes/decimationBracket/gates/unreachableControl` | same | same | null | circular |
| C13 | `/loggerCadence/sensitivityRefresh/noNewDataControl` | `cadence_thinning_estimate` | `cadence_refresh_nonewdata_control` | null | coding_check_only |

All six are declared class `negative_control` (the stage's computed class for a control without problems). None is independent evidence:
- C8 is a positive control in name; in fact a coding check (two implementations of the same rule must give identical counts).
- C9 is circular by construction (a cell of the target analysis); its highway interval bound touches 0.0, so "no shift" is not established.
- C10-C12 are harness checks on the same run; C12 is redundant with C10 and C11.
- C13 is a replication/coding check. Tolerance pre-registered in `analyses/M867_spec.md` item 4: the 130 M379 drives at the current code reproduce the M379 estimates within the seed SD (recorded in the payload block as `maxAbsEstimateDiffVsM379` against `maxSeedSdM379`).

Edited files: `channel_dependency_graph.json` (sha256 `059190e9...` -> `9bdc7a65254e8a4bd31fae7c8b92c7a305e60071e53d29419c9869a91818890a`), `independence_claims.json` (`d7d4545f...` -> `378cd0c5189f8916d1bf478abe141210b97707f84de5fda8e0f9b42fdd00fbd4`). Notes in both files point here.

## Carried-leaf fix (regression, not a method change)

`tools/cadence_regime.py` gains `carry_leaves(old_block, blk)` and `CARRIED_LEAVES = ("sensitivityRefresh",)`: a leaf of the previous `loggerCadence` block that the builder does not write is carried unchanged (deep copy, never overwrites a builder value, never recomputed). Whole-block comparison against HEAD (Director condition 1): the only key of HEAD's block the builder does not produce is `sensitivityRefresh`; the carried leaf is identical to HEAD (0 diffs). The leaf keeps its own M867 basis (357 fast drives, M867 master); it is a stale carry, not a current-corpus value. Regression test: `tests/synthetic/test_cadence_regime.py`. Recomputing the M867 refresh on the current corpus is a new run on request, not part of this ingestion.

## Checks

- Before the run: KA4 on HEAD payload: 6 gaps (above). After the declarations: scan hits 13 of 13 claimed on the HEAD payload; `validate_graph` empty; `control_problems` empty for C8-C13.
- After the run (to be recorded in the CHANGELOG entry): the stage reports no `control_requirements_failed` and no "moved against expectedOutcome"; any trigger returns to the Director.
- `tests/synthetic/test_dependency_audit_r2b.py` expectations extended to C8-C13.
