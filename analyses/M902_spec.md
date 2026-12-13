# M902 spec, Rev 2 (Rev 1 + Director revisions R1-R9; Rev 2 sections below SUPERSEDE Rev 1 where they conflict): weights of the factors behind HV-pack warm-up intensity

Status: PRE-REGISTERED, written before any result exists. Owner request (chat, 2026-12-12): find the weight of each factor
(charge current, discharge current, charge during engine-on, ambient temperature, cabin / heater state, other factors)
in pack warm-up intensity, and whether it is current, ambient, or both. Auxiliary analysis; not an article figure
(article needs Opus audit + Andrii sign-off). Master basis: `drive_master.csv` MD5 `ce842f32d43aa213a46a3d45bb0b0248` (796 rows).

## 1. Estimand
"Weight" of a factor group = its Shapley share of the OUT-OF-SAMPLE explained variance (day-blocked CV R^2) of the pack
warm-up response. It is a variance-attribution share of an estimated, model-derived relation. It is NOT a causal effect,
NOT a physical heat budget, and Joule heat is NOT measured (I^2 is a proxy; the logged pack current is app-recorded).

Response (per drive): `dT_pack = T_end - T_start`, T = mean of the 4 BMS pack sensors (integer degC, ~10 s cadence);
start/end level = median of the first/last 3 valid sensor readings. Secondary response: `dT_pack / duration_h`.

## 2. Population and eligibility
Canonical drives, `ens_outlier_v2 == False`, duration >= 600 s, >= 3 valid readings of every pack sensor at each end,
driver-recorded ambient present (`summary_config.json` `ambientByDrive`). Counts (drives, days) are reported after each filter.
Sensor quantisation (1 degC) is a stated limit: drives with |dT_pack| below one quantum are kept (not trimmed) and the
quantisation noise is carried in the sensitivity S4.

## 3. Factor groups (features per drive, from raw 1 Hz grid; engine-on = rpm > 400, `tools/engine_on_rule.py`)
Current sign is fixed by a gate: the integrated discharge/charge energy from raw must reproduce master `gross_discharge_kwh`
and `gross_charge_kwh` within 2 % in median before any model is fitted; otherwise STOP.
- G1 Discharge current: `Qdis = integral I^2 dt` over discharge samples (A^2 s) [Joule proxy].
- G2 Charge, engine-off (regen): `Qchg_off`, same proxy, engine-off samples.
- G3 Charge, engine-on (generator charging): `Qchg_on`.
- G4 Ambient: driver-recorded ambient (start/end mean) and the start gap `T_pack_start - T_amb` (cooling driver / carried heat).
- G5 Engine / heat-source proxies: engine-on share, mean and max engine coolant temperature, time to first engine-on.
  CABIN TEMPERATURE AND HVAC STATE ARE NOT LOGGED (no such PID in the raw headers, checked on 21 files across the study period; to be re-verified on all files by the script). The
  user's "cabin after engine on / A/C" factor is therefore NOT testable; G5 is a proxy only and is labelled so.
- G6 Other: duration, mean speed (airflow), mean SoC, `T_pack_start` level (temperature-dependent resistance), previous park gap length where known (`M734_park_gaps.csv`).
Not observable and stated as such: pack cooling-fan / duct state, solar load, cabin HVAC load, parked heat soak beyond the park gap.

## 4. Methods
Path A (structural, primary): OLS, `dT_pack ~ Qdis + Qchg_off + Qchg_on + gap + T_amb + G5 + G6`, standardised features, robust
to collinearity by reporting VIFs. Path B (flexible, confirmatory): `HistGradientBoostingRegressor` (fixed small depth, seed 42), same groups.
Both paths: day-blocked 5-fold CV (folds assigned by calendar day, seed 42), out-of-fold (OOF) predictions for EVERY subset of the
6 groups (64 subsets). Shapley share of group g = average marginal gain in OOF R^2 over all orderings. Reported:
per-group share, the three user bundles (current = G1+G2+G3; ambient = G4; joint = R2(current+ambient) - R2(current) - R2(ambient), the interaction part),
and a charge-with-engine-on vs engine-off split. Method disagreement between Path A and Path B is reported, never tuned away.
Interval: day-clustered percentile bootstrap (seed 42, 4000 draws) resampling calendar days of the fixed OOF residuals; every estimate carries CI, n drives, n days.

## 5. Primary vs sensitivity
Primary: full eligible set, response dT_pack, Path A. Sensitivities: S1 response per hour; S2 drives >= 20 min only;
S3 exclude hot-soak starts (start gap > 10 degC); S4 quantisation noise (add U(-0.5,0.5) degC to start/end, 200 repeats, report share spread);
S5 ambient from start only vs mean; S6 seasonal strata (cold / shoulder / warm by the repo's classes) where support is >= 10 drives on >= 5 days;
S7 leave-one-group-out vs Shapley ordering check.

## 6. Decision rules (fixed in advance)
- Model adequacy: CV R^2 of the full model >= 0.30 (Path A). Below it: the weights are reported as "not established" (explained share too small to attribute).
- A group is "material" if its Shapley-share CI lower bound > 5 percentage points of explained variance.
- "Current dominates ambient": (current share - ambient share) CI excludes 0 in favour of current on both Path A and Path B.
  "Ambient dominates": the mirror. Otherwise "no dominance established". Interaction share reported separately.
- Path A vs Path B shares differing by > 10 pp for any bundle: flagged as method disagreement; the claim is limited to the common sign.
- Falsifies "current drives warm-up": ambient bundle share >= current bundle share, or current share CI lower bound <= 5 pp.
- Cabin / HVAC weight: stated "not estimable (no channel)". No number is produced for it.

## 7. Language
estimated / model-derived / variance share; never "measured heat", "effect of", "causes", "proves". Proxy status of G5 stated beside every G5 number.

## 8. Provenance and tests
Script `tools/m902_warmup_factors.py` (utf-8 on every open), output `analyses/M902_warmup_factors.json` with master MD5, script sha256, spec sha256, counts, flags.
Known-answer test `tests/synthetic/test_m902_shapley.py`: synthetic dT = 3*A + 1*B + noise with known shares (Shapley sums to full R^2; symmetric duplicates share equally).
Raw and `drive_master.csv` are read-only; nothing is written to dashboard payload in this milestone.


## 9. Rev 2 amendments (Director review, brief M902 R1-R9; no result existed when written)
- R1 Cabin/HVAC/fan: 0 of 807 raw headers match cabin / HVAC / climate / blower / A/C / heater / fan; not estimable, no number. New group G7 "cooling air": `[BMS] HV Battery Intake Air Temperature (degC)` (values <= -50 are logger sentinels and treated as missing), start value = median of the first 60 s of valid readings. Present in ~614 of 792 files: coverage reported; primary uses complete-case G7 for the G7 models, and every other model is also reported on the same complete-case set (S8). It is NOT called cabin temperature.
- R2 Groups are now: G1 discharge, G2 charge engine-off, G3 charge engine-on, G4 ambient (`T_amb` only), G5 engine proxy, G6 other (duration, speed, SoC), G7 cooling air (intake start), G8 initial thermal state (`T_start`, `gap0 = T_start - T_amb_start`, park gap h with missing indicator, median-imputed for OLS). 8 groups, 256 subsets.
- R3 Coupling: primary response is `T_end` with `T_start` as a G8 feature (equivalent to dT with a free slope on T_start). Quantisation of T_start is shared between response and feature in the dT form; the T_end form removes that identity. dT-form result reported as sensitivity S9. S4 (dither) is retired as a fix and kept only as a noise-floor illustration.
- R4 Physics-shaped Path A2: `T_end ~ T_start + Qdis_rate*dur + Qchg_off_rate*dur + Qchg_on_rate*dur + dur*gap0 + (Qdis_rate*dur)*T_start`, i.e. Joule proxies as mean I^2 rate times duration (exposure), plus a cooling term duration x gap and a resistance-temperature interaction. Reported next to Path A (linear, all groups) and Path B (boosting).
- R5 CI: Path A and A2 use a refit day-clustered bootstrap (resample days, refit the 5-fold day-blocked CV for each draw, seed 42, 4000 draws). Path B: 200 refit draws and 20 fold-seed repeats, spread reported. The fixed-OOF-residual bootstrap of Rev 1 is retired.
- R6 Shares are reported both in R^2 units and as `phi_g / R2_full`; negative marginals are NOT clipped; the current-ambient term is called synergy/redundancy (sign shown), not interaction.
- R7 Rules: material = CI lower bound > 5 pp. A group whose CI lower bound <= 5 pp is "not established" (not "falsified"). "Current contradicted" requires the current-share CI upper bound < 5 pp, or ambient > current with the difference CI excluding 0.
- R8 Cadence: `I_sample_period_s` (master) enters G6 as a covariate and a cadence-stratified (fast/slow polling) rerun is a sensitivity (S10); the B6 cadence-invariance check stays FAILED and is cited.
- R9 Strata with < 10 days are exploratory, no verdict wording. e-4ORCE raw files are excluded explicitly. Added sensitivities: S11 week-blocked CV, S12 max-sensor response, report the dT distribution and the share of drives with |dT| < 1 degC.
- Response noise: T_start/T_end are medians of 3 readings; a fitted-slope response is a sensitivity (S13: end-window mean of the last 5 readings).

## 10. Rev 2.1 (written after a 20-draw SMOKE run of the script, before the registered full run; the smoke output is not a result and is discarded)
Smoke observations (disclosed): (i) the raw I^2 rates have extreme right tails (charge rates up to ~48x the median), which gives absurd out-of-sample OLS shares; (ii) cooling-air (intake) complete cases are 179 of 381 drives (61 of 139 days); (iii) the current sign/energy gate gave raw/master energy ratio 1.03 on both discharge and charge, failing the Rev 1 tolerance of 2 %.
Registered changes:
- P1 Winsorise the three I^2 rate features at the 1st and 99th percentile of the eligible sample (features only, never the response); the unwinsorised form is sensitivity S14.
- P2 Gate tolerance: 5 % (sign and unit sanity; a wrong sign/unit would give ratios near 0 or far from 1). Deviation recorded in the output JSON.
- P3 Two primaries: PRIMARY-7 = groups G1-G6 + G8 on the full eligible sample (G7 not available there); SECONDARY-8 = all eight groups on the G7 complete-case set. Shares from the two sets are never mixed; the complete-case set is checked against PRIMARY-7 on the same drives (S8). The decision rules of section 6 and Rev 2 R7 apply to PRIMARY-7; SECONDARY-8 speaks only to the cooling-air group.
- P4 Path B: 20 fold-seed repeats (spread reported); Path B reports no CI claim, so any dominance verdict needs the Path A CI and a Path B point estimate with the same sign.

## 11. Rev 3 (after the blind audit of the Rev 2.1 run; the Rev 2.1 numbers are superseded and kept only as the audited-against reference)
Audit finding (analytical-auditor, Opus; confirmed by an independent raw scan): 9 raw files carry the logger value |I| = 1049.9 A (1-4 samples each; physically impossible, the rest of the corpus peaks below about 130 A). The Rev 2.1 winsorisation hid this defect. Dropping those samples flipped the current-minus-ambient verdict in the audit (CI excluded 0). The audit also showed that ambient and initial-state shares depend on the response (end temperature vs warm-up change).
- P5 Sentinel rule: current samples with |I| >= 500 A are removed (NaN) before any integral, energy gate or feature. Counts of removed samples and affected drives are reported. Whole drives are not dropped.
- P6 Primary features are UNCLIPPED after P5. The 1/99 percentile clip becomes sensitivity S14. The Rev 2.1 winsorised result is not the primary.
- P7 Co-primary responses: (a) end pack temperature (registered) and (b) warm-up change dT = T_end - T_start (the estimand closest to "warm-up intensity"), with identical features and Path A / Path B. A verdict (dominance, materiality) is stated only if it holds on both responses; otherwise it is reported as response-dependent. For (b), T_start remains in G8 and the initial-state share is reported with that note.
- P8 The addendum A G9 run is repeated on the corrected cache; same rules.
- P9 Minutes to first engine-on when the engine never ran = drive duration (explicit).

## 12. Rev 3.1 (Director review of Rev 3; written BEFORE any Rev 3 output was opened; the interrupted Rev 3 run was stopped and discarded unread)
- R3.1-1 This section is frozen by sha256 (recorded in the output) before the run. Anything added after reading outputs is labelled a disclosed post-hoc sensitivity.
- R3.1-2 Channel screening, bounds fixed here: |I| < 500 A (200 A as sensitivity S15; max |I| after removal reported); pack voltage 150-500 V; pack sensors -40 to 80 degC; engine coolant -40 to 150 degC; rpm 0-6500; speed 0-250 km/h; SoC 0-100 %. Samples outside are set missing; per-channel counts and affected drives are reported. The 5 % energy gate is rerun on the cleaned data.
- R3.1-3 Headline response = dT (matches the "warm-up intensity" estimand); T_end is the co-primary gate. Within dT the G8 share carries regression-to-the-mean and the shared quantisation of T_start; it is NOT a physical initial-state effect. Deterministic verdict step (written by the script): a verdict "current > ambient" (or the reverse) is written only if the current-minus-ambient CI excludes 0 on BOTH responses AND Path B has the same sign on both; both CIs including 0 -> "no dominance established"; otherwise "response-dependent".
- R3.1-4 Partition sensitivity: `gap0` moved from G8 to G4 (as in Rev 1), on both responses; a verdict that flips is "partition-dependent".
- R3.1-5 S1 (per-hour response), S2, S3, S5 (T_amb start only), S6, S7 (leave-one-group-out vs Shapley), S10, S11, S14 (1/99 clip), S15 (200 A) are run on BOTH responses; the addendum A (G9) run is repeated on dT as well.
- R3.1-6 Materiality is in R^2 units: a group is material if the CI lower bound of its Shapley value > 0.05 R^2 (the phi/R2_full fraction is reported beside it).
- R3.1-7 VIFs are reported (Path A design, standardised); no registered sensitivity is dropped.
- R3.1-8 Also reported: A2 CV R^2 on dT, bootstrap median beside each point estimate, and the share of bootstrap draws with R2_full < 0.30.
- Language (Director): estimated, model-derived variance share of out-of-sample R^2; never heat, effect, causes, measured. "current" = I^2 Joule proxy from app-recorded current; "ambient" = driver-recorded T_amb given T_start and gap0, never "ambient does not matter". G9 = "assumed HVAC proxy (owner assumption, untestable)"; electric A/C or heater load is already inside the current terms. G5 is a proxy and coolant is partly an in-drive mediator. Rev 2.1 numbers are superseded.


## 13. Rev 3.2 (post blind audit, frozen BEFORE the Rev 3.2 add-on is run)
Trigger: the blind Opus audit of the Rev 3.1 run (verdict "revise"; reproduced all dT/T_end shares within 0.04). Rev 3.1 outputs stay unchanged; Rev 3.2 is an additive run (`tools/m902_rev32.py`, `analyses/M902_rev32.json`) and a wording correction. All items are post-hoc additions, recorded as deviations for the Director.
- R3.2-1 Corrections to Rev 3.1 reading: (a) dT and T_end full models are the SAME OLS (T_start is a regressor), so their out-of-sample squared error is identical; the Rev 3.1 contrast "ambient ~0 on dT, material on T_end" is a response-choice artefact of the Shapley split, not a finding, and is withdrawn. (b) The unique contribution of ambient is 0 by construction (T_amb = T_start minus gap0, both inside G8).
- R3.2-2 Unique (drop-one) out-of-sample R^2 of every group is reported beside the Shapley share, with the day-clustered refit bootstrap CI (1500 draws, seed 42).
- R3.2-3 Partition dependence is reported, not hidden: (P1) the 3 current groups merged into one "current"; (P2) P1 plus ambient and initial state merged into one "thermal state" group. Current-minus-ambient is only quoted for the 7-group partition and labelled partition-dependent.
- R3.2-4 T_start definition sensitivity on dT (and T_end): T0 = median of the first 3 readings (primary), T0 = maximum sensor of the first 3 readings, and a model with no starting-temperature term (G8 reduced to park gap and missing flag). The share of current under each is reported.
- R3.2-5 Wording: "shared attribution of an estimated relation", never "drives"/"causes"; current, ambient and initial state are not separable at the unique level; the cabin/HVAC proxy stays "not established".
- R3.2-6 Verdict rule for Rev 3.2: a group is described as separately identified only if its unique R^2 CI lower bound > 0.


## 14. Rev 3.2 close-out (Director ruling and scoped blind check recorded; written after the Rev 3.2 run)
- Director: "revise", then "go as an auxiliary record only after a scoped audit; no article figure, no dashboard". The Rev 3.1 `decision.verdict` field is superseded (it ignored the R3.1-4 partition flip); no current>ambient or ambient>current verdict is supported. The ambient versus initial-state split is not answerable by decomposition (T_amb = T0 - gap0, VIF 113-185).
- Scoped blind check (Opus): identity of dT and T_end out-of-sample SSE reproduced; merged-current unique and Shapley reproduced; the absolute SSE and the upper unique CI end depend on fold assignment (merged-current unique on dT ranges 0.077-0.105 across 30 fold seeds, Shapley 0.139-0.159; SSE 1369-1524). The earlier T_start sensitivity mixed a max-sensor start with a mean-sensor end; replaced by the same definition at both ends (current sum 0.176 mean-sensor, 0.191 max-sensor, point estimates, no CI).
- Path B drop-one (merged current, 20 fold seeds): unique 0.051 (0.040-0.063) on dT, 0.011 on T_end; the engine-proxy unique is about 0 under Path B (0.100 under Path A): method disagreement, reported, not tuned.
- Raw/master energy ratio ~1.03 is an integration-rule difference (rectangle vs master trapezoid with sign-crossing split); with the master rule the median ratio is 1.0001 on 60 drives (scratch check, not a registered output).
- Deviations: gate 2 % -> 5 %; Rev 2.1 winsorisation superseded by the 500 A sentinel rule; two primaries (dT headline, T_end co-primary) added after the audit; materiality in R^2 units; Rev 3.2 is entirely post-hoc (1500 draws, Path A, merged partitions).
- Wording: "shared attribution of an estimated, model-derived relation"; "not separately identified", never "no contribution"; dT and T_end are one OLS measured against different total variance.
