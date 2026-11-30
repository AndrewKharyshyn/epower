# Study overview (imported from Claude memory `overview`, last updated 2026-09-20, header and the e-4ORCE and P_aux wording reviewed 2026-11-30; trimmed of stale "current state")

For the CURRENT state run `python tools/state.py` (writes STATE.md); counts, dates and the corpus MD5 are not repeated here.

## Purpose and thesis
Longitudinal OBD-II telemetry study of a Nissan X-Trail T33 e-POWER (FWD), a series hybrid whose HV battery works as a power buffer, not an energy reservoir.
Evidence: narrow SoC band (see the payload for the current percentile band), high-speed engine-on discharge share, buffer-impulse transients at engine starts, SoC-gated engine control.
Targets: Applied Energy or IEEE TVT. Interactive React/JSX dashboard (`xtrail_summary.jsx` -> `xtrail_dashboard.html`). The Ukrainian companion article is manual and out of scope for code changes.

## Vehicle and hardware
- X-Trail T33 e-POWER FWD, registered 2024-08-07. HV pack ~2.1 kWh, NMC-family, 96S (`CAP_KWH=2.1`, `verified:false`). Cell supplier Vehicle Energy Japan (VE-J).
- `VEHICLE_MASS_KG` is class-conditional (M124): highway/mixed_highway 2000 kg; urban/mixed 1860/1920 kg per filename MD5.
- Two-pass current-sensor offset ~ -0.4 A (recalibrates each ingestion); FWD estimate is SoC-anchored.

## e-4ORCE cross-validation rail (DISCONTINUED 2026-11-29, M805: dormant, not rendered; `crossVehicle` and its stage stay in the repo)
- 9 AWD drives on a segregated rail (`ingest_e4orce.py`, `crosscheck_vehicles.py`); pack shared with the FWD car; CAP-dependent columns admitted via `_CAP_ADMITTED` (M128/M135).
- Self-estimated offset -0.5474 A (CI [-0.70, -0.29]); main-rail -0.4130 A lies inside. Cross-vehicle analyses #1-#5 complete (M129-M133); #6 (acceleration) permanently deferred (AWD-confounded).

## Generator->traction reconstruction sub-study
- Model-derived (Path B: fuel flow -> BSFC surface with 217 g/kWh floor -> generator brake -> DC-bus balance), modules `fuel_recon.py`, `recon_engine.py`, `model_constants.py`; `drive_master.csv` read-only.
- Fuel channel caveats: the logged fuel rate/counter (app-calculated by the logger) is present on a subset of drives; coverage is not repeated here; highway f_gen rests on few drives.
- P_aux is taken from standstill draws (logged channels, not a model output) (Parasitic Draws / `auxLoadAmbient`, median ~1.2 kW, scaling 1.0->1.9 kW with ambient); in-motion aux is not separable.
- History: the M245-M249 headline f_gen 0.60-0.69 was invalidated by a battery-current sign error (see findings-and-methods.md); the live value is `generatorTractionRecon.corpus.fGen` with its interval and variant range in `gtrClosure.fGen` (read the payload; no number is typed here).
- Pending: BEV side-by-side (section 17); engine load/MAP in `classify_regime()`; E10-vs-E0 anchor residual; fuel/oil/AFR/MAP pipeline integration; rebuilding per-second sub-analyses (speedSplit, simultaneity, crossval, rpmFinding, sensitivity) to the current basis (files `speed_split.py`, `simultaneity_gtr.py`, `crossval_gtr.py`, `sensitivity_gtr.py`, `rpm_opt_pass.py` now exist).

## Statistics and degradation
- Power fade (`powerFade`, cadence-controlled, primary): slope and interval are in `powerFade` / `powerFadeEquivalence` (read the payload for the current interval; no interval state is typed here). `resistanceVreg` (cadence-uncontrolled) is sensitivity only. Cell-spread trend: cluster-robust OLS is the published interval (`degradationTrends.cellSpread.clusterRobustOLS.ci95`) and `serialDependence.trendSlopes.cellSpread.rowsRule` states whether it is procedure-dependent (M477); the dashboard Health conclusion is generated from both, so read them, not this line.
- TOST bounds locked at M108 (cell-spread 0.2318 mV/month, resistance 0.5439 mOhm/month): verdict "not established, window too short".
- Energy MC policy (M217): full recompute every ingestion.
- RPM histogram: the 1,400-1,600 rpm bin split into two setpoints (~1,500 and ~1,589) at M218.
- Enhancement plan M220-M228 and the independent audit (33 findings F01-F33) closed except F02; F03 (raw provenance) was resolved at the raw-file level by M366 (raw/ holds the sha256-verified originals); see CLAUDE.md Owner decisions.
- M119-v2 (socHysteresisV2) fully recomputed at M264 (basis recorded in the CHANGELOG; M320-M321 replaced the fixed ladder); `recompute_m119v2` stays False for routine ingestion.

## Known artifacts
- `degradation_trends.json` no longer exists (retired); `degradationTrends` in the payload is the live block.
- `corpus_manifest.py` `_classify()` classifies the e4orce masters as `derived` (fixed in M207).

## Article audit (current)
Verdict: "scientifically promising, substantial revision required" (methodological backbone unusually strong). Remaining: three-way EFC disambiguation (FCE / standard EFC / Rainflow-EFC);
the stationary-vs-high-speed start ratio is now the SoC-standardised, day-clustered M497 estimate (`socHysteresis.startRatioClustered`; the earlier "7 events, Wilson CI ~160x-760x" described one SoC-60 cell with an iid interval and is stale); Wikner (Chalmers 2017) source cell is a large-format NMC/LMO pouch (different chemistry/duty class); corpus-size/date reconciliation across sections;
code<->dashboard<->article consistency pass once the manuscript is provided.
