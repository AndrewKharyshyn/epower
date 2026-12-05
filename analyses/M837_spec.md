# M837 spec: refresh of the three carried analysis blocks to the 796-drive master (Group D)

Status: Rev 1 (frozen before any result, committed before the D1 run). Author: main session (Sonnet). Parts: D1 `batteryVsAmbientPeakConvention` (this section), D2 `heatSoakGapSensitivity`, D3 `cloudCrossChecks` (their sections are added as Rev 2 and Rev 3 of this file, each before the part is run). Report only; no article use; no redefinition of any convention.

## D1. M817 Rev 3 addendum: re-register the master and re-run the peak-convention sensitivity

Basis of the carried block: master MD5 `d514d6009d6d9a0a168ad4fb09b9bb98`, 717 drives (M817 Rev 2). Current master: `ce842f32d43aa213a46a3d45bb0b0248`, 796 drives (M827). `drive_master.csv` is not modified.

What is re-run (nothing else): `tools/battery_ambient_peak_sensitivity.py`, unchanged in method (two runs of `compute_summary_arrays._battery_vs_ambient`: registered trajectories; trajectories with only `pm_peak` replaced by the all-four-sensor-seconds value of `tools/pm_peakmin_diagnostic.py` variant A), on the 796-drive master. Rev 3 changes only the pin and the controls:
1. Registered master becomes `ce842f32...` (the script stops on any other MD5). The previous basis (717, `d514d600...`) is recorded inside the block as `basis.previousBasis`.
2. V0 is unchanged: the registered run equals the published `batteryVsAmbient` list leaf for leaf (it now has the 796-drive rows).
3. V1 (counts equal the M815 record) cannot hold on 796 drives because `analyses/M815_pm_peakmin_diagnostic.json` and the M799 block are carried at 717. V1' replaces it: on the drives that are in the 717-drive master (file list `analyses/M837_basis717_files.json`, generated from `git show 2ff7f4a9^:drive_master.csv`, MD5 d514d600) the new run must reproduce the recorded counts exactly: pm_peak changed 346 of 709 (M815), pm_start changed 114 and pm_end changed 128 (M799). A mismatch is a STOP, not tuned.
4. The block's `m799StartEndCounts` (pm_start / pm_end changed counts) are computed by the same run on all drives with an all-four-sensor second, so they no longer read the carried `heatSoakCarryover.startConventionSensitivity`; that block and `analyses/M815_pm_peakmin_diagnostic.json`, `analyses/M799_pm_convention_sensitivity.json` stay carried at 717 and are not touched.

Output: the census of the per-drive list (counts of changed `batPeak` / `deltaPeak`, by absolute difference, largest, thresholds 15/20/26 C, long drives). It is a descriptive census, no estimate with a CI and no test; each count carries n (rows, drives with all four sensors). Calendar-day clustering is not applicable to a deterministic per-drive recomputation.

Expected state of the tests: the carried 717-drive block is no longer the expected state; the block is `computed` at the live master, basis 796.

Escalation: a flag if the share of drives with a peak change differs materially from the 717 basis or the largest change rises; reported to the Director. Neither convention is called corrected or in error. Blind audit: independent reproduction of the counts from the raw files; Director decision on acceptance.

D1 note (added with the blind audit, no figure changes): the registered grid is the 1 s grid anchored to the floor of absolute time-of-day seconds (pandas `resample("1s")`); a grid anchored to the first row's sub-second phase gives different counts (audit: 382 vs 395). Rev 3 also removes the master pin: the block is recomputed on the live master at every ingestion by stage `peak_convention_payload` (declared in `tools/stamp_dependencies.json`), with the controls V0 and V1' as STOP rules. The 788 drives fall on 150 calendar days; the census is not an estimate and carries no interval.

