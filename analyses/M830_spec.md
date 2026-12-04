# M830 spec addendum: refresh of the MyNISSAN cloud auxiliary results M739 and M776 on the 796-drive master (rules unchanged)

Written BEFORE the re-run. Status: refresh of two registered analyses; no estimand, eligibility, threshold, grid, seed or decision rule changes. Specs `analyses/M739_spec.md` (Rev 2.1) and `analyses/M776_spec.md` (Rev 2.1) stay in force verbatim.

## 1. What changes
- Basis: master `drive_master.csv` MD5 `ce842f32d43aa213a46a3d45bb0b0248` (796 drives, M827), cloud store `mynissan_store` with four exports (the new one: 20261201, rows 2026-11-21 to 2026-12-01).
- `tools/mynissan_unlogged.py` and `tools/cloud_monthly_coverage.py`: only the master pin constant moves from d514d600 (717) to ce842f32 (796). No other code edit.
- `tools/cloud_monthly_payload.py`: sha256 pins of the two result files and REGISTERED_MASTER move; status string and basis wording are derived from the registered result, not typed.
- The 717-basis results are replaced in place (git history keeps them); the old file hashes are recorded in the CHANGELOG entry.

## 2. Decisions to be made from the same run
- `cloudMonthlyCoverage`: refreshed (the owner asked). The monthly section then runs through December 2026 (partial month by the existing rule).
- `cloudCrossChecks` (X2 to X4 from M730/M734/M739; X1 registered M752): refreshed only if every source result it copies is available on the 796 basis. M739 is; M730/M734 tools are pinned to 717 and have no Rev 3 addendum (M746). Rule: a block copies registered results of one basis only; a mixed basis is not shown. Decision recorded in the CHANGELOG entry.
- `gradeClassShares` (M767; owner rule: refreshed when a cloud export is available): needs `tools/mynissan_grade.py` / `dem_grade_shares.py` (pinned to 717, DEM input). Decided on feasibility of the same re-pin with unchanged rules; if the chain cannot be re-run with a pin change only, it stays carried and labelled, and that is stated.
- `heatSoakGapSensitivity` stays carried (owner).

## 3. Acceptance and escalation
- Gates unchanged from M739 (R1 verdict wording) and M776 (G1 to G5). Primary results are reported as found; the R1 verdict is not tuned.
- A reading outside its 717-basis interval (M739 aggregate signed bias interval, per-stratum biases; M776 months common to both bases changing by more than the 717 definition range) goes to the Director. Months that existed on both bases are expected to be identical in OBD km (no earlier drive changed); a change in a closed month is a flag.
- Blind audit (`analytical-auditor`): reproduce per-month E1, E2, G1, G2 and the December/November rows from raw files and the cloud store only.
- Not an article figure; no new headline figure.

## 4. Clarifications recorded after the blind audit (`analyses/M830_audit.json`; written after the run, no threshold, estimand or rule changed)
The audit reproduced every claimed M776 and M739 figure (largest difference 0.1 km: the G2 total is a sum of rounded months, exact 1807.1). Its method notes are recorded as the rules the tools already apply, not as changes:
- M776 window start: the OBD window of a drive starts at the raw file-name timestamp and lasts `duration_s`; reading the master `time_start` instead moves closed months by at most 1.5 km (October E2 560.3 versus 560.5 km); Nov and Dec agree under both readings.
- M739 "strict" unit: cloud km of the unit at least 1.0 km (1059 of 1265 units). M739 windows are master drives only; M776 windows are every raw drive file (the comparison-only files included), so the two totals are not on one convention; their relative difference is reported in `crossReferenceM739`.
- M739 V1 "inside the export span" means the whole drive ends by the last odometer row (718 drives); the newest drive ends after the export and is excluded.
Closed months May to October 2026 are identical to the 717-basis result; November moves from partial to a full month, December is a new partial month (3 drives, 5.0 km). No reading left its 717-basis interval (M739 aggregate signed bias -0.0615, interval -0.1015 to -0.0295 versus -0.1041 to -0.0294; R1 verdicts unchanged: distance and duration not met). No escalation trigger: no separate Director dispatch is needed for the refresh (the registered M739/M776 Director decisions stay in force); the statement is recorded in the CHANGELOG entry.
