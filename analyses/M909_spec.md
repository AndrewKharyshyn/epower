# M909 spec addendum: refresh of the carried cloud and heat-soak sections on the 878-drive master (rules unchanged)

Written BEFORE the re-runs. Status: refresh of registered results; no estimand, eligibility, threshold, grid, seed or decision rule changes. Specs `analyses/M776_spec.md` Rev 2.1, `analyses/M767_spec.md` Rev 2, `analyses/M746_spec.md` Rev 5 (grade shares retest-then-promote), `analyses/M830_spec.md` (the refresh pattern) and the heat-soak specs stay in force verbatim.

## 1. Basis
Master `drive_master.csv` MD5 `68d1189870cf86c8155ce248af29a465` (878 drives, M908). Cloud store `mynissan_store` (export ZIP imported 2026-12-14; `XT_CLOUD_STORE`). DEM folder `dem_independent` (`XT_DEM_DIR`, manifest `analyses/M762_dem_manifest.json`).

## 2. Items
1. `cloudMonthlyCoverage` (M776): only the master pin constants move (`mynissan_unlogged.py`, `cloud_monthly_coverage.py`, `cloud_monthly_payload.py`) from ce842f32 to 68d11898; the M739 and M776 results are replaced in place (old hashes recorded in the CHANGELOG). Closed months May to Oct expected identical; Nov and Dec are the months that can move.
2. `gradeClassShares` (M767): `tools/cloud_stage.py --only grade_shares` (retest on the new master), then `grade_shares_payload.py --source` (M746 Rev 5 path; control R1 and floors gate it).
3. Heat-soak: first CHECK of rendered labels versus payload, then `heatsoak_gap_sensitivity.py` and `heatsoak_delta.py --rebuild` together (M904 shared helper), then the M808 splice if `heatSoakCarryover` is rebuilt. The decimation bracket recompute (`heatsoak_carryover_decimation.py`) is a new analysis and is NOT part of this milestone unless the Director rules it in; a stale bracket keeps an explicit basis label.

## 3. Escalation
A closed month changing, a reading leaving its previous interval, or a flipped decision goes to the Director; nothing is tuned. Not an article figure.
