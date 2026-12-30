# M848 spec (spec C), Rev 1 (2026-12-06): pack heating in the cold with the engine on at standstill

Status: DRAFT, pre-registered before any result. Descriptive only: there is NO HVAC or heater channel, so no attribution to a heater is possible.

## 1. Question
In cold ambient, when the car stands still (speed <= 1 km/h) with the engine running, how fast does the pack temperature change, and how does that rate depend on ambient class, SoC and engine state?

## 2. Estimand
Median and interval of the pack-temperature slope (deg C per minute) over stationary engine-on segments, by ambient class (cold <= 5 C, shoulder, warm) and by start pack temperature band. Segments: speed <= 1 km/h for >= 120 s, engine on by the M845 rule for the whole segment, pack temperature sensor T1 defined as in the existing pack-temperature analyses.

## 3. Method
Sen slope per segment, then drive-level summary, then day-clustered percentile bootstrap (seed 42, 4000). Segments with a data gap, a key-off, or a speed excursion are cut at the break. The nearest existing block (`coldNeutralContext`, M605: engine running, coolant <= 60 C, SoC >= 68 %, |I| <= 3 A; fast stratum 25 s) is reported as the support reference; this spec does not require its conditions.

## 4. Support and falsification
Floors n >= 200 s-weighted segments, >= 10 drives on >= 5 days per cell; otherwise exploratory with no verdict wording. Logging starts 20-30 s after key-on (owner), so the first logged minute is not the first minute of operation; segments start from the first logged second and the offset is a disclosed limit. The finding "pack warms while stationary with the engine on" is falsified if the slope interval includes zero in the cold class at support, or if the slope is explained by coolant or oil warm-up co-trending without any dependence on pack-to-ambient difference.

## 5. Wording
"pack-temperature change during stationary engine-on segments"; never "heating by the engine" or "heater". Attribution (engine waste heat, cabin loop, inverter loop) is not identified; the two coolant circuits stated by the owner (engine/cabin and inverter) are context only.

---

# Rev 2 (2026-12-30), replaces sections 2 to 5 where they differ. Frozen before any outcome is computed.

Owner instruction (Andrii, chat 2026-12-30): add the standstill pack heating analysis to the plan.

## Seen before this revision (disclosure)
Support counts only, approximate (1 s grid, no quarantine or gap audit): at ambient <= 5 C, 38 drives, 27 days, 47 segments, 11,343 s; at <= 0 C, 26 drives, 18 days, 31 segments, 7,984 s. No temperature change, slope or rate has been computed.

## Why Rev 1 changes
The probes report in 1 C steps and segments are short, so a per-segment Sen slope is zero for many segments and its median is uninformative.

## Population
Segments: speed <= 1 km/h, engine on (rpm > 400, `tools/engine_on_rule.py`) for every sample, duration >= 120 s. A segment is cut at a speed excursion, an engine-off sample, or a gap over 10 s in speed or rpm. Out-of-range samples are quarantined through `sample_bounds.py`. Ambient is the drive's logged ambient; classes cold <= 5 C (primary), shoulder, warm (the project's existing class limits). Canonical drives only.

## Estimand (primary)
Cold class: ratio of sums R = sum(T_end - T_start) / sum(t_end - t_start), in C per 10 min, where T is the mean of the four pack probes and T_start / T_end are its time-weighted means over the first and last 30 s of the segment, and t_start / t_end the centres of those windows. Day-clustered percentile bootstrap (default_rng(42), B = 4000). Report n segments, drives, days, total seconds, and the smallest rate detectable at 80 % power.

## Secondary and sensitivity (descriptive, no verdict)
- Probe T1 alone; minimum duration 180 s and 300 s; end windows 10 s and 60 s; cold <= 0 C.
- Shares of segments with a rise, no change (|change| < 0.25 C) and a fall.
- R by start pack-minus-ambient difference (below / at or above the cold-class median).
- R for shoulder and warm by the same rule, shown side by side. No difference between classes is computed or worded as a temperature effect.
- Per class: median battery current RMS and median net battery power in the segments (self-heating of the cells is a competing source).
- R split by first segment of the drive versus later segments (residual heat from earlier driving).

## Support and decision rules
Floors per cell: >= 10 drives on >= 5 days and >= 200 s of segment time. Below a floor: exploratory, no verdict wording.
- "Pack temperature rose during cold stationary engine-on segments" is established only if the 95 % interval of primary R lies above zero AND the T1 sensitivity has the same sign.
- If the interval includes zero: "not established" (not "no warming").
- If it lies below zero: "pack temperature fell".
Known-answer test: synthetic segments with a planted rate, rounded to 1 C per probe, must recover the rate with interval coverage of at least 0.90 at the observed segment-length distribution. If it does not, STOP: the channel cannot resolve the question.

## Wording and display
"pack-temperature change during stationary engine-on segments (cold drives)". Never "heating by the engine", "heater", "warms the battery". No source is identified: cell self-heating, cabin air, residual driving heat and both coolant circuits are all unseparated. No dashboard display without the blind audit and a Director ruling; never an article figure.

---

# Rev 3 (2026-12-30): Director pre-review of Rev 2 ("revise"; run after this is committed, no second pre-review). Frozen before any outcome. Overrides Rev 1 and Rev 2 where they differ.

- Title and question: net pack-temperature change during stationary engine-on segments. The Rev 1 co-trending falsification and the SoC / engine-state question are WITHDRAWN.
- Estimand: R as Rev 2; also report the summed net change (C) and the accumulated time.
- Data: native probe readings only, no fill or interpolation. Each of T1 to T4 needs at least 2 native readings in each end window, otherwise the segment is excluded and counted. Ambient: the drive's logged ambient column (named in the output); cold <= 5 C, shoulder above 5 and below 15 C, warm >= 15 C.
- Verdict floors (cold primary only): >= 20 segments, >= 10 drives, >= 10 effective days (time-weighted: (sum w)^2 / sum w^2 over day durations), >= 3600 s. The Rev 2 floors (10 drives, 5 days, 200 s) remain the display floor. Disclosure: these were set after the support counts had been seen.
- Known-answer gate BEFORE unblinding: observed segment lengths, day structure and probe reading times; rates 0, +/-0.5, +/-1, +/-2 C per 10 min; between-day rate SD 0, 0.5, 1; probe rounding by round and by floor; shared and independent probe phase; >= 1000 replicates per cell. Pass in every cell: interval coverage >= 0.90, share of false "rose" at rate 0 <= 0.05, absolute bias <= 0.1. The rate detectable at 80 % power must be <= 1 C per 10 min at SD 0.5. Otherwise STOP and record.
- "Rose": 95 % interval above 0 AND the T1-only point estimate above 0 AND every leave-one-day-out R above 0. "Fell": mirror. Otherwise "not established".
- Sensitivities add logger-cadence strata; no secondary carries a verdict.
- Limits to disclose: no engine-off comparator; residual driving heat and cell self-heating unseparated; "per 10 min" is a scale, segments are shorter; the ambient sensor may heat-soak at standstill.
- Display: none without a blind audit and a Director ruling. No owner sign-off needed except for article use.
