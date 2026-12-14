# M904 spec: DST-aware pair join for the heat-soak gap sensitivity (M751 follow-up)

Status: Rev 2 (Rev 1 written 2026-12-13 before any result exists; Director review: revise, R1-R6 applied in section 9; frozen after this revision). Author: main session (Sonnet). Report-only; no article use; no new estimand.

## 0. Why

M751 / M756 / M837 D2 join each heat-soak pair (previous drive end to next drive start, from the published pairing loop `_heat_soak_carryover`) to the M729 cloud gap table by (prev, next) and a gap tolerance of 0.01 h. The pairing loop forms gaps from tz-naive local `date + time` stamps; the M729 table forms gaps in UTC (Europe/Kyiv local stamps localised, cloud timestamps UTC). Across the 25 Oct 2026 clock change the two differ by 1 h. One of 785 pairs is affected: `2026-10-17_23-13-01.csv -> 2026-11-01_14-36-31.csv` (naive gap 351.245 h, M729 gap 352.245 h, class `driving_observed`, 505.691 km moved). It is labelled `no_cloud_row` (set X, reason `gap_mismatch`), so set C keeps it where class D would exclude it. It lies in the 24 h and longer bin (not estimable at this support). M761 assessed this and deferred the fix to a rerun. This milestone builds the fix and reruns.

## 1. Constraints

- The published pairing loop and its bins stay unchanged: `build_pairs` and `join_classes` source text is NOT edited (their source is hashed into `tools/heatsoak_delta.py` stamps and reused by the M887 bracket and `tools/pm_convention_sensitivity.py`). `gapH` (naive) stays the binning variable everywhere, so the bins equal the published `heatSoakCarryover` bins (control V0).
- Only the join test changes: `main()` of `tools/heatsoak_gap_sensitivity.py` gains `--join-gap {utc,naive}` (default `utc`), implemented by passing `join_classes` a copy of the pair table whose `gapH` is replaced by the UTC gap, then restoring the naive `gapH` on the joined table (row order of a left merge is preserved; asserted).
- UTC gap, literal: for the pair (a, b), localise `ts_full` of b and `te_full` of a (as built by `compute_summary_arrays._full_datetimes`) with `tz_localize("Europe/Kyiv", ambiguous="NaT", nonexistent="NaT")`, convert to UTC, `gap_utc_h = (ts_b_utc - te_a_utc) / 3600 s`. Join tolerance unchanged (0.01 h). Any NaT after localisation for a pair endpoint: STOP (nothing written) and report the file names; no fallback.
- Master MD5 `ce842f32d43aa213a46a3d45bb0b0248` (796 drives), gap table sha256 `b18349bc...` and seed 42 / 4000 draws unchanged. `drive_master.csv` unchanged.
- `--join-gap naive` is control V1: it must reproduce `analyses/M837_rerun/M751_heatsoak_gap_sensitivity.json` leaf for leaf (excluding `toolSha256`, `seconds`, `milestone`, `spec`) and the pair-class CSV byte for byte.

## 2. Pre-registered expectations and STOPs (fixed now)

E1. `reconciliation.gap_mismatch` 1 -> 0 and `matched` 784 -> 785; the pair becomes class `driving_observed` (set D). Any other difference in `reconciliation`: STOP and report.
E2. Every cell of every bin with gap below 24 h is leaf-identical to the M837 result (composition E1, E2 retained-fraction shifts for the three views, E4). The 24 h+ bin may change (one pair moves from set X to set D; it is excluded from sets B and C). If any cell below 24 h differs, or any `supported` flag, verdict word or overall verdict changes anywhere: STOP and escalate to the Director (report as found, do not tune).
E3. The tau fit (E3) and the decay rate k may change only if the pair enters the fit set (initial excess and residual-excess filters); if they change, the change is reported with old and new values and whether the k ratio stays inside [0.80, 1.25].
E4. The published `heatSoakCarryover` is not touched; control V0 (reproduction of the published bins and tau on this machine) must pass as before.

## 3. Outputs

- `analyses/M904_rerun/M751_heatsoak_gap_sensitivity.json` and `M751_heatsoak_pair_classes.csv` (tool output with `--join-gap utc`), `analyses/M904_control_V1.json` (the naive-mode comparison), `analyses/M904_result.json` (the diff of old and new by leaf path, counts, expectation checks E1 to E4).
- `tools/heatsoak_gap_payload.py` re-pinned to the new source (`SRC_REL`, `SRC_SHA`), splice of `/heatSoakGapSensitivity` only (deep-diff guarded, additions and in-place value changes confined to that key and its stamp), `node build_html.js`. Displayed numbers change only where the result changes (expected: the 24 h+ cells of sets B and C and the composition counts of that bin); every displayed string and verdict word stays script-written.
- Tests: `tests/synthetic/test_m904_dst_join.py` (known answer: a synthetic pair across the 25 Oct 2026 boundary, naive gap 1 h short, joins under `utc` and mismatches under `naive`; an ambiguous-hour endpoint STOPs; the tool's bins equal the naive pairing; `join_classes` / `build_pairs` source hashes equal their pre-M904 values), plus the existing heat-soak tests re-run.

## 4. Audit

Blind audit (analytical-auditor, Sonnet, Tier A): the brief holds only literal definitions (section 1 UTC gap, the join rule, the bin edges, the gap table path and sha256) and the pinned tool-derived pair table (`prev`, `next`, naive `gapH`, `tEnd`, `tStart`, ambient, arrival and departure days as built by the unchanged pairing loop). The auditor re-derives: the UTC gap of every pair, the join result counts, the set membership of the 24 h+ bin, and the old-versus-new composition of that bin. Sealed values are not given. Exact match required on counts and membership.

## 5. Language

"DST-aware join (gap compared in UTC)"; "one pair re-labelled from no cloud row to driving observed". Never "corrected", "fixed error" or "more accurate". The 24 h+ cell stays "not estimable at this support" unless the support rule changes the cell status (then reported as found). No new gate rule needed; existing heat-soak wording rules apply.

## 6. Falsification and limits

The change is falsified as harmless if E2 fails (a below-24 h cell moves). The milestone adds no estimator and no headline figure; it changes one pair label. It does not change the pairing loop, the bins or the published `heatSoakCarryover`, so the sensitivity and the carryover keep one bin variable; the M887 decimation bracket and `heatSoakDelta` remain on the naive join and are not recomputed (they are unaffected below 24 h by the same E2 argument, and are labelled with their basis in the CHANGELOG).

## 7. Order of work

1. Director review of this spec (compact JSON brief). 2. Freeze with sha256. 3. Tool flag, test, V1 control, rerun (about 12 minutes). 4. E1 to E4 check, result JSON. 5. Brief tool and blind audit. 6. Director decision. 7. Payload re-pin, splice, rebuild, render, docs, CHANGELOG, gates, PR.

## 8. Questions for the Director

Q1. Is passing the UTC-gap copy through the unchanged `join_classes` (instead of editing it) acceptable as the minimal change given the stamp dependencies? Q2. Is STOP on any ambiguous or non-existent local time the right rule, or should the ambiguous hour be resolved by a stated convention? Q3. Is it acceptable that `heatSoakDelta` and the M887 bracket stay on the naive join with a recorded note, or must they be recomputed in this milestone? Q4. Is a Sonnet blind audit sufficient for a one-pair relabelling that touches only the unsupported bin?

## 9. Rev 2: Director rulings on Rev 1 (override sections 1 to 8 where they differ)

Director verdict on Rev 1: revise. Answers: Q1 yes (UTC-gap copy through the unchanged `join_classes`, naive `gapH` restored, row order asserted; the wrapper lives in ONE shared helper used by every caller); Q2 STOP is acceptable (the tool is carried, not an ingest stage), record the count of pair endpoints in the ambiguous or non-existent hours (expected 0) and note that M729 localises with zoneinfo fold=0; Q3 NO (see R1); Q4 yes, Sonnet Tier A is sufficient.

R1. The shared helper (`join_classes_utc(pf, d, gaps)` in `tools/heatsoak_gap_sensitivity.py`, a new function; `join_classes` and `build_pairs` unchanged) is used by `heatsoak_gap_sensitivity.main()` and by `tools/heatsoak_delta.py` `build_rows()`. The `heatSoakDelta` sidecar and block are rebuilt in M904: `heatsoak_delta.py` G2 compares the C set size with `heatSoakGapSensitivity.unloggedPairCounts.D`, so the two must move together or the next ingestion STOPs (exit 2). G1 and G2 must pass after the splice. Only 24 h+ cells may change; old and new values reported. The stamp that hashes `join_classes` source is unchanged because the source is unchanged; the helper source is added to the stamp parts (script-written, expected stamp change recorded).
R2. After the splice and before the PR run `python tools/heatsoak_delta.py --check`, `python tools/heatsoak_gap_payload.py --check` and `python tools/heatsoak_gap_decimation.py` in check mode; all must pass.
R3. The M887 `decimationBracket` leaf is kept by the splice but rests on the naive join. It is NOT recomputed in M904 (separate family-7 item). It receives a script-written basis label in the payload (`basis`: naive join, M837 source sha256 `2d94286d...`, stated as describing the M837 block and not the M904 block); the display never presents it as describing the new block (it is not displayed at all).
R4. Rerun `tools/pm_convention_sensitivity.py` after the rebuild and report whether `m751Sets` still reproduces; if it falls to "not reproducible" give a stated basis note (and, if its join is the helper's concern, use the helper there too). Any change to that block is reported as found.
R5. E1 gains a per-pair table of every pair with |gap_utc - gapH| > 0.01 h, in the result JSON (expected exactly the one named pair; any other pair: STOP). The auditor re-derives it from the pinned pair table.
R6. Section 6 is amended: delete "they are unaffected below 24 h by the same E2 argument". The G2 set-size coupling (R1) is the reason both are rebuilt. Risk recorded: the 28 Mar 2027 spring-forward will add DST-crossing pairs at the next refresh; the helper handles them by the same rule (STOP only on ambiguous / non-existent endpoints).
