# Plausible-bounds list for the sample-level quarantine rule (PROPOSAL, 2026-12-18)

Status: proposal written by the main session at the owner's request ("define the bounds yourself from existing data and extreme values"). NOTHING is enforced by this file. Each bound takes effect only after the milestone in `docs/roadmap_m916_audit.md` section 5c (spec, Director review, blind audit). Standing rule it serves: an out-of-range value of any PID isolates only that SAMPLE, never the drive (`CLAUDE.md`, owner 2026-12-18).

## Method
1. Scan of all 878 drive CSVs of `drive_master.csv` (228 numeric channels, per channel: n, min, max, quantiles of a 400-per-file random sample, the 25 lowest and 25 highest values per file). Scratch scripts: `bounds_scan.py`, `bounds_prop.py`, `bounds_count.py` (to be committed under `tools/` with the milestone).
2. A channel gets a bound only when the extreme values are physically implausible for the quantity (a battery cell at 53 V, a coolant at 547 C, a percent at 255), or are a repeated sentinel (-100, 107, 255). Channels whose tail only LOOKS isolated statistically but is physically plausible are kept (class B).
3. Exact counts (samples outside the bound, drives touched) come from a second full pass (`bounds_count.py`).

## Class A: proposed bounds (physical or sentinel), exact counts on the 878-drive corpus
| Channel | Proposed [lo, hi] | Samples outside / n | Drives touched | Values seen outside | Basis |
|---|---|---|---|---|---|
| [BMS] HV State of charge (%) | [0, 100] | 1 / 904,014 | 1 | 103.5 | percent; implemented in M919 |
| [BMS] HV Battery Temperature Sensor 1 | [-50, 80] | 10 / 383,960 | 5 | 107 | pack sensor window; 107 repeats across all four sensors and the intake probe (a sentinel) |
| Sensor 2 | [-50, 80] | 13 / 377,839 | 8 | 107 | same |
| Sensor 3 | [-50, 80] | 15 / 377,788 | 10 | 107 | same |
| Sensor 4 | [-50, 80] | 18 / 377,785 | 11 | 107 | same |
| [BMS] HV Battery Intake Air Temperature | [-50, 80] | 29,054 / 357,666 | 354 | -100, 107 | -100 is a missing-value sentinel present in 354 drives (8 % of samples); 107 a repeated glitch; 80 equals the existing records cap |
| [BMS] HV Battery voltage | [200, 450] | 7 / 880,167 | 5 | 529.96, 530.19 | pack nominal about 355 V; corpus q99.99 is 396 V |
| [BMS] Max Cell Voltage | [1.5, 5.0] | 13 / 880,130 | 9 | 52.996, 52.997 | Li-ion cell window; decimal-shift style glitch |
| [BMS] Min Cell Voltage | [1.5, 5.0] | 18 / 880,079 | 10 | 52.996-52.998 | same |
| [VCM] HV Battery Available Charge Display (%) | [0, 100] | 7 / 345,065 | 1 | 255 | percent; 0xFF byte sentinel |
| [VCM] HV Coolant Temperature | [-50, 150] | 12 / 606,737 | 5 | 215, 547.5 | coolant window |
| [BMS] Output possible power (kW) | [0, 200] | 1 / 42,355 | 1 | 13,254.75 | below the 150 kW motor rating; same event as the SoC glitch (M914 holds six composite cells) |
| Instantaneous fuel rate (two aliases, L/h) | [0, 80] | 1 / 555,400 | 1 | 154.75 | engine cannot burn more than about 48 L/h at full load |
| Instantaneous engine power from fuel flow | [0, 250] | 1 / 555,400 | 1 | 605.4 | engine about 106 kW |
| Absolute engine load (%) | [0, 300] | 13 / 898,911 | 10 | 401.6-1204.7 (max 1712.5 in the master) | the existing records cap |

Open point (class A*): "Average fuel consumption (L/100 km) (week)": a running average; the 30 L/100 km bound I first tried excluded 425 samples in 2 drives that are plausible start-of-trip transients (30.07-30.6), and the raw maximum 18,724 is a divide-by-small-distance glitch. Needs a reviewed bound (proposal: hi 100 L/100 km) before use.

## Class B: flagged by the statistical tail rule, physically plausible, NO bound proposed
Catalyst temperature (518 C), fuel rail pressure (up to 39,990 kPa, a direct-injection rail), fuel mass flow (2.6 g/s), throttle position, spark advance angle, VCM motor power consumption (219.6 %: needs a decision whether above 100 % is a real state), water pump target duty, engine coolant PID minimum (-36 C once: a single-sample look is needed, ambient in the corpus does not go that low).

## Class C: composite or code channels (no interpretable physical unit)
`Fuel Group`, `Fuel_Group_1`, `SOC Group`, `Temp Group`, `Pressure Group`, `G04 Pressure and Turbo`, `G05 Throttle`, `G07 BMS Power Limits` carry packed or scaled group values; a bound needs the decoding rule first (M914 already holds the BMS composite cells).

## What the counts say about the dashboard
Class A touches at most 23 drives with single or few samples each, except the intake-air probe (-100 sentinel in 354 drives, 8 % of its samples). The records already work around the intake sentinel by a cap on the drive maximum (13 drives dropped); the sample-level rule would keep those 13 drives and remove only the stray samples. Whether any other aggregate that reads the intake-air or the pack-temperature channels moves is the inventory step of the milestone; it must be measured before any change.

## Owner decision (Andrii, in chat, 2026-12-18): "Approve class A. Classes B and C remain unbounded for now."
Class A rows are approved as written (SoC, the four pack temperature sensors, intake air temperature, pack voltage, max and min cell voltage, Available Charge Display, HV coolant temperature, output possible power, the two fuel-rate aliases, engine power from fuel flow, absolute engine load). The open point A* (weekly average fuel consumption) was not part of the table and is NOT approved: it still needs a reviewed bound. Classes B and C stay unbounded. Approval of the bounds is not approval to enforce them: enforcement still goes through the section 5c milestone (spec, Director review, blind audit, CHANGELOG); until then only SoC is enforced (M919).

## Decisions that were needed (owner or Director)
1. Approve the class A bounds as written, or change individual rows.
2. The weekly average fuel consumption bound (class A*).
3. Class B/C: confirm "no bound for now".
4. Whether co-timed channels at one glitch event are quarantined together (M919 Q3).
