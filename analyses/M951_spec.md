# M951: switch the throughput headline to C1 (direction-separated trapezoid) (spec, Rev 0)

Status: Rev 1 (Director review of Rev 0: revise, ten changes applied; stage 1 may start), before any M951 code.

## 0. Owner decision
2026-12-24, in chat, after M950: "Switch to C1". C1 becomes the headline; R0 (the released rule) stays as a labelled sensitivity beside it. Article use of any changed figure still needs the Opus audit and the owner's sign-off.
(Numbering: M951 in the self-audit milestone plan was the wording milestone; it and the later plan items shift by one.)

## 1. Rule
C1: per interval of duration d, discharge = d(max(p0,0)+max(p1,0))/2, charge = d(max(-p0,0)+max(-p1,0))/2; same I/V pairing (1500 ms) and 5 s cap as R0. Applies to power (kWh) and to current (Ah). Net is identical to R0. No other change of method.

## 2. Architecture (no rewrite of the master)
- `throughput_rule.py` (new, repo root): the one split function for both rules and the one switch `XT_THROUGHPUT_RULE` (`c1` default after the flip, `r0` reproduces the released build).
- `tools/throughput_c1.py` writes the sidecar `throughput_c1.csv` (per drive: discharge, charge, throughput, the charge buckets by engine and torque state, charge fraction, regeneration share; kWh and Ah), only from raw files, incremental by raw sha256. The R0 pass repeats the master's rounding order and must match every master column at stored precision, and `ah_throughput.csv` within 1e-6 Ah, else it stops. C1 buckets use the R0 interval masks and must sum to C1 gross charge; C1 net equals R0 net per drive within 1e-6 kWh before rounding.
- One substitution function in the manner of `tools/exposure_frame.py` (M413-M415): returns the master frame with the gross, charge-bucket, share, `gtc` and `fce` columns replaced by C1 values; under `r0` it returns the same object. `drive_master.csv` is not written; its MD5 is unchanged. The rule is applied before the capacity reference. Rated basis: gtc = C1 Ah / 5, fce = gtc / 2. Legacy basis: gtc = C1 kWh / 2.1. The frame registered for `_pin_legacy` is the C1 legacy frame, so pinned blocks never pair C1 kWh with R0 gtc. C-rates are peak currents and do not change. `rf_efc`, `net_draw_kwh` and offsets do not change.
- A grep gate (in the manner of `test_exposure_readers.py`): every reader of the replaced columns is either routed through the function or declared R0 by design with a reason. The gate also covers direct readers of `ah_throughput.csv` (including `scenario_engine`, `n02_seasonal_fits`, `highway_session_gtc`, `exposure_vector`, `capacity_basis`, `semantic_gate`), dict-row readers, and raw-pass accumulators such as `cycleBySpeed`. `throughput_c1.py` runs inside the ingest step beside `ah_throughput`. A missing row is a coverage error, never an R0 fallback.
- Scripts that integrate with their own R0 split (`energy_mc_precompute.py`, `tools/integration_scenarios.py`, `tools/common_support.py`, `tools/ah_throughput.py`, `tools/energy_packets.py`, `tools/exposure_vector.py`, `tools/grade_energy_flows.py`, `tools/m641_energy_ladder.py`, from `analyses/M950_dependents.json`) are each listed as switched or kept R0 with a reason, in a table in the CHANGELOG entry.

## 3. What stays on R0
`ens_outlier_v2` (rule R1 and the LOF features), the 16 ML/domain columns, `drive_master.csv` itself, every pre-registered frozen instrument or prediction that was defined on R0 (listed; scored on R0), and `integrationScenarios`, where the baseline becomes C1 and R0 becomes a named row. Also R0: `_domain_rules` inputs, including the shadow eligibility and offset in `capacity_tests.py` (its exposure table switches); the F-13 contamination audit; the `dailyFingerprints` feature `gtcMean`; hand-typed session-ledger prose. Each displayed one is tagged R0. The list of frozen pre-registrations is committed in S1 and checked against at least M379, M380, M641, M712, M852 factor selection, M902/M903 and the GTR closure variants. Stored results are not rescored; a C1 rerun is a labelled sensitivity.

## 3a. GTR
`recon_engine.py` scales battery power to master gross discharge and charge. Reconstruction, Monte Carlo, speed split, Sankey and residual therefore switch together from one C1 frame, or S2 does not merge. The residual is reported as it falls; nothing is tuned to close. Pre-registered closure verdicts stay on R0.

## 4. Display
Every place that shows throughput, gross discharge or charge, GTC or FCE shows the C1 value from a payload key; the headline throughput and GTC places also show the R0 value and the words "rule-dependent under the instantaneous-sampling assumption". One method note states both rules and that net energy does not depend on the rule; it says the registered noise gate passed with the median estimator and fails with the post-hoc RMS estimator, and that noise under load is unknown. Never "measured", "true", "corrected" or "more accurate"; R0 is not a defect. The energy Monte Carlo is recomputed on C1; an R0 interval is never shown with a C1 point. All CIs of switched figures are recomputed. No panel, ratio or difference mixes rules, except the labelled R0 comparison. The Monte Carlo interval is labelled as not covering the rule choice. Old wording goes to `language_gate.py`. No chart is removed. The 20,000 GTC threshold is unchanged and still `verified:false`; GTC accumulates about 4 % faster under C1, and anything derived from it says which rule it uses.

## 5. Stages
- **S1** (no displayed change): rule module, sidecar, substitution function under default `r0`, grep gate, known-answer tests. A fresh build at HEAD and the S1 build give an empty diff over all output files.
- **S2** (the flip): default `c1`; build A (`r0`) runs twice with an empty diff; build B (`c1`) uses the same code, master, raw set and sidecars (MD5s recorded). A leaf is spliced only where A equals the published payload; other leaves escalate. Must-change and must-not-change lists (net energy, `ens_*`, ML-derived) are committed before build B. Standalone producers (cohort, seasonal, Monte Carlo, scenario, GTR) are included. Then wording, dashboard, semantic gate and release gate.
Each stage is its own pull request. Neither shares an ingestion; `run_pipeline()` is never called.

## 6. Acceptance
Blind audit of the sidecar (C1 totals reproduce M950: 2220.45 kWh on 864 drives), of C1 Ah, the charge buckets, one GTR total, one pinned legacy block and the A/B diff; Director decision; release gate and CI green; master MD5 unchanged.

## 7. Falsification and limits
If the logger or BMS is later shown to average current, both rules are biased low and this choice is to be revisited. M951 adds no evidence about which rule is true.
