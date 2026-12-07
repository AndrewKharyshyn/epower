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
