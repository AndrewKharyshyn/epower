# M831 pre-registered spec (Rev 1): winter freeze v2 (new version after the E1 trigger)

Status: Rev 1, written and frozen by commit BEFORE any v2 outcome is computed (the only numbers read before writing are the report-only exposure counts of `analyses/M717_winter_exposure_log.json`, master MD5 `ce842f32d43aa213a46a3d45bb0b0248`, 796 drives). Needs: blind audit (`analytical-auditor`, claim + data path only) of the support-count claim and a Director ruling (`research-director`) before any v2 parameter is fitted. No article figure; no dashboard change in this milestone.
Origin: `analyses/M717_winter_predictions.json` `updateTriggers[1]` ("any pack reading below 0 C: refit R(T) and the limit map with a curvature term, as a new version"); M827 CHANGELOG section 4 (Director: E1 valid, v2 is a separate milestone, new file names, frozen files byte-identical, v1 scored from the freeze file only, 2026-12-01 is the freeze deadline not a winter boundary, no hold/fail claim).
Wording: estimated / model-derived / BMS-reported register (not delivered power); "not evaluable" and "not estimable" are not "holds"; no fade, degradation or end-of-life claim; cold outputs stay NOT SUPPORTED until P1 and P2 hold on winter data.

## 1. Question
Which parts of the v1 winter predictions can be re-fitted and re-scored as a new version now that sub-zero pack readings exist, with which pre-registered forms and sample floors, such that no v2 parameter or score can depend on the data that scores it?

## 2. What stays untouched (v1)
All files named in `analyses/M831_winter_v2_freeze.json` `v1Files` (the M717 freeze file and frozen sources, `tools/winter_freeze.py`, `tools/winter_extractors*.py`, the winter_*_freeze outputs, `analyses/M732_extractor_registry.json`) keep their sha256 (recorded there, re-checked by `tools/winter_v2_freeze.py --check`). v1 predictions P1-P7 are scored from the freeze file and the frozen source copies only (`winter_score.refuse_live`); G4: the live sources now contain sub-zero data, the frozen copies do not, so v1 scoring never reads live sources. v2 never edits, re-derives or overwrites a v1 value.

## 3. What v2 changes (and only this)
V2 changes exactly two model components, both flagged in the v1 freeze as extrapolations below the observed range:
- **R(T) curvature (v2-P3).** v1: ln R = ln R25 + (Ea/Rg)(1/T - 1/T0), single activation energy, T0 = 298.15 K. v2 candidate: add c2 (1/T - 1/T0)^2. Same proxy population and estimator as the M713 state parameters (the implementing milestone names the producer in the registry and vendors it by sha256).
- **Charge-limit map curvature (v2-P4, v2-P6).** v1: kW = b0 + bT T + bS (SoC - 60). v2 candidate A: add bT2 (T - Tc)^2 (Tc = mean pack-probe temperature of the fit set). Candidate B (sensitivity): one hinge at 5 C. Register is BMS-reported, not delivered power; C-rate basis stays the rated 5 Ah (`verified:false`).
Unchanged in v2, not re-fitted here: park model, drive heating, diurnal ambient (P1), the scenario band (P2), and the P5 / P7 forms. P5 and P7 are evaluable on v1 now (91 drives on 15 days, ambient below 20 C) and are scored by v1 from the freeze file; v2 does not re-fit them.

## 4. Selection rule (curvature is retained only on evidence)
Day-blocked K-fold cross-validation, K = min(10, number of days), fixed seed-42 day assignment (M622 Rev 1 R4). Statistic: mean paired fold-wise error difference (curvature minus single form, original scale) and its standard error across folds. A curvature form replaces the v1 form only if its CV error is lower by more than that standard error. Otherwise the v2 parameters are the v1 form re-estimated on the larger fit set, labelled "form unchanged". Method disagreement (Path A vs candidate B) is reported, not tuned.

## 5. Fit set, arming and scoring set (no data used twice)
- Fit set of a v2 version: canonical-clean drives of the master named in its freeze record (basis master MD5 and drive list hashed there). Everything in it is in-sample for that version; in-sample fit quality is descriptive only.
- Scoring set of that version: drives NOT in its fit set (next and later ingestions), which also start after the freeze commit time + 1 h guard (clock = Europe/Kyiv local, as M726). The sub-zero drives of 2026-11-28 and 2026-12-01 are therefore fit data for any v2 armed on this master and can never score it.
- **Arming (estimability floor).** A curvature fit is run only if, in the fit set, the sub-zero cell (pack-probe minimum below 0 C, `Tlo_min`) has >= 10 drives on >= 5 calendar days AND the probe window [-5, 3] C of P3/P4/P6 has >= 10 drives on >= 5 days (the project cohort floor, also the v1 rule). Below the floor the status is "not estimable": no curvature parameter, no interval and no v2 prediction is written; the v1 parameters stay the only frozen ones. Counts are produced by `tools/winter_v2_support.py` (same frame, same definitions as `tools/winter_exposure_monitor.py`).
- **Score floor.** Each v2 evaluation cell needs >= 10 drives on >= 5 days in the scoring set, else "not evaluable".
- A version is frozen by a commit that contains its freeze file; the sha256 of the freeze file is recorded in the CHANGELOG before any scoring read. A later version (v2.1, ...) needs a new arming on a larger master and a new freeze; earlier versions are kept.

## 6. Evaluation (all cells)
Calendar day is the resampling cluster; percentile bootstrap, seed 42, 4000 draws. Every estimate carries CI, n drives and n days. Reading: "within" = day-clustered interval inside the frozen interval/envelope; "outside" = interval wholly outside; else "inconclusive"; below the floor "not evaluable" with no number (the semantics of `winter_score.evaluate_cell`). Labels: scored cell range inside the fit range = "interpolation check", else "extrapolation test". No hold/fail wording on a single winter window; the study window ends about 2027-05; the 2027-02-11 look is descriptive.

## 7. Current status at this freeze (script-written, `analyses/M831_v2_support.json`)
Support counts of the fit set (master ce842f32...) for the sub-zero cell, the [-5, 3] C window and ambient below 20 C are written by the script, not typed here. Counts reported after the first script run (support counts only, no outcome; disclosed here because the first draft of this section quoted the M726 scoring-set figure 9 drives on 5 days, which is a different set): fit set = whole master, sub-zero cell (Tlo_min < 0) 4 drives on 2 days (below the floor); probe window [-5, 3] C 11 drives on 7 days (meets the floor); ambient below 20 C 523 drives on 114 days. Consequence: the arming rule needs BOTH cells, so v2 is "not estimable" on this master; it is armed at the first ingestion whose master meets both floors. The P3/P4/P6 scoring cell of v1 (9 drives on 5 days after the v1 freeze) is a v1 quantity and stays "not evaluable"; it is unaffected by this spec.

## 8. Out of scope
Any v2 fit on this master below the floor; P1, P2, P5, P7 re-fits; new predictions or looks; payload splice, dashboard or article. A payload block (counts and status only) is spliced into `summary_arrays.json` only after the M830 and M829 PRs have merged and the branch is rebased; it is a status block, not a figure.

## 9. Checks
C1 known-answer test of the counting function on a planted frame (cell boundaries at 0 C, the window ends -5 and 3, the 10/5 floor, a day cluster with several drives). C2 v1 file hashes unchanged (`--check`). C3 blind reproduction of the three counts by `analytical-auditor` from the claim and the data path only. C4 Director ruling on this spec (selection rule, floors, arming, version scheme) before any fit.
