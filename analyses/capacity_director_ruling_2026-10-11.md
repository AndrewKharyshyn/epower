# Director ruling: capacity basis (CAP_KWH) — 2026-10-11

Source: `research-director` (Opus) on `capacity_director_brief_2026-10-11.json`. Saved verbatim in substance by the main session. Status: **ruling, not applied**. Nothing in the pipeline has changed; needs Andrii's sign-off and a pre-registered spec.

```json
{"decision":"revise","scientific_meaning":"Modified B (B'): the data reject 2.1 kWh per 100 SoC points as the scale of the BMS SoC. Every estimator except the attenuated whole-segment reverse fit excludes it. The data support an apparent scale of about 4.9 Ah (1.80 kWh) per 100 points, valid over SoC 44-83 %. The OEM rated 5 Ah is a separate documentary quantity. Within the observed SoC range the two agree, but they must not be merged.","limits":["Uncertainty is the method range 4.58-5.43 Ah (fwd/rev bracket), not the ~2 % bootstrap CI","Level dependence 4.47/4.84/5.10 is unresolved; per-100 is an extrapolation beyond 44-83 %","A shared current-gain error cannot be cancelled","The 5-min window estimate is post-hoc and counts only as sensitivity","The 12 NaN-flag check is open","R 0.123 Ohm (data) vs 0.210 Ohm @80 % (OEM) is not reconciled"],"language":["'rated capacity 5 Ah (Nissan Article-10)' for throughput normalisation","'apparent capacity of the BMS SoC scale, estimated (SoC 44-83 %)'","Never 'measured', 'usable', 'true' or 'actual' capacity, and never SoH or degradation","2.1 kWh: 'not supported by the data'; never 'wrong', 'error' or 'corrected'","Do not derive a 'rated kWh'","GTC 20,000 stays verified:false; no life-fraction claim"],"follow_ups":["Pre-registered spec plus a no-new-drive control build with dual report","Resolve the NaN-flag check before acceptance","Ready-mode constant-load SoC sweep with 3 PIDs"],"needs_andrii_signoff":true}
```

## Capacity basis, quantity by quantity
- C-rate, FCE, standard EFC, rainflow-EFC: normalise to `CAP_AH_RATED = 5.0 Ah` (Article-10, documentary). The three EFCs stay separately named.
- GTC: re-base on 5.0 Ah. The 20,000 threshold stays `verified:false`, no %-of-life wording.
- SoC energy bookkeeping: `E_PER_SOC100_EST = 1.80 kWh`, labelled estimated, method range carried as uncertainty.
- Offset: the −0.382 A term is replaced by the I²R model only if the held-out test passes; otherwise dual-report.
- Residual closure: current "residual = 0" is circular; report it as closure under an assumed scale, with the residual on the new basis.

## Rationale
1. Option A is no-go (keeps a value the data reject; leaves the closure circular). Option C is deferred: level dependence may be confounding (current magnitude, I²R, BMS behaviour at band edges), the window choice was post-hoc, and a curve cannot be validated beyond 44–83 %. It becomes a pre-registered sensitivity analysis; the disjoint CIs must be disclosed.
2. Article: neither 5.0 Ah nor 1.80 kWh may enter yet. 5.0 Ah is a citation of the OEM document and needs Andrii's sign-off recorded in the CHANGELOG. 1.80 kWh additionally needs the spec to pass, the NaN check resolved, and an Opus audit of pipeline-written numbers.
3. Spec acceptance criteria:
   - (a) Primary estimator B (event-based); day-cluster bootstrap, seed 42, 4000 draws; reported interval = union of bootstrap CI and the 4.58–5.43 method range.
   - (b) Offset/R model: day-blocked CV, ≥ 5 folds; must reduce held-out SoC-drift error vs the global offset; R stable across folds and SoC/temperature strata; disclose the gap to 0.210 Ω.
   - (c) Level test: pre-registered slope term judged by held-out gain; failure ⇒ constant scale with disclosure.
   - (d) NaN check: |Δ| ≤ 1 % of the primary estimate; larger escalates.
   - (e) No-new-drive control build: 0/16 ML diffs; every non-capacity key byte-identical; every changed key attributed to CAP or the offset; MD5 before and after.
   - (f) The ~+17–20 % shifts are declared a method change, not drift; expected CI exceedances are listed.
4. Experiment: park in Ready mode with a steady HVAC load from high SoC down to engine start; repeat once or twice from different starting SoC to cover 45–85 %; log only HV current, HV voltage and SoC (faster than the 1.2 s round-robin).
5. Escalate to Director/Andrii if: a non-capacity key changes; the NaN check moves the estimate > 1 %; the R model fails CV; the level test is positive (reopens C); or a GTC life-fraction claim is proposed.
