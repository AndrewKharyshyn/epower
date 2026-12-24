# M951: switch the throughput headline to C1 (direction-separated trapezoid) (spec, Rev 0)

Status: before any M951 code. Needs a Director review.

## 0. Owner decision
2026-12-24, in chat, after M950: "Switch to C1". C1 becomes the headline; R0 (the released rule) stays as a labelled sensitivity beside it. Article use of any changed figure still needs the Opus audit and the owner's sign-off.
(Numbering: M951 in the self-audit milestone plan was the wording milestone; it and the later plan items shift by one.)

## 1. Rule
C1: per interval of duration d, discharge = d(max(p0,0)+max(p1,0))/2, charge = d(max(-p0,0)+max(-p1,0))/2; same I/V pairing (1500 ms) and 5 s cap as R0. Applies to power (kWh) and to current (Ah). Net is identical to R0. No other change of method.

## 2. Architecture (no rewrite of the master)
- `throughput_rule.py` (new, repo root): the one split function for both rules and the one switch `XT_THROUGHPUT_RULE` (`c1` default after the flip, `r0` reproduces the released build).
- `tools/throughput_c1.py` writes the sidecar `throughput_c1.csv` (per drive: discharge, charge, throughput, the charge buckets by engine and torque state, charge fraction, regeneration share; kWh and Ah), only from raw files, incremental by raw sha256. Its R0 pass must reproduce the master columns and `ah_throughput.csv` (tolerance 5.5e-5 kWh), else it stops.
- One substitution function in the manner of `tools/exposure_frame.py` (M413-M415): returns the master frame with the gross, charge-bucket, share, `gtc` and `fce` columns replaced by C1 values; under `r0` it returns the same object. `drive_master.csv` is not written; its MD5 is unchanged. `gtc`, `fce` and C-rates on the rated 5 Ah basis take the C1 Ah from the sidecar.
- A grep gate (in the manner of `test_exposure_readers.py`): every reader of the replaced columns is either routed through the function or declared R0 by design with a reason.
- Scripts that integrate with their own R0 split (`energy_mc_precompute.py`, `tools/integration_scenarios.py`, `tools/common_support.py`, `tools/ah_throughput.py`, `tools/energy_packets.py`, `tools/exposure_vector.py`, `tools/grade_energy_flows.py`, `tools/m641_energy_ladder.py`, from `analyses/M950_dependents.json`) are each listed as switched or kept R0 with a reason, in a table in the CHANGELOG entry.

## 3. What stays on R0
`ens_outlier_v2` (rule R1 and the LOF features), the 16 ML/domain columns, `drive_master.csv` itself, every pre-registered frozen instrument or prediction that was defined on R0 (listed; scored on R0), and `integrationScenarios`, where the baseline becomes C1 and R0 becomes a named row.

## 4. Display
Every place that shows throughput, gross discharge or charge, GTC or FCE shows the C1 value from a payload key; the headline throughput and GTC places also show the R0 value and the words "rule-dependent". One method note states both rules, the assumption (instantaneous samples), the post-hoc RMS noise result and that net energy does not depend on the rule. The Monte Carlo interval is labelled as not covering the rule choice. Old wording goes to `language_gate.py`. No chart is removed. The 20,000 GTC threshold is unchanged and still `verified:false`; GTC accumulates about 4 % faster under C1, and anything derived from it says which rule it uses.

## 5. Stages
- **S1** (no displayed change): rule module, sidecar, substitution function under default `r0`, grep gate, known-answer tests. Payload identical to the released one (deep diff empty).
- **S2** (the flip): default `c1`; control build A (`r0`) equals the released payload, build B (`c1`) deep-diffed, every changed key listed and classified; net-energy keys, `ens_*` and ML-derived keys must not change. Then wording, dashboard, semantic gate and release gate.
Each stage is its own pull request. Neither shares an ingestion; `run_pipeline()` is never called.

## 6. Acceptance
Blind audit of the sidecar (C1 totals reproduce M950: 2220.45 kWh on 864 drives) and of the A/B diff; Director decision; release gate and CI green; master MD5 unchanged.

## 7. Falsification and limits
If the logger or BMS is later shown to average current, both rules are biased low and this choice is to be revisited. M951 adds no evidence about which rule is true.
