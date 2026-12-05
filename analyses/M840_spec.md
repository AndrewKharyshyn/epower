# M840 spec: refresh of the `cloudCrossChecks` notes X4 (M730) and X2 (M739) on the 796-drive master; X1 (M766) redesign; X3 (M734) stays carried

Rev 1, written and committed BEFORE any M840 result is computed. Status: refresh of registered analyses; no estimand, eligibility, grid, seed or decision rule changes. Specs `analyses/M730_spec.md` (Rev 1) and `analyses/M739_spec.md` (Rev 2.1, refreshed by M830) stay in force verbatim. Context: `analyses/M837_spec.md` section D3, M839.

## 1. Basis
Master `drive_master.csv` MD5 `ce842f32d43aa213a46a3d45bb0b0248` (796 drives), cloud store `mynissan_store` (four exports, latest 20261201). Registered 717-drive results stay on disk as `*_717.*` copies for provenance; their sha256 are recorded in the CHANGELOG entry.

## 2. X4 (M730), this Rev
- `tools/mynissan_clock_offset.py` runs unchanged in estimand and rules. Only addition: the output records `masterMd5` and `masterRows` (provenance; no number changes).
- Output `analyses/M730_clock_offset.json` and `_drives.csv` are replaced; the registered 717 versions are kept as `M730_clock_offset_717.json` / `M730_clock_offset_drives_717.csv`.
- Expectations declared before the run (from the uncommitted scratch run, not a result): about 573 eligible drives on about 148 days, pooled best offset 16 s, `adopt_global_offset` false, closed months May to Oct identical to the registered result. Any deviation from the 717 closed-month medians, any change of `adopt_global_offset`, or a pooled offset outside the 717 day-bootstrap interval goes to the Director.
- Acceptance: held-out rule and month rule are evaluated as found, never tuned. Blind audit (`analytical-auditor`, claim plus data path only) reproduces n drives, n days, pooled offset, per-drive median and its day interval.

## 3. X2 (M739), this Rev
- The block switches from the frozen `M739_unlogged_exposure_717.json` to `M739_unlogged_exposure.json` (796 basis, M830 result, master ce842f32). No tool re-run; the pinned sha256 of the 796 file is recorded in `tools/cloud_payload.py`. Reading outside the 717 intervals (strict units, days, U2 directions, V1 time share) is reported with the 717 values and goes to the Director.

## 4. Mixed basis and labels
X1 and X3 stay on the registered 717 basis until their own parts land. While the block is mixed, every note carries `basisLabel` (n drives, master md5 prefix, status carried or refreshed), the block `basis` states the mixture, and `release_check` and tests are updated to require per-note labels. X3 stays carried: its stop rule E1 fires (0.49 h below 0 C) and a re-run needs a winter re-spec; not in scope.

## 5. X1 (M766) is specified separately (M766 Rev 3), after X4 and X2.
