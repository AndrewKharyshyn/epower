# M951 S1: what stays on R0 (frozen or pre-registered on the released rule)

Stored results are not rescored. A C1 rerun of any of these is a labelled sensitivity. `ah_throughput.csv`, `drive_master.csv` and `throughput_rule.DEFAULT_RULE` handling keep their inputs on R0.

| Item | Rule dependence (checked 2026-12-24) | Stays on R0 because |
|---|---|---|
| Winter predictions P1-P7 (`M717_winter_predictions.json`, extractors `M732_extractor_registry.json`, engine `M731_frozen_engine`) | P5 (Ah per km, cold against autumn) depends on it; P2 (Ah share below 10 C) is a share of Ah; both read the scenario frame with its project-rule ratios from `ah_throughput.csv` and master `gross_throughput_kwh` | frozen commit and sources |
| Scenario exposure (M712 / M713) | Ah, GTC and FCE of the scenario engine carry the project rule | pre-registered; a C1 version is a sensitivity (S2 labels the displayed values R0) |
| All-year model (M852) | FCE per km from master `fce` | pre-registered selection; waits for the winter ingestion |
| Cadence monitors (M379 emulator, M380) | throughput compared on one basis | same-basis comparison |
| Energy ladder (M641) | throughput and gross flows | stored study |
| Warm-up factors (M902) | gross charge | stored study; rerun after winter is already planned |
| GTR closure verdicts | gross flows | pre-registered verdicts (the displayed GTR switches in S2, spec 3a) |
| M948, M949 freezes, M831 winter v2 freeze, M495, M557, M678 frozen files | no throughput field found (M948 and M949 use current and voltage) | unaffected |
| Seasonal fits (M667, `tools/n02_seasonal_fits.py`; reads `ah_throughput.csv`) | Ah-based fit inputs | pre-registered decision rule; kept on R0, Director to confirm |
| `ens_outlier_v2`, 16 ML/domain columns, shadow eligibility (`capacity_tests.py`), F-13 audit, `dailyFingerprints.gtcMean`, hand-typed ledger prose | derived from R0 values | spec section 3 |

The routing of every other reader is decided in S2 from `analyses/M950_dependents.json` and enforced there by a grep gate.
