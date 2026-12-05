# M834 spec (Rev 0): leaf_guard carried-to-computed stamp rule, step count out of the gradeClassShares keys, whole-file CHANGELOG reads

Tooling milestone. No analysis, no new figure, no change to any displayed number. Motivation: the M830 cloud-block refresh needed a fresh Director acknowledgement for leaves that every refresh of the same block loses again.

## 1. Problem (from M830)
- P1. Refreshing a CARRIED block under its producer stage (the stamp changes from `carriedForward` to `computed`) loses the stamp carry leaves (`_artifactStamps/<k>/carriedForward`, `.../basisNDrives`). No rule covered this generally; M830 pinned them one by one in `analyses/M830_lost_leaf_ack.json` (valid for one master only).
- P2. `gradeClassShares/fabdemSensitivityStepSharePct` keys embed the step count (`primary_set_11331_steps`). Every refresh renames the keys and loses the 5-class lists.
- P3. `tools/m442_gate.py`, `tools/regen_std.py`, `tools/zero_fuel.py` test whether the frozen spec hash is in CHANGELOG.md with `read(60000/80000/150000)`; the M442/M444/M460 spec lines sit past character 1.39 M, so a clean checkout fails them silently as "spec not frozen".

## 2. Rule R1: condition `stamp_carried_to_computed` (leaf guard)
A lost leaf `_artifactStamps/<k>/<f>` is expected iff ALL hold:
1. `<f>` is one of the carry-only stamp fields named in the rule (`carriedForward`, `basisNDrives`, `carriedBlocks` is NOT included: it is a list handled elsewhere).
2. previous stamp of `<k>`: `carriedForward` is true or `computationStatus == "carriedForward"` (it WAS carried).
3. current stamp of `<k>`: `computationStatus == "computed"`, no `carriedForward` key, `corpusHash` equals the MD5 of the live `drive_master.csv` (computed on the live corpus, never typed), and `computedAt` is non-null.
4. block `<k>` is declared in `tools/stamp_dependencies.json` with a producer stage (so the move happens under a declared producer, not by hand), and the block body `<k>` exists in the current payload.
Nothing else is licensed: block-body leaves, other stamp fields and other keys stay guarded. The rule replaces per-master pinning for the stamp carry leaves only.

## 3. Rule R2: condition `key_step_count_normalised`
Applies to `gradeClassShares/fabdemSensitivityStepSharePct/{key}/{i}`. A lost leaf is expected iff `{key}` matches `^(pre_mask_set|no_glo_flag_set|primary_set)_\d+_steps$`, the current payload holds the stable key (the same name without the `_<n>_steps` suffix) and that list has the same length as the previous one. It is a pure key normalisation (values may change: it is a refreshed block). After the one-time migration the rule is inert.

## 4. Payload change (additive, backward-compatible in meaning)
- `fabdemSensitivityStepSharePct` keys become `pre_mask_set`, `no_glo_flag_set`, `primary_set` (step count stripped by `tools/grade_shares_payload.py`, which reads it from the registered result's key; never typed).
- New sibling `fabdemSensitivityStepCounts` = `{pre_mask_set: n, ...}` (integers parsed from the registered key).
- `xtrail_summary.jsx` (one line, the "other step sets" sentence) binds to the stable keys and the counts; the rendered text is unchanged (verify by rendered diff). No alias of the old keys is kept: the old keys were never a stable interface (they changed at M830) and the only consumer is that one line plus `release_check.py` (checked by grep before the edit).

## 5. CHANGELOG reads
The three `frozen_ok()` functions read the whole file (`encoding="utf-8"`). Regression test `tests/synthetic/test_changelog_whole_file.py`: (a) AST scan of `tools/*.py` for `read(<int literal>)` on a file opened from `CHANGELOG.md` (any bounded window fails); (b) behavioural: a synthetic CHANGELOG whose spec line sits past 1.5 M characters is found by each of the three `frozen_ok()` functions with the spec path patched.

## 6. Known-answer tests (tests/synthetic/test_leaf_guard_m834.py)
T1 carried block turns computed, flags lost: pass. T2 same but corpusHash != live master: fail. T3 previous stamp not carried (already computed): fail. T4 block not declared in stamp_dependencies: fail. T5 a block-body leaf lost in the same block: still fails. T6 unrelated key rename (`gradeClassShares/foo_1_steps`, or a rename under another block): fails. T7 `primary_set_11331_steps` to `primary_set` with equal list length: pass; different length: fail. T8 rule file well formed (`check_rules`).

## 7. Gates / acceptance
Blind or Director review of sections 2-3 BEFORE implementation (Director brief, `research-director`). `drive_master.csv` MD5 unchanged (ce842f32...). `python tests/synthetic/test_encoding_guard.py`, `python tools/ci_local.py`, `python release_check.py` green; PR; merge on green CI with `expectedHeadSha`; tag M834.
