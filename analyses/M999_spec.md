# M999: M951 stage 2, the flip to C1 (execution record of `M951_spec.md`)

Written before comparison build B existed. Corpus: 948 drives, master MD5 `9d43013775f03224b12ac0d00da2d116`; `drive_master.csv` is not written.

## Builds
- A1, A2: `tools/exposure_control_build.py` with `XT_THROUGHPUT_RULE=r0`. A1 against A2 must be empty (ignoring `generatedAt`).
- B: the same code and inputs with `XT_THROUGHPUT_RULE=c1`.
- Splice: a leaf that differs between A1 and B is taken from B only where the published payload equals A1. Any other case is listed and decided leaf by leaf.

## Must change (an unchanged one stops the splice)
`meta.gtcSum`, `meta.fceSum`, `metricConvention`, `energyUncertaintyMC` (recomputed, `recomputeMode` fresh in A1 and B), `cycleByType`, `cycleCumulative`, `capacityBasis` (exposure table).

## Must not change (a changed one stops the splice)
`dailyFingerprints`, `contaminationSensitivity`, `cycleBySpeed` (a 1 Hz-grid accumulator that uses neither rule), `constantProvenance`, and every leaf whose name starts with `netDraw`, `net_draw` or `ens`.

## Deviations from M951_spec.md
- The reader gate is `tests/synthetic/test_throughput_readers.py` (static classification of every live script).
- Seasonal fits (M667) stay on r0 (pre-registered); Director to confirm.
- Stored GTR closure verdicts stay on r0; how the displayed `gtrClosure` follows the flip is put to the Director before the pull request.
- No pre-wiring build: neutrality under r0 is shown by comparing the published payload with A1 at every spliced leaf.

## Recorded after the builds
- A1 against A2: 0 differing leaves.
- `capacityBasis` was listed as must-change in error: the control build does not produce it (stage `capacity_basis` does), so it is refreshed by that stage, not by the splice.
- Two leaves where the published payload differs from A1 by 0.0001 kWh are taken from B (`--take-b`): `energyUncertaintyMC.grossThroughputMC.dataQualityNote.topContributors` 2 and 4, `nominalKwh_1500ms`.

## Acceptance
As `M951_spec.md` section 6.
