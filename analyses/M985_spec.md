# M985: refresh of the carried cloud and heat-soak sections on the 948-drive master (rules unchanged)

Written BEFORE the re-runs. Owner instruction (Andrii, chat 2026-12-29): "Import the Dec 28 cloud export and refresh the cloud blocks, this chart included". Refresh of registered results by the M909 recipe: no estimand, eligibility, threshold, grid, seed or decision rule changes. Specs `M776_spec.md` Rev 2.1, `M739_spec.md`, `M767_spec.md` Rev 2, `M746_spec.md` Rev 5, `M830_spec.md` and the heat-soak specs stay in force.

## 1. Basis
Master MD5 `9d43013775f03224b12ac0d00da2d116` (948 drives, M983). Cloud store `mynissan_store` (holds the export of 2026-12-28, sha256 `27eb6723cdd30b7bf73162971139e059bb4aa84ad9686de871b52b31c439eca9`, imported during M983; rows end 2026-12-27). DEM folder as in M909.

## 2. Items
1. `cloudMonthlyCoverage` (M776): only the master pin constants move (`mynissan_unlogged.py`, `cloud_monthly_coverage.py`, `cloud_monthly_payload.py`); M739 and M776 results are replaced in place (old sha256 recorded in the CHANGELOG). Closed months May to Oct are expected identical; Nov and Dec may move.
2. `gradeClassShares` (M767): `tools/cloud_stage.py --only grade_shares`, then `grade_shares_payload.py --source` (M746 Rev 5 path; control R1 and floors gate it).
3. `heatSoakDelta`, `heatSoakGapSensitivity`: `heatsoak_delta.py --rebuild` and `heatsoak_gap_sensitivity.py`, then their payload splices. The decimation bracket recompute is not part of this milestone; a stale bracket keeps an explicit basis label.
4. `cloudCrossChecks`, `cloudSignalLookup`: refreshed only if their registered tool re-runs under unchanged rules; otherwise carried with their basis and listed in the report.

## 3. Escalation
A closed month changing, a reading leaving its previous interval, or a flipped decision goes to the Director; nothing is tuned. Blind audit of the refreshed headline counts before merge. Not article figures.
