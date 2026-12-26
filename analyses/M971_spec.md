# M971 spec Rev 0: median and concentration of the independent energy re-integration deviation

Problem (self-audit, via M957): the evidence-ledger row shows a mean deviation of about 0.32 % between the released gross throughput and the independent trapezoidal re-integration, while its p95 is about 0.07 %. A mean far above the p95 is set by very few drives (known before the run: one excluded drive, 20260813_144601).

Estimand: over exactly the drives and per-drive deviation definition of energyUncertaintyMC.independentIntegrationCheck.trueTrapezoidal, the median of the per-drive percentage deviation; also the largest deviation and its drive, the number of drives above 1 %, and the mean without the single largest drive (leave-one-out, sensitivity only; the registered mean stays unchanged and includes every drive).
No interval: a description of agreement between two computations on the same samples, not an estimate of a population quantity.
Method: the producer code of the existing mean/p95, re-run from raw (energy_mc_precompute over the 864 drives). Stop if the re-run does not reproduce the published mean, p95 and n.
Payload: additive keys beside the existing ones; no existing value changes. Display: the evidence-ledger check shows the median, with the mean and p95 kept; the note states that the mean is set by the largest drive. Every number from the payload.
Audit: blind reproduction of median, maximum and n. Falsifier: if the median is not below the mean, or more than a handful of drives exceed 1 %, the sentence about a single drive is not written and the distribution is reported as it is.

## Rev 1 (Director; overrides the text above)
- Known before the run: the stored maxAbsDevPctThroughput is 245.5774 % (n = 864), about 89 % of the sum behind the 0.3185 % mean; p95 0.0743 % already forces median < mean. Unknown: the median, the count above 1 % and the exact leave-one-out mean.
- Single-drive sentence only if the largest drive's share of the sum is >= 50 %, the leave-one-out mean <= p95 and the count above 1 % is <= 5 (this replaces "handful"); otherwise report the distribution.
- Reuse maxAbsDevPctThroughput; add only its file, the median (4 decimals, never shown as 0), the count above 1 % and the leave-one-out mean.
- Ledger checks[].value stays the mean; add medianValue beside it. The table must also render p95. Align the related text near jsx line 16352.
- Drop "explained" (small, explained deviation) and reconcile with the dataQualityNote's "not yet root-caused"; old wording goes to language_gate.
- The new keys are produced in _aggregate_independent_integration_check so later ingestions keep them; run build() with XT_RAW_DIR (not __main__).
- Wording: "median absolute per-drive deviation", all 864 drives with outliers included; same samples, different numerical method, not accuracy.
