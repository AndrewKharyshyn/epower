# M864 spec DRAFT (N-11 step 2), for Director review (2026-12-08): decimation bracket for the cadence-sensitive displayed metrics, one family per run

Status: DRAFT, not frozen, no estimate exists. Origin: M863 inventory (`analyses/M863_cadence_inventory.json`, read-only) and the Director scoping of 2026-12-08. The number M864 is a proposal (M856 to M858 belong to a parallel session; M862 reserved for the stopped C4 work): renumber from the CHANGELOG head.

## 1. What the inventory found

Treatment counts over the 240 top-level blocks: {"none": 144, "cadenceTextOnly": 44, "regimeStrata": 33, "emulation": 6, "keyNamesOnly": 12, "decimationBracket": 1}. Only `regenDisplayV2` carries a decimation bracket and `loggerCadence` the M379b emulation; the rest is strata, text, key names or nothing.

## 2. Families in the Director's predicted order (a rank by mechanism, not a finding) with their current treatment

- 1. peaks, power-duration, C-rate: bmsPowerMap [regimeStrata]; powerDuration [regimeStrata]; powerDurationUninterrupted [regimeStrata]; powerPeakTemperature [regimeStrata]
- 2. event detectors: engineOnDuration [none]; bufferImpulse [none]; rampLatency [none]; engineStateMachine [none]; handoffSequence [cadenceTextOnly]; engineStartHazard [regimeStrata]; engineStartRate [none]
- 3. charge-current screens: exposureVector [regimeStrata]
- 4. rainflow, SoC hysteresis, linked SoC episodes: socHysteresis [none]; socHysteresisV2 [cadenceTextOnly]; socEpisodes [none]
- 5. generator-traction reconstruction: generatorTractionRecon [cadenceTextOnly]
- 6. SoC ceiling view: socCeilingView [none]
- 7. heat-soak and warm-up endpoints: warmupPoints [none]; shortTripWarmup [none]; warmupCurve [none]; heatSoakCarryover [none]; fuelWarmup [none]; heatSoakDelta [none]; heatSoakGapSensitivity [none]
- 8. All-year model inputs: seasonalLife [none]; allYearModel [keyNamesOnly]

## 3. Proposed order of decimation runs (one family per run, cost cap about 30 min wall each)

1. peaks / power-duration / C-rate; 2. event detectors; 3. charge-current screens; 4. rainflow, socHysteresis, linked SoC episodes; then 5 to 8 as the Director decides; REFRESH (not new) the M379b energy keys on the current fast regime (358 drives on 67 days, two PID sets).

## 4. Design pins (each run)

Thinning factors f in {2, 3}, all phases, per PID column with native intervals; f = 1 reproduces exactly; fast drives = I-PID period < 1.10 s, canonical-clean, pinned master MD5; b = max over f of the mean over phases of |native - decimated|; slow drives use their own f = 2; paired by drive; day-clustered percentile bootstrap seed 42, 4000 draws; the bracket is shown beside a metric and never applied (never cadence-corrected); margins frozen before the run; the engine On/Off constant from `tools/engine_on_rule.py`; EVERY detector parameter and the grid construction written in the spec text so a text-only blind audit can reproduce it (the lesson of the stopped C4 milestone).

## 5. Open questions for the Director

Q1 first family for M864 and its metric list; Q2 whether the M379b refresh runs first; Q3 where the bracket is shown (leaf only, or beside the metric); Q4 compute cap; Q5 blind-audit scope.
