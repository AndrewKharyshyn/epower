# tools/archive: one-off milestone scripts with no reference left

Moved here by the safe cleanup (owner 2026-12-22, `docs/open_items.md` 0.0c item 2). Each script was found, by a token search over every tracked code, test, CI, stage and document file (analyses history excluded), to be referenced by NOTHING outside its own file, and its last commit was before 2026-12-01. They are kept, not deleted, because many are the audit trail of a splice or a comparison that a CHANGELOG entry or an analyses file describes by its old path `tools/<name>.py`: read the old path as `tools/archive/<name>.py`. Nothing here is run by the pipeline, CI or the release gate. To use one again, move it back with `git mv` and re-register it.

| old path | new path | last commit |
|---|---|---|
| `tools/m312_analysis.py` | `tools/archive/m312_analysis.py` | 2026-09-30 |
| `tools/m312_posthoc.py` | `tools/archive/m312_posthoc.py` | 2026-09-30 |
| `tools/m317_apply.py` | `tools/archive/m317_apply.py` | 2026-09-30 |
| `tools/m317_calibration.py` | `tools/archive/m317_calibration.py` | 2026-09-30 |
| `tools/m326_w0_splice.py` | `tools/archive/m326_w0_splice.py` | 2026-10-02 |
| `tools/m348_patch_jsx.py` | `tools/archive/m348_patch_jsx.py` | 2026-10-03 |
| `tools/m349_deepdiff.py` | `tools/archive/m349_deepdiff.py` | 2026-10-03 |
| `tools/m349_inventory.py` | `tools/archive/m349_inventory.py` | 2026-10-03 |
| `tools/m349_result.py` | `tools/archive/m349_result.py` | 2026-10-03 |
| `tools/m351_triage.py` | `tools/archive/m351_triage.py` | 2026-10-03 |
| `tools/m356_compare_audit.py` | `tools/archive/m356_compare_audit.py` | 2026-10-03 |
| `tools/set_stale_waiver.py` | `tools/archive/set_stale_waiver.py` | 2026-10-05 |
| `tools/parity_analyze_bytes.py` | `tools/archive/parity_analyze_bytes.py` | 2026-10-06 |
| `tools/m399_splice.py` | `tools/archive/m399_splice.py` | 2026-10-11 |
| `tools/m428_splice.py` | `tools/archive/m428_splice.py` | 2026-10-14 |
| `tools/m453_wording_splice.py` | `tools/archive/m453_wording_splice.py` | 2026-10-19 |
| `tools/m458_standby_splice.py` | `tools/archive/m458_standby_splice.py` | 2026-10-19 |
| `tools/m466_ladder_compare.py` | `tools/archive/m466_ladder_compare.py` | 2026-10-21 |
| `tools/m466_ladder_control.py` | `tools/archive/m466_ladder_control.py` | 2026-10-21 |
| `tools/m466_m119v2_compare.py` | `tools/archive/m466_m119v2_compare.py` | 2026-10-21 |
| `tools/m484_wording_splice.py` | `tools/archive/m484_wording_splice.py` | 2026-10-22 |
| `tools/m502_text_splice.py` | `tools/archive/m502_text_splice.py` | 2026-10-24 |
| `tools/m520_delta_splice.py` | `tools/archive/m520_delta_splice.py` | 2026-10-27 |
| `tools/m528_a3_sweep.py` | `tools/archive/m528_a3_sweep.py` | 2026-10-28 |
| `tools/m530_a3_sweep.py` | `tools/archive/m530_a3_sweep.py` | 2026-10-28 |
| `tools/engine_dwell_sensitivity.py` | `tools/archive/engine_dwell_sensitivity.py` | 2026-10-31 |
| `tools/engine_on_blocks_g0.py` | `tools/archive/engine_on_blocks_g0.py` | 2026-10-31 |
| `tools/engine_state_machine_g0.py` | `tools/archive/engine_state_machine_g0.py` | 2026-10-31 |
| `tools/m550_sample_rule.py` | `tools/archive/m550_sample_rule.py` | 2026-10-31 |
| `tools/m559_audit_compare.py` | `tools/archive/m559_audit_compare.py` | 2026-11-01 |
| `tools/m559_window_report.py` | `tools/archive/m559_window_report.py` | 2026-11-01 |
| `tools/m560_audit_compare.py` | `tools/archive/m560_audit_compare.py` | 2026-11-01 |
| `tools/m560_audit_sample.py` | `tools/archive/m560_audit_sample.py` | 2026-11-01 |
| `tools/csr_wording_splice.py` | `tools/archive/csr_wording_splice.py` | 2026-11-02 |
| `tools/ingest_watch.py` | `tools/archive/ingest_watch.py` | 2026-11-05 |
| `tools/prev_ci_check.py` | `tools/archive/prev_ci_check.py` | 2026-11-05 |
| `tools/m592_m574_recheck.py` | `tools/archive/m592_m574_recheck.py` | 2026-11-06 |
| `tools/m593_splice.py` | `tools/archive/m593_splice.py` | 2026-11-06 |
| `tools/m619_splice.py` | `tools/archive/m619_splice.py` | 2026-11-11 |
| `tools/m623_splice.py` | `tools/archive/m623_splice.py` | 2026-11-12 |
| `tools/m624_splice.py` | `tools/archive/m624_splice.py` | 2026-11-12 |
| `tools/oem_source_register.py` | `tools/archive/oem_source_register.py` | 2026-11-16 |
| `tools/m721_powerfade_wording_splice.py` | `tools/archive/m721_powerfade_wording_splice.py` | 2026-11-21 |
| `tools/winter_p1_check.py` | `tools/archive/winter_p1_check.py` | 2026-11-22 |
| `tools/winter_p1_replay.py` | `tools/archive/winter_p1_replay.py` | 2026-11-22 |
| `tools/winter_p2_band_check2.py` | `tools/archive/winter_p2_band_check2.py` | 2026-11-22 |
| `tools/winter_p6_check.py` | `tools/archive/winter_p6_check.py` | 2026-11-22 |
| `tools/ambient_control_diff.py` | `tools/archive/ambient_control_diff.py` | 2026-11-23 |
