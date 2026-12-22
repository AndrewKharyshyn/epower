## M201 (2026-08-31) — New analysis: cold-start thermal fuel penalty (August subset), closing Module O's deferred fuel-cost question

**Scope.** Builds the fuel-consumption sub-analysis that Module O
(`_thermal_warmup_lag`, M191) deliberately deferred: "The fuel-consumption
penalty is a separate August-subset analysis and is not computed here."
Uses Module H's (M192) August fuel-accumulator channel on cold-start drives
(coolant start <60 °C, warms past 70 °C) and DECOMPOSES the naive trip-level
penalty into a duty-cycle component (how much the ICE runs) and a combustion
component (how thirsty it is once running), each controlled for the confound
the other view ignores.

**Two reusable bugs found & fixed while prototyping.** (1) Index-alignment
trap: constructing the 1 Hz frame with `index=t` while component Series still
carried an integer RangeIndex silently reindexed everything to NaN — fixed by
using `.values` on every column (as Module H already does). (2)
`ffill(limit=5)` starved the coolant channel, which polls in a slower ~0.25 Hz
multiplex group (~4 s interval) distinct from the ~1.23 Hz core group
(accumulator/engine-rpm/load/SoC/speed) — fixed with `ffill(limit=15)`. A
third suspect (list- vs callable-form `usecols`) turned out to be the actual
root cause of one intermediate all-NaN result: the list form mis-parsed the
unicode `℃` coolant column name; the callable form (`lambda c: c in want`,
already Module H's convention) parses it correctly.

### What changed
- **`compute_summary_arrays.py`**: added `_thermal_fuel_penalty(dm,
  raw_loader, raw_dir)` + `_of_grid` helper + `_OF_*` constants, inserted
  before `_day_label_by_file` (immediately after the `_full_cell_case_study`
  block), wired `arrays['thermalFuelPenalty']` right after `fullCellCaseStudy`
  in the raw-module pass.
- **`xtrail_summary.jsx`**: added the `ThermalFuelPenalty()` component
  (Distribution tab, registered as a `Section` right after "Full-Cell Array
  Worked Examples", accent `#dc2626`): three headline KPIs (naive / duty-cycle
  / combustion ratios), a reconciliation callout, paired on-fraction bars by
  speed band (cold vs warm), a top-matched-cells table, and idle/trip-level
  detail. All figures bind to `S.thermalFuelPenalty.*`.
- **`build_html.js`**: `thermalFuelPenalty` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**:
  `125 → 126` keys.
- `drive_master.csv` MD5 unchanged; all other core files byte-identical.

### Method
August accumulator subset, **35 cold-start drives, 14 days** (Aug 12 – Aug 28,
2026). Four views:
1. **tripLevel (naive)** — within-drive warm-up-window vs warm-window
   L/100km, per-drive ratio. Confounded by driving regime (warm-up is
   early/low-speed/urban) and slightly by SoC banking (disclosed).
2. **combustionPenalty** — fuel per engine-ON second at a matched RPM×load
   operating point, cold vs warm; exposure-weighted by warm-state cell
   counts; day-clustered bootstrap (seed 42, 4000 draws).
3. **dutyCycle** — engine-ON fraction at matched road speed, cold vs warm;
   day-clustered bootstrap on the matched 20–40 km/h band.
4. **idle** — fuel L/h at standstill (<3 km/h), cold vs warm.

### Findings
- **tripLevel**: warm-up window 9.09 L/100km (IQR 7.64–14.27) vs warm window
  4.91 L/100km (IQR 4.13–5.51); per-drive ratio **median 2.14×** (IQR
  1.44–2.94). SoC drift during warm-up +1.2 pp (minor banking confound,
  disclosed).
- **combustionPenalty**: exposure-weighted ratio **1.073×**, 95% CI
  **[1.069, 1.10]**, resolved above unity, 8 matched RPM×load cells (rests
  largely on the best-populated cell, [1700,2200)×[25,50)). A modest
  cold-friction/enrichment effect.
- **dutyCycle**: ratio ranges 2.6× (idle-speed band) down to ~1.4× (highway);
  matched **20–40 km/h band ratio 1.91×**, 95% CI **[1.56, 2.47]** — the
  **dominant** mechanism: the series-hybrid runs the ICE nearly twice as much
  when cold.
- **idle**: 0.329 vs 0.106 L/h, ratio **3.11×**.
- **Reconciliation**: duty (1.91) × combustion (1.073) ≈ **2.05×**, close to
  the naive 2.14× trip-level ratio — the small remainder is driving-regime.
  Physically sensible, honest-null discipline maintained throughout (no
  effect inflated beyond what the matched comparison supports).

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**
  (`drive_master.csv` MD5 unchanged throughout).
- Production `_thermal_fuel_penalty` reproduced the standalone prototype
  exactly: n=35 drives / 14 days, trip ratio median 2.138, combustion 1.073
  (CI [1.069, 1.10]), duty 1.907 (CI [1.558, 2.467]), idle ratio 3.106.
- Isolation diff vs the pristine M200 baseline: **ADDED** `thermalFuelPenalty`
  key only (125→126 keys); **REMOVED** none; **CHANGED** none.
  `compute_summary_arrays.py` +292 lines / 0 deletions (module + one 8-line
  wiring block); `build_html.js` +1 line; `xtrail_summary.jsx` +108 lines / 0
  deletions across exactly 2 hunks (component definition + `Section`
  registration). All other core pipeline/JSX files byte-identical to
  pristine.
- Dashboard: build gates pass (M94 `REQUIRED_BLOCKS` incl.
  `thermalFuelPenalty`); jsdom **9 tabs / 52 buttons / 0 console errors**.

## M200 (2026-08-29) — New analysis: full-cell array worked examples (feasibility-review candidate S5, §2 case study) — §2 SEQUENCE COMPLETE

**Scope.** Ninth and final §2 module (after H, B, N, S, R, F, P, S3): candidate
**S5**, full-cell array worked examples — case study only, not a statistical
module. Corpus- and methodology-unchanged session; M119-v2 carried forward.

**Coverage note.** A header-column scan (properly redone after an earlier shell
bug produced a false 53-file match) confirms exactly **3** files carry the
individual per-cell array (`[BMS] Battery Cell #01 (V)`..`#80`), matching the
review's estimate precisely: `20260513_182950.csv` (80/80 columns present),
`20260515_075207.csv` (60/80), `20260511_185709.csv` (25/80). The header column
appears in far more files, but non-null coverage sufficient to reconstruct a
snapshot remains rare — this module deliberately stays within the reviewed
"worked examples" scope; a broader statistical successor is a separate,
undecided scope question.

### What changed
- **`compute_summary_arrays.py`**: added `_full_cell_case_study(dm, raw_loader,
  raw_dir)` + `_fcs_snapshot` helper + `_FCS_FILES` constant, inserted before
  `_day_label_by_file`, wired `arrays['fullCellCaseStudy']` after
  `auxLoadAmbient`.
- **`xtrail_summary.jsx`**: added the `FullCellCaseStudy()` component (Distribution
  tab, after `AuxLoadAmbient`, `Section` accent `#b45309`, CASE STUDY tag): a card
  per example (mean/min/max/spread/std, lowest-3/highest-3 cells), and the caveat
  block. All figures bind to `S.fullCellCaseStudy.*`.
- **`build_html.js`**: `fullCellCaseStudy` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `124 → 125` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_FCS_FILES`)
Each cell updates only a handful of times across an entire drive (slow round-robin
poll), so no single row has a full snapshot. Per file: resample to 1 s, forward-fill
(limit 90 s), take the timestamp with the highest cell completeness as the
RECONSTRUCTED snapshot (disclosed, not simultaneous). Report mean/min/max/spread/
std across the reconstructed cells and the 3 lowest/3 highest cells by number.

### Findings (3 worked examples)
- **`20260513_182950.csv`**: 80/80 cells reconstructed, SoC 62.5%. Mean 3.7385 V,
  spread **8.0 mV**, std 1.62 mV. Lowest: #32, #04, #18; highest: #07, #35, #37.
- **`20260515_075207.csv`**: 60/80 cells, SoC 73.5%. Mean 3.8675 V, spread
  **21.0 mV** (the widest of the three), std 4.87 mV.
- **`20260511_185709.csv`**: 25/80 cells. Mean 3.7098 V, spread **7.0 mV**, std
  1.49 mV.

**Reading (case study, not a corpus claim).** All three examples show tight
balance (spread ≤21 mV) across the observed SoC range, consistent with a
well-balanced pack. Illustrative only — three snapshots, not a statistical sample.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_full_cell_case_study` reproduced the standalone prototype exactly
  (80/60/25 cells; spreads 8.0/21.0/7.0 mV). Additive module; isolation diff vs the
  current pristine baseline (M198, from the interim save): **ADDED
  `['auxLoadAmbient','fullCellCaseStudy']` (the two modules built since that save);
  REMOVED none; CHANGED none.**
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### §2 (subset/exploratory) sequence status: COMPLETE
All nine §2 candidates (H, B, N, S, R, F, P, S3, S5) are now implemented,
corpus-verified, and dashboard-rendered across M192–M200, completing the entire
"implement now" (§1, M183–M191) + "subset/exploratory" (§2, M192–M200) program
from the feasibility review. Remaining review tiers: §3 (defer: Q, S4, seasonal-
cold-fuel) and §4 (reject: L, M, S2) — neither is scheduled for implementation.

## M199 (2026-08-29) — New analysis: HV aux/climate load vs ambient, extends standstillStats (feasibility-review candidate S3, §2 exploratory)

**Scope.** Eighth §2 module (after H, B, N, S, R, F, P): candidate **S3**, HV
aux/climate load proxy vs ambient — exploratory. Corpus- and methodology-unchanged
session; M119-v2 carried forward.

**NOTE — baseline advanced via interim save.** Between P and this module the
person performed an interim save, updating Project Knowledge to the M198 state.
`/mnt/project` (pristine) now reflects 123 keys through `baroCompensation`;
`drive_master.csv` MD5 `396d157…` and the CHANGELOG head (M198) confirm the save
landed cleanly. Isolation diffs from here compare against this new baseline.

### What changed
- **`compute_summary_arrays.py`**: added `_aux_load_ambient(dm, ambient_by_drive)`,
  inserted before `_day_label_by_file`, wired `arrays['auxLoadAmbient']` after
  `baroCompensation`. Reuses `standstill_draw_kw` from `drive_master` (M26,
  ens-unfiltered) paired with `ambientByDrive[file][0]` (drive-start ambient) — no
  raw pass needed.
- **`xtrail_summary.jsx`**: added the `AuxLoadAmbient()` component (Distribution
  tab, after `BaroCompensation`, `Section` accent `#ea580c`, EXPLORATORY tag): three
  KPI cards, a method `Callout`, the draw-by-ambient-band IQR chart, and the caveat
  block. All figures bind to `S.auxLoadAmbient.*`.
- **`build_html.js`**: `auxLoadAmbient` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `123 → 124` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_aux_load_ambient`)
Per-drive standstill draw (key-on, stationary median, `standstill_draw_kw`) paired
with drive-start ambient temperature. Spearman rank correlation (day-clustered
bootstrap, seed 42, 4000 draws); an OLS slope (kW/°C) reported as a descriptive
summary, not causal. Binned median/IQR by ambient band (10–15/15–20/20–25/25–30/
30–40 °C).

### Findings (215 drives, 50 days, ambient 11–38°C)
- **Spearman ρ = 0.64** (day-cluster bootstrap 95% CI [0.54, 0.72]) between ambient
  and standstill draw.
- **Monotonic rise above ~15°C**: 0.99 kW (15–20°C) → 1.22 (20–25) → 1.46 (25–30)
  → 1.91 kW (30–40°C). Slope 0.053 kW/°C (descriptive).
- The 10–15°C bin (n=8) is sparse and slightly elevated — consistent with cold-
  weather heating load, but too thin to characterise.

**Reading (descriptive, single-vehicle / ~single-driver, NO causality claim).**
Consistent with an AC-compressor climate-load proxy at the warm end, but there is
no HVAC state channel (compressor on/off, fan speed, setpoint), so the mechanism
cannot be confirmed — reported as correlation only. No sub-15°C data exists
(warm-season corpus); this characterises the warm end of the range.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_aux_load_ambient` reproduced the standalone prototype exactly
  (ρ=0.64, boot CI [0.54,0.72], slope 0.053, monotonic bins). Additive module;
  isolation diff vs the (advanced) pristine baseline: **ADDED `['auxLoadAmbient']`
  only; REMOVED none; CHANGED none.**
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the §2 sequence
**S5** (full-cell case study) — the final §2 candidate, closing the entire
feasibility-review "implement now" + subset/exploratory program.

## M198 (2026-08-29) — New analysis: barometric/air-density compensation, circularity-disclosed (feasibility-review candidate P, §2 exploratory)

**Scope.** Seventh §2 module (after H, B, N, S, R, F): candidate **P**, barometric/
air-density compensation — exploratory, circularity-disclosed. Corpus- and
methodology-unchanged session (290 drives, `drive_master.csv` MD5 `396d157…`
unchanged); M119-v2 carried forward.

### What changed
- **`compute_summary_arrays.py`**: added `_baro_compensation(dm, raw_loader,
  raw_dir)` + `_bc_aligned` helper + constants, inserted before
  `_day_label_by_file`, wired `arrays['baroCompensation']` after `energyShifting`.
  Reads sparse baro/MAP/MAF/RPM channels from raw, time-aligned. (A stale partial
  P block from an earlier interrupted attempt was found duplicated in the file and
  removed; the shipped source now has exactly one clean definition, verified against
  the regenerated arrays.)
- **`xtrail_summary.jsx`**: added the `BaroCompensation()` component (Distribution
  tab, after `EnergyShifting`, `Section` accent `#2563eb`, EXPLORATORY tag): three
  KPI cards, a method `Callout` leading with the circularity disclosure, the
  load-point MAF-by-baro IQR chart, and the caveat block. All figures bind to
  `S.baroCompensation.*`.
- **`build_html.js`**: `baroCompensation` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `122 → 123` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_BC_BARO`)
Sparse channels (baro/MAP/MAF/RPM) time-aligned by 1 s ffill (limit 30 s).
Circularity: residual boost−(MAP−baro)/100 (median/std, frac |resid|<0.05 bar).
Baro range overall and at the load-point (rpm 1800–2200). Air-density compensation
test: MAF (air mass) at the load-point by baro bin + rank correlation — baro-
invariant MAF ⇒ compensated. Boost is NOT used as an outcome (circular).

### Findings (218 files, 55 days)
- **Circularity confirmed**: calc-boost = (MAP−baro)/100 to within sensor noise
  (residual median 0.0 bar, std 0.0023, |resid|<0.05 for 100% of samples) — boost
  is gauge pressure and cannot test baro compensation.
- **Baro range**: 92–101 kPa overall (9 kPa, ~756 m altitude-equivalent), but only
  98–101 kPa (3 kPa, ~252 m) at the load-point.
- **Load-point air mass is near-constant across baro**: MAF 18.84 g/s (98–100 kPa)
  vs 18.66 g/s (100–103 kPa), span 0.18 g/s, rank corr −0.30 — consistent with the
  engine holding a fixed air-mass operating point (density-compensated).

**Reading (descriptive, single-vehicle / ~single-driver).** The firm result is the
circularity disclosure. The compensation signal — near-invariant load-point air mass
— is suggestive but under-powered: the barometric range at the load-point is narrow,
so this is exploratory, not conclusive. Flat terrain; baro is weather-driven.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_baro_compensation` reproduced the standalone prototype (circularity
  residual 0.0/0.0023; baro 9 kPa overall / 3 kPa load-point; MAF span 0.18 g/s;
  corr −0.30). Additive module; FINAL isolation diff vs pristine: **ADDED the
  fifteen prior new keys plus `baroCompensation`; REMOVED none; CHANGED none.**
  `energyUncertaintyMC`/`crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the §2 sequence
**S3** (aux-load vs ambient), then **S5** (full-cell case study) — the last two §2
candidates.

## M197 (2026-08-29) — New analysis: energy-shifting behaviour (feasibility-review candidate F, §2 exploratory; no acoustic claim)

**Scope.** Sixth §2 module (after H, B, N, S, R): candidate **F**, energy-shifting
behaviour — exploratory, no acoustic claim. Corpus- and methodology-unchanged
session (290 drives, `drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried.

### What changed
- **`compute_summary_arrays.py`**: added `_energy_shifting(dm, raw_loader,
  frame_loader)` + `_esh_grid` helper + constants, inserted before
  `_day_label_by_file`, wired `arrays['energyShifting']` after `highSocRegen`.
- **`xtrail_summary.jsx`**: added the `EnergyShifting()` component (Distribution tab,
  after `HighSocRegen`, `Section` accent `#7c3aed`, EXPLORATORY tag): three KPI
  cards, a key-finding `Callout`, a dual chart (engine-on bars + net battery kW
  line vs speed), and the caveat block. All figures bind to `S.energyShifting.*`.
- **`build_html.js`**: `energyShifting` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `121 → 122` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_ESH_COLS`)
Per-drive 1 Hz grid (speed via M167 priority). Per speed bin: engine-on fraction
(rpm>400), per-drive median/IQR with a day-clustered bootstrap (seed 42, 4000 draws)
at low speed; and pooled median NET battery power p=(-I)·V (M11, discharge-positive).

### Findings (288 drives, 70 days)
- **Engine-on fraction rises monotonically** with speed: ~1% (0–5 km/h) → 8%
  (5–15) → 37% (30–50) → 61% (50–70) → 93% (90–110) → 98% (110+). At 5–15 km/h the
  engine is off ~92% of the time (day-cluster bootstrap CI [0.061, 0.104] engine-on).
- **Net battery flow flips sign**: net discharge below 50 km/h (+1.7 kW at 5–15,
  buffer supplying electric driving), net **charge at 50–70 km/h** (−0.76 kW,
  engine banking energy at its load-point), then discharge again at the highest
  speeds (+0.82 kW, demand exceeding generator output).

**Reading (descriptive, single-vehicle / ~single-driver).** Energy is shifted:
banked into the buffer where the engine runs with headroom (mid-speed) and spent to
run electric at low speed. This is the power-buffer used as a time-shifter of
generator energy across the speed range. NO acoustic claim is made — there is no
microphone, and whether the shifting is efficiency-, demand- or noise-motivated is
not identifiable.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_energy_shifting` reproduced the standalone prototype exactly
  (engine-on 1%→98%; net kW +1.7 low / −0.76 charge band). Additive module; FINAL
  isolation diff vs pristine: **ADDED the fourteen prior new keys plus
  `energyShifting`; REMOVED none; CHANGED none.** `energyUncertaintyMC`/
  `crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the §2 sequence
**P** (barometric/air-density compensation, circularity-disclosed), then **S3**
(aux-load vs ambient), **S5** (full-cell case study) — the last three §2 candidates.

## M196 (2026-08-29) — New analysis: high-SoC regen reduction (feasibility-review candidate R, §2 thin)

**Scope.** Fifth §2 module (after H, B, N, S): candidate **R**, high-SoC regen
reduction — flagged thin by the review. Corpus- and methodology-unchanged session
(290 drives, `drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried forward.

### What changed
- **`compute_summary_arrays.py`**: added `_high_soc_regen(dm, frame_loader)` +
  `_hr_grid` helper + constants, inserted before `_day_label_by_file`, wired
  `arrays['highSocRegen']` after `vgtAirPath`.
- **`xtrail_summary.jsx`**: added the `HighSocRegen()` component (Distribution tab,
  after `VgtAirPath`, `Section` accent `#16a34a`, THIN tag): three KPI cards, a
  method `Callout`, the p95/median regen-envelope-vs-SoC curve, and the caveat
  block. All figures bind to `S.highSocRegen.*`.
- **`build_html.js`**: `highSocRegen` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `120 → 121` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_HR_I`)
Regen samples = charge power I·V/1000 kW in (1, 120) kW (cap drops sensor glitches,
e.g. a 374 kW spike). Envelope = median/p95/p99 charge kW per SoC bin (≥50 samples).
The p95/p99 envelope (not the mean) is used because regen magnitude is set by decel
intensity, not SoC — the envelope is the allowed ceiling. High-SoC reduction = drop
in p95 from the peak bin to the mean of bins at SoC≥69%. Day-clustered bootstrap
(seed 42, 4000 draws) on the peak-bin and top-bin p95.

### Findings (193,689 regen samples; 72k above SoC 66%, 34k above 69%, max 88%)
- The regen p95 envelope is **dome-shaped**: rises from ~20 kW at 40–50% SoC to a
  **peak of 36.1 kW at 60–63%** (day-cluster bootstrap 95% CI [34.9, 36.9]), then
  declines to **~30.9 kW above 69%** (top-bin CI [29.8, 31.9]).
- **High-SoC reduction 14.3%** from the peak; the peak-bin and top-bin CIs do not
  overlap, so the taper is statistically distinguishable — but modest.

**Reading (descriptive, single-vehicle / ~single-driver).** A real but thin high-SoC
charge-acceptance taper (~14%), not a hard cutoff. Consistent with mild BMS charge
limiting near the top of the operating band; confounded by how driving is
distributed across SoC, so reported descriptively, not as a BMS-strategy claim.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_high_soc_regen` reproduced the standalone prototype exactly (peak
  36.06 kW @ 60–63%; high-SoC 30.89 kW; 14.3% reduction; CIs [34.9,36.9] vs
  [29.8,31.9]). Additive module; FINAL isolation diff vs pristine: **ADDED the
  thirteen prior new keys plus `highSocRegen`; REMOVED none; CHANGED none.**
  `energyUncertaintyMC`/`crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the §2 sequence
**F** (energy-shifting behaviour, no acoustic claims), then **P** (baro compensation,
circularity-disclosed), **S3** (aux-load vs ambient), **S5** (full-cell case study).

## M195 (2026-08-29) — New analysis: VGT-A command tracking + air-path map (feasibility-review candidate S, §2 subset; absorbs S6)

**Scope.** Fourth §2 module (after H, B, N): candidate **S**, VGT-A command tracking
+ air-path operating map — subset; absorbs S6 (generator air-path MAF/AFR/throttle).
Corpus- and methodology-unchanged session (290 drives, `drive_master.csv` MD5
`396d157…` unchanged); M119-v2 carried forward.

### What changed
- **`compute_summary_arrays.py`**: added `_vgt_airpath(dm, raw_loader, raw_dir)` +
  `_vgt_drive` helper + constants, inserted before `_day_label_by_file`, wired
  `arrays['vgtAirPath']` after `cellSpreadRelaxation`. Reads the sparse VGT/MAF/AFR
  channels directly from raw (not in the slim cache).
- **`xtrail_summary.jsx`**: added the `VgtAirPath()` component (Distribution tab,
  after `CellSpreadRelaxation`, `Section` accent `#0891b2`, SUBSET tag): three KPI
  cards, a key-finding `Callout`, the air-path operating-map table (boost/RPM/MAF/
  AFR by VGT position), and the caveat block. All figures bind to `S.vgtAirPath.*`.
- **`build_html.js`**: `vgtAirPath` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `119 → 120` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_VGT_CMD`)
Subset: files with real VGT-A actual variation (std>0.5). Commanded & actual VGT-A
are co-sampled → static tracking error = actual−command. All channels resampled to
1 s and ffilled (limit 60 s) to align the sparse multiplex groups, then restricted
to engine-on (rpm>400) — VGT is only actively controlled when running (at rest
cmd==act==parked would inflate tracking). Tracking error median/IQR overall and by
commanded-position bin; day-clustered bootstrap (seed 42, 4000 draws) on |error|.
Air-path operating map: median boost/RPM/MAF/AFR by actual-position bin. Hysteresis
(error by command direction) is EXPLORATORY. A-only: VGT-B actual absent.

### Findings (54 files, 14 days, 25,794 engine-on paired samples)
- **VGT-A tracks command to the sensor resolution**: median error 0.0%, |error|
  0.39% (day-cluster bootstrap 95% CI [0.2, 0.39]) — one 0.39% quantization step,
  i.e. near-perfect closed-loop tracking.
- **Consistent ~0.4% directional hysteresis** (one step): rising command → actual
  −0.39%, falling → +0.39% — the actual trails the command direction (exploratory).
- **Air-path operating map**: engine runs at the ~2000-rpm load-point (MAF ~18–19
  g/s) with higher-airflow excursions (MAF ~28 g/s at the 40–60% VGT / 2591-rpm
  band); **AFR stays stoichiometric (~14.7) across the entire envelope** — the
  generator runs closed-loop, air flow scaling with demand.

**Reading (descriptive, single-vehicle / ~single-driver).** The turbo air path is a
tightly-controlled, stoichiometric closed loop around the generator load-point:
faithful actuator tracking, minimal hysteresis, constant AFR. Nothing about the
air path departs from a well-behaved generator operating at its efficient point.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_vgt_airpath` reproduced the standalone prototype exactly (54 files;
  |error| 0.39%, boot CI [0.2,0.39]; AFR ~14.7 across the map). Additive module;
  FINAL isolation diff vs pristine: **ADDED the twelve prior new keys plus
  `vgtAirPath`; REMOVED none; CHANGED none.** `energyUncertaintyMC`/`crossVehicle`
  preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Subset caveats (displayed)
54 files with real VGT-A variation, 14 days; sparse-poll secondary channels aligned
by 1 s ffill; the ±0.39% error/hysteresis is one actuator sensor step (tracking at
the resolution limit, hysteresis exploratory); A-side only. Do not generalise timing.

### Next in the §2 sequence
**R** (high-SoC regen reduction — flagged thin), then **F**, **P**, **S3**, **S5**.

## M194 (2026-08-29) — New analysis: cell-spread transient/relaxation (feasibility-review candidate N, §2 exploratory)

**Scope.** Third §2 module (after H, B): candidate **N**, cell-spread transient/
relaxation on the max/min channel — exploratory. Corpus- and methodology-unchanged
session (290 drives, `drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried.

**Why new, ≠ cellHealthTrend.** `cellHealthTrend` is a long-term unloaded LEVEL/
trend (degradation). N is the within-event transient/relaxation: how the max−min
spread widens under load and relaxes at rest. Uses the max/min cell-voltage channel
(97.6% coverage, already in the slim cache — no schema bump). No cell diagnosis.

### What changed
- **`compute_summary_arrays.py`**: added `_cell_spread_relaxation(dm, frame_loader)`
  + `_csr_grid` helper + constants, inserted before `_day_label_by_file`, wired
  `arrays['cellSpreadRelaxation']` after `handoffSequence`.
- **`xtrail_summary.jsx`**: added the `CellSpreadRelaxation()` component (Distribution
  tab, after `HandoffSequence`, `Section` accent `#2563eb`, EXPLORATORY tag): three
  KPI cards, a method `Callout`, a loaded-vs-relaxed spread bar, and the caveat
  block. All figures bind to `S.cellSpreadRelaxation.*`.
- **`build_html.js`**: `cellSpreadRelaxation` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `118 → 119` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_CSR_MAXV`)
Rest window = |I|<5 A sustained ≥5 s, immediately preceded by a loaded period (mean
|I|≥20 A over the prior 3 s). Per window: spread (max−min)·1000 mV at load-off, the
rest asymptote (median of the last ≤5 s), the relaxation magnitude (onset−asymptote)
and half-time (first second below onset−0.5·magnitude, only for >1 mV relaxations).
Median/IQR over rest windows; day-clustered bootstrap (seed 42, 4000 draws) on the
magnitude. Exploratory; sub-5 s relaxation not resolvable at this cadence.

### Findings (277 drives, 544 rest windows, 59 days) — small-effect / near-null
- **Spread at load-off 11 mV** (IQR 9–13.5); **rest asymptote 10 mV** (IQR 8–12).
- **Relaxation magnitude 1 mV** (IQR −0.5 to 3; day-cluster bootstrap CI [1.0, 1.5]);
  52.9% of rests exceed 1 mV.
- The observed relaxation half-time (~1–2 s) sits below the ~1.3 Hz resolvable floor,
  so the ≥5 s relaxation dynamics the analysis targets are essentially absent.

**Reading (descriptive, single-vehicle / ~single-driver).** The max−min spread is a
stable ~10 mV baseline (cell manufacturing/SoC variation); load adds only ~1 mV that
relaxes almost immediately. The shallow-cycled buffer barely stresses the cells —
consistent with the power-buffer picture — reported honestly as a small-effect
result, NOT a cell-health diagnosis.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_cell_spread_relaxation` reproduced the standalone prototype exactly
  (11/10/1 mV; boot CI [1.0,1.5]; 52.9%). Additive module; FINAL isolation diff vs
  pristine: **ADDED the eleven prior new keys plus `cellSpreadRelaxation`; REMOVED
  none; CHANGED none.** `energyUncertaintyMC`/`crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the §2 sequence
**S** (VGT-A command tracking + air-path maps), then **R**, **F**, **P**, **S3**,
**S5** — several are thin/exploratory; each channel will be confirmed before build,
and reclassified honestly if too thin to support a real finding.

## M193 (2026-08-29) — New analysis: battery→engine/turbo handoff sequence, extends M116/M118 (feasibility-review candidate B, §2 coarse)

**Scope.** Second §2 module (after H): candidate **B**, battery→engine/turbo handoff
sequence, coarse timing. Corpus- and methodology-unchanged session (290 drives,
`drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried forward.

**Extends M116/M118.** M116 detects the engine start; M118 measures the ramp latency
to the load-point. B adds the full multi-signal ORDERING at each handoff (battery-
discharge peak, engine start, load-point reached, boost onset, discharge
relaxation), reusing `_engine_start_triggers` verbatim for the handoff set.

### What changed
- **`compute_summary_arrays.py`**: added `_handoff_sequence(dm, frame_loader)` +
  `_hs_grid` helper + constants, inserted before `_day_label_by_file`, wired
  `arrays['handoffSequence']` after `socBalancedFuel`.
- **`xtrail_summary.jsx`**: added the `HandoffSequence()` component (Distribution
  tab, after `SocBalancedFuel`, `Section` accent `#7c3aed`): the median handoff
  timeline SVG, three-line intro, a key-finding `Callout`, and two panels (coarse
  lags; modal orderings). All figures bind to `S.handoffSequence.*`.
- **`build_html.js`**: `handoffSequence` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `117 → 118` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_HS_RPM`)
Handoff = canonical engine start. Around each t0, coarse event times on a 1 Hz grid:
battery-discharge peak (argmax p=(-I)·V over [t0−8,t0+30]); load-point reached
(first rpm≥1400 at/after t0); boost onset (first boost≥0.10 bar); discharge
relaxation (first drop below half the discharge peak). Per-event coarse lag vs t0
(median/IQR), the modal event ORDERING, and day-clustered bootstrap (seed 42, 4000
draws) on the load-point and boost-onset lags. COARSE ONLY: ordering to ~±1–2 s;
t10/t50/t90 below the ~1.3 Hz cadence floor and NOT reported.

### Findings (4,818 handoffs, boost in 53.5%, 67 days)
- **Coarse lags vs engine start:** battery-discharge peak **−0.8 s** (before the
  start), load-point **+0.5 s** (bootstrap CI [0.5, 0.5]), boost onset **+1.6 s**
  (CI [1.5, 1.7]), discharge relaxation **+0.7 s**.
- **Modal ordering** (19.0%): battery peak → engine start → load-point → discharge
  relax; with boost inserted after load-point when present (next most common).
- The buffer moves first (discharge peaks ~0.8 s before the engine starts), the
  engine reaches the load-point in ~0.5 s, boost builds by ~1.6 s, and the battery
  relaxes as the generator assumes the load.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** The
handoff is the power-buffer signature in miniature: the pack covers the instantaneous
demand transient first, the generator is recruited and reaches its load-point within
~0.5 s, and the buffer is relieved once the engine carries the load — the whole
handoff completing in ~1–2 s.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_handoff_sequence` reproduced the standalone prototype exactly (4,818
  handoffs; lags −0.8/+0.5/+1.6/+0.7 s; modal ordering 19.0%). Additive module;
  FINAL isolation diff vs pristine: **ADDED the ten prior new keys plus
  `handoffSequence`; REMOVED none; CHANGED none.** `energyUncertaintyMC`/
  `crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the §2 sequence
**N** (cell-spread ≥5 s relaxation, max/min channel), then **S**, **R**, **F**,
**P**, **S3**, **S5**.

## M192 (2026-08-29) — New analysis: SoC-balanced fuel economy (feasibility-review candidate H, §2 subset) — first §2 module

**Scope.** First §2 (subset/exploratory) module after the tier-1 sequence:
candidate **H**, SoC-balanced fuel economy on the August accumulator subset.
Corpus- and methodology-unchanged session (290 drives, `drive_master.csv` MD5
`396d157…` unchanged); M119-v2 carried forward.

**Why.** Raw trip L/100 km is confounded by SoC drift: a trip ending lower-SoC
borrowed buffer energy (flattering economy); one ending higher-SoC spent fuel
charging the buffer. H corrects this with a physical energy-equivalence.

### What changed
- **`compute_summary_arrays.py`**: added `_soc_balanced_fuel(dm, raw_loader,
  raw_dir)` + `_hf_perdrive` helper + constants, inserted before
  `_day_label_by_file`, wired `arrays['socBalancedFuel']` into the raw block after
  `thermalWarmupLag`. Reads the used-fuel accumulator `Використане паливо (L)`
  directly from raw (not in the slim cache) via `raw_loader` (with a `raw_dir`
  fallback; local `import os` so the fallback is robust).
- **`xtrail_summary.jsx`**: added the `SocBalancedFuel()` component (Distribution
  tab, after `ThermalWarmupLag`, `Section` accent `#16a34a`): three KPI cards, a
  key-finding `Callout`, a raw-vs-balanced fleet bar comparison, and two panels
  (η-sensitivity; charge-balancing regression). All figures bind to
  `S.socBalancedFuel.*`.
- **`build_html.js`**: `socBalancedFuel` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `116 → 117` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical to M191 state.

### Method (see the block comment above `_HF_FUEL`)
August accumulator subset: drives carrying the monotonic used-fuel accumulator;
trip fuel = accumulator delta, distance = speed integral, ΔSoC = end−start. Raw
L/100 km is SoC-balanced by subtracting the fuel-equivalent of the net battery-
energy change: ΔFuel = ΔE/(η·LHV), ΔE = ΔSoC/100·CAP_KWH (CAP=2.1 kWh,
verified:false), swept over η ∈ {0.25,0.30,0.35} (LHV 8.9 kWh/L), headline η=0.30.
Day-clustered bootstrap (seed 42, 4000 draws) on the balanced fleet economy. A
charge-balancing regression (fuel ~ dist + ΔE) is reported as a descriptive
cross-check only — the ΔE coefficient is NOT identifiable (2.1 kWh buffer → tiny
per-trip energy variance), so no generator efficiency is claimed.

### Findings (55 accumulator drives, 15 days, 2026-08-12→08-28, 796.9 km, 42.07 L)
- **Raw fleet economy 5.28 L/100 km** (distance-weighted; per-trip median 5.47,
  IQR 4.8–7.2).
- **SoC-balanced fleet economy 5.13 L/100 km** (η=0.30; day-cluster bootstrap 95%
  CI [4.91, 5.36]); robust to η (5.10 / 5.13 / 5.15 at η 0.25/0.30/0.35).
- **The SoC correction is small (−0.15 L/100 km, ~3%)** — because the 2.1 kWh
  buffer holds <0.1 L of fuel-equivalent, its charge state cannot materially move
  the fuel accounting. Per-trip the correction matters only for short high-drift
  outliers (|Δ| median 0.27, p95 ~2.5 L/100 km).
- ΔSoC per trip median +3 pp (range −14 to +17) — net trips ended slightly
  higher-SoC, so balancing lowers economy.
- Regression (R²=0.95, descriptive): per-trip fixed fuel 0.10 L (15% of a typical
  trip — the cold-start/idle overhead, a bigger per-trip factor than SoC drift),
  SoC-neutral marginal economy 4.56 L/100 km; ΔE coefficient not identifiable.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** SoC-
balancing — which materially shifts economy for large-pack plug-in hybrids — is
nearly immaterial here (≈3%). That the pack is too small for its charge state to
distort fuel accounting is itself a power-buffer (not energy-reservoir)
confirmation.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_soc_balanced_fuel` reproduced the standalone prototype exactly
  (raw 5.28, balanced 5.13, boot CI [4.91,5.36], regression intercept 0.10 /
  marginal 4.56 / R²=0.95). Additive module; FINAL isolation diff vs pristine:
  **ADDED the nine tier-1 keys plus `socBalancedFuel`; REMOVED none; CHANGED none.**
  `energyUncertaintyMC`/`crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Subset caveats (displayed)
Single month, urban-dominated (no pure-highway fuel), summer (no seasonal-cold
penalty). CAP_KWH unverified; η assumed and swept; ΔE regression coefficient not
identifiable. Do not generalise to the full corpus.

### Next in the §2 sequence
**B** (handoff sequence, coarse timing), then **N**, **S**, **R**, **F**, **P**,
**S3**, **S5**.

## M191 (2026-08-29) — New analysis: coolant/oil warm-up + coolant–oil lag, extends warmupCurve (feasibility-review candidate O-thermal) — tier-1 sequence COMPLETE

**Scope.** Ninth and final module of the tier-1 "implement now" sequence (after D,
A, C, I, J, E, G, K): candidate **O-thermal**, coolant/oil warm-up + coolant–oil
lag. Corpus- and methodology-unchanged session (290 drives, `drive_master.csv` MD5
`396d157…` unchanged); M119-v2 carried forward.

**Extends warmupCurve.** warmupCurve (M31/M86) is distance-domain COOLANT rise only.
O adds the engine OIL warm-up trajectory and the coolant–oil thermal lag, in the
time domain, on cold-start drives. Oil (more thermal mass, indirect heating) lags
the coolant. The fuel-penalty part (Aug-only subset) and emissions (uninstrumented)
are explicitly NOT computed here, per the review's O tiering.

### What changed
- **`drive_raw_cache.py`**: `SCHEMA_VERSION` 6 → 7; added the engine oil-temperature
  channel `Температура олії у двигуні (℃)` to `SLIM_COLS` (~96% corpus coverage,
  reusable by later thermal work). Cache rebuilt from scratch (290 entries, 61 s).
  Same superset-add pattern as M167 (v4→v5) and M184 (v5→v6).
- **`compute_summary_arrays.py`**: added `_thermal_warmup_lag(dm, frame_loader)` +
  `_twl_grid`/`_twl_time_to` helpers + constants, inserted before
  `_day_label_by_file`, wired `arrays['thermalWarmupLag']` after
  `engineStateMachine`.
- **`xtrail_summary.jsx`**: added the `ThermalWarmupLag()` component (Distribution
  tab, after `EngineStateMachine`, `Section` accent `#ea580c`): three KPI cards, a
  key-finding `Callout`, the paired coolant/oil warm-up-curve SVG with the 70 °C
  reference, and two summary panels (time-to-threshold; lag & offset). All figures
  bind to `S.thermalWarmupLag.*`.
- **`build_html.js`**: `thermalWarmupLag` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `115 → 116` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical.

### Method (see the block comment above `_TWL_COOL`)
Cold-start drives (coolant start <60 °C). Per drive on a 1 Hz grid: time from start
for coolant and oil to cross 60/70/80 °C; coolant→oil lag = oil_t70 − coolant_t70;
steady-state offset = median(coolant − oil) once coolant≥80 °C; paired warm-up
curves (median temp by time-from-start bin). Medians/IQR over cold-start drives;
day-clustered bootstrap (seed 42, 4000 draws) on the lag.

### Findings (173 cold-start drives of 279; 172 with oil temp; 67 days)
- **Coolant → 70 °C in 262 s** (IQR 180–376); **80 °C in 337 s**.
- **Oil → 70 °C in 600 s** (IQR 436–886); **80 °C in 1060 s** (~18 min) — far slower.
- **Coolant–oil lag to 70 °C = 305 s** (~5 min; day-cluster bootstrap 95% CI
  [250, 382]) — oil trails coolant by ~5 minutes.
- **Steady-state coolant–oil offset 9 °C** (IQR 5–15) — oil runs cooler even once warm.
- Warm-up curves: both start ~36–38 °C; coolant reaches 80 °C by ~420–600 s while
  oil is still ~61 °C there, only nearing 76 °C by 600–900 s.

**Reading (descriptive, single-vehicle / ~single-driver).** The coolant gauge reads
"warm" while the oil is still climbing for several more minutes; the engine is not
fully thermally settled until well into a trip — the thermal basis for the
short-trip penalty (and, on the August fuel subset, its economic cost). No sub-15 °C
ambient data exists, so this characterises warm-season cold-starts only.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_thermal_warmup_lag` reproduced the standalone prototype exactly
  (173 cold starts; coolant/oil t70 262/600 s; lag 305 s; offset 9 °C).
- **Schema-v7 non-perturbation verified**: an existing slim-cache-derived key,
  `lowSpeedDissipation`, recomputes byte-identical to the pristine shipped value
  under the v7 cache, and `crawlStopGo` reproduces its FINAL value — confirming the
  oil-column add changes no existing computed value (the same superset-safety M184
  established via a completed full control build). Full end-to-end build hits the
  documented OOM ceiling (M148), so the module is generated via the production
  function and spliced. FINAL isolation diff vs pristine: **ADDED
  `['crawlStopGo','accelDecelEnvelopes','rpmSpeedSync','engineStartContext',
  'bufferDebtRecovery','drivingStateTaxonomy','departureArrival','engineStateMachine',
  'thermalWarmupLag']` (all nine tier-1 modules from this session); REMOVED none;
  CHANGED none.** `energyUncertaintyMC`/`crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Tier-1 sequence status
**COMPLETE.** All nine "implement now" candidates (D, A, C, I, J, E, G, K,
O-thermal) are implemented, corpus-verified, isolation-verified and dashboard-
rendered across M183–M191. Remaining feasibility-review work is the §2 subset/
exploratory tier (H, B, N, S, R, F, …) and the flagged follow-ups: hand-validation
of the engine-start context labels (I), and the O fuel-penalty August-subset
sub-analysis.

## M190 (2026-08-29) — New analysis: engine operating-point state machine, extends rpmDistribution + M118 (feasibility-review candidate K)

**Scope.** Eighth module of the tier-1 sequence (after D, A, C, I, J, E, G):
candidate **K**, engine operating-point state machine. Corpus- and methodology-
unchanged session (290 drives, `drive_master.csv` MD5 `396d157…` unchanged);
M119-v2 carried forward.

**Extends, ≠ duplicate.** `rpmDistribution` (M82) is RPM occupancy only; M118 is
start-dwell only. K adds the full operating-point state machine: per-state dwell,
entry rate, the transition matrix and per-state buffer power across all engine time.

### What changed
- **`compute_summary_arrays.py`**: added `_engine_state_machine(dm, raw_loader,
  frame_loader)` + `_esm_grid`/`_esm_classify` helpers + constants, inserted before
  `_day_label_by_file`, wired `arrays['engineStateMachine']` after
  `departureArrival`.
- **`xtrail_summary.jsx`**: added the `EngineStateMachine()` component (Distribution
  tab, after `DepartureArrival`, `Section` accent `#7c3aed`): three KPI cards, a
  key-finding `Callout`, the 5×5 transition heatmap, a per-state table
  (occupancy/dwell/battery kW with the RPM band), and the caveat block. All figures
  bind to `S.engineStateMachine.*`.
- **`build_html.js`**: `engineStateMachine` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `114 → 115` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical to M189 state.

### Method (see the block comment above `_ESM_COLS`)
Per-second operating-point state on a 1 Hz grid: off rpm<400; low 400–1400;
loadPoint 1400–2300 (the OEM-nominal ~2000-rpm generator load-point — NOT a measured
BSFC optimum, no efficiency claim); mid 2300–3200; high ≥3200. Per drive: occupancy,
within-drive first-order transitions (t→t+1), per-state dwell run-lengths, per-state
entry counts and per-state battery kW (p=(-I)·V, M11). Occupancy is per-drive
median/IQR with a day-clustered bootstrap (seed 42, 4000 draws); dwell, entry rate
(per engine-on hour), battery kW and the transition matrix are pooled.

### Findings (289 drives, 67.9 engine-on hours, 71 days)
- **Engine off 67% of the time** (self-transition 0.979); when running it sits
  overwhelmingly at the **load-point (30% occupancy, dwell 8 s, self-transition
  0.944)** — a clear attractor entered **162×/engine-hour**, the most-entered state.
- The engine jumps **off→loadPoint directly**; the "low" band is a 1 s transient
  (self-transition 0.393) it passes through on the ramp.
- Excursions to mid/high are brief (dwell 3–4 s) and fall back to the load-point
  (mid→loadPoint 0.121).
- **Per-state battery power:** off **+1.85 kW** (buffer supplying), load-point
  **−4.22 kW** (generator refilling), low **−8.54 kW** (hard charge during ramp),
  mid **+3.05**, high **+2.64 kW** (demand outruns the running generator).

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** The
off↔load-point cycle IS the buffer's charge/discharge cycle at the engine level: off
→ the pack supplies; load-point → the generator refills the pack; brief high-rpm
excursions when demand outruns the running generator. The engine behaves as a
bang-bang generator around a single load-point, exactly as a power-buffer (not
energy-reservoir) architecture implies.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_engine_state_machine` reproduced the standalone prototype exactly
  (289 drives; off/loadPoint occupancy 0.674/0.298; identical dwell, entry rates and
  transition matrix). Full end-to-end control build hits the documented OOM ceiling
  (M148); module is strictly additive and the schema-v6 cache was proven byte-
  identical-reproducing in M184's completed control build, so the payload was
  generated via the production function and spliced. FINAL isolation diff vs
  pristine: **ADDED `['crawlStopGo','accelDecelEnvelopes','rpmSpeedSync',
  'engineStartContext','bufferDebtRecovery','drivingStateTaxonomy','departureArrival',
  'engineStateMachine']` (this session's eight modules); REMOVED none; CHANGED
  none.** `energyUncertaintyMC`/`crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the sequence
**O-thermal** (coolant/oil warm-up + coolant–oil lag, extends warmupCurve) — the
final tier-1 module.

## M189 (2026-08-29) — New analysis: departure/arrival vs matched mid-trip (feasibility-review candidate G)

**Scope.** Seventh module of the tier-1 sequence (after D, A, C, I, J, E): candidate
**G**, departure/arrival behaviour. Corpus- and methodology-unchanged session
(290 drives, `drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried forward.

**Why new.** No prior block contrasts trip boundaries against the steady middle;
`shortTripWarmup` touches departure warm-up once, arrival never.

### What changed
- **`compute_summary_arrays.py`**: added `_departure_arrival(dm, frame_loader)` +
  `_da_grid`/`_da_wmetrics`/`_da_speed_matched` helpers + constants, inserted before
  `_day_label_by_file`, wired `arrays['departureArrival']` after
  `drivingStateTaxonomy`.
- **`xtrail_summary.jsx`**: added the `DepartureArrival()` component (Distribution
  tab, after `DrivingStateTaxonomy`, `Section` accent `#ea580c`): three KPI cards,
  a key-finding `Callout`, dep/mid/arr triple bars for the confound-free channels
  (coolant, SoC), the speed-matched control panel, and the caveat block. All figures
  bind to `S.departureArrival.*`.
- **`build_html.js`**: `departureArrival` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `113 → 114` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical to M188 state.

### Method (see the block comment above `_DA_COLS`)
Within-drive paired windows of W=60 s on drives ≥240 s: departure (first W),
midtrip (centre W), arrival (last W), non-overlapping. Per window: median battery kW
(p=(-I)·V, M11), engine-on fraction (rpm>400), mean SoC/speed/coolant, canonical
start count. Boundary-vs-mid reported as within-drive paired deltas (each drive its
own control). **Boundary windows are low-speed by construction**, confounding
engine-on/battery-kW; for those a SPEED-MATCHED control uses mid-third seconds within
the boundary window's [p10,p90] speed band. SoC and coolant are not speed-driven, so
their departure deltas are the confound-free headlines (day-clustered bootstrap, seed
42, 4000 draws). Time-normalised (GPS-free, corpus-wide).

### Findings (275 drives, 71 days)
- **Departure is cold: coolant −25.6 °C vs mid-trip** (day-cluster bootstrap 95% CI
  [−28.3, −20.8]) — the cold-start signature (departure 51 °C vs mid 83 °C).
- **Departure starts with a depleted buffer: SoC −4.5 pp vs mid** (CI [−6.0, −3.3])
  (departure 57.8% vs mid 62.7%); the trip refills the buffer to its operating band.
- **Arrival is indistinguishable from mid-trip** in coolant (+1.5 °C) and SoC
  (−0.8 pp) — arrival is just a low-speed slice, not a distinct state.
- **The apparent "engine off at boundaries" is entirely a speed artifact**: the
  speed-matched departure engine-on delta is 0.0 (IQR −0.06–0) and arrival 0.0 — once
  speed is matched, the engine-on difference vanishes. A small residual remains: at
  matched speed, departure draws +0.78 kW more battery power (cold-start accessory
  load).

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** Each trip
departs cold and buffer-depleted and is spent warming the engine and refilling the
buffer to its operating band; by mid-trip and arrival the buffer sits in-band. The
boundary engine-on difference is kinematic (low speed), not a distinct control mode —
a clean negative result the speed-matched control establishes.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_departure_arrival` reproduced the standalone prototype exactly.
  Full end-to-end control build hits the documented OOM ceiling (M148); module is
  strictly additive and the schema-v6 cache was proven byte-identical-reproducing in
  M184's completed control build, so the payload was generated via the production
  function and spliced. FINAL isolation diff vs pristine: **ADDED
  `['crawlStopGo','accelDecelEnvelopes','rpmSpeedSync','engineStartContext',
  'bufferDebtRecovery','drivingStateTaxonomy','departureArrival']` (this session's
  seven modules); REMOVED none; CHANGED none.** `energyUncertaintyMC`/`crossVehicle`
  preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the sequence
**K** (engine operating-point state machine, extends rpmDistribution + M118 dwell),
then **O-thermal** (coolant/oil warm-up + coolant–oil lag, extends warmupCurve) —
the final two tier-1 modules.

## M188 (2026-08-29) — New analysis: within-drive driving-state taxonomy (feasibility-review candidate E)

**Scope.** Sixth module of the tier-1 sequence (after D, A, C, I, J): candidate **E**,
within-drive driving-state taxonomy. Corpus- and methodology-unchanged session
(290 drives, `drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried forward.

**Why new, ≠ M142.** M142 `regimeTransition` is a BETWEEN-drive first-order Markov
chain over whole-drive TYPES (drive granularity). E is a WITHIN-drive, 1 Hz
instantaneous-state taxonomy — a different granularity and estimand. It is also
distinct from D (stop-go cycles) and A (speed-conditioned envelopes): E adds the
state-occupancy census, the within-drive state Markov structure and per-state
buffer behaviour.

### What changed
- **`compute_summary_arrays.py`**: added `_driving_state_taxonomy(dm, raw_loader,
  frame_loader)` + `_dst_grid`/`_dst_classify` helpers + constants, inserted before
  `_day_label_by_file`, wired `arrays['drivingStateTaxonomy']` after
  `bufferDebtRecovery`.
- **`xtrail_summary.jsx`**: added the `DrivingStateTaxonomy()` component
  (Distribution tab, after `BufferDebtRecovery`, `Section` accent `#2563eb`):
  an occupancy stacked bar, a key-finding `Callout`, the 4×4 within-drive
  transition heatmap, a per-state table (battery kW / engine-on / dwell), and the
  caveat block. All figures bind to `S.drivingStateTaxonomy.*`.
- **`build_html.js`**: `drivingStateTaxonomy` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `112 → 113` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical to M187 state.

### Method (see the block comment above `_DST_COLS`)
Per-second state on a 1 Hz grid (speed via M167 priority; accel from the logged
accel(g) sensor, schema-v6): idle speed<3 km/h; accel accg≥+0.02 g; decel
accg≤−0.02 g; cruise otherwise (moving). Per drive: occupancy fraction, within-drive
first-order transition counts (t→t+1), per-state battery kW (p=(-I)·V, M11),
engine-on fraction (rpm>400) and dwell run-lengths. Occupancy is per-drive
median/IQR with a day-clustered bootstrap (seed 42, 4000 draws); transition
probabilities, per-state battery kW and dwell are pooled.

### Findings (289 drives, 71 days)
- **Occupancy (per-drive median):** cruise **38%**, accel **21%**, decel **21%**,
  idle **18%** — accel/decel near-symmetric, cruise the plurality.
- **Per-state battery power** tracks the buffer cleanly: accel **+4.83 kW** (draw),
  decel **−2.07 kW** (regen), cruise **+0.56 kW** (near-balanced), idle **+1.20 kW**
  (accessory/maintenance).
- **Engine-on fraction:** cruise 61%, accel 56%, decel 27%, idle 9% — the generator
  runs where sustained/high demand sits, off at stops and during regen.
- **Within-drive transitions are sticky** (self-transition idle 0.955, cruise 0.914,
  accel 0.860, decel 0.860), with the expected accel→cruise (0.114) and
  cruise→decel/accel structure.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** The state
census ties kinematics to buffer flow directly: the pack sources power in accel,
sinks regen in decel, and sits near-balanced in cruise, while the generator runs
where demand is sustained — the power buffer working state-by-state.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_driving_state_taxonomy` reproduced the standalone prototype exactly
  (289 drives; occupancy 0.18/0.211/0.379/0.211; identical per-state kW and
  transition matrix). Full end-to-end control build hit the documented OOM ceiling
  (M148); module is strictly additive and the schema-v6 cache was proven byte-
  identical-reproducing in M184's completed control build, so the payload was
  generated via the production function and spliced. FINAL isolation diff vs
  pristine: **ADDED `['crawlStopGo','accelDecelEnvelopes','rpmSpeedSync',
  'engineStartContext','bufferDebtRecovery','drivingStateTaxonomy']` (this session's
  six modules); REMOVED none; CHANGED none.** `energyUncertaintyMC`/`crossVehicle`
  preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the sequence
**G** (departure/arrival vs matched mid-trip), then **K**, **O-thermal**.

## M187 (2026-08-29) — New analysis: buffer energy-debt recovery, extends M116 (feasibility-review candidate J)

**Scope.** Fifth module of the tier-1 sequence (after D, A, C, I): candidate **J**,
buffer energy-debt recovery. Corpus- and methodology-unchanged session (290 drives,
`drive_master.csv` MD5 `396d157…` unchanged); M119-v2 carried forward.

**Extends M116.** M116 `bufferImpulse` measures the discharge impulse (energy debt)
the pack sources at each engine start. J measures the recovery that follows: how
fast and how completely the generator refills that debt. It **reuses
`_buffer_impulse_events` verbatim** for the event set and per-event debt (no
re-derivation), then integrates net-discharge energy forward over a recovery window.

### What changed
- **`compute_summary_arrays.py`**: added `_buffer_debt_recovery(dm, frame_loader)`
  + `_bdr_grid` helper + constants, inserted before `_day_label_by_file`, wired
  `arrays['bufferDebtRecovery']` into the raw block after `engineStartContext`.
- **`xtrail_summary.jsx`**: added the `BufferDebtRecovery()` component (Distribution
  tab, after `EngineStartContext`, `Section` accent `#16a34a`): three KPI cards, a
  key-finding `Callout`, a schematic debt→recovery curve using the measured
  half-time with a t½ marker, two summary panels (per-impulse medians + outcome
  shares), and the caveat block. All figures bind to `S.bufferDebtRecovery.*`.
- **`build_html.js`**: `bufferDebtRecovery` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `111 → 112` keys.
- `drive_master.csv` MD5 unchanged; other core files byte-identical to M186 state.

### Method (see the block comment above `_BDR_I`)
Reuse `_buffer_impulse_events` for the impulse set and debt (≥3 Wh floor). On a 1 Hz
I/V grid, integrate net-discharge Wh from the event over a 120 s window (signed
p=(-I)·V, M11). The debt peak is the cumulative-net-discharge maximum (~impulse
end); recovery is measured from there. recoveryHalfTimeS = time to repay 50% of the
debt; fracRecovered120 = net fraction repaid by window end (clamped ≤1);
overshootFrac = peak refill past the debt (generator banking headroom while
running); fracNotRecovered120 = residual; socRecoveredPP = independent SoC
cross-check. Per-event median/IQR; day-clustered bootstrap (seed 42, 4000 draws) on
median half-time.

### Findings (2,270 impulses across 215 drives, 62 days)
- **Recovery half-time 8.0 s** (day-cluster bootstrap 95% CI [7.0, 9.0], 61 days) —
  the generator repays half the debt in ~8 s.
- **Energy debt 61.9 Wh / impulse** (IQR 31.6–104.2).
- **Fraction recovered by 120 s: 0.913** (IQR 0.21–1.0); **8.7% median not
  recovered**; **47.3% fully recovered** within the window.
- **57.7% of impulses overshoot** (median +37% past the debt, i.e. the generator
  refills beyond the impulse to bank buffer headroom while already running).
- SoC cross-check rises **+2.5 pp** median — confirms the buffer refills.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** Rapid
discharge burst (~62 Wh), rapid generator-driven refill (t½ ≈ 8 s), typically
overshooting to bank headroom — the defining power-buffer cycle. The pack is churned
and refilled by the ICE on a seconds timescale, never used as a deep reservoir.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_buffer_debt_recovery` reproduced the standalone prototype exactly
  (2,270 events, t½ 8.0 s, debt 61.9 Wh, 57.7% overshoot). Full end-to-end control
  build hit the documented OOM ceiling (M148); module is strictly additive and the
  schema-v6 cache was proven byte-identical-reproducing in M184's completed control
  build, so the payload was generated via the production function and spliced. FINAL
  isolation diff vs pristine: **ADDED `['crawlStopGo','accelDecelEnvelopes',
  'rpmSpeedSync','engineStartContext','bufferDebtRecovery']` (this session's five
  modules); REMOVED none; CHANGED none.** `energyUncertaintyMC`/`crossVehicle`
  preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Next in the sequence
**E** (within-drive driving-state taxonomy), then **G**, **K**, **O-thermal**.

## M186 (2026-08-29) — New analysis: engine-start context taxonomy (feasibility-review candidate I)

**Scope.** Fourth module of the tier-1 sequence (after D, A, C): candidate **I**,
engine-start context taxonomy. Corpus- and methodology-unchanged session
(290 drives, `drive_master.csv` MD5 `396d157…` unchanged, no ingestion); M119-v2
carried forward.

**Why new, ≠ M119.** M119/M119-v2 model start PROBABILITY (a hazard model);
`engineStartsByType` counts starts per drive-type. I instead *classifies the
pre-start context* of each start with rule-based multi-label rules and reports the
label mix and the unclassified share — a descriptive "why did it fire?" taxonomy.
It reuses the **canonical** debounced detector verbatim (`_engine_start_triggers`,
the RPM>800-preceded-by-sustained-RPM≤100 trigger shared by M116/M119), not the
frozen M119-v2 model.

### What changed
- **`compute_summary_arrays.py`**: added `_engine_start_context(dm, frame_loader)`
  + helpers (`_isc_grid`, `_isc_context`, `_isc_labels`, grounded threshold
  constants), inserted before `_day_label_by_file`, wired
  `arrays['engineStartContext']` into the raw block after `rpmSpeedSync`.
- **`xtrail_summary.jsx`**: added the `EngineStartContext()` component (Distribution
  tab, after `RpmSpeedSync`, `Section` accent `#7c3aed`): three KPI cards, a
  key-finding `Callout`, a horizontal label-share bar chart (incl. the unclassified
  bar), the threshold-sensitivity note, an illustrative classified-start sample, and
  the caveat block. All figures bind to `S.engineStartContext.*`.
- **`build_html.js`**: `engineStartContext` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `110 → 111` keys.
- `drive_master.csv` MD5 unchanged; the other core files are byte-identical to their
  M185 state.

### Method (see the block comment above `_ISC_SOC`)
Canonical start trigger per drive; per start, pre-start context from a 1 Hz grid —
SoC/speed/coolant at the last valid sample in [t0−2s, t0]; demand = median discharge
kW and median clipped TARGET torque over [t0−5s, t0−1s] (M102: actual torque
invalid). Multi-label rules, thresholds grounded on the observed pre-start
distributions (SoC clusters 54–70%, speed 22–85 km/h, coolant mostly warm, demand
median ~10 kW / torque ~27 N·m): lowBuffer SoC≤55; socMaintenance 55<SoC≤63;
highDemand disc≥20 kW or tqTgt≥60 N·m; highSpeedCruise speed≥70; creepLaunch
speed<20; coldEngine coolant≤60 °C. Starts matching no rule are reported as
unclassified. Day-clustered bootstrap (seed 42, 4000 draws) on per-drive starts/100
km. A `thresholdSensitivity` sweep and a `validationSample` (for the pending
hand-validation) are shipped.

### Findings (4,951 canonical starts, all with context; 70 days)
- Label mix (multi-label, so shares sum >100%): **highDemand 28.5%**,
  **highSpeedCruise 27.5%**, **socMaintenance 22.4%**, **lowBuffer 10.8%**,
  creepLaunch 8.8%, coldEngine 4.3%.
- **Unclassified 27.5%** (mean 1.023 labels/start) — mostly SoC at/above setpoint
  with moderate speed and low demand, i.e. no single dominant trigger; reported
  honestly, not force-fit.
- **82.2 engine starts / 100 km** (day-cluster bootstrap 95% CI [73.4, 89.4]).
- Threshold-robust: low-buffer share 4.6 / 10.8 / 18.5% at SoC {50, 55, 60}; the
  label ranking is stable across the sweep.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** The two
leading triggers are instantaneous power demand and sustained high-speed cruise
(≈28% each), with a further ~33% driven by SoC-band maintenance (top-up +
low-buffer). The generator fires either when demand outruns the buffer's delivery
or to keep the buffer in-band — both faces of power-buffer, not energy-reservoir,
operation.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- Production `_engine_start_context` reproduced the standalone prototype exactly
  (4,951 starts, 27.5% unclassified, identical label shares). Full end-to-end
  control build hit the documented OOM ceiling (M148); as with M185, the module is
  strictly additive and the schema-v6 cache was already proven byte-identical-
  reproducing in M184's completed control build, so the payload was generated via
  the production function and spliced. FINAL isolation diff vs pristine: **ADDED
  `['crawlStopGo','accelDecelEnvelopes','rpmSpeedSync','engineStartContext']` (this
  session's four modules); REMOVED none; CHANGED none.** `energyUncertaintyMC` and
  `crossVehicle` preserved verbatim.
- Dashboard: build gates pass; jsdom 9 tabs / 52 buttons / 0 console errors.

### Open follow-up
Formal hand-validation of the context labels against a user-labelled subset of
starts (the `validationSample` seeds this) — flagged, not yet done.

### Next in the sequence
**J** (buffer energy-debt recovery, extends M116), then **E**, **G**, **K**, **O-thermal**.

## M185 (2026-08-29) — New analysis: engine RPM–speed synchronisation / series-hybrid decoupling (feasibility-review candidate C)

**Scope.** Third module of the tier-1 sequence (`feasibility_review_new_findings.md`,
after D and A): candidate **C**, RPM–speed synchronisation. Corpus- and
methodology-unchanged session (290 drives, `drive_master.csv` MD5 `396d157…`
unchanged, no ingestion) — code-and-arrays-only. **M119-v2 not recomputed**
(carried forward via `prev_arrays`).

**Why new.** No existing block relates engine RPM to wheel speed. The estimand is
architecture-specific: in a series hybrid the engine turns only the generator, so
its RPM is mechanically decoupled from speed; C quantifies that decoupling and
contrasts it against a geartrain reference (ρ≈1).

### What changed
- **`compute_summary_arrays.py`**: added `_rpm_speed_sync(dm, raw_loader,
  frame_loader)` + helpers (`_rsync_grid`, `_rsync_spearman`, `_RSYNC_COLS`/edges),
  inserted before `_day_label_by_file`, wired `arrays['rpmSpeedSync']` into the raw
  block immediately after `accelDecelEnvelopes`. Spearman ρ is computed
  dependency-free (Pearson on pandas ranks) — no new import added to the core
  module.
- **`xtrail_summary.jsx`**: added the `RpmSpeedSync()` component (Distribution tab,
  after `AccelDecelEnvelopes`, `Section` accent `#7c3aed`): three KPI cards, a
  key-finding `Callout`, the RPM-vs-speed envelope SVG (median + IQR band with the
  generator-load-point reference line), a per-drive summary panel, an exploratory
  lead/lag histogram, and the caveat block. All figures bind to `S.rpmSpeedSync.*`.
- **`build_html.js`**: `rpmSpeedSync` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt. **`summary_arrays.json`**: `109 → 110` keys.
- Other core pipeline/JSX files byte-identical to pristine; the two files touched
  earlier this session (`drive_raw_cache.py` schema-v6, and A's edits) are unchanged
  from their M184 state. `drive_master.csv` MD5 unchanged.

### Method (see the block comment above `_RSYNC_COLS`)
Per drive, engine-on (rpm>400) moving (speed≥3 km/h) 1 Hz samples: Spearman ρ (rank
monotonicity), OLS slope (rpm per km/h), and load-point fraction (rpm in
[1800,2200]) as per-drive median/IQR; day-clustered bootstrap (seed 42, 4000 draws)
on median ρ. `rpmBySpeed` is the pooled engine-on RPM occupancy envelope per speed
bin. Lead/lag is the per-drive best speed–RPM cross-correlation lag over ±2 s,
exploratory only (cadence-limited). No acoustic/NVH claim (no cabin-noise channel).

### Findings (281 drives covered, 70 days)
- **RPM–speed rank correlation ρ = 0.377** (day-cluster bootstrap 95% CI
  [0.334, 0.425]) — far below a mechanical geartrain's ≈1.
- **slope 8.3 rpm per km/h** (per-drive median) — shallow; a fixed-gear geartrain
  would be several times steeper and gear-stepped.
- **71% of engine-on time at the ~2000-rpm generator load-point** (IQR 59–81%).
- The RPM-vs-speed envelope is flat at ~2000 rpm across the entire 30–110 km/h
  range (median 1999–2001 rpm), rising only above 110 km/h (2507 rpm at 110–130,
  3464 at 130+) when sustained high-speed demand exceeds buffer supply.
- Lead/lag skews to +lag (speed leads RPM) — the engine responds to demand — but
  this is exploratory at the cadence floor.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** The low ρ,
shallow slope and load-point clamp are the defining series-hybrid decoupling
signature: the engine is a generator serving power demand and the buffer at a
near-constant efficient RPM, not a traction source geared to the wheels.

### Validation
- `py_compile` clean; acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS**.
- The production `_rpm_speed_sync` (run via the pipeline module against the real
  frame_loader) reproduces the standalone prototype byte-for-byte (ρ boot 0.377,
  CI [0.334,0.425], load-point 0.711, slope 8.301). The full end-to-end control
  build hit the documented ≤4 GB sandbox OOM ceiling (M148) on this corpus; since
  C is strictly additive (new function + new key, no edit to any existing function)
  and the schema-v6 cache was already proven in M184's completed control build to
  reproduce every base key byte-identical, the module's output was generated
  directly and spliced. FINAL isolation diff vs the pristine shipped file:
  **ADDED `['crawlStopGo','accelDecelEnvelopes','rpmSpeedSync']` (this session's
  three modules); REMOVED none; CHANGED none.** `energyUncertaintyMC` and
  `crossVehicle` preserved verbatim.
- Dashboard: `build_html.js` gates pass; jsdom 9 tabs / 52 buttons / 0 console
  errors, M119-v2 still renders.

### Next in the sequence
**I** (engine-start context taxonomy), then **J**, **E**, **G**, **K**, **O-thermal**.

## M184 (2026-08-29) — New analysis: accel/decel speed-binned dynamics envelopes (feasibility-review candidate A)

**Scope.** Second module of the tier-1 sequence (`feasibility_review_new_findings.md`,
after D): candidate **A**, acceleration/deceleration dynamics envelopes. Corpus-
and methodology-unchanged session (290 drives, `drive_master.csv` MD5 `396d157…`
unchanged, no ingestion) — a code-and-arrays-only addition. **M119-v2 not
recomputed** (`recompute_m119v2=False`, carried forward from M182 via
`prev_arrays`, unchanged).

**Why new, not a duplicate.** `torqueBySpeed` is a speed × target-torque
*occupancy* histogram only — no phase split, no dynamics envelope. A conditions
the joint dynamics (acceleration, battery power, engine RPM, boost, target
torque, SoC-rate) on speed AND on accel/decel phase, which no existing block does.

### What changed
- **`drive_raw_cache.py`**: `SCHEMA_VERSION` 5 → 6; added the logged longitudinal
  acceleration channel `Прискорення (g)` to `SLIM_COLS`. This is a first-class
  batched-synchronous sensor reading (~1.26 Hz, same rows as speed/RPM/SoC), NOT a
  diff(speed) derivative — the sensor is far less noisy. The bump invalidates the
  slim cache; it was rebuilt from scratch (290 entries, 66 s). Same pattern as M167
  (v4 → v5 for OBD speed). The channel is reused by the later C (RPM–speed sync)
  and E (driving-state taxonomy) modules, so it belongs in the cache once.
- **`compute_summary_arrays.py`**: added `_accel_decel_envelopes(dm, raw_loader,
  frame_loader)` and helpers (`_ade_grid`, `_ade_mi`, `_ade_dayboot`, `_ADE_COLS`,
  `_ADE_SPEED_EDGES`), inserted before `_day_label_by_file`, wired
  `arrays['accelDecelEnvelopes']` into the raw block immediately after
  `crawlStopGo`. frame_loader-preferred with raw_loader fallback.
- **`xtrail_summary.jsx`**: added the `AccelDecelEnvelopes()` component (Distribution
  tab, after `CrawlStopGo`, `Section` accent `#ea580c`): three KPI cards, a
  key-finding `Callout`, a battery-power-vs-speed dual envelope SVG (accel + / decel
  −, median line + IQR band), a per-band medians table, the threshold-sensitivity
  line and the resolution/caveat block. Every figure binds to
  `S.accelDecelEnvelopes.*` — no computed literals in the JSX.
- **`build_html.js`**: `accelDecelEnvelopes` registered in `REQUIRED_BLOCKS`.
- **`xtrail_dashboard.html`**: rebuilt.
- **`summary_arrays.json`**: `108 → 109` keys.
- The other core pipeline/JSX files are byte-identical to pristine; `drive_master.csv`
  MD5 `396d157…` unchanged.

### Method (see the block comment above `_ADE_COLS`)
Per-drive 1 Hz grid (resample → ffill(limit=3); speed via the M167 VCM/OBD priority
rule). Phase from the logged accel(g): ACCEL accg ≥ +0.02 g, DECEL accg ≤ −0.02 g,
moving samples (speed ≥ 3 km/h) only. Battery power p=(-I)·V/1000 kW (M11 discharge-
positive): +ve = traction draw, −ve = regen/charge. Ten speed bins (0–130+ km/h);
per (phase, bin) pooled sample median/IQR of accg, battKw, engine RPM, boost, per-
second SoC-rate and TARGET motor torque (M102: actual torque/RPM invalid). Unit
discipline: pooled samples give the per-bin envelope shape (nSamples), but CIs use a
day-clustered bootstrap (seed 42, 4000 draws) over PER-DRIVE medians — never 1 Hz
seconds as replicates. thresholdSensitivity sweeps the accel/decel threshold
{0.015, 0.02, 0.03} g.

### Findings (289/290 drives covered, 277 with I&V; 71 days)
- **median battery power, accel phase: +3.95 kW** (day-cluster bootstrap 95% CI
  [3.31, 4.61], 67 days) — the pack sources traction power. Per-band: accel draw
  peaks mid-range (≈ +7.7 kW at 30–40 km/h).
- **median battery power, decel phase: −1.72 kW** (CI [−2.10, −1.31]) — the pack
  sinks regen; per-band regen deepens strongly with speed (≈ −4.9 kW at 20–30 up to
  ≈ −32 kW at 130+ km/h).
- **Engine RPM = 0 through the low/mid accel bands** (pure-electric launch), rising
  to the ~2000-rpm generator load-point only from ~50 km/h and higher (~2560–3950)
  at sustained high-speed demand; boost and target torque track the same recruitment.
- Robust to threshold: accel median 3.14 / 3.95 / 5.44 kW and decel −1.51 / −1.72 /
  −2.03 kW across {0.015, 0.02, 0.03} g — same sign and order of magnitude.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver).** The
speed-conditioned envelope is a clean power-buffer signature: the pack sources
launch/accel power and sinks decel regen, with the engine recruited (at a fixed
generator load-point) only when sustained demand exceeds what the buffer supplies —
exactly power-buffer, not energy-reservoir, behaviour.

**Resolution limits (disclosed).** Acceleration is the logged sensor, but sub-second
latency / time-constants remain below the ~1.26 Hz cadence floor and are NOT
reported. Jerk (|d accg/dt|, p95 ≈ 0.077 g/s accel / 0.041 g/s decel) and the per-
second SoC-rate column are exploratory only — SoC-rate is quantisation-dominated
(0.5 % steps at ~1 Hz), so the battery-kW envelope is the real energy-flow signal.

### Validation
- `py_compile` clean.
- Acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS** (T-01 golden INFO drift
  n=289→290 expected, non-gating).
- Control reproduction under the exact M182 invocation (fresh schema-v6 slim cache,
  290 drives, 66 s; `recompute_m119v2=False`, `prev_arrays`) reproduced **all 105
  base build-emitted keys AND `crawlStopGo` byte-identical** — proving the added
  accel column perturbed no existing array. FINAL isolation diff vs the pristine
  shipped file: **ADDED `['accelDecelEnvelopes','crawlStopGo']` (this session's two
  modules); REMOVED none; CHANGED none.** `energyUncertaintyMC` carried forward
  verbatim; `crossVehicle` preserved verbatim.
- Dashboard: `build_html.js` gates pass; jsdom 9 tabs / 52 buttons / 0 console
  errors, M119-v2 still renders.

### Next in the sequence
**C** (RPM–speed sync) — now unblocked by the schema-v6 accel channel — then
**I**, **J**, **E**, **G**, **K**, **O-thermal**.

## M183 (2026-08-29) — New analysis: crawl & stop-go operating-mode census (feasibility-review candidate D, top priority)

**Scope.** First module of the Phase-1 feasibility/novelty review's tier-1
"implement now" sequence (`feasibility_review_new_findings.md`): candidate **D**,
crawl & stop-go operating mode. Corpus- and methodology-unchanged session
(290 drives, `drive_master.csv` MD5 `396d157…` unchanged, no ingestion) — a
code-and-arrays-only addition. **M119-v2 not recomputed** (`recompute_m119v2=
False`, carried forward from M182 via `prev_arrays`, unchanged).

**Why new, not a duplicate.** The only prior low-speed-halt reading is
`standstillStats` (M26), which is *pure* key-on standstill (speed==0)
parasitic draw and says nothing about the launch→crawl→approach→stop CYCLE
that dominates urban duty (219/290 drives). D segments that cycle and
integrates the buffer energy each phase moves — a genuinely new estimand.

### What changed
- **`compute_summary_arrays.py`**: added `_crawl_stop_go(dm, raw_loader,
  frame_loader)` and helpers (`_csg_grid`, `_csg_events`, `_csg_runs`,
  `_csg_med_iqr`, `_csg_dayboot`), inserted before `_day_label_by_file`, and
  wired `arrays['crawlStopGo']` into the raw block immediately after
  `lowSpeedDissipation`. frame_loader-preferred with raw_loader fallback,
  matching `_low_speed_dissipation`.
- **`xtrail_summary.jsx`**: added the `CrawlStopGo()` dashboard component
  (rendered in the Distribution tab, immediately after
  `LowSpeedDissipation`, as a `Section` accent `#0891b2`). Four KPI cards
  (net Wh/cycle + bootstrap CI, gross launch-out, gross approach-in, engine
  starts/10 min), a key-finding `Callout` with an `EvidenceBadge`, a
  per-cycle energy-flow SVG (launch-out vs approach-in median + IQR + p95),
  a by-drive-type grid, the threshold-sensitivity table, and coverage/caution
  `Caveat`s. Every figure binds to `S.crawlStopGo.*` — no computed literals in
  the JSX.
- **`build_html.js`**: `crawlStopGo` registered in `REQUIRED_BLOCKS` (the
  build now aborts if a future regeneration drops the dashboard-bound key).
- **`xtrail_dashboard.html`**: rebuilt from the above.
- The remaining core pipeline/JSX files (the other 11) are byte-identical to
  the pristine M182 tree; `drive_master.csv` MD5 `396d157…` unchanged.
- **`summary_arrays.json`**: `107 → 108` keys. Isolation-diff vs the pristine
  M182 file: **ADDED `['crawlStopGo']`; REMOVED none; CHANGED none.**
  `energyUncertaintyMC` (out-of-band MC block `build_summary_arrays` never
  emits) carried forward verbatim; `crossVehicle` preserved verbatim
  (a fresh `crosscheck_*.inject()` reproduced its payload byte-for-byte,
  differing only in `_meta.generated` wall-clock stamps, so the shipped block
  was retained to keep the on-disk diff to the single new key).

### Method (see the block comment above `_CSG_COLS`)
Per-drive 1 Hz grid (`resample('1s').mean().ffill(limit=3)`; speed resolved by
the M167 VCM/OBD priority rule before use). STOP = speed<1.5 km/h sustained
≥3 s; LAUNCH/APPROACH = transient to/from 15 km/h (cap 20 s); STOP-GO CYCLE =
consecutive-stop pair with inter-stop speed peak ≤30 km/h. Energy uses the
module convention `p_dis=(-I)*V/1000` kW (M11 discharge-positive):
`whCycleNet` = signed integral over the cycle; `whLaunchOut` / `whApproachIn`
= GROSS discharge-out / regen-in over the phase windows; `recoveryRatio` =
in/out. The gross/net split is deliberate — at ≤15 km/h approach regen is
small and net approach flow is frequently still discharge (creep + accessory
load), so a single signed "approach regen" would mislead. Aggregation is
cycle/drive/day (never 1 Hz seconds as replicates); median/IQR for skewed
energy; day-clustered bootstrap (seed 42, 4000 draws) for headline CIs.
Threshold sensitivity sweeps STOP_V ∈ {1.0,1.5,2.5} and stop-go-ceiling ∈
{25,30,40} km/h.

### Findings (286/290 drives covered, 275 with I&V for energy; 1394 stop-go
### cycles, 2844 stops, 2404 launches)
- **net Wh per stop-go cycle: 6.13 Wh** (day-cluster bootstrap median, 95% CI
  [5.50, 7.17], 67 days; cycle-level median 6.13, IQR 2.52–15.03).
- **launch-out 4.13 Wh** (IQR 1.68–10.83) vs **approach-in ≈ 0.0 Wh**
  (IQR 0.0–1.68); **recoveryRatio median ≈ 0** (IQR 0.0–0.09).
- **engine starts per 10 min of low-speed operation: 2.31** (bootstrap CI
  [1.99, 2.67], 70 days).
- Headline robust to thresholds: net Wh/cycle median 5.56–7.16, starts/10 min
  1.86–2.97 across the sweep.

**Buffer-thesis reading (descriptive, single-vehicle / ~single-driver; no
causal or control-strategy claim).** In low-speed stop-go the pack is spent to
launch (≈4 Wh) and returns almost none of it on the deceleration
(recovery ≈ 0, because e-POWER regen is minimal below ~15 km/h) — so the
cycle's energy is closed by the GENERATOR (~2.3 restarts / 10 min of
low-speed operation), not by regen. This is a clean power-buffer signature:
the pack is churned and refilled by the ICE, not replenished by braking, at
crawl speeds.

**Resolution limits (disclosed).** Sub-second launch dynamics (jerk,
t10/t50/t90) are below the ~1.3 Hz batched-synchronous cadence floor and are
NOT reported — only phase-integrated energy and counts. Speed is the VCM/OBD
channel, not wheel-speed; the threshold sweep is shipped so no headline hinges
on one cut.

### Validation
- `py_compile` clean on the edited `compute_summary_arrays.py`.
- Acceptance tests **T-01/T-01b/T-02/T-03/T-04 all PASS** (T-01 golden-snapshot
  INFO drift n=289→290 is expected and non-gating; golden last refreshed M181).
- Control reproduction: a full `build_summary_arrays` under the exact M182
  invocation (odometer 43,504; `seasonalAssumptions`/`ambientByDrive`/full
  `session_cfg`; `raw_dir=raw_only`; freshly rebuilt schema-v5 slim cache,
  290 drives, 36.6 s; `recompute_m119v2=False`, `prev_arrays`=M182) reproduced
  all 105 shared build-emitted keys byte-identically (only `crossVehicle`
  regeneration timestamps differed), confirming the change is isolated.

### Not done this session (next steps in the sequence)
- Dashboard render of `crawlStopGo` (`xtrail_summary.jsx` component +
  `REQUIRED_BLOCKS` registration in `build_html.js` + `xtrail_dashboard.html`
  rebuild + the jsdom 9-tab/N-button/0-console chain). The shipped dashboard
  is unchanged and still validates; the new arrays key is currently
  carried but not yet consumed by the JSX.
- Remaining tier-1 candidates in order: **A** (accel/decel envelopes),
  **C** (RPM–speed sync), **I** (engine-start context taxonomy),
  **J** (buffer energy-debt recovery, extends M116), **E** (driving-state
  taxonomy), **G** (departure/arrival), **K** (engine operating-point state
  machine), **O-thermal** (coolant/oil warm-up).

## M182 (2026-08-28) — Routine ingestion: 1 new Aug-28 drive (289→290)

Standard incremental append per standing workflow, no methodology change.
One evening leg (20:20→21:15), `sign_check ok`, `f_domain_2p`-clean,
`ens_outlier_v2`-clean, classified `urban`.

D1 (`20260828_202030.csv`, 43.8km, urban, +19→+21→+17°C): SoC 51.0→58.5,
net corr2p −0.30/100km (−0.1317 kWh absolute over the whole leg —
net-negative, i.e. net charge, another clean illustration of the study's
buffer-not-reservoir framing); pct_highway=4.3%; clears the 80-120km/h
deficit gate (band_80_120_s=186.1s, deficit_80_120_pct=14.0%,
deficit_80_120_valid=True).

File carries the identical 79-column raw schema as the immediately
preceding Aug-26 files (header-verified before ingestion, not assumed) —
no PID-configuration change.

### What changed

- **`drive_master.csv`**: 289→290 rows (182 cols unchanged). Procedure:
  archive 16 ML/domain columns → `analyze_bytes` × 1 → append+sort →
  `postprocess_master` on the full 290-row frame → restore the 16 frozen
  ML/domain columns from archive for the 289 pre-existing rows. Pre-restore
  diff: 12 of 16 columns showed nondeterministic jitter (604 cells total:
  `iso_score`/`lof_score` moved on 276/289 rows each — continuous sklearn
  scores refit on n=290 rather than n=289, a genuine refit, not
  nondeterminism; boolean/categorical flags moved on 3-9 rows each,
  consistent with the M47 finding; `f_domain`, `ens_invalid`, `f_domain_2p`
  showed 0 diff, also consistent with M47). Post-restore: **0/16 diffs**,
  frozen-block byte-exact. Twelve continuous-correction columns
  (`I_offset_A_applied`, `offset_kwh_removed`, `net_draw_kwh_corr[2p]`,
  `energy_residual_kwh_corr[2p]`, `net_draw_per100km_corr[2p]`,
  `cell_spread_loaded_p95_adj_[hub_]mv`, `I_offset_2p_A_applied`,
  `offset_2p_kwh_removed`) legitimately moved on the pre-existing rows —
  global offset/spread models recalibrate by design on corpus growth;
  magnitudes are tiny (max ~0.0008 kWh on offset-corrected columns,
  ~0.1mV on spread adjustment, ~0.01/100km on the per-distance figures),
  consistent with a 1/289 ≈ 0.3% corpus-size bump. All other 158
  non-frozen, non-recomputed pre-existing columns identical (0 unexpected
  diffs; NaN-safe comparator used throughout). Final MD5:
  `396d157b25e8f2a24d96cd5a51c33600`.
- **`summary_config.json`**: `vehicle.odometerKm` 43,460 → **43,504**
  (`odometerAsOf` → 2026-08-28); one new `ambientByDrive` entry
  (`202030`→[19,21,17]). No new `sessions`/`sessionGroups` entry this
  batch (single routine leg, not part of a named session).
- **`summary_arrays.json`**: full rebuild via `build_summary_arrays`
  (frame_loader from a freshly rebuilt schema-v5 slim raw cache —
  `raw_cache.tar` was absent from Project Knowledge this session, as has
  recurred across multiple prior sessions, and was rebuilt from scratch
  for all 290 drives, 43.3s — plus `raw_loader` supplied for the M170
  cadence-density covariate and `_audit_raw_manifest`; `recompute_m119v2=
  False`, `prev_arrays`=pre-session M181 state) → `crosscheck_vehicles.
  inject()` → `crosscheck_events.inject()`. **107/107 keys preserved** (0
  dropped, 0 added): 84 changed (corpus-wide statistics legitimately
  moving on 1 new drive) + `crossVehicle` rebuilt fresh by the two
  `inject()` calls, 23 unchanged. `energyUncertaintyMC` carried forward
  byte-identical from pre-session state (Tier-1/2 Monte Carlo
  re-integration remains separate P2 audit work, not part of routine
  ingestion — the key is never touched by `build_summary_arrays` itself,
  so it required an explicit manual carry-forward this session after the
  fresh `build_summary_arrays` call dropped it, matching prior-session
  experience). `build_html.js`'s provenance gate flags it stale-but-
  disclosed: nominal 1188.1206 kWh vs current 1195.8 kWh (+7.68 kWh,
  0.64%) — within tolerance, non-fatal WARN only. `socHysteresisV2`
  carried forward correctly — only `currentCorpusSize` moved (289→290,
  now lagging the M147-fit basis of 259 by 31 drives, disclosed stale by
  the provenance gate), the M147 fit itself byte-identical (`ladder`,
  `surfaces`, `sensitivity`, `partialDependence`, `detector` all verified
  byte-for-byte unchanged), per the standing OOM-safety procedure
  (`recompute_m119v2=False` default — untouched pending Andrii's explicit
  request). `meta.totalDrives` 289→290, `meta.totalKm` 7,494.9→**7,538.7**,
  `meta.grossThroughputKwh` 1,188.1→**1,195.8**, `meta.gtcSum`
  565.8→**569.4**, `meta.fceSum` 282.9→**284.7**, `meta.rfEfcSum`
  309.9→**311.9**, `meta.offset2pA` −0.4062→**−0.4057** (2 passes, 2
  domain-excluded — `20260513_182950.csv`, `20260813_144601.csv` —
  unchanged set), `meta.odometer` 43,460→**43,504**. T-01 golden-snapshot
  note: n drifted further (289→290; golden last refreshed at M181 to
  n=289) — informational-only drift, `peakChargeA` unchanged at 213.0 A,
  never gates acceptance; `_T01_GOLDEN` left untouched this session
  (routine-ingestion precedent per M171/M172: golden refresh is reserved
  for dedicated audit tranches, not every incremental batch).
- **`raw_manifest.json`**: new snapshot `2026-08-28_00be29da7be77b58`
  (no parent chain available — the standalone manifest file, like
  `raw_cache.tar`, was absent from Project Knowledge this session and
  built fresh), via the standing `raw_only/` workaround (canonical +
  comparison_only + e4ORCE captures, masters excluded, avoiding the
  `_classify()` `e4orce_master.csv`/`e4orce_ambient.csv`
  misclassification). Integrity: 290 canonical / 2 comparison_only / 9
  auxiliary, `nOrphan=0`, `nMissing=0`, `oneToOneCanonical=true`,
  `clean=true`.
- **`xtrail_dashboard.html`**: rebuilt via `build_html.js` (REQUIRED_BLOCKS
  + M94 stale-key gates pass; the standing non-fatal hardcoded-literal
  WARN fired on the same pre-existing historical-prose numbers it always
  has — unrelated to this batch, unchanged from M181).

### Note on the acceptance-test invocation

Ran `python3 compute_summary_arrays.py test drive_master.csv
summary_config.json` (third argument is the **config** path, not the
arrays path — an incorrect first invocation this session passed
`summary_arrays.json` there by mistake, which caused T-03/T-04 to report
FAIL; re-running with the correct argument order passed clean). Confirmed
by a control run against the untouched, pristine M181-shipped
`drive_master.csv`/config that T-03/T-04 fail identically when invoked
with the wrong argument — i.e. this is an invocation-order footgun in the
test harness itself, not a data or pipeline regression. Flagged for
Andrii: worth a `--config`/positional-arg guard or a clearer usage string
in the harness if this is likely to recur.

### Validation

`py_compile` (all 11 pipeline scripts) · full ingestion (raw ML16
freeze/restore + `build_summary_arrays` + both `crosscheck_*.inject()`
calls, not arrays-only regen — a new drive was added) · `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates pass, no abort) · jsdom (9/9 tab
buttons click, 52 inner buttons, 0 console errors, M119-v2 section
rendered) · T-01 through T-04 acceptance tests (all PASS with the correct
invocation; T-01b live cross-check 213.0 A = 213.0 A) · leaf isolation-
diff (all 13 code/JSX files byte-identical to Project Knowledge, MD5-
confirmed — no methodology change this session; only `drive_master.csv` /
`summary_config.json` / `summary_arrays.json` / `raw_manifest.json` /
`xtrail_dashboard.html` changed) · `drive_master.csv` MD5 held constant
(`396d157b25e8f2a24d96cd5a51c33600`) across both `crosscheck_*.inject()`
calls, per the isolation-diff discipline assertion built into each.

## M181 (2026-08-28) — Deep Article Audit remediation, tranche 2: P1.4 fully closed, P2-01/02/09/10 implemented, P2-03/04/07 confirmed already-compliant, T-01 golden refreshed

**Scope.** Continuation of M180. Andrii confirmed P0-05b (5.0 Ah -> kWh
sensitivity) stays blocked (no pack-voltage range available) and asked to
proceed on everything else feasible. Same discipline as M180: verify against
actual source before editing, prefer additive/non-breaking changes, validate
end-to-end after every change, no fabricated "fixes" where the audit
premise didn't hold once checked.

**P1.4 -- fully closed (was: headline claim only, from M180).** The
"Pure regen" / "ICE-only charge" / "pure-regen" *display labels* are now
operational ("Regen-only", "Generator-only", "engine off + regen braking",
etc.) everywhere a reader sees them -- both the `regenByType` chart's
`short` label map and the independent `socPatterns` illustrative-chart
legend prose. Internal `type` string values, `.find()` lookups and
color-map keys were deliberately left untouched (JSX-display-layer change
only; no Python change, no regeneration needed, zero risk to chart logic).

**Latent bug caught and fixed as a side effect.** A second, unfixed copy of
the M164 mass-caption code (`xtrail_summary.jsx`, the "zone" view of the
regen-capture chart) still destructured `MASS_BY_DRIVE_TYPE_KG.value.urban`
as a `[lo,hi]` array; a sibling copy of the same caption had already been
updated to the M164 point-value scalar. Invisible while the shipped JSON
still had the pre-P0.4 array structure (stale data was accidentally keeping
stale code "working"); the M180 regeneration would have silently rendered
"undefined-undefined kg" in that caption. Fixed to match the already-
corrected sibling, plus surfaced the disclosed sensitivity range via the
`urbanMixedSensitivityRangeKg` field added at M180. Verified by direct
evaluation of the fixed template literal against the regenerated JSON
(jsdom's console-error count alone would not catch this -- `undefined-
undefined` is valid, non-throwing JS).

**T-01 golden snapshot refreshed (Andrii-confirmed expected drift).**
`_T01_GOLDEN` updated from `(219, 213.0, '2026-08-10')` to
`(289, 213.0, '2026-08-28')`. The tracked value is unchanged (213.0 A);
only n grew via routine ingestion since the snapshot was taken. T-01 now
reports MATCH instead of DRIFTED. Prior snapshot preserved in a code
comment for provenance.

**P2-09 (environment/lockfile pinning) -- implemented.** Added
`requirements.txt` (pandas==3.0.2, numpy==2.4.4, statsmodels==0.15.0,
scikit-learn==1.8.0, rainflow==3.2.0 -- the last is already a hard runtime
guard in `compute_drive_summary_v6.py`, not just a suggestion) and rewrote
`package.json` with exact (non-caret) pins plus a regenerated
`package-lock.json`. Reproducibility verified for real, not just asserted:
`npm ci` (strict lockfile install) followed by a full `build_html.js` +
`validate_jsdom.js` run passed clean. **Flag for Andrii:** the pinned JS
versions (`@babel/core`/`@babel/preset-react` 8.0.1, `jsdom` 30.0.1) are a
major version ahead of what prior session memory recorded as the working
toolchain (Babel 7, jsdom 22.1.0). Both validated clean in this sandbox;
this is either stale prior documentation or genuine environment drift
between sessions -- worth checking against whatever Andrii's own
environment actually resolves.

**P2-01 (consolidated release-provenance object) -- implemented.** Added
`arrays.releaseProvenance`, built by `build_html.js` at build time from the
exact same checks its existing P0-02/P0-03 gate already performs (corpus
basis, per-injected-block staleness/disclosure, count of unverified
tracked constants). This information previously existed only as build-time
console output -- invisible to anyone reading the shipped dashboard.
Additive only: `constantProvenance`, `rawManifest`, `_provenance` and
`sessionLedgerAudit` are untouched (not renamed, not moved, nothing that
reads them today broke). Rendered as a compact summary paragraph in the
dashboard's Data Provenance section (Methods & Statistics tab), immediately
after the existing narrative provenance paragraph.

**P2-03 / P2-07 (thermal missingness funnel / cohort n-per-timepoint) --
already fully implemented, no work needed.** Checked against source rather
than assumed: the Thermal Step Response section already discloses the
complete candidate -> gated -> fit funnel in prose (113 candidates, 9 fits,
full `gateRejections` breakdown: 44 no_transient / 47 plateau_not_reached /
9 poor_fit), and the Battery 4-Sensor Thermal Pattern chart already shades
the "thin-support" region past `solidToMin` and shows the exact `n=` at
every timepoint in its hover tooltip.

**P2-04 (clustered uncertainty for grouped comparisons) -- reviewed, no
gap found requiring action.** Every claim in the dashboard that asserts
statistical significance or a trend direction already uses day-clustered
bootstrap or cluster-robust SE (cell-spread, power-fade, current-offset,
all pre-existing from earlier milestones). The remaining grouped
comparisons (`efficiencyBands`, `cycleByType`) are purely descriptive
percentile bars (lo/hi/median/n per class) that make no significance
claim, so a formal CI was not fabricated for them -- percentile spread is
the appropriate disclosure for a descriptive summary, not an inferential
one.

**P2-10 (single-command build with fail conditions) -- implemented.**
Added `build_and_validate.sh`, chaining: preflight file/tool check ->
`py_compile` on every pipeline module -> the `drive_raw_cache.py`
SLIM_COLS consumer check -> the pipeline's own acceptance suite
(`compute_summary_arrays.py test`, T-01..T-04/T-01b) -> `build_html.js`
(which runs its own M94 stale-key gate and P0-02/P0-03 provenance gate) ->
`validate_jsdom.js`. Aborts at the FIRST failing stage with a clear
message naming which stage and why; does not attempt to continue past a
failure. Explicitly does NOT perform full raw-corpus regeneration (that
stays a separate, heavier, corpus-dependent step -- see M180's
"Regeneration" note for the exact invocation). Tested in both directions,
not just written: a clean run passes end-to-end (exit 0); a deliberately
broken file (syntax error injected into `compute_summary_arrays.py`) is
caught at exactly stage 1 with a clear message and exit 1, then the file
was restored and re-verified compiling clean.

**Bonus finding, surfaced by building P2-10, confirmed pre-existing (not
introduced this session).** `drive_raw_cache.py check compute_summary_arrays.py`
failed against the *original, unmodified* project files: 5 column literals
(`[BMS] Battery Cell #01 (V)`, `[BMS] Input possible power (hp)`,
`[BMS] Output possible power (hp)`, `[BMS] Input/Output possible power`,
`[BMS] Input/Output possible power (hp)`) are referenced in
`compute_summary_arrays.py` but absent from `SLIM_COLS`. Traced by call-site
inspection (not assumed): all 5 are read exclusively via
`raw_loader(fn)->bytes` (M140's `_headroom_utilization_events`, called as
`_headroom_utilization_events(raw_loader(fn), fn)`, and
`_audit_raw_manifest`'s per-PID header-presence coverage map, whose own
docstring states "raw_loader(fname)->bytes; header is read from the first
line only") -- never via `frame_loader`/the slim cache -- so cache coverage
was never actually required for correctness; the check's plain-regex
literal scan simply couldn't tell frame_loader consumers (which genuinely
need `SLIM_COLS` coverage) from raw_loader-only consumers (which don't).
Fixed `check_consumer()` with a documented, call-site-verified
`RAW_LOADER_ONLY_EXCEPTIONS` set (each entry commented with which function
and call path justifies the exception) rather than either bloating
`SLIM_COLS` with columns the cache never needs to serve, or leaving a
permanent false failure that would make the new P2-10 script red out of
the box. `check_consumer` now reports `[INFO]` for excepted columns and
still `[FAIL]`s on any genuinely uncovered one.

**Verification (this tranche).** `py_compile` clean on all edited `.py`
files (`compute_summary_arrays.py`, `drive_raw_cache.py`). `node -c
build_html.js` clean. Full `build_and_validate.sh` run: preflight -> 
py_compile -> SLIM_COLS check -> T-01..T-04/T-01b (all PASS, T-01 now
MATCH not DRIFTED) -> `build_html.js` (no abort, same clean provenance-gate
result as M180) -> jsdom (9/9 tabs, 52 buttons, 0 console errors). `npm ci`
from the new lockfile reproduces the identical passing build.
`summary_arrays.json` unchanged from M180's regeneration (this tranche's
Python changes were to `drive_raw_cache.py`'s check tool and
`compute_summary_arrays.py`'s golden-snapshot constant only -- neither
touches any computed array value; confirmed via `diff` against M180's
output, zero difference). `drive_master.csv` MD5 unchanged
(`44f8fd8...`).

**Isolation scope.** Changed: `compute_summary_arrays.py` (T-01 golden
constant only), `drive_raw_cache.py` (`check_consumer` exceptions),
`build_html.js` (`releaseProvenance` injection), `xtrail_summary.jsx`
(P1.4 label fixes + latent-bug fix + `releaseProvenance` renderer),
`xtrail_dashboard.html` (rebuilt). New: `requirements.txt`, `package.json`
(rewritten with exact pins), `package-lock.json` (regenerated),
`build_and_validate.sh`. Unchanged: `summary_arrays.json`,
`drive_master.csv`, every raw CSV, `summary_config.json`, `m119v2_model.py`,
`energy_uncertainty_mc.py`, `degradation_trends.py`/`.json`,
`crosscheck_vehicles.py`/`crosscheck_events.py`/`corpus_manifest.py`.

**Unresolved / needs Andrii's input (carried forward + new):**
1. P0-05b's 5.0 Ah -> kWh sensitivity still blocked on a pack-voltage range
   (confirmed unavailable this session).
2. P1.4b: internal `type` strings (still literally "Pure regen" etc.) and
   the `charge_pure_regen_kwh` master-column name remain unrenamed --
   deliberate, they're internal identifiers not reader-facing claims, and
   renaming needs a coordinated Python+JSX change plus a master-column
   rename. Flag if wanted as its own tranche.
3. JS toolchain version discrepancy (Babel 8.0.1/jsdom 30.0.1 here vs.
   Babel 7/jsdom 22.1.0 in prior session memory) -- worth checking against
   Andrii's actual environment before treating either as canonical.
4. P2-02 (evidence-status schema everywhere): still only reviewed at
   accept/modify/defer level, not started -- large surface area, intended
   to be incremental (headline metrics first) rather than a single pass.
5. P2-05, P2-06, P2-08: still not feasible for a single remediation session
   (detector sensitivity suite; hand-labeled validation set requiring
   Andrii's manual labeling; publication export guard).
6. Article-only cross-check (deliverable 5 of the original remediation
   prompt) still not producible -- the Ukrainian-language article is
   handwritten and not in Project Knowledge.

## M180 (2026-08-28) — Deep Article Audit remediation, tranche 1 (source-only): P0.1-P0.6 fixed, P1.4 partial, P1.1/P1.6/P1.7/P1.8/P1.9/P1.10 spot-verified as already-compliant

**Trigger.** A new, independent "Deep Scientific Article Audit" (source-only
remediation prompt, 2026-08-28) identified 6 P0 must-fix source contradictions,
10 P1 methodological items, and 10 P2 quality items -- a broader and more
detailed pass than the 2026-08-27 audit closed out at M176-M179. Every item
was verified against the actual current source (not assumed) before any edit;
several claimed defects turned out to already be fixed by prior milestones
(P0.1.F via M179; P1.1 via M178; P1.9's specific overclaim not found; large
parts of P1.6/P1.7/P1.8/P1.10 already correctly hedged) and were left alone
per the audit's own scope rule ("exclude article-only defects when the
corresponding source is already correct").

**P0 fixes (all six confirmed as genuine, current defects):**

* **P0.1 (M119-v2 description accuracy).** `m119v2_model.py`'s docstring
  claimed "penalized interactions" (no `fit_regularized` call exists
  anywhere in the module -- verified by grep), a day-random-intercept GLMM
  sensitivity (`BinomialBayesMixedGLM` appeared only in prose, never called),
  and an implied logistic-link sensitivity (never run; `link` ships as
  `cloglog` only). "Blocked chronological CV" was renamed to "grouped
  contiguous day-block k-fold CV" throughout (the scheme trains each fold on
  ALL other blocks, including later-dated ones -- not forward-only). Fixed
  in the module docstring/comments, in a new lightweight *description-only*
  carry-forward patch in `compute_summary_arrays.py` (methodology string
  correction + `deferredBacklog` list + `medianProfilePredictions`
  compatibility alias for the misleadingly-named `partialDependence` key --
  original key preserved), and in ~10 `xtrail_summary.jsx` sites. **No
  refit was performed or attempted** -- verified by diffing every fitted
  numeric field (`ladder`, `surfaces`, `sensitivity`, `partialDependence`,
  all at-risk/event counts, `detector`) between before/after: byte-identical.
* **P0.2 (cell-spread two-source contradiction).** `cellHealthTrend`'s
  independent day-cluster-bootstrap slope (CI `[-0.91,-0.02]`, does not span
  zero) was being read as a second "the" trend result alongside the
  authoritative `degradationTrends.cellSpread` cluster-robust-OLS estimate
  (CI `[-0.8972,+0.0116]`, spans zero) -- and JSX asserted "95% CI spans
  zero" directly beside the non-spanning legacy CI. `_cell_health_trend` now
  stamps `authoritative: false` / `seeAuthoritative` / `methodNote`; JSX
  reframed so headline claims cite the authoritative object and the M19
  cross-check is explicit about being a different specification (deconfounded
  series + unconditional bootstrap vs. raw series + explicit T/I controls +
  cluster-robust SE), not a competing conclusion.
* **P0.3 (>=60 vs >=90 km/h "highway" ambiguity).** The per-second
  SoC-hysteresis speed-band classifier (`>=60` km/h, labelled "highway" in
  prose) and the drive-type classifier (`>=90` km/h "Highway", M115) are
  independently-thresholded and were using the same word. Disambiguated in
  `compute_summary_arrays.py`'s `_soc_hysteresis` methodology string and in
  JSX; the >=60 computation is preserved unchanged (no recomputation), per
  the audit's stated preference.
* **P0.4 (stale MD5 hash-split mass provenance) -- root cause traced.**
  `compute_summary_arrays.py`'s `CONSTANT_PROVENANCE['MASS_BY_DRIVE_TYPE_KG']`
  dict was already fixed at M164 (point value 1890 kg + disclosed
  1860-1920 kg range), but the *exported* `constantProvenance` block is
  actually read verbatim from `summary_config.json`'s `auditMetadata` via
  `_audit_metadata_from_cfg()` -- a second, hand-maintained copy that was
  never updated when M164 shipped. Fixed the true root cause
  (`summary_config.json`) plus the dead-for-this-purpose dict for
  consistency.
* **P0.5 (unverified CAP_KWH called "nameplate").** Fixed in
  `summary_config.json`, `compute_summary_arrays.py`'s
  `CONSTANT_PROVENANCE['CAP_KWH']`, and 6 `xtrail_summary.jsx` sites (2 sites
  discussing the *generic BEV industry convention* were correctly left
  alone -- they are not claims about this vehicle's own pack). Deferred: a
  5.0 Ah-to-kWh sensitivity analysis across a stated pack-voltage range
  (needs a voltage-range decision -- see Unresolved items).
* **P0.6 (Monte Carlo intervals mislabelled "credible interval").** Renamed
  to "95% Monte Carlo sensitivity interval under the stated input
  distributions" in `xtrail_summary.jsx` (3 sites) and
  `energy_uncertainty_mc.py` (1 comment).

**P1 (9 of 10 items spot-checked against source; P1.4 fully fixed):**

* **P1.4 fully addressed this tranche (was partial).** Beyond the headline
  overclaim fixed earlier, the "Pure regen" / "ICE-only charge" / "pure-regen"
  *display labels* are now operational ("Regen-only", "Generator-only",
  "engine off + regen braking", etc.) everywhere a reader sees them, across
  both the `regenByType` chart and the independent `socPatterns` illustrative
  chart. Internal `type` string values / `.find()` lookups / color-map keys
  were deliberately left untouched (no Python change, no regeneration
  needed for this part) -- only the JSX-side display-label mapping changed,
  so chart logic carries zero risk from this fix.
* **Latent bug caught and fixed as a side effect of the P0.4 regeneration.**
  A second, unfixed copy of the M164 mass-caption code (xtrail_summary.jsx,
  the "zone" view of the regen-capture chart) still destructured
  `MASS_BY_DRIVE_TYPE_KG.value.urban` as a `[lo,hi]` array
  (`u[0]`/`u[1]`); a sibling copy of the same caption had already been
  fixed to the M164 point-value scalar. This was invisible while the
  shipped JSON still had the pre-P0.4 array structure (the stale data
  accidentally kept the stale code "working"); regenerating with the
  corrected point-value schema would have silently rendered
  "undefined–undefined kg" in that caption. Fixed to match the already-
  corrected sibling and to additionally surface the disclosed sensitivity
  range via the new `urbanMixedSensitivityRangeKg` field. Verified by
  direct evaluation of the fixed template literal against the regenerated
  JSON values (jsdom's console-error count alone would not have caught this
  class of bug, since `undefined–undefined` is valid non-throwing JS).

**Re-verification after the P1.4/latent-bug JSX changes.** `build_html.js`:
same clean provenance-gate result as the first build this tranche, no new
warnings. jsdom: 9/9 tabs, 52 buttons, 0 console errors (unchanged).
`summary_arrays.json` key-diff against the original: still exactly the same
5 keys (`cellHealthTrend`, `constantProvenance`, `rawManifest`,
`socHysteresis`, `socHysteresisV2`) -- the P1.4/latent-bug fixes are
JSX-only and don't touch the arrays payload. `drive_master.csv` MD5
unchanged.


**Regeneration (arrays-only, no M119-v2 execution).** Ran
`build_summary_arrays(recompute_m119v2=False, prev_arrays=<shipped>)`
end-to-end: rebuilt the slim raw cache (289/289 files, ~45s, matching the
documented estimate), sourced `odometer_km` unchanged from the previously-
shipped `meta.odometer` (43460 km -- no new reading was provided this
session, so the last-known value was carried forward rather than guessed),
`seasonal_cfg`/`ambient_by_drive`/`session_cfg` read directly from
`summary_config.json`. Used the `raw_only/`-style clean raw_dir (masters
excluded) documented as the standing `corpus_manifest.py` workaround.
`crossVehicle` and `energyUncertaintyMC` (populated by separate
`crosscheck_vehicles.inject()` / `energy_mc_precompute.py`+
`energy_uncertainty_mc.py` post-steps, not by `build_summary_arrays()`
itself) were carried forward unchanged, since no computational logic in
either path was touched this tranche.

**Verification.** Key-by-key diff of the regenerated 107-key payload against
the shipped one: **5 keys changed** (`cellHealthTrend`, `constantProvenance`,
`rawManifest`, `socHysteresis`, `socHysteresisV2` -- every one of them an
intended fix from this tranche); **0 unintended changes**. `rawManifest`'s
only diff is the disappearance of `e4orce_ambient.csv`/`e4orce_master.csv`
from `typedExclusions`, which is the *correct* effect of using the documented
clean `raw_dir` workaround (they were being mis-typed as auxiliary raw drives
before). All frozen `socHysteresisV2` fitted numerics (`ladder`, `surfaces`,
`sensitivity`, `partialDependence`, every at-risk/event count, `detector`)
verified byte-identical before/after -- no refit occurred. `py_compile`
clean on all 6 edited `.py` files. Pipeline's own acceptance suite: T-01
(peakChargeA, golden-snapshot drift flagged as expected per its own design --
n=219→289), T-01b, T-02, T-03, T-04 all PASS. `build_html.js`'s provenance
gate: no abort; `socHysteresisV2` correctly reported "stale but disclosed"
(259 vs 289 basis); `energyUncertaintyMC` within its own tolerance (-0.02 kWh,
0%). jsdom: 9/9 tabs, 52 inner buttons, M119-v2 section rendered, 0 console
errors. `drive_master.csv` MD5 unchanged (`44f8fd8...`); spot-checked raw
CSVs byte-identical to source.

**Isolation scope.** Changed: `compute_summary_arrays.py`,
`m119v2_model.py`, `xtrail_summary.jsx`, `summary_config.json`,
`energy_uncertainty_mc.py` (source), `summary_arrays.json`,
`xtrail_dashboard.html` (regenerated). Unchanged: `drive_master.csv`, every
raw CSV, `degradation_trends.py`/`.json` (P0.2's authoritative object was
already correct; only its *consumers* needed fixing), `energy_mc_precompute.py`
(comment-only elsewhere, no logic touched),
`crosscheck_vehicles.py`/`crosscheck_events.py`/`corpus_manifest.py` (not
edited; their outputs carried forward).

**Unresolved / needs Andrii's input:**
1. P0.5's 5.0 Ah -> kWh sensitivity analysis needs a defensible pack-voltage
   range decision before it can be computed.
2. P1.4's user-facing *display labels* are now fixed everywhere (chart
   legends, captions, both regenByType and socPatterns consumers); the
   underlying internal `type` string values (e.g. still literally "Pure
   regen") and the `charge_pure_regen_kwh` master-column name were
   deliberately left unrenamed -- they're internal identifiers, not
   reader-facing claims, and renaming them would need a coordinated
   Python+JSX change plus a master-column rename, out of scope for a
   source-only pass. Flag if you'd like that done as its own tranche.
3. P1.1, P1.2, P1.3, P1.5, P1.6, P1.7, P1.9, P1.10 were spot-checked (each
   with concrete evidence in this and the prior response), not exhaustively
   verified line-by-line the way P0 was.
4. P2 items 2.1-2.10: reviewed at accept/modify/defer level only (see chat
   response), none implemented yet.
5. Article-only cross-check (deliverable 5 of the remediation prompt) could
   not be produced -- the Ukrainian-language article is handwritten and not
   in Project Knowledge.
6. `_T01_GOLDEN` snapshot (n=219, 2026-08-10) is now well behind the current
   n=289 corpus; update if this drift is expected (it is, per the corpus
   having grown through routine ingestion since that date) and confirmed
   reviewed.

## M179 (2026-08-28) — Audit 2026-08-27 remediation, tranche 2c (final): M119-v2 machine-checkable freeze stamp + explicit recompute-on-demand policy (P0-03)

**Trigger.** M177's provenance gate could already detect that `socHysteresisV2`
was stale (training basis 259 drives < current 289) and that its
`recomputeMode==='carriedForward'` string was present, but "the string is
present" is not the same claim as "this staleness is sanctioned" — a block that
merely forgot to set `recomputeMode` for some other reason would have looked
identical to a properly-disclosed carry-forward. P0-03 asked for the disclosure
to be explicit; this closes that gap with a machine-checkable marker rather than
relying on the mode string or prose alone, and states the recompute policy
explicitly: **M119-v2 recomputation is performed only on the user's explicit
demand for that session, never automatically and never merely because the
corpus has grown.**

**Method.** `compute_summary_arrays.py`'s M148 carry-forward branch now stamps
`socHysteresisV2` with `frozenBasis: true`, `recomputeBlockedReason` (states the
OOM cause) and `recomputePolicy` (states the demand-only policy in full) whenever
the block is carried forward unchanged; the fresh-fit branches (explicit
`recompute_m119v2=True`, and first-run-ever) stamp `frozenBasis: false` /
`recomputeBlockedReason: None` so the field is never silently absent either way.
`build_html.js`'s M177 gate was tightened to require `frozenBasis===true`
specifically (not just the mode string) before treating a stale
`socHysteresisV2` as disclosed — verified this catches a regression case (mode
string present, freeze stamp absent) that the M177-only check would have missed.
The dashboard's existing carried-forward banner (`xtrail_summary.jsx`, already
present pre-audit) is sharpened to state the demand-only policy in the same
words, rather than the softer "run on demand (it is computationally heavy)."

**Verification.** Applied the stamp to the shipped 259-drive-basis block
(pure carry-forward re-stamp; no refit attempted — see *Recompute status*
below). Gate re-run: `socHysteresisV2` reports "[stale, disclosed]" via the new
check and does not abort; regression-tested by stripping `frozenBasis` alone
(mode string left intact) — gate correctly ABORTS with "STALE & UNDISCLOSED";
restored cleanly. jsdom 9/9 tabs, 52 inner buttons, 0 console errors; M119-v2
section confirmed rendered; the new `V.frozenBasis` binding confirmed correctly
compiled into the bundle.

**Recompute status.** No refit was attempted in this tranche — this is by
design, not an oversight. A true M119-v2 refit reliably OOM-kills this
environment's ≤4 GB sandbox (M148) and was not requested. Per the policy this
milestone encodes, the next refit happens only when explicitly requested
(`recompute_m119v2=True` / `--recompute-m119v2`), on a host with sufficient RAM.

**Isolation scope.** Changed: `compute_summary_arrays.py` (freeze-stamp logic),
`build_html.js` (gate tightened to `frozenBasis`), `xtrail_summary.jsx` (single
hunk, disclosure text), `summary_arrays.json` (**`socHysteresisV2` block only**
— key-diff confirms 1/107 top-level keys changed), `xtrail_dashboard.html`
(rebuilt). `drive_master.csv` unchanged (`44f8fd8…`). `py_compile` clean.

**Audit 2026-08-27 status after this tranche.** All five P0 findings addressed
(P0-01 ✓ M176, P0-04 ✓ M178, P0-05 ✓ M176, P0-02 enforced via the M177/M179
provenance gate with the physical single-DAG unification explicitly deferred as
a separate, larger reengineering task, P0-03 ✓ this milestone); P1-02 ✓ M178.
Remaining audit items (parasitic-literal sweep, further narrative-generation
cleanup, the P0-02 DAG unification itself, HPPC/bench capacity ground truth,
winter/cold logging) require either a scoping decision, additional hardware
resources, or calendar time, and are catalogued but not started.

## M178 (2026-08-28) — Audit 2026-08-27 remediation, tranche 2b: energy-MC regeneration + de-hardcoded release constants (P1-02, closes P0-04 value residual)

**Trigger.** The M177 provenance gate flagged `energyUncertaintyMC` as stale
(nominal 1130.2847 vs current 1188.1 kWh, +4.87 %) — the P1-02 finding — and this
same block holds the P0-04 `offsetGrossSensitivity` value, which was therefore
also stale (3.5073 kWh at a −0.4055 A offset, vs the audit's independently
computed current +3.7641 kWh at −0.4062 A).

**Root cause.** `energy_mc_precompute.py` and `energy_uncertainty_mc.py` carried
the released offset (−0.4055), its 95 % CI ([−0.457, −0.311]) and the
net-correction magnitude (19.83 kWh) as HARDCODED literals from a 274-row corpus,
and the block was injected once and never regenerated. As the corpus grew to 289
drives (offset −0.4062, CI [−0.463, −0.329], net-correction 21.0 kWh) the block
silently diverged.

**Method.** (1) Parameterised both scripts: `build()` now takes
`offset_point_a` / `ci95a` / `net_correction_kwh` (module constants demoted to
fallback defaults), and both `__main__` blocks SOURCE the current values from
`summary_arrays.json`'s `offsetUncertainty` block (`pointEstimateA`, `ci95A`,
`correctionScope.netCorrectionMagnitudeKwh`) so a regeneration is self-currenting
and cannot re-hardcode a stale constant. Prose strings that embedded the literals
(e.g. "−0.4055 A", "[−0.457,−0.311]", "=19.83 kWh") are now f-strings bound to the
sourced values. (2) Re-ran the Tier-1 raw re-integration over the current corpus
(277 of 289 drives carry the BMS current/voltage channels; the other 12 have no
gross data in the master either, so coverage is consistent) — independent
re-implementation matches the shipped `drive_master.csv` gross columns to
5e-05 kWh at the 1500 ms nominal tolerance, confirming it is not a redrafted
approximation. (3) Re-ran the B=20 000 Monte Carlo (seed 20260822, deterministic)
and injected the fresh block.

**Before/after.** `energyUncertaintyMC.grossThroughputMC.nominalReleasedThroughputKwh`
1130.2847 → **1188.1206** (= `meta.grossThroughputKwh` 1188.1, gate now clean);
GTC nominal → 565.772, FCE → 282.886 (matching the audit's current 565.8 / 282.9).
`offsetGrossSensitivity`: atPointEstimateOffsetA −0.4055 → **−0.4062**;
throughputShiftKwh 3.5073 → **3.7641**; throughputShiftPct 0.3103 → **0.3168**;
across-CI [.,.] → **[3.0487, 4.2905]** — all three exactly reproducing the audit's
independent numbers. This **closes the P0-04 value residual**: the dashboard's
gross-offset-sensitivity paragraph now renders the current +3.7641 kWh / +0.3168 %.

**Isolation scope.** Changed: `energy_mc_precompute.py`, `energy_uncertainty_mc.py`
(parameterisation + sourcing), `summary_arrays.json` (**`energyUncertaintyMC`
block only** — key-diff confirms 1/107 top-level keys changed; the injected block's
schema is byte-compatible with the prior one, so all JSX bindings are unchanged),
`xtrail_dashboard.html` (rebuilt). Regeneration caches `energy_mc_precompute.json`
/ `energy_uncertainty_mc.json` produced. `drive_master.csv` unchanged (`44f8fd8…`).
Validation: `py_compile` both scripts; MC schema equality vs prior block confirmed;
`build_html.js` provenance gate now reports `energyUncertaintyMC` current (0 %
drift, WARN cleared); jsdom 9/9 tabs, 0 console errors; refreshed sensitivity
confirmed in rendered DOM. Remaining gate WARN: `socHysteresisV2` (M119-v2,
259/289) — the sole open staleness, addressed next (freeze-with-disclosure here;
true refit needs a >4 GB host).

## M177 (2026-08-28) — Audit 2026-08-27 remediation, tranche 2a: injected/carried-forward block provenance gate (P0-02/P0-03 enforcement)

**Trigger.** Audit P0-02 (crossVehicle + energyUncertaintyMC injected out of band,
socHysteresisV2 carried forward → "rebuild ≠ release") and P0-03 (M119-v2 shipped
on a 259-drive fit against a 289-drive corpus). Investigation found the
*reader-facing* half of P0-03 already satisfied — `xtrail_summary.jsx` conditionally
renders a "Carried forward … last fit on {nDrivesCovered} drives … current
{currentCorpusSize}-drive corpus … re-fitting on demand" disclosure whenever
`recomputeMode==='carriedForward' && currentCorpusSize!==nDrivesCovered`. The real
gaps were (i) `crossVehicle`/`energyUncertaintyMC`/`socHysteresisV2` are **absent
from `REQUIRED_BLOCKS`**, so a payload missing an injected block would build clean
and ship blank sections, and (ii) nothing surfaced basis staleness to the
*operator* at build time.

**Method.** Added a release-provenance gate to `build_html.js` (immediately after
the REQUIRED_BLOCKS and M94 gates). For each out-of-band/carried-forward block it
checks presence and compares the declared basis to the current corpus:
`crossVehicle._meta.nPrimary` and `socHysteresisV2.nDrivesCovered` against
`meta.totalDrives`; `energyUncertaintyMC.grossThroughputMC.nominalReleasedThroughputKwh`
against `meta.grossThroughputKwh` (≥0.5 % divergence = materially stale). Verdicts:
a MISSING block or a STALE-and-UNDISCLOSED block aborts the build; a
STALE-but-DISCLOSED block (carry-forward marker / dataQualityNote present) prints
a WARN but never blocks — a disclosed carry-forward is by design (e.g. the OOM-heavy
M119-v2 refit), so the gate enforces *disclosure*, not *freshness*. This makes
"rebuild ≠ release" a checked, operator-visible condition instead of a silent one.

**Before/after.** Current build now emits a provenance summary: crossVehicle basis
289 == current 289 (clean); socHysteresisV2 basis 259 vs 289 (lags 30)
[stale, disclosed → WARN]; energyUncertaintyMC nominal 1130.2847 vs 1188.1 kWh
(+57.82 kWh, +4.87 %) [stale, disclosed → WARN]. Verified the gate ABORTS on a
dropped `crossVehicle` (MISSING) and on a `socHysteresisV2` with `recomputeMode`
stripped (STALE & UNDISCLOSED); both restore to a clean build. The two WARNs are
the honest, operator-facing surfacing of the P0-03 (M119-v2 259-basis) and P1-02
(stale energy MC / stale offsetGrossSensitivity) residuals that tranche 2b will
clear.

**Isolation scope.** Changed: `build_html.js` only. `summary_arrays.json` and
`xtrail_dashboard.html` are byte-identical to their M176 state (MD5 unchanged —
the gate is build-time only and emits no payload); `drive_master.csv` unchanged
(`44f8fd8…`). Validation: `build_html.js` all gates pass (2 disclosed-staleness
WARNs, 0 aborts); FAIL modes proven; jsdom 9/9 tabs, 0 console errors.

**Deferred to tranche 2b.** The *physical* single-DAG unification (folding
`crosscheck_vehicles.py`/`crosscheck_events.py`/`energy_uncertainty_mc.py`
production into one reproducible `build_summary_arrays` entry point so no post-hoc
mutation is needed) and the actual refreshes the gate now flags — regenerate the
energy MC (P1-02, ~500 s raw pass; also refreshes the P0-04 `offsetGrossSensitivity`
value), and either refit M119-v2 (needs a >4 GB host — OOM-blocked here) or formally
freeze it with the disclosure already shipped (P0-03). The gate ensures none of
these can be forgotten at release.

## M176 (2026-08-28) — Audit 2026-08-27 remediation, tranche 1: manifest-gated cohort selection (P0-01) + TOST estimator-reference coherence (P0-05)

**Trigger.** Independent deep audit (`XTrail_ePOWER_Deep_Project_Audit_2026-08-27`),
two Critical (P0) findings addressed here; the remaining P0/P1 items are deferred
to tranche 2 (see *Deferred* below).

**P0-01 — cohort selection was unsafe by default.** `build_master_from_raw`
selected drives with a bare `glob('2026*.csv')`, which matches the two
discontinued `*_comparison` captures: the documented one-command path selects
291 files while the shipped master is 289. The correct exclusion had been
happening out of band, so a future release could silently re-contaminate every
statistic with no code change.
*Method.* Added `_select_canonical_cohort` (+ `_load_cohort_manifest`), driving
selection from the typed `raw_manifest.json` `role` records (canonical /
comparison_only / auxiliary) rather than a glob. Fails loud on any missing
canonical file; new `--strict-cohort` release gate enforces exact-set equality
(rejects any untyped orphan); default ingest mode admits genuinely-new canonical
files append-only with a notice; filename-marker exclusion retained only as a
no-manifest fallback. Threaded `manifest_path` / `strict_cohort` through
`run_pipeline` and `__main__`.
*Before/after.* raw glob 291 → selected **289** (== master file set exactly);
strict gate passes cleanly today; verified to raise on injected orphan (strict),
on a missing canonical (both modes), and to fall back safely with no manifest.
**Master is unchanged** — the 289-set is now a checked invariant, not an
accident.

**P0-05 — TOST paired a mixed-effects slope/SE with a cluster-OLS reference df.**
For `resistanceVreg`, `primaryEstimator == mixedEffects` (non-singular at 289
drives), so the TOST consumed the mixed-model slope/SE (1.3902 / 0.8208) but a
`t(df=57)` reference whose df = day-clusters−1 from the *cluster-robust OLS* — an
invalid hybrid. The prior M158 guard comment asserted this branch was "not
reachable … both are OLS"; that assumption went stale as the corpus grew (it was
true only while the resistance mixed model was still singular).
*Method.* The equivalence test now draws slope, SE, and reference df from one
coherent estimator — the convergence-independent cluster-robust OLS the module
was designed around (audit option "use cluster OLS throughout"). Added
`tostEstimatorBasis: 'clusterRobustOLS'` to both metrics; headline
`primaryEstimator` (point estimate) is untouched. A Kenward-Roger/Satterthwaite
mixed-model equivalence test is explicitly left as a separate, larger task.
*Before/after (resistanceVreg TOST).* tostSlopeUsed 1.3902 → **1.3928**;
tostSeUsed 0.8208 → **0.7583**; releasedEquivalence.equivCI90 [0.0178, 2.7626] →
**[0.1249, 2.6607]**; refDist stays t(df=57) but now legitimately.
**equivalent = False on every bound, unchanged — no scientific conclusion
flipped**, the inference is merely made coherent. cellSpread unchanged (already
cluster-OLS) beyond the new `tostEstimatorBasis` field.
*Dashboard narrative.* The Methods/Statistical-inference paragraph in
`xtrail_summary.jsx` claimed the mixed model was "degenerate for both metrics …
never the released estimator" — provably false for resistance. Replaced with a
self-correcting narrative bound to `S.degradationTrends.*.primaryEstimator` and
`tostEstimatorBasis` (renders "resistance … the mixed-effects slope; cell-spread
… the cluster-robust OLS slope; TOST on the cluster-robust OLS estimator").

**Isolation scope.** Changed: `compute_drive_summary_v6.py` (cohort guard),
`degradation_trends.py` (TOST basis), `summary_arrays.json`
(**`degradationTrends` block only** — key-diff confirms 1/107 top-level keys
changed, key set preserved), `xtrail_summary.jsx` (single hunk),
`xtrail_dashboard.html` (rebuilt). `drive_master.csv` MD5 unchanged
(`44f8fd8145496388870e8fa6cb40fd68`). Validation: `py_compile` both scripts;
degradation before/after key-diff (only resistance TOST fields + both
`tostEstimatorBasis`); `build_html.js` REQUIRED_BLOCKS + M94 gates pass; jsdom
9/9 tabs, 52 inner buttons, **0 console errors**; corrected narrative confirmed
in rendered DOM. Pre-existing hardcoded-literal build WARNING (259/93/… drives)
is untouched — it belongs to the deferred literal sweep, not this tranche.

**Deferred to tranche 2 (audit items not addressed here).** P0-02 out-of-band
injection of `crossVehicle`/`energyUncertaintyMC` + `carriedForward`
`socHysteresisV2` (needs the single-DAG rebuild); P1-02 stale energy MC — note
this also makes `offsetGrossSensitivity` stale (throughputShiftKwh 3.5073 vs
audit-current 3.7641), the residual of **P0-04** (whose correction-scope
descriptor + raw-re-integration mechanism already ship correctly; the article's
"gross is offset-corrected" claim is author-side); P0-03 M119-v2 disclosure;
and the parasitic-literal sweep + estimator-narrative generation elsewhere.

## M175 (2026-08-27) — Restore the M174-era Capacity-Fade redesign lost to a stale-source overwrite

**Root cause.** A same-day redesign of the Charts-tab `ProjectionView` (comment-dated
"redesigned, 2026-08-27" in the recovered build) was carried out against
`xtrail_summary.jsx` but never landed back in the project copy of that file.
Later same-day work (M172 ingestion, M173 `hvcEngine80C` split retirement, M174
mountain-window/cadence/dissipation fixes) was applied on top of the older,
pre-redesign source, silently reverting the capacity-fade section to its
M61/M64-era design (five-trajectory envelope chart + `SensitivityMatrix`
crossing-year table) while every other section kept moving forward. Recovered
from a previously-exported build (`xtrail_dashboard_capacity_fade.html`,
289-drive corpus state, i.e. contemporaneous with M172/M173) supplied by
Andrii.

**Fix.** Reconstructed the redesign in `xtrail_summary.jsx` by diffing the
recovered build against the current build at the compiled-output level,
isolating exactly the capacity-fade delta from the legitimate M172–M174 deltas
(mountain-window bound, `hvcEngine80C` native-class retagging, dissipation-chart
wording, polling-cadence caveat — all confirmed newer than the recovered
snapshot and left untouched):

- `ProjectionView` replaced with the redesigned horizontal bar-chart-by-scenario
  view (evidence-class palette: measured/archetype/modeled/limitation), with
  every figure bound to `S.fadeModes.capacity` / `S.cycleProjections` /
  `S.observedMix` / `S.constantProvenance` / `S.realisticBlend` /
  `S.seasonalRate` — no literals.
- `SensitivityMatrix` (dead code post-M114: read `crossingYr[]` /
  `thresholdSpanYr[0]`, both null since the M114 crossing-year retraction)
  removed entirely; no remaining call site.
- Technical-detail block (SoC-level/thermal/seasonal-tail sensitivity) now
  wrapped in `Collapsible` (title "Technical detail — thermal, SoC-level &
  seasonal-tail sensitivity") instead of a bare fragment.
- Evidence-status caption, Chart-P capacity-fade summary line, the M92
  observed-mix paragraph, and the F-04 methodology note all had their
  crossing-year/"sensitivity matrix" language retired to match the M114
  retraction; the stale `view==="projection"` caption block (still describing
  the removed five-trajectory chart) deleted, and its parent caption strip now
  skips rendering for the projection view (the new `ProjectionView` carries its
  own narrative inline).

**Scope / isolation.** `xtrail_summary.jsx` only; `summary_arrays.json`,
`summary_config.json`, `drive_master.csv` (MD5 unchanged), and all pipeline
`.py` scripts untouched — this is a JSX/HTML-only content restoration, not a
recompute. Rebuilt `xtrail_dashboard.html` diffed against the recovered build:
zero remaining differences in the capacity-fade region; all other differences
map 1:1 to the legitimate M172–M174 entries above. `py_compile` n/a (no Python
changed); `build_html.js` REQUIRED_BLOCKS + M94 stale-key gates pass; jsdom
9/9 tabs, 52 inner buttons, 0 console errors.

## M174 (2026-08-27) — Bound the M57 mountain-trip window; disclose ramp-detector polling-cadence sensitivity; reconcile the two dissipation charts

Triggered by Andrii flagging three items against the low-speed-dissipation /
mountain-pattern / high-speed-blending sections. All three resolved; only
`summary_arrays.json['mountainPattern']` changed in the data payload (strict
key-by-key isolation, 106/107 top-level keys byte-identical; `drive_master.csv`
untouched — this is an arrays-only + prose change, not an ingestion).

### (1) M57 window was an open-ended tail, not the trip — DATA FIX

`_mountain_pattern` selected the trip with `dm['date'] >= '2026-07-18'` and **no
upper bound**. When M57/M60 were authored (2026-07-27) that captured the
documented **53-drive, Jul 18–26** window; as ordinary post-trip daily driving
was appended through Aug 26 the same filter silently grew the "Carpathian trip"
to **148 drives / 3378.9 km**, contradicting this function's own docstring
("Jul 18-26 ... 53-drive window") and the still-present M60 stale-check comment
in the JSX Conclusions tab ("now spans Jul 18-26 across 53 drives"). It also
diluted every gate statistic with a month of flat, low-SoC-ceiling driving.

Empirical basis for bounding at Jul 26 (all recomputed against the raw corpus):
- **97%** of the window's motored-unfuelled seconds (1275 of 1316) fall on or
  before Jul 26; the 40 days after add **95 drives but only 41 motored s**.
- Mountain elevation (GPS altitude) appears **only Jul 24–26** (peak **1028 m**;
  Kyiv ≈ 150 m); every August drive in the old window sits at 120–222 m.
- Restoring the `<= '2026-07-26'` bound reproduces the docstring's documented
  correlations **exactly**: ρ_SoC **0.82** (had drifted to 0.62), ρ_relief
  **0.60**, partial ρ_relief|SoC **0.25 (p=0.077)** ("~0.25, p~0.08").

**Fix:** `TRIP_START='2026-07-18'`, `TRIP_END='2026-07-26'` bound added to the
filter. Regenerated `mountainPattern` via the unchanged pipeline function
(fidelity-checked: the pre-fix harness reproduces the on-disk 148-drive block
byte-for-byte before the change). New block: window **53 drives / 1707.5 km**;
dissipation **1275 s / 19 active drives**; gate ρ_SoC 0.62→**0.82**; incidence
low bins (<72.5 / 72.5-75) 67+40→**23+9** drives; gradeCoverage nFiles 20→**5**
(only the trip's Jul 24–26 GPS-altitude drives, not August Kyiv driving);
torqueGradeCalibration n 3610, r² 0.296. All JSX/Conclusions figures bind to
`S.mountainPattern.*` and update automatically; no hardcoded window literals
existed.

### (2) Polling-cadence sensitivity of the M116/M118 event detectors — DISCLOSED

Andrii asked whether the faster polling now in use influences the generator-ramp
segmentation and power-blending sections. Investigation confirms it does, in a
bounded way, and the section previously did not disclose it. The RPM channel's
native cadence is ~1.2 s (≈0.83 Hz) for most of the corpus and steps to ~0.78 s
(≈1.28 Hz) from ~2026-08-14 (same logging-generation family as the current-channel
shift documented at M102/M126/M170). Both `_buffer_impulse_events` (M116) and
`_ramp_latency_events` (M118) segment the **native** stream (no fixed-grid
resample), so their resolution tracks cadence. A within-drive control (fast
drives re-run after decimation back to ~1.2 s, holding the population fixed)
isolates the effect:
- **Cadence-sensitive:** resolved event count (+~21%: 625→518 events when the
  63 fast drives are decimated) and the ramp-latency distribution (median
  0.76→1.2 s; zeroLatencyPct 23→30 pp — the zero-latency figure is partly a
  resolution floor, already flagged in the prose). Pooled counts/latencies are
  therefore a cadence-weighted mixture, not a physical trend.
- **Cadence-robust:** the plateau segmentation itself (250 rpm bins, ≥3 s dwell,
  both coarse vs either interval) — nPlateaus 1.84→1.81, dwell 12.7→13.2 s,
  transitions/event 0.84→0.81 essentially unchanged — so the "discrete load
  points" conclusion is not a sampling artefact. The M41 blend-share / deficit /
  saturation-gate null run on a fixed 1 Hz grid and are cadence-immune.

**Change:** a bounded "Polling-cadence caveat (M174)" note added to the M118
subsection of the High-Speed Power Blending section. Qualitative/directional,
no new hardcoded figures. No data recompute (the M116/M118 keys are unchanged;
this discloses an existing property, it does not correct a value).

### (3) "Buffer-Saturation Dissipation at Low Speed" ↔ "Mountain-Road Pattern (M57)" reconciliation — PROSE FIX

Andrii flagged that the two sections read as mixed and that the M57
reconciliation note said "The two panels are consistent" while only one chart is
visible in that section. Correct: the note compares the M57 incidence chart with
the corpus-wide chart in the **separate** section above; they are never shown
side by side. Reworded the M60 note and its code comment to name the companion
section explicitly and to say "the two **charts** are consistent" rather than
"panels"; tightened the intro ("this trip" not "this one week"). Live figures
(denominators, per-bin comparison, the 90%-of-corpus-motored-seconds share) are
bound to the pipeline and updated with the new 53-drive window.

### Validation

`py_compile` clean; `summary_arrays.json` round-trips; `build_html.js`
REQUIRED_BLOCKS + M94 stale-key gates pass; jsdom 9-tab click-through 0 console
errors; targeted acceptance checks pass (rendered window "(53 drives, 1707.5
km)", "148 drives" absent, "two panels are consistent" absent / "two charts are
consistent" present, gate ρ=0.82, cadence caveat present).

## M173 (2026-08-27) — Retire the city_short/city_long distance split on `hvcEngine80C` (Section 2 narrative fix)

Triggered by Andrii flagging that the Engine Warm-Up Curve section's "M30
short/long urban trips" prose reflected a classification no longer in use.
Investigation found this was a real, load-bearing inconsistency rather than
stale wording: the pipeline carried **two contradictory docstrings** on the
same computation. `_cycle_projection`'s M86 comment claimed `hvcEngine80C`
had already been migrated to the native `CLASS_ORDER` taxonomy like every
sibling condition-class array in the module (`hvcTurboActivity`, `socBand`,
`warmupCurve`, engine trigger/stop SoC); `self.hvc_warm`'s own `__init__`
comment claimed the opposite — that the retired `DIST_BINS`-style
city_short (\<5km) / city_long (5–20km) urban split was a *deliberate,
permanent* holdout ("time-to-80°C is a trip-duration question, not a
driving-condition question"). The live code matched the second docstring,
and the module's own top-of-file note on `DIST_BINS` ("retained ONLY as a
legacy/reference constant — no longer applied anywhere") was therefore
false: it was being re-implemented inline for this one metric. The split
also silently dropped every urban trip \>20km from the metric entirely
(`bucket=None`, undisclosed in the JSX) — a second, independent defect.

**Fix (methodology decision, not a data correction):** `hvcEngine80C.urban`
is now a single native-`CLASS_ORDER` bucket, computed identically to mixed /
mixed_highway / highway (no distance sub-split, no upper-distance
exclusion) — closing the one holdout and making the M86 docstring's claim
actually true. `_warm_str` now reports `with_timing=True` for `urban` too,
consistent with its three siblings.

- **`urban` (was `city_short`/`city_long`):** 53% (n=116, <5km) / 96%
  (n=67, 5–20km) → single **72% of drives (n=214), typically within 2–7
  min**. n rises from 183 to 214 because the 31 urban drives >20km — with
  raw coolant telemetry, previously excluded outright — are now counted,
  not because of any change to which drives reach 80°C.
- **`highwayVsCity` "Engine reaches 80°C+" row:** the two-part "short
  trips <5km: ... · long trips 5-20km: ..." caption is replaced by the
  same unified figure, matching how the other three columns of that row
  are already presented.
- All nine other `highwayVsCity` rows and every other `summary_arrays.json`
  key are unchanged (key-by-key diff against the pre-fix rebuild: exactly
  `hvcEngine80C` and `highwayVsCity` differ, 105/107 byte-identical;
  `crossVehicle` and `rawManifest` carried forward byte-identical — neither
  depends on this computation).

### JSX (Section 2 — Engine Warm-Up Curve)

`xtrail_summary.jsx`'s M30-tagged caption line ("urban short-trip ...;
urban long-trip ...; mixed highway ...; highway ...") is replaced with a
single `urban` figure retagged **M173**, and a `mixed` figure is added —
the class was already computed but had been omitted from this one caption
line (all four `CLASS_ORDER` classes now appear, matching the rest of the
section and the Comparison tab). No other prose in Section 2 referenced the
retired split; the distance-domain warm-up chart itself (`WarmupCurve`,
`S.warmupCurve`) was already on native `CLASS_ORDER` per M86 and is
untouched.

### Validation

`py_compile` (all 16 pipeline scripts) · full raw-pass rebuild via
`build_summary_arrays` (fresh schema-v5 slim cache, all 289 canonical +
2 comparison-only + 9 e4ORCE files, `recompute_m119v2=False`,
`prev_arrays`=pre-session state — harness cross-checked first against an
unmodified-pipeline rebuild, which reproduced the shipped
`summary_arrays.json` at 105/106 keys byte-identical, `crossVehicle`
excepted since `crosscheck_*.inject()` weren't re-run) · `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates pass; the standing non-fatal
hardcoded-literal WARN fired on the same 8 pre-existing historical-prose
numbers it always has) · jsdom 9-tab click-through (9/9 tabs, 52 inner
buttons, 0 console errors, M119-v2 section rendered) · T-01 through T-04
acceptance tests (all PASS; T-01b live cross-check 213.0 A = 213.0 A;
T-01 golden-snapshot drift note is the same pre-existing informational-only
n=219→289 drift carried since M108) · leaf isolation-diff (`drive_master.csv`
and `summary_config.json` byte-identical throughout; every pipeline script
other than `compute_summary_arrays.py` byte-identical to Project Knowledge;
only `compute_summary_arrays.py`, `xtrail_summary.jsx`,
`summary_arrays.json`, `xtrail_dashboard.html` changed).

## M172 (2026-08-26) — Routine ingestion: 2 new Aug-26 drives (287→289)

Standard incremental append per standing workflow, no methodology change.
Two evening legs (20:38→23:31), both `sign_check ok`, `f_domain`-clean,
`ens_outlier_v2`-clean, both classified `urban`.

D1 (`20260826_203739.csv`, 32.1km, urban, +19→+17→+18°C): SoC 61.0→52.5,
net corr2p +0.36/100km (+0.1164 kWh absolute over the whole leg);
pct_highway=6.0%; clears the 80-120km/h deficit gate (band_80_120_s=175.7s,
deficit_80_120_pct=38.9%, deficit_80_120_valid=True).
D2 (`20260826_224518.csv`, 30.9km, urban, +18→+14°C): SoC 53.0→53.0 —
essentially net-neutral over the whole leg, net corr2p −0.07/100km
(−0.0212 kWh absolute); pct_highway=5.8%; clears the 80-120km/h deficit gate
(band_80_120_s=144.9s, deficit_80_120_pct=62.5%, deficit_80_120_valid=True).
Both legs sign_check ok, f_domain-clean, ens_outlier_v2-clean throughout —
D2 sits essentially net-neutral over its full-length leg, another clean
illustration of the study's central buffer-not-reservoir framing.

Both files carry the identical 79-column raw schema as the immediately
preceding Aug-25 files (header-verified before ingestion, not assumed) —
no PID-configuration change.

### What changed

- **`drive_master.csv`**: 287→289 rows (182 cols unchanged). Procedure:
  archive 16 ML/domain columns → `analyze_bytes` × 2 → append+sort →
  `postprocess_master` on the full 289-row frame → restore the 16 frozen
  ML/domain columns from archive for the 287 pre-existing rows. Pre-restore
  diff: iso_score/lof_score moved on 274/275 of 287 rows (continuous
  sklearn scores refit on n=289 rather than n=287, a genuine refit, not
  nondeterminism); boolean flags moved on 0-8 rows each (f_domain/
  ens_invalid/ens_outlier_v2/f_domain_2p: 0 diff — consistent with the M47
  finding). Post-restore: **0/16 diffs**, frozen-block byte-exact. Twelve
  continuous-correction columns (`I_offset_A_applied`, `offset_kwh_removed`,
  `net_draw_kwh_corr[2p]`, `energy_residual_kwh_corr[2p]`,
  `net_draw_per100km_corr[2p]`, `cell_spread_loaded_p95_adj_[hub_]mv`,
  `I_offset_2p_A_applied`, `offset_2p_kwh_removed`) legitimately moved on
  the pre-existing rows — global offset/spread models recalibrate by design
  on corpus growth; magnitudes are tiny (max ~0.0017 A on the two-pass
  offset, ~0.2mV on spread adjustment), consistent with a 2/287 ≈ 0.7%
  corpus-size bump. All other 158 non-frozen, non-recomputed pre-existing
  columns MD5-identical. Final MD5: `44f8fd8145496388870e8fa6cb40fd68`.
- **`summary_config.json`**: `vehicle.odometerKm` 43,396 → **43,460**
  (`odometerAsOf` → 2026-08-26); two new `ambientByDrive` entries
  (`203739`→[19,17,18], `224518`→[18,14]); one new `sessions` entry and one
  new `sessionGroups` entry ("Aug 26").
- **`summary_arrays.json`**: full rebuild via `build_summary_arrays`
  (frame_loader from a freshly rebuilt schema-v5 slim raw cache —
  `raw_cache.tar` was absent from Project Knowledge this session and was
  rebuilt from scratch for all 289 drives, ~39s — plus `raw_loader` supplied
  for the M170 cadence-density covariate; `recompute_m119v2=False`,
  `prev_arrays`=pre-session state) → `crosscheck_vehicles.inject()` →
  `crosscheck_events.inject()`. **107/107 keys preserved** (0 dropped, 0
  added): 85 changed (corpus-wide statistics legitimately moving on 2 new
  drives) + `crossVehicle` rebuilt fresh by the two inject() calls, 21
  unchanged. `energyUncertaintyMC` carried forward byte-identical from
  pre-session state (Tier-1/2 Monte Carlo re-integration remains separate P2
  audit work, not part of routine ingestion — the key is never touched by
  `build_summary_arrays` itself, so it required an explicit manual
  carry-forward this session after the fresh `build_summary_arrays` call
  dropped it, matching prior-session experience). `socHysteresisV2` carried
  forward correctly — only `currentCorpusSize` moved (287→289), the M147 fit
  itself byte-identical, per the standing OOM-safety procedure
  (`recompute_m119v2=False` default). `powerFade` (M170 cadence-controlled)
  updated on the larger corpus: slope **+0.238 mΩ/mo**, CI **[−1.71, 2.314]**,
  `pSlopeGt0`=0.59 — the CI still comfortably spans zero, consistent with
  the M170 null result. `meta.totalDrives` 287→289, `meta.totalKm`
  7,431.9→**7,494.9**, `meta.grossThroughputKwh` 1,175.2→**1,188.1**,
  `meta.gtcSum` 559.6→**565.8**, `meta.fceSum` 279.8→**282.9**,
  `meta.rfEfcSum` 306.4→**309.9**, `meta.offset2pA` −0.4045→**−0.4062**
  (2 passes, 2 domain-excluded — `20260513_182950.csv`,
  `20260813_144601.csv` — unchanged set). T-01 golden-snapshot note: n
  drifted further (219→289, pre-existing informational-only drift carried
  since M108-era baselines; peakChargeA unchanged at 213.0 A, informational
  only, never gates acceptance).
- **`raw_manifest.json`**: new snapshot `2026-08-26_946e01095144a3bb`
  (parent `2026-08-25_4508c6a531c5181c`), built via the standing
  `raw_only/` workaround (canonical + comparison_only + e4ORCE captures,
  masters excluded, avoiding the `_classify()` `e4orce_master.csv`/
  `e4orce_ambient.csv` misclassification). Integrity: 289 canonical / 2
  comparison_only / 9 auxiliary, `nOrphan=0`, `nMissing=0`,
  `oneToOneCanonical=true`, `clean=true`.
- **`xtrail_dashboard.html`**: rebuilt via `build_html.js` (REQUIRED_BLOCKS
  + M94 stale-key gates pass; the standing non-fatal hardcoded-literal WARN
  fired on the same 8 pre-existing historical-prose numbers it always has —
  unrelated to this batch, verified by grep against `xtrail_summary.jsx`).

### Validation

`py_compile` (all 11 pipeline scripts) · arrays-only regen · `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates pass) · jsdom (9/9 tab buttons click,
52 inner buttons, 0 console errors, M119-v2 section rendered) · T-01
through T-04 acceptance tests (all PASS; T-01b live cross-check
213.0 A = 213.0 A) · leaf isolation-diff (all 15 code/JSX files byte-identical
to Project Knowledge — confirmed via MD5, no methodology change this
session; only `drive_master.csv` / `summary_config.json` /
`summary_arrays.json` / `raw_manifest.json` / `xtrail_dashboard.html`
changed) · `drive_master.csv` MD5 held constant (`44f8fd8145496388870e8fa6cb40fd68`)
across both `crosscheck_*.inject()` calls, per the isolation-diff discipline
assertion built into each.

## M171 (2026-08-25) — Routine ingestion: 3 new Aug-25 drives (284→287)

Standard incremental append per standing workflow, no methodology change.
Three legs spanning the morning-to-evening window (10:26→18:34), all
`sign_check ok`, `f_domain`-clean, `ens_outlier_v2`-clean; two classified
`urban`, one `mixed`.

D1 (`20260825_102604.csv`, 19.5km, mixed, +17→+21°C): SoC 63.0→61.0, net
corr2p +0.06/100km, close to net-neutral (+0.0114 kWh absolute over the
whole leg); pct_highway=10.3%; clears the 80-120km/h deficit gate
(band_80_120_s=183.1s, deficit_80_120_pct=38.4%, deficit_80_120_valid=True).
D2 (`20260825_123247.csv`, 7.7km, urban, +21→+22°C): SoC 48.0→59.5, net
corr2p −2.06/100km — the batch's largest net-charge leg (−0.1587 kWh
absolute over the whole leg); pct_urban=100.0%; no 80-120km/h band time.
D3 (`20260825_183427.csv`, 26.8km, urban, +24→+21°C): SoC 59.0→63.0, net
corr2p −0.29/100km (−0.0789 kWh absolute over the whole leg), the batch's
longest leg (52.43min); pct_highway=4.6%; clears the 80-120km/h deficit
gate (band_80_120_s=134.6s, deficit_80_120_pct=48.2%, deficit_80_120_valid=True).
All three legs sign_check ok, f_domain-clean, ens_outlier_v2-clean
throughout — D1 sits close to net-neutral over its full-length leg, another
clean illustration of the study's central buffer-not-reservoir framing.

All three files carry the identical 79-column raw schema as the immediately
preceding Aug-24 D1/D2/D4/D6 files (header-verified before ingestion, not
assumed) — no PID-configuration change.

### What changed

- **`drive_master.csv`**: 284→287 rows (182 cols unchanged). Procedure:
  archive 16 ML/domain columns → `analyze_bytes` × 3 → append+sort →
  `postprocess_master` on the full 287-row frame → restore the 16 frozen
  ML/domain columns (`drive_cluster_k3`, `iso_outlier`, `iso_score`,
  `lof_score`, `f_iso`, `f_lof`, `f_mad`, `f_domain`, `ens_outlier`,
  `f_iso_i`, `f_lof_i`, `f_mad_i`, `ens_invalid`, `ens_extreme`,
  `ens_outlier_v2`, `f_domain_2p`) from archive for the 284 pre-existing
  rows. Pre-restore diff: 12 of 16 columns showed nondeterministic jitter
  on a handful of rows (`iso_score`/`lof_score` moved on 270/271 of 284
  rows as expected — continuous sklearn scores refit on n=287 rather than
  n=284, a genuine refit not nondeterminism; boolean flags moved on 0-8
  rows each, consistent with the M47 finding that NaN-residual edge rows
  can jitter). Post-restore: **0/16 diffs**, frozen-block byte-exact. Twelve
  continuous-correction columns (`I_offset_A_applied`, `offset_kwh_removed`,
  `net_draw_kwh_corr[2p]`, `energy_residual_kwh_corr[2p]`,
  `net_draw_per100km_corr[2p]`, `cell_spread_loaded_p95_adj_[hub_]mv`,
  `I_offset_2p_A_applied`, `offset_2p_kwh_removed`) legitimately moved on
  the pre-existing rows — global offset/spread models recalibrate by design
  on corpus growth; magnitudes are tiny (max ~0.0017 kWh on offset-corrected
  columns, ~0.3mV on spread adjustment), consistent with a 3/284 ≈ 1.1%
  corpus-size bump. All other 158 non-frozen, non-recomputed pre-existing
  columns MD5-identical. Final MD5: `98ff349ef401238d8cd5d295a77f629f`.
- **`summary_config.json`**: `vehicle.odometerKm` 43,339 → **43,396**; three
  new `ambientByDrive` entries (`102604`→[17,21], `123247`→[21,22],
  `183427`→[24,21]); one new `sessions` entry and one new `sessionGroups`
  entry ("Aug 25").
- **`summary_arrays.json`**: full rebuild via `build_summary_arrays`
  (frame_loader from a freshly rebuilt schema-v5 slim raw cache —
  `raw_cache.tar` was absent from Project Knowledge this session and was
  rebuilt from scratch for all 287 drives, ~43s — `recompute_m119v2=False`,
  `prev_arrays`=pre-session state) → `crosscheck_vehicles.inject()` →
  `crosscheck_events.inject()`. **107/107 keys preserved** (0 dropped, 0
  added): 89 changed (corpus-wide statistics legitimately moving on 3 new
  drives), 18 unchanged. `energyUncertaintyMC` carried forward
  byte-identical from pre-session state (Tier-1/2 Monte Carlo re-integration
  remains separate P2 audit work, not part of routine ingestion — the key is
  never touched by `build_summary_arrays` itself). `socHysteresisV2` carried
  forward correctly — only `currentCorpusSize` moved (284→287), the M147 fit
  itself byte-identical, per the standing OOM-safety procedure
  (`recompute_m119v2=False` default). `powerFade` (M170 cadence-controlled)
  updated on the larger corpus: slope **+0.321 mΩ/mo**, CI **[−1.562, 2.469]**,
  `pSlopeGt0`=0.616 — the CI still comfortably spans zero, consistent with
  the M170 null result. `meta.totalDrives` 284→287, `meta.totalKm`
  7,377.9→**7,431.9**, `meta.grossThroughputKwh` 1,162.03→**1,175.2**,
  `meta.gtcSum` 553.35→**559.6**, `meta.fceSum` 276.67→**279.8**,
  `meta.rfEfcSum` 302.70→**306.4**, `meta.offset2pA` −0.4057→**−0.4045**
  (2 passes, 2 domain-excluded — `20260513_182950.csv`,
  `20260813_144601.csv` — unchanged set). T-01 golden-snapshot note: n
  drifted 219→287 as expected on corpus growth; `peakChargeA` value itself
  unchanged at 213.0 A (informational only, non-gating).
- **`raw_manifest.json`**: rebuilt against a clean `raw_dir` (287 canonical
  + 2 comparison-only + 9 e-4ORCE auxiliary = 298 files on disk),
  deliberately excluding `e4orce_master.csv`/`e4orce_ambient.csv` per the
  standing workaround for the known `_classify()` misclassification bug.
  **Clean: 0 orphans, 0 missing, one-to-one canonical.**
- **`xtrail_dashboard.html`**: rebuilt (1874KB). No JSX/code changes this
  session — every displayed figure re-bound to the live `S.*` keys above
  automatically.
- Deliberately **untouched**: all 10 core pipeline/JSX files
  (`compute_drive_summary_v6.py`, `compute_summary_arrays.py`,
  `crosscheck_vehicles.py`, `crosscheck_events.py`, `corpus_manifest.py`,
  `drive_raw_cache.py`, `build_html.js`, `validate_jsdom.js`,
  `xtrail_summary.jsx`, `m119v2_model.py`) — byte-identical to the
  pre-session baseline (verified by direct MD5 comparison) — this is a
  pure data-ingestion session, no methodology change.

### Validation

`py_compile` (all 11 pipeline scripts) · arrays-only regen · `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates pass) · pinned toolchain confirmed
(React 18.2.0, react-dom 18.2.0, jsdom 22.1.0) · jsdom 9-tab click-through
(9/9 tabs clicked, 52 inner buttons exercised, M119-v2 section confirmed
rendered, 0 console errors) · T-01/T-01b/T-02/T-03/T-04 acceptance tests
all **PASS** (T-01 golden snapshot n drifted 219→287 as expected,
peakChargeA unchanged at 213.0 A) · isolation diff confirming only data
artefacts changed (`drive_master.csv` / `summary_config.json` /
`summary_arrays.json` / `raw_manifest.json` / `xtrail_dashboard.html`); all
10 code/JSX files byte-identical to pre-session baseline. `drive_master.csv`
MD5 verified unchanged throughout the two `crosscheck_*.inject()` calls.

## M170 (2026-08-24) — Power-fade trend: HV-current sampling-cadence normalization; stale `powerFade.note` fixed

**Trigger.** The M25 temperature-controlled power-fade slope (`powerFade.slopeMohmPerMoTctrl`) had drifted monotonically upward across recent batches — roughly −0.001 → +0.60 → +0.77 → +1.19 → +1.28 → **+1.57 mΩ/mo**, with `pSlopeGt0` rising 0.16 → 0.72 → **0.977** and the day-cluster CI just clearing zero (**[0.021, 3.165]**). A jackknife showed the entire zero-crossing was created by the post-Aug-8 drives (slope = −0.001 through Aug 8, +0.49 through Aug 17, +1.19 through Aug 21, +1.57 through Aug 24), i.e. an edge phenomenon on a 3.32-month, single-season (May–Aug 2026) window.

**Diagnosis (mechanism, not battery).** Ruled out empirically, in order: (1) time↔temperature collinearity — refuted, corr(months, T_pack)=0.032, VIF=1.03; (2) linear-T-control misspecification — refuted, slope survives quadratic/cubic-T (1.65/2.10) and a common-T-band restriction (2.57); (3) drive-length/excitation composition — refuted, survives distance/duration/peak-I controls and a ≥20 km & ≥120 A restriction (1.70). What survived: the recent batch carries a genuine ~+7 % `vreg_R` level shift (133.8 vs 124.6 mΩ) **not** explained by mean-T, p95-I, distance, duration, or peak-I. Root cause is the **HV-current logging cadence**: the raw-logging PID configuration changed mid-corpus (see M126, fifth configuration; M102 corrupt-PID rejection at Aug 8), roughly doubling `[BMS] HV Battery Current (A)` coverage (4.1 % → 10.3 % of rows; effective inter-sample interval 1.27 s → 0.82 s). Denser I/V sampling reduces regression dilution and captures more of the true instantaneous sag under the 1500 ms (`V_ALIGN_TOL`) alignment, biasing the load-excited proxy **upward**; because coverage is confounded with calendar time (corr(months, I_coverage)=0.66), the OLS reads the instrumentation shift as a positive time trend.

**Fix.** `_powerfade_trend(dm, raw_loader=None)` (compute_drive_summary_v6.py) now, when a `raw_loader` is supplied, adds the per-drive HV-current sampling density (median inter-sample interval + coverage, via new `_i_channel_sampling_density`) as OLS covariates in both the point fit and the seeded day-cluster bootstrap, so the reported time slope holds logging cadence constant. `raw_loader=None` preserves the pre-M170 design byte-for-byte (postprocess_master report path unchanged). `_power_fade(dm, raw_loader=None)` (compute_summary_arrays.py) threads `raw_loader` through and the `build_summary_arrays` call site passes it; if absent, the block degrades gracefully to uncontrolled and emits an explicit WARNING in `note`.

**Result (corpus-wide, 4000-draw day-cluster bootstrap, nClean=163 unchanged):** cadence-controlled slope **+0.303 mΩ/mo**, CI **[−1.62, 2.462]**, `pSlopeGt0`=0.611 — the CI re-spans zero and the null result is restored. `bTMohmPerDegC` stable (−2.53 → −2.49); `mdeRisePctPerYr` 15.0 → 19.5 (df cost of the two covariates). New field `powerFade.cadenceControlled` (bool).

**Stale-note fix.** The pre-M170 `powerFade.note` hardcoded *"the 95 % day-cluster interval spans zero"* unconditionally; once the confounded slope crossed the boundary this contradicted the shipped CI. The significance clause is now derived from the actual CI (`spans_zero = lo ≤ 0 ≤ hi`) and states whether cadence was controlled.

**Scope / integrity.** Isolation diff: exactly four `summary_arrays.json` keys changed — `powerFade`, `fadeModes`, `officialDisclosureCorrelation` (both consume the trend), and `_provenance` (new `powerFade` entry). 107 top-level keys preserved; no keys added/removed. `drive_master.csv` MD5 `68c6236d6611af3c1250db3d3ff98295` unchanged (cadence computed at fit-time; no new master column, no re-analyze, 16 frozen ML/domain columns untouched). `py_compile` clean on both scripts; `build_html.js` REQUIRED_BLOCKS + M94 gates pass; jsdom 9/9 tabs, 52 inner buttons, 0 console errors. No capacity/SOH/EOL claim; `CAP_KWH` untouched (this metric is CAP-invariant). Winter/cross-season data remains the way to break the single-season confound at the source (cadence normalization neutralizes it in-model but does not substitute for range in T or time).

## M169 (2026-08-24) — Routine ingestion: 7 new Aug-24 drives (277→284)

Standard incremental append per standing workflow, no methodology change.
Seven legs spanning the full day (08:18→22:24), all `sign_check ok`,
`f_domain`-clean, `ens_outlier_v2`-clean; six classified `urban`, one
(`212048`) `mixed`.

D1 (`20260824_081823.csv`, 19.6km, +14→+18°C): SoC 64.0→69.5, net corr2p
−0.68/100km, pct_highway=7.0%; clears the 80-120km/h deficit gate
(band_80_120_s=149.9s, deficit_80_120_pct=21.3%, deficit_80_120_valid=True).
D2 (`20260824_104612.csv`, 9.6km, +18→+19°C): SoC 62.5→48.5, net corr2p
+2.11/100km — the batch's single largest net-discharge leg (+0.2024 kWh
absolute over the whole leg); no 80-120km/h band time. D3
(`20260824_133602.csv`, 5.4km, +20°C constant): SoC 59.0→70.5, net corr2p
−3.69/100km (a per-100km artefact of the short distance denominator —
absolute net draw only −0.1991 kWh over the whole leg); no 80-120km/h band
time. D4 (`20260824_174511.csv`, 12.0km, +24°C constant): SoC 60.5→66.0,
net corr2p −0.55/100km; no 80-120km/h band time. D5 (`20260824_202635.csv`,
13.5km, +21→+19°C): SoC 65.5→63.5, net corr2p +0.35/100km (+0.0470 kWh
absolute); no 80-120km/h band time. D6 (`20260824_212048.csv`, 27.7km,
mixed, +19→+16°C): SoC 61.0→65.5, net corr2p −0.27/100km, the batch's
longest leg (38.04min) and only non-urban drive type (pct_highway=7.1%,
speed_max=107km/h); clears the 80-120km/h deficit gate (band_80_120_s=140.3s,
deficit_80_120_pct=60.7%, deficit_80_120_valid=True). D7
(`20260824_222425.csv`, 2.4km, +16°C constant): a brief 7.01-minute late
hop, SoC 64.5→64.0, net corr2p +0.11/100km — the batch's closest leg to
net-neutral, absolute net draw only +0.0027 kWh over the whole leg; no
80-120km/h band time; the batch's shortest leg. All seven legs sign_check
ok, f_domain-clean, ens_outlier_v2-clean throughout — D5 and especially D7
sit close to net-neutral over their full-length legs, another clean
illustration of the study's central buffer-not-reservoir framing.

D1, D2, D4 and D6 carry the same 79-column raw schema as the immediately
preceding Aug-23 files; D3, D5 and D7 drop the unconsumed 'Середня витрата
палива (л/100 км) 10 sec (L/100km)' rolling fuel-economy display column —
the same logging-app display toggle seen on prior batches (Aug-20 D4,
Aug-23 D2), not a channel change, irrelevant to every pipeline metric
(verified via header diff before ingestion, not assumed).

### What changed

- **`drive_master.csv`**: 277→284 rows (182 cols unchanged). Procedure:
  archive 16 ML/domain columns → `analyze_bytes` × 7 → append+sort →
  `postprocess_master` on the full 284-row frame → restore the 16 frozen
  ML/domain columns (`drive_cluster_k3`, `iso_outlier`, `iso_score`,
  `lof_score`, `f_iso`, `f_lof`, `f_mad`, `f_domain`, `ens_outlier`,
  `f_iso_i`, `f_lof_i`, `f_mad_i`, `ens_invalid`, `ens_extreme`,
  `ens_outlier_v2`, `f_domain_2p`) from archive for the 277 pre-existing
  rows. Pre-restore diff: 12 of 16 columns showed nondeterministic jitter
  on a handful of rows (`iso_score`/`lof_score` moved on 262/264 of 277
  rows as expected — continuous sklearn scores refit on n=284 rather than
  n=277, a genuine refit not nondeterminism; boolean flags moved on 1-8
  rows each, consistent with the M47 finding that NaN-residual edge rows
  can jitter). Post-restore: **0/16 diffs**, frozen-block byte-exact. Nine
  continuous-correction columns (`energy_residual_kwh_corr[2p]`,
  `net_draw_kwh_corr[2p]`, `net_draw_per100km_corr`,
  `offset_kwh_removed`, `offset_2p_kwh_removed`,
  `cell_spread_loaded_p95_adj_mv`, `cell_spread_loaded_p95_adj_hub_mv`)
  legitimately moved on the pre-existing rows — global offset/spread models
  recalibrate by design on corpus growth; magnitudes are tiny (max ~0.0001
  kWh on offset-corrected columns, ~0.3mV on spread adjustment), consistent
  with a 7/277 ≈ 2.5% corpus-size bump. All other 156 non-frozen,
  non-recomputed pre-existing columns MD5-identical. Final MD5:
  `68c6236d6611af3c1250db3d3ff98295`.
- **`summary_config.json`**: `vehicle.odometerKm` 43,249 → **43,339**;
  seven new `ambientByDrive` entries (`081823`→[14,18], `104612`→[18,19],
  `133602`→[20,20], `174511`→[24,24], `202635`→[21,19], `212048`→[19,16],
  `222425`→[16,16]); one new `sessions` entry and one new `sessionGroups`
  entry ("Aug 24").
- **`summary_arrays.json`**: full rebuild via `build_summary_arrays`
  (frame_loader from the freshly rebuilt schema-v5 slim raw cache —
  `raw_cache.tar` was absent from Project Knowledge this session and was
  rebuilt from scratch for all 284 drives, ~43s — `recompute_m119v2=False`,
  `prev_arrays`=pre-session state) → `crosscheck_vehicles.inject()` →
  `crosscheck_events.inject()`. **107/107 keys preserved** (0 dropped, 0
  added): 91 changed (corpus-wide statistics legitimately moving on 7 new
  drives), 16 unchanged. Notably `socHysteresisV2` carried forward
  correctly — only `currentCorpusSize` moved (277→284), the M147 fit
  itself byte-identical, per the standing OOM-safety procedure
  (`recompute_m119v2=False` default). `energyUncertaintyMC` carried
  forward byte-identical (Tier-1/2 Monte Carlo re-integration is separate
  P2 audit work, not part of routine ingestion). `meta.totalDrives`
  277→284, `meta.totalKm` 7,287.7→**7,377.9**, `meta.grossThroughputKwh`
  1,142.06→**1,162.03**, `meta.gtcSum` 543.84→**553.35**, `meta.fceSum`
  271.92→**276.67**, `meta.rfEfcSum` 297.07→**302.70**, `meta.offset2pA`
  unchanged at **−0.4057** (2 passes, 2 domain-excluded —
  `20260513_182950.csv`, `20260813_144601.csv` — unchanged set; v5
  single-pass unchanged at −0.4043). T-01 golden-snapshot note: n drifted
  219→284 as expected on corpus growth; `peakChargeA` value itself
  unchanged at 213.0 A (informational only, non-gating).
- **`raw_manifest.json`**: rebuilt against a clean `raw_dir` (284 canonical
  + 2 comparison-only + 9 e-4ORCE auxiliary = 295 files on disk),
  deliberately excluding `e4orce_master.csv`/`e4orce_ambient.csv` per the
  standing workaround for the known `_classify()` misclassification bug.
  **Clean: 0 orphans, 0 missing, one-to-one canonical.**
- **`xtrail_dashboard.html`**: rebuilt (1874KB). No JSX/code changes this
  session — every displayed figure re-bound to the live `S.*` keys above
  automatically.
- Deliberately **untouched**: all 10 core pipeline/JSX files
  (`compute_drive_summary_v6.py`, `compute_summary_arrays.py`,
  `crosscheck_vehicles.py`, `crosscheck_events.py`, `corpus_manifest.py`,
  `drive_raw_cache.py`, `build_html.js`, `validate_jsdom.js`,
  `xtrail_summary.jsx`, `m119v2_model.py`) — byte-identical to the
  pre-session baseline (verified by direct MD5 comparison) — this is a
  pure data-ingestion session, no methodology change.

### Validation

`py_compile` (all 11 pipeline scripts) · arrays-only regen · `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates pass) · pinned toolchain confirmed
(React 18.2.0, react-dom 18.2.0, jsdom 22.1.0) · jsdom 9-tab click-through
(9/9 tabs clicked, 52 inner buttons exercised, M119-v2 section confirmed
rendered, 0 console errors) · T-01/T-01b/T-02/T-03/T-04 acceptance tests
all **PASS** (T-01 golden snapshot n drifted 219→284 as expected,
peakChargeA unchanged at 213.0 A) · isolation diff confirming only data
artefacts changed (`drive_master.csv` / `summary_config.json` /
`summary_arrays.json` / `raw_manifest.json` / `xtrail_dashboard.html`); all
10 code/JSX files byte-identical to pre-session baseline. `drive_master.csv`
MD5 verified unchanged throughout the two `crosscheck_*.inject()` calls.

## M168 (2026-08-23) — Routine ingestion: 3 new Aug-23 drives (274→277)

Standard incremental append per standing workflow, no methodology change.
Three afternoon-to-evening legs (15:30→21:41), all `sign_check ok`,
`f_domain`-clean, `ens_outlier_v2`-clean, all classified `urban`.

D1 (`20260823_152957.csv`, 17.5km, +24°C constant): SoC 61.0→62.0, net
corr2p −0.21/100km, pct_highway=5.6%; clears the 80-120km/h deficit gate
(band_80_120_s=174.4s, deficit_80_120_pct=32.1%, deficit_80_120_valid=True).
D2 (`20260823_161315.csv`, 9.1km, +24°C constant): SoC 61.0→66.0, net
corr2p −1.26/100km (a per-100km artefact of the short distance denominator
— absolute net draw only −0.1146 kWh over the whole leg); no 80-120km/h
band time. D3 (`20260823_210116.csv`, 27.8km, +18→+16°C): SoC 64.5→66.0,
net corr2p −0.04/100km — the batch's closest leg to net-neutral, absolute
net draw only −0.0112 kWh over the whole 27.8km leg; the batch's longest
leg (39.23min); no 80-120km/h band time. D1 and D3 both sit close to
net-neutral over their full-length legs, another clean illustration of the
study's central buffer-not-reservoir framing.

D1 and D3 carry the same 79-column raw schema as the immediately preceding
Aug-22 files; D2 alone drops the unconsumed 'Середня витрата палива
(л/100 км) 10 sec (L/100km)' rolling fuel-economy display column — the
same logging-app display toggle seen on the Aug-20 D4 leg, not a channel
change, irrelevant to every pipeline metric (verified via header diff
before ingestion, not assumed).

### What changed

- **`drive_master.csv`**: 274→277 rows (182 cols unchanged). Procedure:
  archive 16 ML/domain columns → `analyze_bytes` × 3 → append+sort →
  `postprocess_master` on the full 277-row frame → restore the 16 frozen
  ML/domain columns (`drive_cluster_k3`, `iso_outlier`, `iso_score`,
  `lof_score`, `f_iso`, `f_lof`, `f_mad`, `f_domain`, `ens_outlier`,
  `f_iso_i`, `f_lof_i`, `f_mad_i`, `ens_invalid`, `ens_extreme`,
  `ens_outlier_v2`, `f_domain_2p`) from archive for the 274 pre-existing
  rows. Pre-restore diff: 11 of 16 columns showed nondeterministic jitter
  on a handful of rows (`iso_score`/`lof_score` moved on ~260/274 rows as
  expected — continuous sklearn scores refit on n=277 rather than n=274,
  a genuine refit not nondeterminism; boolean flags moved on 3-8 rows each,
  consistent with the M47 finding that NaN-residual edge rows can jitter).
  Post-restore: **0/16 diffs**, frozen-block byte-exact. The 12 continuous-
  correction columns (`I_offset_A_applied`, `I_offset_2p_A_applied`,
  `offset_kwh_removed`, `offset_2p_kwh_removed`, `net_draw_kwh_corr[2p]`,
  `energy_residual_kwh_corr[2p]`, `net_draw_per100km_corr[2p]`,
  `cell_spread_loaded_p95_adj_mv`, `cell_spread_loaded_p95_adj_hub_mv`)
  legitimately moved on the pre-existing rows — global offset/spread models
  recalibrate by design on corpus growth; magnitudes are tiny (max ~0.0002
  kWh on offset-corrected columns, ~0.1-0.3 mV on spread adjustment),
  consistent with a 3/274 ≈ 1.1% corpus-size bump. All other 153 non-
  frozen, non-recomputed pre-existing columns MD5-identical.
- **`summary_config.json`**: `vehicle.odometerKm` 43,194 → **43,249**;
  three new `ambientByDrive` entries (`152957`→[24,24], `161315`→[24,24],
  `210116`→[18,16]); one new `sessions` entry and one new `sessionGroups`
  entry ("Aug 23").
- **`summary_arrays.json`**: full rebuild via `build_summary_arrays`
  (frame_loader from the freshly rebuilt schema-v5 slim raw cache,
  `recompute_m119v2=False`, `prev_arrays`=pre-session state) →
  `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`.
  **107/107 keys preserved** (0 dropped, 0 added): 88 changed (corpus-wide
  statistics legitimately moving on 3 new drives), 19 unchanged. Notably
  `socHysteresisV2` carried forward correctly — only `currentCorpusSize`
  moved (274→277), the M147 fit itself byte-identical, per the standing
  OOM-safety procedure (`recompute_m119v2=False` default). `energyUncertaintyMC`
  carried forward byte-identical (Tier-1/2 Monte Carlo re-integration is
  separate P2 audit work, not part of routine ingestion — see the "on the
  horizon" tracking). `meta.totalDrives` 274→277, `meta.totalKm`
  7,233.3→**7,287.7**, `meta.grossThroughputKwh` 1,130.28→**1,142.06**,
  `meta.gtcSum` 538.23→**543.84**, `meta.fceSum` 269.12→**271.92**,
  `meta.rfEfcSum` 294.08→**297.07**, `meta.offset2pA` −0.4055→**−0.4057**
  (2 passes, 2 domain-excluded — `20260513_182950.csv`,
  `20260813_144601.csv` — unchanged set; v5 single-pass −0.4041→−0.4043).
- **`raw_manifest.json`**: rebuilt against a clean `raw_dir` (277 canonical
  + 2 comparison-only + 9 e-4ORCE auxiliary = 288 files on disk),
  deliberately excluding `e4orce_master.csv`/`e4orce_ambient.csv` per the
  standing workaround for the known `_classify()` misclassification bug.
  **Clean: 0 orphans, 0 missing, one-to-one canonical.**
- **`xtrail_dashboard.html`**: rebuilt (1803KB). No JSX/code changes this
  session — every displayed figure re-bound to the live `S.*` keys above
  automatically.
- Deliberately **untouched**: all 10 core pipeline/JSX files
  (`compute_drive_summary_v6.py`, `compute_summary_arrays.py`,
  `crosscheck_vehicles.py`, `crosscheck_events.py`, `corpus_manifest.py`,
  `drive_raw_cache.py`, `build_html.js`, `validate_jsdom.js`,
  `xtrail_summary.jsx`, `m119v2_model.py`) — this is a pure data-ingestion
  session, no methodology change.

### Validation

`py_compile` all 16 pipeline scripts, clean · fresh slim raw cache built
(277/277, schema v5, 0 misses) · `drive_raw_cache.py check
compute_summary_arrays.py` passes with the same pre-existing 5-item FAIL
set as baseline (known `[BMS] Input/Output possible power` / `Battery
Cell #01` grep false-positives — unrelated, unchanged) · JSON round-trip
on `summary_arrays.json` confirmed semantically identical (content +
key order) · `build_html.js` (`REQUIRED_BLOCKS` + M94 stale-key gates
pass; same pre-existing 9-item hardcoded-literal WARN list, no new
regressions) · jsdom 9-tab click-through: **9/9 tabs clicked, 45 inner
buttons exercised, 0 console errors**, M119-v2 section still renders ·
T-01/T-01b/T-02/T-03/T-04 acceptance tests all **PASS** (T-01 golden
snapshot DRIFTED on `n` only — 219→277 — informational, non-gating, from
unrelated corpus growth since the snapshot was last updated;
`peakChargeA` itself unchanged at 213.0 A) · isolation diff: **10/10**
core code/JSX files byte-identical to their pre-session copies ·
`drive_master.csv` MD5 asserted unchanged during both cross-check
injections.

## M167 (2026-08-23) — Project-wide VCM/OBD vehicle-speed fallback (closes the socBySpeed 230/274 coverage gap)

Audit finding (prompted by a question about why "3 — Battery SoC Band by
Speed" covered only 230 of 274 drives). Root cause: `RAW_MAP` in
`compute_summary_arrays.py` maps only the native VCM PID
(`'[VCM] Vehicle Speed (km/h)'`) to `'speed'`, with no fallback to the
OBD-generic PID (`'Швидкість автомобіля (km/h)'` — a genuinely distinct
channel, not a locale translation). 44/274 files (the 5 earliest, May
11-13, plus 39 from Aug 14-22 — apparently a logging-app/locale change
reverting speed back to the OBD-generic PID) log speed exclusively under
the OBD channel and were silently dropped from every raw-pass array gated
on `col('speed')`.

`compute_drive_summary_v6.py` already carried the correct fallback
(`speed_source='vcm'`/`'obd_fallback'`, threshold 20 native samples) for
per-drive stats in `drive_master.csv` — those were never affected. The gap
was specific to the Category-B (raw 1 Hz) pipeline stage. The stale M35
(2026-07-14) code comment claiming the 5-file exclusion was "correct, not
a bug" was accurate at 5 files but had gone undetected as the true count
grew to 44.

### What changed

- **`drive_raw_cache.py`**: `SLIM_COLS` schema bumped v4 → v5, adding the
  OBD-generic speed PID so the slim frame cache carries it for every file.
- **`compute_summary_arrays.py`**: replaced seven independent, VCM-only
  local column maps (`RAW_MAP`/`_RawAccum.add()`, plus ad hoc maps/literals
  in `_motor_temp_stats`, `_highspeed_census`, `_ramp_latency_events`,
  `_soc_hysteresis_grid`, `_dissipation_census`, `_mountain_pattern`,
  `_low_speed_dissipation`) with ONE shared helper,
  `_apply_speed_priority()`: VCM channel if it carries >= 20 native
  non-null samples, else the OBD-generic channel — identical rule and
  threshold to `compute_drive_summary_v6.py` and to what
  `m119v2_model.py`'s `build_grid()` had already independently arrived at
  (that file needed no change; it doesn't take a `frame_loader` and reads
  raw CSVs directly via its own `read_needed()`). Added
  `socBySpeedMeta.nSpeedObdFallback` to disclose, per session, how many
  contributing drives resolved speed via the fallback rather than the
  native channel. Corrected the now-stale M35 __init__ comment and a
  stale M147/M148-area comment that had claimed the OBD channel "is not
  in the slim frame cache" (schema v5 now carries it).
- **`extract_soc_patterns.py`**: same fallback applied to the illustrative
  SoC-panel generator's `load()`. No-op for the two current example
  drives (`HIGHWAY_CSV`/`URBAN_CSV`, both VCM-complete) — kept so a future
  re-pointing to a VCM-sparse drive doesn't silently break the panel.
- **`xtrail_summary.jsx`**: Chart 3 ("Battery SoC Band by Speed") coverage
  caption rebound from a hardcoded "May 11-13" gap description to the live
  `socBySpeedMeta` fields (`nDrives`, `hours`, `nSpeedObdFallback`, and any
  remaining gap), so it can no longer drift out of sync with the pipeline.
- Deliberately **untouched**: `_audit_raw_manifest` / `rawManifest` /
  `coverageMap` / `gpsAltitudeCoverage`. These exist to report the actual,
  literal per-file PID inventory (logging-generation/PID-configuration
  history); synthesizing a resolved VCM column into that audit trail would
  have falsified it. They still read `raw_loader` directly, untouched.

### Coverage impact (274-row corpus, `drive_master.csv` unchanged throughout)

`socBySpeedMeta`: **230 → 272 of 274 drives** (141.0 h, was 125.4 h),
**42 via the OBD fallback**. The remaining 2 (not 274) are unrelated: two
pre-existing, documented zero-BMS 19-column-schema files
(`20260816_124817.csv`, `20260816_144003.csv`) that carry no SoC PID under
either name and were never going to contribute regardless of speed
source. `cycleBySpeedMeta`: 224 → 261 (residual gap is separate I/V
coverage, not speed). `engineOnDrives`: 228 → 272.

24 top-level `summary_arrays.json` keys changed value (all col('speed')-
gated or direct downstream propagations of them): `cycleBySpeed`,
`cycleBySpeedMeta`, `engineOnBySpeed`, `engineOnDrives`,
`lowSpeedDissipation`, `motorTemp`, `mountainPattern`, `rampLatency`,
`regenByTempMeasured`, `regenByZone`, `regenCaptureMeasured`,
`regenCaptureMeasuredMassUncertainty`, `regenCaptureMeta`, `socBySpeed`,
`socBySpeedMeta`, `socHysteresis`, `speedDist`, `terrainCoverage`,
`terrainTorqueDist`, `terrainTorqueDistLow`, `torqueBySpeed`,
`turboBySpeedCtx`, `warmupCurve`, `crossVehicle` (only its
speed-conditioned `eventDetectors.rampLatency`/`socHysteresis` sub-fields
and `_meta.generated` timestamps moved; `turboPattern`/`pureElectric`
data is byte-identical, timestamp only; e-4ORCE aux-side fields and all
non-speed cross-vehicle stats untouched). **83/107 keys unchanged**,
including the carried-forward `energyUncertaintyMC` (untouched by this
fix, copied through byte-identical) and `socHysteresisV2`
(`recompute_m119v2=False`, per standing OOM-safety procedure — unaffected
either way since `m119v2_model.py` already had the correct fallback).

### Validation

`py_compile` all touched modules, clean · fresh slim cache built
(274/274, schema v5) · `drive_raw_cache.py check compute_summary_arrays.py`
passes with the same pre-existing FAIL set as baseline (the known
`[BMS] Input/Output possible power` / `Battery Cell #01` grep
false-positives — unrelated, unchanged) · full `build_summary_arrays`
(raw_loader + frame_loader, `recompute_m119v2=False`, `prev_arrays`=
pre-session state for the `socHysteresisV2` carry-forward) →
`crosscheck_vehicles.inject()` → `crosscheck_events.inject()` (both
MD5-asserted `drive_master.csv` unchanged during their own execution) ·
isolation diff of the 10 core code/JSX files: only the four files listed
above differ from their pre-session copies, byte-identical otherwise ·
`summary_arrays.json` deep-diffed against pre-session state: 107/107 keys
preserved, 24 changed as itemized above, 83 unchanged · `build_html.js`
(`REQUIRED_BLOCKS` + M94 stale-key gates pass; same pre-existing 9-item
hardcoded-literal WARN list) → wrote `xtrail_dashboard.html` (1798 KB) ·
jsdom 9-tab click-through: 0 console errors, M119-v2 section still
renders · T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01
golden snapshot DRIFTED on `n` only — 219→274 — informational, non-gating,
from unrelated corpus growth since the snapshot was last updated;
`peakChargeA` itself unchanged at 213.0 A).

## M166 (2026-08-23) — Recompute energyUncertaintyMC on the full 274-row corpus (retires the M165 carry-forward)

`energy_mc_precompute.py` and `energy_uncertainty_mc.py` (built at M163,
never previously persisted to Project Knowledge) were added to Project
Knowledge this session. Retired the M165 carry-forward placeholder and ran
both modules fresh against the 274-row corpus, closing the queued
follow-up flagged in M165.

### What changed

- **Three hardcoded release constants updated** in both modules (they were
  still pinned to M163's 267-row-corpus values) — `OFFSET_POINT_A`
  −0.4093 → **−0.4055 A** (M165's released two-pass offset),
  `offsetUncertainty.ci95A` bounds [−0.463, −0.328] →
  **[−0.457, −0.311]**, `correctionScope.netCorrectionMagnitudeKwh`
  19.63 → **19.83 kWh**. All three independently re-verified against the
  live 274-row artefacts before editing (`ci95A`/`netCorrectionMagnitudeKwh`
  read directly from this session's `summary_arrays.json`;
  `sum(net_draw_kwh_corr2p − net_draw_kwh)` recomputed directly from
  `drive_master.csv` = +19.832, matching to 3dp). Every prose echo of these
  numbers inside the modules' own output `note`/`method` strings was
  updated alongside the numeric constants so the shipped JSON text and the
  shipped numbers agree.
- **Tier 1** (`energy_mc_precompute.py.build('raw_only', dm)`): 262/274
  drives have usable I/V coverage (up from 255/267 at M163 — +7 clean,
  0 newly lost), 157.2 s. Validation against the shipped
  `drive_master.csv` gross_discharge/charge_kwh columns at the nominal
  1500 ms tolerance: **max deviation 5×10⁻⁵ kWh** (identical to M163's own
  reported figure), confirming this remains an independent
  re-implementation of the exact released algorithm, not a redrafted
  approximation.
- **Tier 2** (`energy_uncertainty_mc.py.build`, B=20,000 draws):
  `grossThroughputMC` 95% CI **[1129.607, 1136.962] kWh** (median
  1133.272, nominal 1130.285 — released point value, +0.264% mean shift)
  — GTC [537.908, 541.411], FCE [268.954, 270.705] at CAP_KWH=2.1.
  `offsetGrossSensitivity`: applying the released −0.4055 A offset to
  gross metrics would increase throughput by **+3.5073 kWh (+0.3103%)**,
  +2.690 to +3.953 kWh across the offset's 95% CI (M163: +3.4788 kWh/
  +0.3138% at the old −0.4093 A point — same sign and order of
  magnitude, small shift tracks the offset recalibration exactly as
  expected: `dThroughputKwhPerOffsetA` the sensitivity slope itself is
  corpus-derived and barely moved, −8.6492 vs. M163's implied ≈−8.5).
  `netDrawCorrMC`: 95% interval **[−20.053, −8.986] kWh** around a
  released value of −14.348 kWh — cross-validated directly against
  `drive_master.csv`: `sum(net_draw_kwh_corr2p)` on the 262-drive
  validated subset = −14.3475 kWh, matching `nominalReleasedNetDrawCorrKwh`
  (−14.348) to the digit.
- `energyUncertaintyMC.recomputeMode`/`lastComputedCorpusSize` (the M165
  carry-forward markers) are gone — this is a genuine fresh computation
  again, not a disclosed staleness flag.

### Validation

`py_compile` both MC modules, clean · isolation diff of the two modules
against their pre-session copies: **exactly the four constant edits above
and their prose echoes, nothing else** · full isolation diff of the 10
core code/JSX files (`compute_drive_summary_v6.py`,
`compute_summary_arrays.py`, `corpus_manifest.py`, `drive_raw_cache.py`,
`degradation_trends.py`, `ingest_e4orce.py`, `crosscheck_vehicles.py`,
`crosscheck_events.py`, `xtrail_summary.jsx`, `build_html.js`): all
byte-identical to their pre-session (M165) copies, confirming this
session touched only the two MC modules plus data artefacts ·
`summary_arrays.json` deep-diffed against the M165 state: **107/107
top-level keys preserved, exactly one changed (`energyUncertaintyMC`),
zero others** — programmatically confirmed, not just asserted ·
`build_html.js` (`REQUIRED_BLOCKS` + M94 stale-key gates pass; same
pre-existing 9-item hardcoded-literal WARN list) → wrote
`xtrail_dashboard.html` (1670 KB) · SSR `renderToStaticMarkup`
(103,500-char output, no throw) · jsdom 9-tab click-through: 0
console/window errors, M119-v2 section still renders · targeted
Conclusions-tab check confirms the live-rendered DOM carries the fresh
figures, not the carried-forward ones (new CI bounds, new −0.4055 A
offset, new 19.83 kWh correction magnitude all present in rendered
text) · T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden
snapshot unchanged at 213.0 A, n-drift INFO-only as always).

## M165 (2026-08-23) — +7 Aug-22 drives; routine ingestion

Routine incremental ingestion of seven Aug-22 drives (`20260822_102139.csv`
through `20260822_215052.csv`, 10:22→22:24), lifting the corpus from
267 → **274 drives / 7,233.3 km / 1,130.28 kWh gross throughput / GTC
538.23 / FCE 269.12 / rf_efc 294.08**.

### Batch detail

Seven legs across the full day (10:22–22:24), 93.5 km / 158.89 min combined,
21.5706 kWh gross throughput, GTC 10.2717, FCE 5.1359, rf_efc 5.5550. D1
(`102139`, 14.3 km, `mixed`, +26→+28°C): SoC 53.5→64.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −1.35/100km, `pct_highway`=10.9%; clears
the 80-120km/h deficit gate (`band_80_120_s`=126.5s, `deficit_80_120_pct`=
30.4%, `deficit_80_120_valid`=True). D2 (`110317`, 24.0 km, `urban`,
+28→+30°C): SoC 62.5→59.0, `sign_check ok`, `ens_outlier_v2`-clean, net
corr2p +0.07/100km, the batch's longest leg (42.85 min); no 80-120km/h band
time (`band_80_120_s`=0.0, `deficit_80_120_valid`=False). D3 (`141715`,
12.7 km, `urban`, +33°C constant): SoC 54.0→52.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p +0.06/100km; `band_80_120_s`=10.0s falls
short of the 120s deficit-validity floor (`deficit_80_120_pct`=16.0%,
`deficit_80_120_valid`=False). D4 (`173539`, 5.7 km, `urban`, +33°C
constant): SoC 48.0→59.0, `sign_check ok`, `ens_outlier_v2`-clean, net
corr2p −2.70/100km (a per-100km artefact of the short distance denominator
— absolute net draw is only −0.1539 kWh over the whole leg); no 80-120km/h
band time; the batch's warmest leg (`T_pack_mean_max`=40.0°C). D5
(`191324`, 6.9 km, `urban`, +32→+30°C): SoC 51.5→58.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −1.72/100km (−0.1188 kWh absolute); no
80-120km/h band time. D6 (`205359`, 3.9 km, `urban`, +28°C constant): a
brief 10.4-minute evening hop, SoC 49.5→65.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −6.05/100km (a per-100km artefact of
the very short distance denominator — absolute net draw is only
−0.2360 kWh over the whole leg); `n_vsag_load`=14 falls below
`VSAG_MIN_LOAD`=15, so `vsag_R_pack_mohm` is NaN for this leg only (a
genuine per-drive coverage gap, not a defect). D7 (`215052`, 26.0 km,
`mixed`, +27°C constant): SoC 62.0→63.0, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −0.01/100km — the batch's
closest-to-neutral leg, absolute net draw only −0.0023 kWh over the whole
26.0 km leg; clears the 80-120km/h deficit gate (`band_80_120_s`=133.9s,
`deficit_80_120_pct`=69.2%, `deficit_80_120_valid`=True), the batch's
longest-distance leg. All seven legs `sign_check ok`, `f_domain`-clean,
`ens_outlier_v2`-clean throughout — D2, D3 and especially D7 sit close to
net-neutral over their full-length legs, another clean illustration of the
study's central buffer-not-reservoir framing. Pack-mean peak temperature
climbs across the day's warming legs (31.0→38.0→39.0→40.0→41.0°C, D1
through D5) tracking intra-day thermal accumulation through the +26 to
+33°C ambient window, then holds at 41.0°C through the two evening legs
(D6, D7) despite ambient cooling to +27–+28°C — consistent with the
study's heat-soak carryover framing (τ≈18.49h) rather than instantaneous
ambient tracking. All seven files carry the same 79-column raw schema as
the immediately preceding Aug-21 files (no PID-configuration change).

Two-pass current-sensor offset recalibrated −0.4093 → **−0.4055 A** (2
passes, 2 domain-excluded, unchanged 4-file `f_domain` set; v5 single-pass
−0.4041 A). Degradation trending remains statistically null: adjusted
loaded-spread slope −0.402 mV/month (v2 OLS; CI [−0.921, 0.075],
P(slope>0)=0.046, n_clean=255); power-fade (vreg) slope +1.284 mΩ/month
T-controlled (CI [−0.388, 2.998], P(slope>0)=0.937, n_clean=154) — both
CIs straddle zero, consistent with every prior session.

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute): archive
  16 ML/domain columns → `analyze_bytes` × 7 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 267 pre-existing
  rows → rebuild slim raw cache (274/274, built fresh — no `raw_cache.tar`
  carried into this session) → full `build_summary_arrays` (raw_loader +
  frame_loader, `recompute_m119v2=False`, `prev_arrays`=pre-session
  `socHysteresisV2`+`energyUncertaintyMC` — both carried forward, see
  below) → `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`
  (crossVehicle base + M130/M131/M132 sub-blocks, re-derived against the
  274-row primary rail; e-4ORCE side untouched, nAux still 9).
- **Pre-existing per-drive physical invariants: ALL ZERO** — verified by a
  NaN-safe diff of all 165 non-ML16 master columns for the 267
  pre-existing rows (0 unexpected diffs) against the pre-session copy; the
  only movement was on the 12 corpus-dependent columns that recalibrate by
  design with every ingestion (`I_offset_A_applied` /
  `I_offset_2p_A_applied` and their derived `offset_kwh_removed` /
  `offset_2p_kwh_removed` / `net_draw_kwh_corr(2p)` /
  `energy_residual_kwh_corr(2p)` / `net_draw_per100km_corr(2p)`, plus
  `cell_spread_loaded_p95_adj_mv` / `_adj_hub_mv`).
- **ML16 restore byte-exact** (0 diffs after restore, NaN-safe verified;
  pre-restore fresh-recompute-vs-archive diffs matched the expected
  sklearn IsolationForest/LOF nondeterminism — `iso_score` differed on
  253/267 rows, `lof_score` on 255/267 — zero after restoration).
- Config: `vehicle.odometerKm` 43,100 → 43,194 (dash reading, Aug 22,
  +94 km vs. 93.5 km of combined OBD trip distance across the seven legs
  — a 0.5 km / 0.5% gap, within the study's typical dash/OBD
  reconciliation tolerance); `ambientByDrive` +7 (D1 [26,28], D2 [28,30],
  D3 [33,33], D4 [33,33], D5 [32,30], D6 [28,28], D7 [27,27]).
- `crossVehicle` block: re-derived, not carried over unmodified —
  `crosscheck_vehicles.inject()`/`crosscheck_events.inject()` read the
  full, now-274-row primary rail for their median/IQR reference stats, so
  `_meta.nPrimary` moves 267→274 (`nAux` unchanged at 9). Both `inject()`
  calls MD5-asserted `drive_master.csv` unchanged during their own
  execution. `summary_arrays.json` top-level key set unchanged (107/107,
  see energyUncertaintyMC note below); 82 keys changed value
  (corpus-size-dependent recompute + the ledger fix, expected);
  `socHysteresisV2` shows exactly one leaf diff (`currentCorpusSize`
  267→274) with all hazard-model coefficients byte-unchanged, confirming
  the M148 carry-forward worked as designed.
- **`energyUncertaintyMC` carry-forward (new this session):** this
  session's sandbox has neither `energy_mc_precompute.py` nor
  `energy_uncertainty_mc.py` on disk — the two M163 modules were never
  persisted to Project Knowledge, so the Tier-1 raw re-integration /
  Tier-2 Monte Carlo cannot be rerun here. `xtrail_summary.jsx` reads this
  key with a defensive `A.energyUncertaintyMC || null` guard, so a silent
  drop would have built and validated clean while quietly hiding the
  entire Conclusions-tab energy-uncertainty panel — an invisible
  regression. Applied the same disclosed-staleness pattern M148 already
  established for `socHysteresisV2`: the M163 block is carried forward
  byte-for-byte from the pre-session artefact with two additive fields,
  `recomputeMode: "carriedForward"` and `lastComputedCorpusSize: 255`
  (M163's own "255-drive usable-I/V corpus" figure) — no existing leaf
  changed, nothing invented. Targeted jsdom check on the Conclusions tab
  confirms the panel still live-renders ("Energy-integral uncertainty
  propagation" / "credible interval" both present in the rendered DOM).
  Recomputing this block on the full 274-row corpus is now a queued
  follow-up (needs the two modules restored to Project Knowledge or
  rewritten) — flagged, not silently lost.
- `corpus_manifest.py` rerun this session (`raw_only/` workaround
  directory, per the standing `_classify()` bug note — excludes
  `e4orce_master.csv`/`e4orce_ambient.csv` while including the 9
  individual `e4ORCE_*.csv` raw drives and the 2 comparison files):
  fresh snapshot `2026-08-23_5d6daf7f52a52e6a`. `nCanonical`=274 matches
  `nMasterRows`=274 exactly, `nOrphan`=0, `nMissing`=0,
  `oneToOneCanonical`=true, `clean`=true (274 canonical + 2
  `comparison_only` D/B-mode files + 9 `auxiliary` e-4ORCE files = 285 on
  disk). `drive_raw_cache.check_consumer('compute_summary_arrays.py')`
  reports the same pre-existing FAIL set as prior sessions (`'[BMS]
  Battery Cell #01 (V)'` plus the `[BMS] Input/Output possible power`
  family) — known false positives of the grep-based heuristic; these
  literals are consumed via direct raw-CSV passes (M140 headroom
  coverage, `rawManifest` PID tracking), bypassing the slim cache
  entirely, not through the `frame_loader` path. Pre-existing, unrelated
  to this session, not touched.

### `sessionLedgerAudit` reconciliation

Added the missing "Aug 22" row (7 drives / 93.5 km / `urban`) to both
`sessions` and `sessionGroups` in `summary_config.json` in the same pass
as the ingestion (no separate patch needed this time — done before the
first `build_summary_arrays` call completed, then verified against the
post-build audit). `driveShortfall` moved 7→0 on both scopes,
`nMismatched`=0 throughout, `cfgDrives`=274=`masterDrives` on both.
Deep-diffed `summary_arrays.json` before/after the ledger append: only
`sessionLedgerAudit` changed (isolation confirmed programmatically, not
just asserted).

### Validation

`py_compile` (all 14 pipeline scripts, clean) · full regen (raw + frame
loader, 274 drives, 183 s) · `crosscheck_vehicles.inject()` +
`crosscheck_events.inject()` (both MD5-asserted `drive_master.csv`
unchanged) · `corpus_manifest.py` (clean, one-to-one) ·
`sessionLedgerAudit` reconciliation (above) · `build_html.js`
(`REQUIRED_BLOCKS` + M94 stale-key gates pass; same pre-existing 9-item
hardcoded-literal WARN list as prior builds) · wrote
`xtrail_dashboard.html` (1670 KB) · SSR `renderToStaticMarkup` (103,500-char
output, no throw) · jsdom 9-tab click-through (`window.MessageChannel`
polyfill): all 9 tabs click cleanly, 45 inner buttons exercised, 0
console/window errors, M119-v2 section still renders (carried-forward
block, identical shape); targeted Conclusions-tab check confirms the
carried-forward `energyUncertaintyMC` panel renders correctly · isolation
diff against the pre-session (M164) baseline: all 10 code/JSX files
(`compute_drive_summary_v6.py`, `compute_summary_arrays.py`,
`corpus_manifest.py`, `drive_raw_cache.py`, `degradation_trends.py`,
`ingest_e4orce.py`, `crosscheck_vehicles.py`, `crosscheck_events.py`,
`xtrail_summary.jsx`, `build_html.js`) confirmed byte-identical to the
pre-session copies — this session touched only data artefacts
(`drive_master.csv`, `summary_config.json`, `summary_arrays.json`,
`raw_manifest.json`, `xtrail_dashboard.html`) · `summary_arrays.json`
deep-diffed: 107/107 top-level keys preserved (0 added, 0 removed), 82
changed values, all attributable to corpus growth / the ledger fix / the
disclosed `energyUncertaintyMC` carry-forward · T-01/T-01b/T-02/T-03/T-04
acceptance tests all PASS (T-01 golden snapshot unchanged at 213.0 A
despite n 219→274, flagged INFO-only "DRIFTED" on n, not a failure, per
the test's own design, same as every session since the corpus passed
219).

## M164 (2026-08-22) — Audit §5 P2: mass model — replace the pseudo-random hash-split with a point value plus closed-form uncertainty range

No ingestion, no change to `drive_master.csv` (MD5 `28b6c5573570830fb417d02a1e07cc45`
unchanged — the mass model has never been a `drive_master.csv` column; it is computed
entirely inside `compute_summary_arrays.py` and consumed only by the two mass-scaled
physics estimates). `summary_arrays.json`: `ddc6f28c5a20fede624246292e22c413` →
`41f87f6db817cffe7ddfe9ba7e2203bc`. **One new top-level key added** (`regenCaptureMeasuredMassUncertainty`,
additive — the existing `regenCaptureMeasured` chart-series shape is untouched so no
chart-rendering risk); **four pre-existing top-level keys changed** (`regenByZone`,
`regenByTempMeasured`, `mountainPattern`, `constantProvenance`) — verified in every case
that only NEW sub-fields were added and every existing point value (`eff`,
`captureFraction`, `netDropToSaturateM`, etc.) is byte-identical to before. Code
changed: `compute_summary_arrays.py` (`_mass_for_drive`, new `_mass_uncertainty_bounds`
helper, `_RawAccum`'s regen-capture accumulation, `_mountain_pattern`'s descent-budget
computation, `CONSTANT_PROVENANCE`); `xtrail_summary.jsx` (regen-chart mass description,
descent-budget panel).

### What was wrong (audit §5 "Remaining precision gaps")

"The mass model assigns 1,860/1,920 kg using a deterministic file-hash split for some
classes. This is pseudo-random imputation, not a physical measurement; replace with an
uncertainty range or measured payload." `_mass_for_drive` assigned EVERY urban/mixed
drive to either 1860 or 1920 kg via an md5 hash of its filename — a fair coin flip
presented per-file as if it carried physical information, feeding two downstream
physics estimates (regen-capture KE loss, descent-energy-budget PE) that both scale
linearly with the assumed mass.

### Fix

- **Source**: urban/mixed drives now use a single honest point value,
  **1890 kg** (the exact midpoint of the retired 1860–1920 kg range) — matching how
  highway/mixed_highway has always used a single point value (2000 kg), not a split.
  Verified this removes negligible information: the retired hash-split's actual
  per-drive-count mean across 217 urban/mixed drives was 1893.7 kg (95 at 1860, 122 at
  1920) — only 0.20% from the new midpoint, confirming the fair-coin design was already
  close to unbiased and the point-value simplification loses nothing material.
- **Uncertainty, not silence**: every output that scales with the assumed mass now
  carries a closed-form uncertainty range from the disclosed ±30 kg urban/mixed band,
  rather than a single point derived from the retired coin flip:
  - `regenByZone[].effRangeMassUncertainty`, `regenByTempMeasured[].effRangeMassUncertainty`,
    `regenCaptureMeasuredMassUncertainty` (parallel array, keyed the same as
    `regenCaptureMeasured`): **exact** per-zone/per-bin bounds going forward — `_RawAccum`
    now separately tracks `ke_um` (the urban/mixed-only KE contribution) alongside the
    total `ke` per zone/bin/temperature-band, so a future raw rebuild recovers each
    bin's own urban/mixed KE-share exactly (not a worst-case guess: zones dominated by
    highway decel correctly get a tighter band than zones dominated by urban/mixed
    decel). This session's arrays-only patch (no raw rebuild) uses the CONSERVATIVE
    upper bound instead (assumes each bin's entire KE is urban/mixed-uncertain — the
    exact per-bin split isn't recoverable from the already-stored aggregates without
    re-touching raw data), giving ±1.5–1.6% typical.
  - `mountainPattern.descentBudget.captureFractionRangeMassUncertainty` /
    `.toSaturationRangeMassUncertaintyM`, `.urbanMixedRowShare`: **exact**, both in code
    (segments are now tagged `mass_is_urban_mixed` at the point of ingestion) and in
    this session's patch (backed out algebraically from the already-stored
    `assumedMassKg`=1982.8, giving `urbanMixedRowShare≈16.2%` — most qualifying
    descents are highway drives at the fixed 2000 kg point, so the band is tight:
    captureFraction 0.40 → [0.399, 0.401]).
  - **netDropToSaturateM is near mass-invariant** — verified numerically, not asserted:
    the assumed mass appears in both `captureFraction`'s denominator and the
    saturation-distance formula's own denominator and nearly cancels (computed
    explicitly at both mass bounds: all four SoC-entry rows unchanged to the metre).
- **`CONSTANT_PROVENANCE['MASS_BY_DRIVE_TYPE_KG']`** updated to the new point-value
  shape and disclosure note; the corresponding stored `constantProvenance` block in
  `summary_arrays.json` was a static snapshot from a prior run and needed its own
  surgical patch (caught by the live-DOM verification below, not by the isolation diff
  alone — a real gap in the first patch attempt, fixed before landing).
- **Dashboard**: the regen-efficiency chart's mass description now reads "2000 kg
  highway/mixed-highway, 1890 kg urban/mixed" (previously silently rendered
  "undefined–undefined kg" after the value-shape change, from JSX code that indexed the
  old value as a `[lo,hi]` array — caught and fixed before this landed) plus a new
  sentence disclosing the ±1.5% typical band. The descent-budget panel's capture-fraction
  row now shows the range inline, and its note explains the urban/mixed row share and
  the verified near-invariance of the saturation-distance figures.

### Validation

`py_compile` clean · isolation (one key added — additive, existing `regenCaptureMeasured`
chart-series shape untouched — four keys changed with every pre-existing point value
confirmed byte-identical; `drive_master.csv` MD5 unchanged) · `build_html.js` gates pass ·
`validate_jsdom.js` 9 tabs / 0 console errors · T-01…T-04 all PASS · additionally, a
targeted live-DOM check (same React-18 MessageChannel-polyfilled, `dispatchEvent`
methodology as M163's verification) caught TWO real rendering bugs before they shipped:
(1) the regen chart's mass description initially rendered "1860,1920 kg urban/mixed"
because the stored `constantProvenance.MASS_BY_DRIVE_TYPE_KG` snapshot hadn't been
included in the arrays-only patch (fixed by patching it explicitly); (2) prior to that,
a JSX destructuring pattern (`mp.urban[0]`/`[1]`) that assumed the old array shape would
have silently rendered "undefined–undefined kg" (fixed before the first build). Both
confirmed resolved by re-running the live-DOM check after each fix — the panel now
renders "1890 kg urban/mixed" correctly on the charts tab, and the descent-budget
uncertainty note renders correctly on the distribution tab, both with zero
`undefined`/`NaN` leakage and zero console errors.

## M163 (2026-08-22) — Audit §5 P2: Monte Carlo uncertainty propagation for the energy integral

No ingestion, no change to `drive_master.csv` (MD5 `28b6c5573570830fb417d02a1e07cc45`
unchanged). New modules: `energy_mc_precompute.py` (Tier 1, raw re-integration),
`energy_uncertainty_mc.py` (Tier 2, Monte Carlo). `xtrail_summary.jsx`: one new panel
in the Conclusions tab (audit-remediation appendix section, alongside the existing
M155–M158 degradation and §4.3 offset-uncertainty prose). `summary_arrays.json`:
`3ced431cfa61e02bc9a449a9b2ecb714` → `ddc6f28c5a20fede624246292e22c413`; **one new
top-level key added (`energyUncertaintyMC`), all 105 pre-existing keys byte-identical**
— this is the first M163+ change that touches raw CSVs, and it is a pure addition.

### What was built

Addresses the audit's own §5 finding: gross throughput/GTC/FCE quote only the I/V
nearest-voltage-tolerance sweep as uncertainty; current offset, ADC quantization, and
missing-sample/gap-truncation coverage were never propagated. Two-tier design so raw
CSVs are read exactly once (~171s for the full 255-drive usable-I/V corpus), not on
every Monte Carlo draw:

- **Tier 1** (`energy_mc_precompute.py`) re-integrates each drive's raw current/voltage
  samples with the EXACT algorithm in `compute_drive_summary_v6.py` (same COL_MAP,
  artifact filters, discharge-positive sign convention, DT_CAP_S=5s step cap,
  merge_asof-nearest alignment) across a 7-point tolerance grid (500–2000 ms), plus an
  analytic (delta-method) quantization SD, gap-truncation bounds, and an
  offset-on-gross-metrics sensitivity (one extra re-integration pass at the released
  offset, sample-level).
- **Tier 2** (`energy_uncertainty_mc.py`) runs 20,000 Monte Carlo draws over the cached
  Tier-1 outputs (fast — no raw re-reads): tolerance drawn Uniform(500,2000ms) and
  piecewise-linearly interpolated per drive from the real 7-point grid; quantization
  drawn per-drive Normal(0, delta-method SD); gap-truncation coverage drawn as a
  per-iteration severity weight in [0,1], always additive (DT_CAP_S is a one-sided
  conservative-low truncation, never an over-count).

### Validation against independent references

- **Nominal throughput reproduces the audit's own §5 table to the digit**: this
  session's re-implementation gives 1108.714 kWh at 1500ms (audit: 1108.7143), and the
  full tolerance-sweep curve matches: 500ms −0.2320% (audit −0.232%), 1000ms −0.0368%
  (audit −0.037%), 2000ms +0.1569% (audit +0.157%).
- **Cross-validated against `drive_master.csv`** at the nominal tolerance: max absolute
  deviation 5×10⁻⁵ kWh across 255/255 drives (rounding-level agreement, confirming this
  is not a redrafted approximation of the released algorithm).
- **Net-draw-corrected nominal reproduces the master**: -13.484 kWh vs
  `net_draw_kwh_corr2p` sum of -13.4865 kWh in `drive_master.csv`.

### Results

- **grossThroughputMC**: combined 95% credible interval on gross throughput
  **[1108.007, 1115.372] kWh** (median 1111.740, +0.269% mean shift from the released
  1108.714 kWh point value) — GTC [527.622, 531.130], FCE [263.811, 265.565] at
  CAP_KWH=2.1. Right-skewed, not centred on the release point: gap-truncation and most
  of the tolerance-widening effect are one-sided (can only add energy).
  Source budget: alignment tolerance ±0.175%, gap-truncation up to +0.567%,
  quantization ±0.0001% (negligible after per-drive sample-count averaging).
- **Data-quality finding**: 96.0% of the tolerance-widening tail (1500→2000ms) is
  concentrated in just 2 of 255 drives (`20260813_145651.csv`, `20260813_150341.csv`),
  which poll their voltage channel at ~4s intervals (corpus-typical ~0.9–1s) — no
  current sample finds a voltage match within the released 1500ms tolerance at all, so
  both drives contribute literal 0.0 kWh gross throughput at the released tolerance
  (matching `drive_master.csv` exactly), only picking up matches as tolerance widens.
  Flagged explicitly rather than left to read as diffuse corpus-wide alignment noise;
  not excluded or altered here (a corpus-composition decision, not a data question).
- **offsetGrossSensitivity** (deterministic, not Monte Carlo): answers
  `offsetUncertainty.correctionScope`'s own previously-unresolved question ("its
  gross-metric effect is asymmetric and cannot be recovered from master aggregates;
  quantifying it requires a raw re-integration pass"). Applying the released offset
  (-0.4093 A) to raw current before the discharge/charge split would **increase** gross
  throughput by **+3.4788 kWh (+0.3138%)**, +2.788 to +3.935 kWh across the offset's
  95% CI — because a constant bias does not cancel in a |I| integral the way it cancels
  in signed net draw. Reported as a labeled sensitivity alongside the released
  offset-uncorrected values, not applied to them: extending the correction to gross
  metrics is a convention decision, not something this pass should decide unilaterally.
- **netDrawCorrMC**: 95% interval **[-18.977, -8.363] kWh** around the released
  -13.484 kWh, propagating the same tolerance/quantization/gap sources plus the
  offset's own bootstrap uncertainty (reusing `correctionScope.netCorrectionMagnitude
  Kwh=19.63` rather than re-deriving a parallel offset-application formula). A real
  sign bug was caught and fixed here during development: the offset correction is
  ADDED (net_draw_kwh_corr = net_draw_kwh − off_kwh, and off_kwh < 0 at the released
  offset since i_off < 0) — verified directly against `drive_master.csv`
  (`sum(net_draw_kwh_corr − net_draw_kwh) = +19.559`) before landing the fix.
- **Capacity**: not Monte-Carloed (CAP_KWH has exactly one credible alternative
  reference point — the official 5.0 Ah disclosure, ≈1.80 kWh at this corpus's median
  pack voltage — not a distribution shape to assume a prior for). GTC/FCE reported at
  the current CAP_KWH=2.1 convention with a deterministic rescale factor (×1.1667) to
  1.80 kWh alongside, consistent with the existing `capacitySensitivity` table's own
  approach.

### Dashboard

New panel in the Conclusions tab, immediately after the existing §4.3 offset-
uncertainty paragraph, bound to `S.energyUncertaintyMC.*` (no hardcoded figures).

### Validation

`py_compile` clean on both new modules · Tier-1 cross-validated against
`drive_master.csv` (5×10⁻⁵ kWh max deviation) and the audit's own §5 table (matches to
4 decimals) · isolation (one key added, 105 pre-existing byte-identical,
`drive_master.csv` MD5 unchanged) · `build_html.js` gates pass · `validate_jsdom.js`
9 tabs / 0 console errors · T-01…T-04 all PASS · additionally, a targeted jsdom check
(React-18 MessageChannel-polyfilled, `dispatchEvent` clicks matching
`validate_jsdom.js`'s proven methodology) clicked into the Conclusions tab specifically
and confirmed every new panel value renders correctly in the live (non-script) DOM text
— not just present in the embedded data payload — with zero `undefined`/`NaN` leakage
and zero console errors.

## M162 (2026-08-22) — Audit §7 (P2): within-session transition variants under prospective gap rules

No ingestion. Corpus 267 drives / 7,139.8 km. `drive_master.csv` MD5
`28b6c5573570830fb417d02a1e07cc45` unchanged. Code changed: `compute_summary_arrays.py`
(`_regime_transition` gains a `_variant` guard and a `sessionVariants` block) and
`xtrail_summary.jsx` (one §7 sentence). `summary_arrays.json`
`1591966fa50538064cff1d9e1ccdb58e` → `3ced431cfa61e02bc9a449a9b2ecb714`; **only
`regimeTransition` changed** (one key `sessionVariants` ADDED; every pre-existing
field byte-identical), other 104 top-level keys byte-identical.

Implements the audit's §7 "define sessions prospectively using a gap rule" method:
`sessionVariants` computes the transition/persistence analysis restricted to
within-session transitions at idle-gap thresholds of 1/3/6/12 h; the label-permutation
preserves the per-session run-length structure (bootstrapping sessions, not individual
transitions). Reproduces the audit's §7 table exactly — n=120/175/194/206,
κ=0.371/0.340/0.319/0.312 — showing the persistence is a genuine within-session effect,
robust to session definition, not an artifact of pooling across long idle gaps. The
dashboard §7 conclusion now states this (bound to `S.regimeTransition.sessionVariants`).
Validation: `py_compile` clean · isolation (only `regimeTransition`, only
`sessionVariants` added) · build gates pass · jsdom 9 tabs / 0 errors · T-01…T-04 all PASS.

## M161 (2026-08-22) — Audit §6: reconcile the two resistance-trend estimates (1.432 vs 1.186)

No ingestion. Corpus 267 drives / 7,139.8 km. `drive_master.csv` MD5
`28b6c5573570830fb417d02a1e07cc45` unchanged. Code changed: `degradation_trends.py`
(`build`, resistance covariates + note). `summary_arrays.json`
`db571b3146b71c636a78272e3dfca9bd` → `1591966fa50538064cff1d9e1ccdb58e`; **only
`degradationTrends` changed**, and within it only `resistanceVreg` (cellSpread
byte-identical), other 104 top-level keys byte-identical.

- **Root cause.** The standalone `degradation_trends` resistance model used
  `vreg_R_pack_mohm ~ months + T` and reported **1.432 mΩ/mo**, while the dashboard
  `powerFade` block used `months + T + current` and reported **1.186** — two
  specifications presented against the same "is resistance rising?" question.
- **Fix.** The degradation resistance model now includes the load current present
  during the measurement (`vreg_I_p95_A`), i.e. `months + T + I`, matching `powerFade`.
  One reconciled estimate: **1.186 mΩ/mo, 95% CI [−0.517, 2.890]**, n=147/53 —
  reproducing the audit's own "V-reg resistance, linear T + I" reference exactly and
  agreeing with `powerFade` to display precision. The under-specified 1.432 (no current
  control) is retired. Equivalence conclusion unchanged (CI spans the bound). Closes the
  last §6 P1 item.
- Validation: `py_compile` clean · isolation (only `degradationTrends`/`resistanceVreg`;
  `cellSpread` byte-identical) · build gates pass · jsdom 9 tabs / 0 errors · T-01…T-04
  all PASS.

## M160 (2026-08-22) — Audit §7: replace the "near-memoryless" regime conclusion with a real serial-dependence test

No ingestion. Corpus 267 drives / 7,139.8 km. `drive_master.csv` MD5
`28b6c5573570830fb417d02a1e07cc45` unchanged. Code changed: `compute_summary_arrays.py`
(new `_regime_persistence`; `_regime_transition` builds run-segments and calls it) and
`xtrail_summary.jsx` (§7 conclusion sentence). `summary_arrays.json`
`cd3a430a97bfeda00a83c5b8cc698319` → `db571b3146b71c636a78272e3dfca9bd`; **only
`regimeTransition` changed** (one key `persistence` ADDED; every pre-existing
regimeTransition field byte-identical), other 104 top-level keys byte-identical.

- **Root cause.** The dashboard concluded the regime sequence is "near-memoryless
  day-to-day" because the Markov stationary distribution sits on the empirical
  marginal. That is not an independence test: for an ergodic chain fit to a single
  sequence, the stationary distribution approximates the empirical marginal **by
  construction**, whatever the persistence. The project's own self-transition share
  (0.71) already contradicts "memoryless."
- **Fix.** `_regime_persistence` computes the independence baseline for the same-state
  share, Cohen's κ (from- vs to-state agreement above chance), mutual information
  (nats), the likelihood-ratio G-test of independence (df=(n−1)²), and a
  label-permutation p-value (B=5000, seed=42) that shuffles regime labels within the
  same run-length structure — preserving the marginal, destroying serial order. Runs
  are split at the same chain breaks the matrix uses (unknown-type drives; over-
  threshold idle gaps in session variants).
- **Result (independently reproduces the audit's §7 numbers exactly).** Across all
  262 transitions: observed same-state **71.4%** vs **59.5%** under independence,
  **κ=0.293**, **MI=0.135 nats**, **G=71.0 (df=9)**, **permutation p<0.0002**
  (internal check G=2·N·MI=71.0). Verdict: statistically detectable, moderate short-
  range persistence — same-type drives cluster — NOT a memoryless sequence.
- **Dashboard.** The §7 conclusion now reports these statistics (bound to
  `S.regimeTransition.persistence.*`) and states the stationary-vs-marginal agreement
  is expected by construction and not an independence test; the stationary/marginal
  descriptive pairing is retained. Within/across-session transition matrices and
  day/session-level bootstrapping (audit §7 "preferred methods") remain a P2 item.
- Validation: `py_compile` clean · isolation (only `regimeTransition`, only
  `persistence` added) · `build_html.js` gates pass · jsdom 9 tabs / 0 errors ·
  T-01…T-04 all PASS.

## M159 (2026-08-22) — Editorial: degradation prose aligned to the M155–M158 remediation (JSX only)

No data change. `summary_arrays.json` (MD5 `cd3a430a97bfeda00a83c5b8cc698319`),
`degradation_trends.json`, `summary_config.json` and `drive_master.csv` are
**byte-identical to the M158 state** — verified. Only `xtrail_summary.jsx` changed
(one prose block, 2 hunks; line count unchanged at 6553), `xtrail_dashboard.html`
rebuilt. Edits to the degradation-trend paragraph: (1) it now states that the
day-random-intercept mixed model is degenerate for **both** metrics and that
cluster-robust OLS is the released estimator (previously it named only the resistance
model); (2) it describes cell-spread as a **single-stage** fit on the raw loaded-p95
spread with T and peak-current controls, not a re-adjustment of an already-adjusted
outcome; (3) it notes the TOST reference distribution is a **t with the day-cluster
df**, not a normal; (4) "a bound fixed before looking at the result" → "a bound
**internally locked** on 2026-08-11 … an internal lock, not an externally timestamped
pre-registration" (audit §6); (5) the displayed cell-spread interval now **binds to
`S.degradationTrends.cellSpread.clusterRobustOLS.ci95`** instead of a hardcoded
`tostSeUsed*1.96` normal-z literal. jsdom: 9 tabs, 0 console errors.

## M158 (2026-08-22) — Audit §6: TOST reference distribution normal-z → cluster-df t

No ingestion. Corpus 267 drives / 7,139.8 km. `drive_master.csv` MD5
`28b6c5573570830fb417d02a1e07cc45` unchanged. Code changed: `degradation_trends.py`
(`_tost`, `_analyse`). Applied together with M157 in one editing pass; combined
`summary_arrays.json` MD5 `8d95b4b6fb34d7056586f685405689fb` (M156) →
`cd3a430a97bfeda00a83c5b8cc698319`; **only `degradationTrends` changed**, other 104
top-level keys byte-identical.

The two one-sided tests used normal-z limits despite only 52–61 day-clusters, which
understates the tails. `_tost` now takes the released estimator's cluster degrees of
freedom and uses **t(G−1)** as the reference (cellSpread `t(df=60)`, resistanceVreg
`t(df=52)`); `refDist` is recorded in each equivalence block. Point estimates and SEs
are unchanged; only the equivalence CIs and TOST p-values move outward slightly:
cellSpread `equivCI90` [−0.7541, 0.1049] → [−0.7731, 0.1117]; resistanceVreg
[0.0653, 2.7987] → [0.0405, 2.8235]. Neither test establishes equivalence (unchanged
conclusion — window too short). Closes one of the M156-flagged §6 P1 items.

## M157 (2026-08-22) — Audit §6: single-stage cell-spread model (remove the double temperature adjustment)

No ingestion. Corpus 267 drives / 7,139.8 km. `drive_master.csv` MD5
`28b6c5573570830fb417d02a1e07cc45` unchanged. Code changed: `degradation_trends.py`
(`_prep`, `_mixedlm`, `_cluster_ols`, `_analyse`, `build`). See M158 for the combined
`summary_arrays.json` MD5 transition and isolation (only `degradationTrends`).

- **Root cause.** The released cell-spread trend used the already
  temperature/current-adjusted outcome `cell_spread_loaded_p95_adj_mv` (M15) **and**
  re-added a temperature term in the trend model — temperature entered twice.
- **Fix.** Cell-spread is now fit in a **single stage on the raw outcome**
  `cell_spread_loaded_p95_mv ~ months + T_pack_mean_avg + peak_I_discharge`
  (cluster-robust OLS, cluster = day) — the same T and peak-current controls M15 used
  to build the `_adj` column, applied once. `_prep`/`_mixedlm`/`_cluster_ols`/`_analyse`
  were generalised to accept a per-metric covariate list (cell-spread `('T','I')`,
  resistance `('T',)`; all rows of both metrics carry T, so the resistance path is
  behaviourally unchanged and its point estimate is byte-identical).
- **Result.** Cell-spread slope **−0.331 mV/month**, 95% CI **[−0.850, 0.188]**,
  n=248 / 61 day-clusters — reproducing the independent audit's own "Raw spread,
  linear T + I" reference exactly. Empirically verified: `corr(months,T)=0.16`,
  `corr(months,I)=0.16`, `corr(T,I)=0.47`, VIF 1.0–1.3 (T+I stable in OLS).
- **Mixed model retained as diagnostic only.** On the raw outcome the day
  random-intercept model is unidentifiable — `months + T` collapses the RE variance to
  the boundary (SE ~10⁸), `months + T + I` raises a singular design matrix — so the
  M155/M156 gate keeps cluster-robust OLS as the released estimator for both metrics.
  The failed fit is retained flagged `degenerate: true` (transparency, never rendered).
- Validation (M157+M158 combined): `py_compile` clean · isolation diff shows only
  `degradationTrends` changed, cell-spread block updated, resistance point estimate
  unchanged · `build_html.js` gates pass · jsdom 9 tabs / 0 errors · T-01…T-04 all PASS.
  Closes one of the M156-flagged §6 P1 items.

## M156 (2026-08-22) — Audit §6 remediation: remove the singular cell-spread mixed model as released estimator; route TOST through cluster-robust OLS

No ingestion. Corpus unchanged at **267 drives / 7,139.8 km**. `drive_master.csv`
(MD5 `28b6c5573570830fb417d02a1e07cc45`) and `summary_config.json` are **byte-identical
to the M155 baseline** — verified. `summary_arrays.json` MD5
`b84ce4385a8f4184929585ce7501a831` → `8d95b4b6fb34d7056586f685405689fb`; **exactly one
of 105 top-level keys changed** (`degradationTrends`), the other 104 byte-identical
(key-by-key value diff). Code changed: `degradation_trends.py` only. Artefacts
regenerated: `summary_arrays.json` (surgical, `degradationTrends` key), standalone
`degradation_trends.json` (re-synced to the embedded copy), `xtrail_dashboard.html`
(rebuilt). No JSX change.

### Released-model failure fixed (independent audit, section 6)

- **Root cause.** `_analyse`'s mixed-model acceptance gate (`me_ok`) tested only that
  the fixed-effect SE was finite and positive. statsmodels returns `converged==True`
  on a **singular day random-effects covariance** for the cell-spread outcome and
  emits a fixed-effect SE of **523,394,626.37 mV/month** (95% CI ±1.03×10⁹). That
  "result" passed the naive gate, was published as `cellSpread.primaryEstimator =
  mixedEffects`, **and** fed the equivalence test (`tostSeUsed = 5.23×10⁸`,
  `equivCI90 = ±8.6×10⁸`, `tostSlopeUsed` rounded to 0.0). The dashboard rendered the
  interval as `tostSeUsed × 1.96` = **±1,025,834,617 mV/month**. A numerical optimiser
  returning finite values is not a scientific validity criterion.
- **Fix.** The mixed model is accepted as primary only if it (a) returned a finite,
  positive fixed-effect SE, (b) converged, **and** (c) that SE is not blown up
  relative to the convergence-free cluster-robust OLS SE (`SE_BLOWUP_FACTOR = 25×`;
  the singular case exceeds it by ~10⁸ — the boundary/singular tell). Otherwise the
  cluster-robust OLS is authoritative and **both** the released slope and the TOST
  inherit its slope/SE via the existing `(b, se)` selection. `.converged` alone is
  insufficient (it reports True here); the SE-blowup check does the work. `_mixedlm`
  now also records the day random-intercept variance (`groupVar`) and the gate sets
  `reCovarianceSingular` for transparency. This fits **no new model** — it stops
  publishing an already-computed singular one.
- **cellSpread result (released, now OLS).** slope **−0.3246 mV/month**, SE 0.2611,
  `equivCI90` **[−0.7541, 0.1049]**, `pTOST` 0.6384. Equivalence still **not**
  established (window too short) — the honest "inconclusive, window too short"
  finding is preserved, not reframed. Displayed CI **±1.03×10⁹ → ±0.51 mV/month**.
- **resistanceVreg unchanged.** Already `clusterRobustOLS` (its `_mixedlm` returns a
  non-finite SE and fell back correctly). slope 1.432 mΩ/mo, SE 0.8309, `equivCI90`
  [0.0653, 2.7987] — numerically identical. Only its `degenerateNote` was reworded to
  the accurate reason (non-finite SE) and `groupVar`/`reCovarianceSingular` added.
- **Singular fit retained, not deleted.** The `cellSpread.mixedEffects` block is kept
  in the payload flagged `degenerate: true` + `reCovarianceSingular: true` +
  `degenerateNote`, consistent with the M108 convention already used for the
  resistanceVreg degenerate block. It is never rendered; only the OLS result is
  released and displayed.

### Validation

`py_compile` clean · isolation diff: **only `degradationTrends` changed**, 104/105
top-level keys byte-identical, `drive_master.csv` MD5 unchanged · shipped
`degradationTrends` confirmed byte-equal to an unmodified-code regeneration before
patching (faithfulness) · `build_html.js` REQUIRED_BLOCKS + M94 stale-key gates pass
(new keys `degenerate`/`degenerateNote`/`groupVar`/`reCovarianceSingular` are not
forbidden) → `xtrail_dashboard.html` rebuilt · jsdom 9-tab click-through: 9/9 tabs,
45 inner buttons, M119-v2 present, **0 console errors** · full `build_summary_arrays(with_raw=False)`
runs end-to-end with the patched module · **T-01/T-01b/T-02/T-03/T-04 all PASS** ·
singular value (`523394626` / `1025834617`) no longer rendered — present only inside
the flagged, non-rendered `mixedEffects` diagnostic block.

### Out of scope — P1 follow-ups NOT done this session (audit §6, deferred by design)

- Double temperature adjustment: `cell_spread_loaded_p95_adj_mv` is already
  T/I-deconfounded, yet `_mixedlm` re-adds `+ T`. Collapse to a single-stage model on
  the raw outcome or a propagated two-stage residual.
- TOST uses normal-z limits despite 53–61 day clusters; move to a cluster-df t /
  wild-cluster bootstrap.
- The standalone resistance model (1.432 mΩ/mo, months+T) and the dashboard
  `powerFade` block (1.186 mΩ/mo, months+T+current) are different specifications
  presented against the same question — reconcile or label explicitly.
- Dashboard prose (JSX ~L6523) still names only the resistance model as degenerate;
  it should now also state that the cell-spread model is degenerate and OLS-authoritative.
- "preregistered"/"LOCKED 2026-08-11" is self-asserted; relabel "internally locked"
  unless an externally timestamped protocol predating analysis exists.

## M155 (2026-08-22) — Reproducibility + editorial: stale `degradation_trends.json` refresh; power-fade point-estimate diagnosis; two JSX de-risking edits

No ingestion. Corpus unchanged at **267 drives / 7,139.8 km**. `drive_master.csv`
(MD5 `28b6c5573570830fb417d02a1e07cc45`), `summary_arrays.json` (MD5
`b84ce4385a8f4184929585ce7501a831`) and `summary_config.json` are **byte-identical
to the M154 baseline** — verified. Files changed this session: `degradation_trends.json`
(regenerated), `xtrail_summary.jsx` (two edits), `xtrail_dashboard.html` (rebuilt).

### Diagnostic findings (no code change required)

- **Power-fade point estimate is not accelerating fade.** The P — Power-Fade Status
  slope moved from ≈0 to **+1.186 mΩ/mo** over the last ingestion batch. Independent
  re-fit of the M25 model (`vreg_R_pack_mohm ~ months + T_pack_mean_avg + vreg_I_p95_A`,
  ens-clean) reproduces +1.186 exactly at n=147; refit **without the last 23 drives**
  (n=124, window 2.79 mo) gives **−0.001 mΩ/mo**. The entire move is those ~23 recent
  drives, which read higher resistance (median 133.2 vs 121.8 mΩ) while **cooler**
  (32.4 vs 35.7 °C). The proxy is temperature-dominated (`corr(T,R) = −0.848`,
  `bT = −2.553 mΩ/°C`); the linear T-control over-corrects a late-window cool batch and
  leaks seasonal effect onto the time slope (raw slope +0.328 → T-controlled +1.186).
  95% CI [−0.547, 2.958] spans zero, P(slope>0)=0.909, implied 11.5%/yr sits **below**
  the ±16.9%/yr MDE. Correct read unchanged: **no detectable power fade; report the CI,
  not the point estimate.**
- **n=147 is a genuine load-excitation gate, not a stale scalar.** `vreg_R_pack_mohm`
  has exactly 147 non-null rows in the 267-row master; coverage cascade
  267 → 253 (HV-current PID) → 169 (vsag gate, ≥15 load samples) → 147 (vreg V–I
  regression gate). Populated on drives through 2026-08-21; grew 124→147 with the last
  batch. `powerFade.nClean` is pipeline-bound (regenerated each build), not hardcoded.

### `degradation_trends.json` — stale standalone artifact refreshed

The standalone reproducibility deliverable was frozen at an earlier corpus
(**n=124/207, window 2.79 mo, resistanceVreg cluster-robust OLS +0.032 mΩ/mo,
pTOST 0.301**) — exactly the "without last 23 drives" snapshot. Its `__main__` only
prints to stdout, so nothing in the pipeline refreshed the on-disk file; the dashboard
reads the *embedded* `A.degradationTrends` block, which `build_summary_arrays`
regenerates fresh (`degradation_trends.build(dm)`), so the page was already correct.
Regenerated the standalone file with `degradation_trends.build('drive_master.csv')`
→ **n=147/248, window 3.22 mo, resistanceVreg +1.432 mΩ/mo, pTOST 0.8547**; verified
**full-dict identical** to the embedded block. (Mixed-model singular-covariance
warnings are the documented resistance-model degeneracy; cluster-robust OLS is
authoritative, as already disclosed.)

### `xtrail_summary.jsx` — two edits

1. **Relic-key de-risk (risk-row lookup).** `live[r0.factor]` matched the cell-health
   row only because the config factor string and the JSX dict key were *both* frozen at
   `"Cell health at 4,105.6 km"`; editing one without the other would silently drop the
   dynamic override and render stale config prose. Added a stable-prefix fallback
   (`r0.factor.startsWith("Cell health at ")`) so the override fires regardless of the km
   in either string. Displayed km remains `S.totalKm` (renders "Cell health at 7,140 km").
2. **Power-fade scope note (Cell Health section).** The two Cell Health sections cover
   *cell-spread* (mV imbalance) only; a reader took the reassuring "flat" prose as a
   whole-pack claim contradicting the P-section's positive power-fade point estimate.
   Added one `S.powerFade`-bound sentence to the M19 box clarifying that power fade
   (pack resistance) is a separate axis, also currently null, to be read as its interval.
   All figures bind to `S.powerFade.*` (no new hardcoded literals).

Latent item left for a future session (not touched): the Jun19 paragraph in the Cell
Health section (`0.0104–0.0121V`, `0.084V`, `0.122V`, `0.060V`) remains hardcoded
historical narrative rather than `S.*`-bound.

### Validation

`node build_html.js` — REQUIRED_BLOCKS ✓, M94 stale-key gate ✓ (no JSON keys changed),
literal-warning set unchanged from baseline (all pre-existing narrative literals, none
from these edits). `node validate_jsdom.js` — **9/9 tabs, 0 console errors**, M119-v2
section renders. Health-tab render confirmed: scope note interpolates
`+1.186 mΩ/month / CI [-0.547, 2.958] / P=0.909 / ±16.9%/yr / 3.22-month`; relic
override yields "Cell health at 7,140 km"; no "4,105.6" in rendered `#root`.

## M154 (2026-08-21) — +3 Aug-21 drives; routine ingestion

Routine incremental ingestion of three Aug-21 drives (`20260821_193713.csv`
through `20260821_225137.csv`, 19:37→23:26), lifting the corpus from
264 → **267 drives / 7,139.8 km / 1,108.7 kWh gross throughput / GTC
528.0 / FCE 264.0 / rf_efc 288.5**.

### Batch detail

Three legs across an evening-to-night window (19:37–23:26), 39.0 km /
80.72 min combined, 8.8305 kWh gross throughput. D1 (`193713`, 2.5 km,
`urban`, +28°C constant): a brief 17.5-minute hop, SoC 50.0→56.5,
`sign_check ok`, `ens_outlier_v2`-clean; `n_vsag_load`=10 falls below
`VSAG_MIN_LOAD`=15, so `vsag_R_pack_mohm` is NaN for this leg only (a
genuine per-drive coverage gap, not a defect). D2 (`205225`, 9.2 km,
`urban`, +28→+27°C): SoC 53.5→54.5, `sign_check ok`, `ens_outlier_v2`-clean,
net corr2p +0.07/100km — the batch's closest-to-neutral leg. D3 (`225137`,
27.3 km, `mixed`, +27→+23°C): SoC 52.5→55.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −0.15/100km, the batch's longest leg
(35.0 min) and only non-`urban` drive type (`pct_highway`=7.1%,
`speed_max`=107 km/h). All three legs `f_domain`-clean,
`ens_outlier_v2`-clean throughout — D1 and D2 both sit close to
net-neutral over their full-length legs, another clean illustration of the
study's central buffer-not-reservoir framing.

All three files carry the full BMS/VCM schema including the
fourth-raw-logging-PID-configuration `[BMS] Input/Output possible power
(hp)` channels (M121/M140 headroom-utilization coverage) — no
PID-configuration change vs. the immediately preceding Aug-20 files.

Two-pass current-sensor offset recalibrated −0.4118 → **−0.4093 A** (2
passes, 2 domain-excluded, unchanged set; v5 single-pass −0.4079 A).
Degradation trending remains statistically null: adjusted loaded-spread
slope −0.32 mV/month (v2 OLS; CI [−0.869, 0.162], P(slope>0)=0.099,
n_clean=248); power-fade (vreg) slope +1.186 mΩ/month T-controlled (CI
[−0.547, 2.958], P(slope>0)=0.909, n_clean=147) — both CIs straddle zero,
consistent with every prior session.

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute): archive
  16 ML/domain columns → `analyze_bytes` × 3 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 264 pre-existing
  rows → rebuild slim raw cache (267/267, built fresh — no `raw_cache.tar`
  carried into this session) → full `build_summary_arrays` (raw_loader +
  frame_loader, `recompute_m119v2=False`, `prev_arrays`=pre-session
  `socHysteresisV2` — carried forward per the M148 standing procedure) →
  `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`
  (crossVehicle base + M130/M131/M132 sub-blocks, re-derived against the
  267-row primary rail; e-4ORCE side untouched, nAux still 9).
- **Pre-existing per-drive physical invariants: ALL ZERO** — verified by a
  NaN-safe diff of all 152 non-ML16, non-corpus-dependent master columns
  for the 264 pre-existing rows (0 diffs) against the pre-session copy.
- **ML16 restore byte-exact** (0 diffs after restore, NaN-safe verified;
  pre-restore fresh-recompute-vs-archive diffs matched the expected
  sklearn IsolationForest/LOF nondeterminism — e.g. `iso_score` differed
  on 249/264 rows, `lof_score` on 252/264 — zero after restoration).
- The only pre-existing-row changes are the 13 corpus-dependent columns
  that recalibrate by design with every ingestion: `I_offset_A_applied` /
  `I_offset_2p_A_applied` and their derived `offset_kwh_removed` /
  `offset_2p_kwh_removed` / `net_draw_kwh_corr(2p)` /
  `energy_residual_kwh_corr(2p)` / `net_draw_per100km_corr(2p)` /
  `implied_offset_A_drive`, plus `cell_spread_loaded_p95_adj_mv` /
  `_adj_hub_mv`.
- Config: `vehicle.odometerKm` 43,060 → 43,100 (dash reading, Aug 21,
  +40 km vs. 39.0 km of combined OBD trip distance across the three legs —
  a 1.0 km / 2.5% gap, within the study's typical dash/OBD reconciliation
  tolerance); `ambientByDrive` +3 (D1 [28,28], D2 [28,27], D3 [27,23]).
- `crossVehicle` block: re-derived, not carried over unmodified —
  `crosscheck_vehicles.inject()`/`crosscheck_events.inject()` read the
  full, now-267-row primary rail for their median/IQR reference stats, so
  `_meta.nPrimary` moves 264→267 (`nAux` unchanged at 9). Both `inject()`
  calls MD5-asserted `drive_master.csv` unchanged during their own
  execution. `summary_arrays.json` top-level key set unchanged (105/105);
  73 keys changed value (corpus-size-dependent recompute, expected),
  `socHysteresisV2` shows exactly one leaf diff (`currentCorpusSize`
  264→267) with all hazard-model coefficients byte-unchanged, confirming
  the carry-forward worked as designed.
- `corpus_manifest.py` rerun this session: fresh snapshot
  `2026-08-22_8f744eda77bbf05a`. `nCanonical`=267 matches `nMasterRows`=267
  exactly, `nOrphan`=0, `nMissing`=0, `oneToOneCanonical`=true,
  `clean`=true (267 canonical + 2 `comparison_only` D/B-mode files + 9
  `auxiliary` e-4ORCE files = 278 on disk).

### `sessionLedgerAudit` reconciliation (post-ingestion catch)

The initial pass of this session left the hand-typed `sessions`/
`sessionGroups` ledger rows out of sync — the existing "Aug 21" row still
described only D1 (`081939`, 1 drive / 25.1 km), so `sessionLedgerAudit`
correctly flagged a mismatch (`cfgDrives`=1 vs. `masterDrives`=4,
`kmAgrees`=false) once the three new legs landed in `drive_master.csv`.
Fixed by merging D2–D4 into the existing "Aug 21" row (now 4 drives /
64.1 km / 139.69 min combined / 14.9158 kWh gross throughput / GTC 7.1028 /
FCE 3.5514 / rf_efc 4.0200) in both `sessions` and `sessionGroups`, rather
than adding a second same-named row (the audit's date parser resolves
"Aug 21" to a single calendar date, so two rows would have double-counted).

While reconciling, `sessionLedgerAudit.sessions.datesUncovered` also
surfaced a **pre-existing, unrelated gap**: `2026-08-06` had no ledger row
at all, despite `20260806_155444.csv` (33.4 km, `mixed_highway`) having
been in the master since the M117 batch. CHANGELOG M137 (2026-08-18)
previously closed this exact gap (`driveShortfall` 1→0); it silently
reopened at some point after that fix without a corresponding CHANGELOG
entry — the mechanism is not identified, only the symptom. Restored the
missing "Aug 6" row (1 drive / 33.4 km) in both ledgers, sourced entirely
from the existing `drive_master.csv` row (no new data, no assumptions).

Both `sessionLedgerAudit.sessions` and `.sessionGroups` now report
`nMismatched`=0 and `driveShortfall`=0 (`cfgDrives`=267=`masterDrives`
on both). The only entries in `unresolvedNames`/`datesUncovered` are the
three legitimate non-date-resolvable groupings ("May 23+31", "Jun 20 AM",
"Jun 20 PM") that the audit's own design correctly leaves alone. This
patch touched only `summary_config.json` (`sessions`/`sessionGroups`) and
the single `sessionLedgerAudit` top-level key of `summary_arrays.json`
(recomputed directly via `_session_ledger_audit(dm, session_cfg)` and
patched in place — cheap, config-only, no raw pass — rather than
re-running the full `build_summary_arrays`); deep-diffed against the
pre-patch artifact to confirm zero other keys changed.
`xtrail_dashboard.html` was rebuilt to pick up both corrected ledgers;
`drive_master.csv` and all 12 code/JSX files are untouched by this patch
(re-verified MD5-identical after it).

### Validation

`py_compile` (all 8 pipeline scripts, clean) · full regen (raw + frame
loader, 267 drives, 246 s) · `crosscheck_vehicles.inject()` +
`crosscheck_events.inject()` (both MD5-asserted `drive_master.csv`
unchanged) · `corpus_manifest.py` (clean, one-to-one) · `sessionLedgerAudit`
reconciliation (above) · `build_html.js` re-run after the ledger patch
(`REQUIRED_BLOCKS` + M94 stale-key gates pass both times; same
pre-existing 9-item hardcoded-literal WARN list as prior builds) · wrote
`xtrail_dashboard.html` (1647 KB final) · SSR `renderToStaticMarkup`
re-run after the patch (99,370-char output, no throw) · jsdom 9-tab
click-through re-run after the patch (`window.MessageChannel` polyfill
delivering via `setImmediate`): all 9 tabs click cleanly, 45 inner
buttons exercised, 0 console/window errors, M119-v2 dashboard section
still renders (carried-forward block, identical shape) · isolation diff
against the pre-session baseline (M153 — the most recent session of any
kind; M150–M153 were `xtrail_summary.jsx`-only dashboard-editorial passes
that left `drive_master.csv` unchanged at 264 rows / MD5
`85e5184b98a926028112645fe69fcbb1` throughout, so 264 is the correct
pre-ingestion row count): all 10 code/JSX files
(`compute_drive_summary_v6.py`, `compute_summary_arrays.py`,
`corpus_manifest.py`, `drive_raw_cache.py`, `degradation_trends.py`,
`ingest_e4orce.py`, `crosscheck_vehicles.py`, `crosscheck_events.py`,
`xtrail_summary.jsx`, `build_html.js`) confirmed byte-identical to the
pre-session (M153) copies at the end of the session, after both the
ingestion and the ledger-reconciliation patch — this session touched
only data artefacts (`drive_master.csv`, `summary_config.json`,
`summary_arrays.json`, `raw_manifest.json`, `xtrail_dashboard.html`) ·
`summary_arrays.json` deep-diffed against its own pre-patch state after
the ledger fix: exactly one top-level key changed (`sessionLedgerAudit`,
14 leaf diffs, all mismatch/shortfall fields moving to their resolved
values), zero others · T-01/T-01b/T-02/T-03/T-04 acceptance tests
re-run after the patch, all PASS (T-01 golden snapshot unchanged at
213.0 A despite n 219→267, flagged INFO-only "DRIFTED" on n, not a
failure, per the test's own design, same as every session since the
corpus passed 219).

## M153 (2026-08-22) — Dashboard readability installment 3 (final): Chart-P capacity/power-fade wall split; remaining four density targets assessed and left as-is

Final corrective installment. **`xtrail_summary.jsx`-only, text-layout only:** JSON artefacts byte-unchanged (`summary_arrays.json` MD5 `42ea23244300e0b08227a91ba3c6b9e2`), `drive_master.csv` MD5 `85e5184b98a926028112645fe69fcbb1` unchanged, no pipeline run. Net JSX +148 B.

**Split — Chart-P capacity/power-fade caption (Charts tab).** The one genuine single-paragraph wall in the review: History, capacity-fade and power-fade were crammed into a single `<div>`. Sliced at its existing bold sub-leads into three separate blocks (History+M61 intro / Capacity fade / Power fade) so the two mechanisms — whose evidence status differs by kind (capacity fade modelled-only vs power fade measured-null) — are visually distinct. Done by string-slicing the live block, so every `{S.*}` binding is byte-preserved; no prose retyped.

**Assessed and deliberately NOT converted — the other four density targets.** On close inspection (as opposed to the review's initial scan), these are not undifferentiated walls:
- **Chart-3 (SoC-by-speed)** is already three discrete labelled blocks — "What's plotted / Chart anatomy / Reading the shape." Converting them to generic `<Callout>` tags ("How it's calculated / Interpretation") would *replace specific, informative labels with generic ones* — a downgrade. Left as-is.
- **Battery Operating Map caption** is entangled with the component's SVG internals (IIFE-computed geometry); a split there is high transcription risk for no correctness gain. Left as-is.
- **Chart-1 C-rate caption** is short and already carries its cold-plating caveat (added M151/CH-3). No wall.
- **Highway-vs-City M116/M118/M119/M119-v2/M42 blocks** are already discrete `<p>` elements, one analysis each, with the carried-forward disclosure (M151/HV-1) at the top. Dense per-paragraph, but individually scoped and not stackable into a single scaffold without merging distinct analyses.

The `<Callout>` scaffold (added M152) remains available for future new content; retrofitting it onto already-lead-segmented captions was judged cosmetic-with-risk and declined. This closes the editorial review: M151 (corrections + safety-language + proxy precision + consistency disclosures + SoC casing), M152 (Callout + Methods & Glossary panel), M153 (Chart-P split). No Critical findings were present in the dashboard; the review's net effect is improved accessibility and self-containment with zero change to any computed value or scientific claim.

### Validation

Babel clean; `REQUIRED_BLOCKS`/M94 gates clean; wrote `xtrail_dashboard.html` (1766 KB). jsdom 9-tab click-through: all 9 tabs clean, M119-v2 renders, 0 console/window errors. Isolation: `summary_arrays.json` + `drive_master.csv` MD5s byte-identical to the M150 baseline; hardcoded-literal WARN list unchanged.


## M152 (2026-08-22) — Dashboard readability installment 2: `Callout` + `Methods & Glossary` reference panel added; 83-tag inline rename declined on ground-truth grounds

Second corrective installment of the editorial review. **`xtrail_summary.jsx`-only, additive, text/UI-only:** both production JSON artefacts byte-unchanged (`summary_arrays.json` MD5 `42ea23244300e0b08227a91ba3c6b9e2`), `drive_master.csv` MD5 `85e5184b98a926028112645fe69fcbb1` unchanged, no pipeline run. Net JSX +~8.1 KB.

**Added — `<Callout>` component.** A single colour/icon-coded scaffold (Key finding / How it's calculated / Interpretation / Limitation / Data gap) inserted after `Section`. Self-contained; no behaviour change until used. It is the building block for the deferred density-splits (installment 3).

**Added — `Methods & Glossary` panel (`<Glossary>` component).** Toggled by a `? Methods & Glossary` button in the top nav (`showGlossary` state), rendered as a collapsible panel above the tab content. Populated from the review's deliverable D: 13 abbreviations (SoC, BMS, VCM, PID, RPM, DoD, GTC, FCE/EFC, SOH, CI, C-rate, DCIR, IQR), 13 methods/statistics (rainflow, gross-throughput, the M119-v2 hazard model, Wilson interval, Brier/log-loss/PR-AUC, calibration slope, OLS-vs-Huber, Spearman rho, time-constant/half-life, Markov, blocked chronological CV, Sen's slope, Arrhenius), and a revision-tag (M-number) map. Each entry is plain-language first. jsdom exercised the toggle (inner-button clicks 32 -> 45) and the panel opens/closes cleanly.

**M-tag treatment — grounded subset only; full inline rename deliberately declined.** The review called for descriptive-name-first treatment of all **83** reader-facing M-tags. Ground-truth check: only **19** have a `## M<n>` CHANGELOG heading; a further ~15 are namable from the dashboard's own in-context descriptions. The remaining ~49 cannot be named from any artefact, so a blind inline mass-rename would risk **mislabelling provenance** — the specific failure mode this project guards against ("ground truth from artefacts, not memory"). Resolution: the Glossary panel now lets a reader look up any tag (grounded names for the confirmed subset + a note that M-numbers are internal revision identifiers with full provenance in CHANGELOG.md), and **no inline tag was renamed on an unconfirmed name.** The confirmed inline relabels already shipped in M151 (M12 torque-verified -> target-torque-based) stand.

**Still deferred (installment 3).** The `<Callout>`-based density splits of the five wall-of-text captions (Battery Operating Map, Chart-P capacity/power-fade, Chart-1 C-rate, Chart-3 SoC-by-speed, and the Highway-vs-City M116/M118/M119/M119-v2/M42 blocks). These are large exact-match block replacements (highest transcription/break risk) and are kept for their own isolated, validated pass now that `<Callout>` exists.

### Validation

Babel transpile clean (classic runtime); `REQUIRED_BLOCKS` + M94 gates clean; wrote `xtrail_dashboard.html` (1765 KB, +3 KB vs M151's 1762 KB). jsdom 9-tab click-through: all 9 tabs clean, 45 inner buttons exercised (toggle + Close included), M119-v2 renders, **0 console/window errors**. Confirmed in rebuilt HTML: `Callout` component present, `Methods & Glossary` panel + all three definition groups render, honesty note present. Isolation: `summary_arrays.json` and `drive_master.csv` MD5s byte-identical to the M150/M151 baseline; the build's hardcoded-literal WARN list unchanged (9 pre-existing items, none introduced).


## M151 (2026-08-22) — Dashboard editorial/readability corrections pass (installment 1 of the review): §G safety-language cluster, SoC casing, proxy relabels, two consistency disclosures

Applied the concrete, corrective subset of the standing editorial/readability review of `xtrail_dashboard.html` (deliverables A–G; provisional score 64/100, dragged down by accessibility/terminology, not scientific quality). **`xtrail_summary.jsx`-only session, text-only:** both production JSON artefacts byte-unchanged throughout (`summary_arrays.json` MD5 `42ea23244300e0b08227a91ba3c6b9e2`, `summary_config.json` unchanged), `drive_master.csv` MD5 `85e5184b98a926028112645fe69fcbb1` unchanged, corpus 264 drives/182 cols, `run_pipeline()` never invoked, no arrays regeneration. 15 reader-facing string sites changed (14 single-match asserted edits + a 4× global relabel), net JSX +~1.5 KB.

**Terminology — `SOC`→`SoC` standardisation (12 sites).** The dashboard carried both casings (`SoC` 161× / `SOC` 12×); the 12 uppercase whole-word instances (Conclusions fade boxes, etc.) are now canonical `SoC`. The 6 `SOH` (State of Health) instances are correctly untouched.

**§G safety-adjective cluster — prohibited-without-criterion terms replaced with the observed measurement (not a weaker claim).** (a) "well within a **safe** uniformity margin" → "consistent and uniform across the corpus" (Thermal). (b) "**runaway** heating" → "unbounded temperature climb" at all three reader-facing sites (Thermal convergence note, Health risk table, Conclusions) — removes the loaded thermal-failure term while preserving the true observation (the pack reaches an equilibrium plateau). (c) "Both are **normal** operating states, **not faults**" → "Both are expected given the conditions" (Thermal). (d) "**None of this reduces mobility.**" → "None of these prevent the vehicle from operating — the failure mode is graceful degradation (more engine cycling, poorer economy, less EV creep), not loss of drive" (Conclusions capacity-fade box). Item 12's "within traction-motor thermal limits (150 °C+ rated)" was left unchanged — it is the correct pattern (cites an explicit criterion).

**Scientific precision — proxy relabels.** (a) CH-1: the hardcoded `2.1 kWh` in the Chart-C GTC caption is now **bound** to `S.constantProvenance?.CAP_KWH?.value ?? 2.1`, and "X-Trail e-Power nameplate pack capacity" → "assumed pack capacity — unverified, not an OEM nameplate figure" (the value is `verified:false`; describing it as nameplate overstated it). (b) CH-2 and family: all 5 reader-facing "torque-**verified**" labels (charge-mode split, regen attribution, four-way partition, charge-mode shading) → "target-torque-**based** … (a commanded-torque proxy, M12)" — target torque is a commanded set-point, not a measured/verified output. (c) HV-4: the M119-v2 STOP-model "demand **index**" → "demand **proxy** (a stand-in for driver power demand, not measured power)". (d) CH-4 grammar: "no observable whatsoever" → "no observable **signal** whatsoever" in the capacity-fade headline claim.

**Consistency — two disclosures added.** (a) **CH-3:** the C-rate risk-map top caption asserted the cold-plating red zone flatly while Conclusions item 6 correctly caveats it; added an inline caveat ("generic Li-ion guidance, not a pack-specific rating, and no drive in this corpus falls inside it — asserted from chemistry, not observed here") so the two sections agree. (b) **HV-1 (the one dug out of the arrays):** `socHysteresisV2` is `recomputeMode:"carriedForward"` — fit on **259** drives while `currentCorpusSize` is **264** — so the M119-v2 section rendered "259 drives" against 264 elsewhere with no explanation. Added a self-maintaining carried-forward disclosure at the top of the `SocHysteresisV2` panel, gated on `recomputeMode==="carriedForward" && currentCorpusSize !== nDrivesCovered` (auto-hides once refit). **No computed value altered** — the model genuinely was fit on 259.

**CV-1:** "buffer behaviour **conserved** across a heavier dual-motor platform" → "consistent across a heavier dual-motor platform within this 9-drive auxiliary comparison — a cross-check, not an independent validation" (§5: the e-4ORCE rail is auxiliary, not a validation corpus).

**Deferred (documented, not defects).** (1) The 83 reader-facing internal M-tags (descriptive-name-first treatment) and a `<Glossary>` help panel, plus the `<Callout>`-based density splits of the five wall-of-text captions (Battery Operating Map, Chart P, Chart 1, Chart 3, Highway-vs-City analysis blocks) — a larger, judgment-heavy structural change staged as review installment 2, kept out of this build to keep the diff clean. (2) Two flagged terms persist in **generated JSON provenance strings** — `summary_config.json` ("runaway heating") and `summary_arrays.json` ("M12 torque-verified four-way partition") — reachable only by editing the data payload, which would break this pass's byte-identical isolation guarantee; flagged for update at source (`compute_summary_arrays.py` / config) on the next pipeline regeneration.

### Validation

Babel transpile via `build_html.js` clean (classic runtime); `REQUIRED_BLOCKS` + M94 stale-key gates both clean; wrote `xtrail_dashboard.html` (1756 KB, +2 KB vs M150's 1754 KB). jsdom 9-tab click-through (`MessageChannel` polyfill): all 9 tabs click cleanly, 32 inner buttons exercised, M119-v2 section renders, **0 console/window errors**. Isolation: `summary_arrays.json` MD5 `42ea23244300e0b08227a91ba3c6b9e2` and `drive_master.csv` MD5 `85e5184b98a926028112645fe69fcbb1` byte-identical to the M150 baseline; all 14 asserted edits matched exactly once (no drift); each replaced/added string verified present in the rebuilt HTML; the build's hardcoded-literal WARN list is unchanged from the M148–M150 baseline (9 residual items, all pre-existing provenance/threshold literals, none introduced by this pass).


## M150 (2026-08-21) — Dashboard audit: two render bugs fixed, one drift-prone literal bound, one stale date range bound, requested styling change

Full narrative/binding audit of `xtrail_dashboard.html` at the CHANGELOG-M149 / 264-drive corpus state. No new drives ingested this session (corpus already in sync: `drive_master.csv` 264 rows/182 cols, MD5 `85e5184b98a926028112645fe69fcbb1`, matching the M149 record) and no pipeline run — `xtrail_summary.jsx`-only session, both production JSON artefacts (`summary_arrays.json`, `summary_config.json`) byte-unchanged throughout.

**Fixed — `[object Object]` render bug (F-09 Constant Provenance list, Methodology tab).** `MASS_BY_DRIVE_TYPE_KG.value` became a class-conditional object at M124 (`{highway, mixed_highway, mixed, urban}`, two of those themselves `[lo,hi]` arrays), but the F-09 list's template did a flat `${v.value}` over every `constantProvenance` entry, so that one entry rendered literally as `MASS_BY_DRIVE_TYPE_KG=[object Object] kg`. Added a small formatter that expands objects/arrays (`highway 2000, mixed 1860/1920, mixed_highway 2000, urban 1860/1920`) instead of stringifying them; every other entry (`CAP_KWH`, `REG_DATE`, `RF_DAMAGE_EXP`, `SCENARIO_THRESHOLD_GTC`) is a scalar and renders unchanged.

**Fixed — "null yr" render bug (M79 official-disclosure card, Charts tab).** M114 (audit P0-01) intentionally nulls every life-YEAR output corpus-wide via `_null_life_years()`, including `officialDisclosureCorrelation.usageRate.yearsToOfficialLifeKm` — by design, not a defect. The headline-card guard checked only that `usageRate` itself was truthy, not the field, so the correctly-retracted `null` rendered as the literal string "null yr". Guarded the field directly; it now falls back to the same em-dash used elsewhere on this card. The card's other two figures (GTC-bracket range, governing-limit caption) are unaffected — neither key is in the M114 retraction set.

**Bound — hardcoded "20,000-turnover" literal (M17 damage-weighted cross-check paragraph, Conclusions tab).** Two occurrences of the bare literal, both now bound to `S.scenarioThresholdGtc` (currently 20000 — value was already correct, but hand-typed and drift-prone the moment the threshold is revised; the file's own header comment already warns against this exact pattern). `S.scenarioThresholdGtc` is unaffected by the M114 year-retraction (it's a GTC count, not a year).

**Bound — stale "Jul 18–21" date range (M48 retraction paragraph, Thermal tab).** `S.mountainPattern.window` has grown well past this fixed string since it was written (now `2026-07-18`–`2026-08-21` across 94 drives, not a 4-day window) — same drift class as every other hand-typed window already bound elsewhere in this file, including the identical claim in the Open Questions section. Bound to the pipeline window for consistency.

**Styling (requested):** background of the "High-Speed Power Blending & SoC Steering (120+ km/h)" content panel changed from `#f1f5f9` to `#ffffff`, matching the white Section wrapper used throughout the dashboard. Nested accent callouts inside (blue M42 panel, green OEM cross-check) are unaffected.

**Audit scope, no action taken.** Full narrative pass across all 9 tabs found the JSX binding discipline otherwise intact: the build's own hardcoded-literal detector returns the same 9 residual items as the M148/M149 baseline (now 9, not 10 — the "21 drives" false-positive from the Jul-18–21 string above no longer matches), all traced to provenance comments, fixed unit-step captions ("per +1,000 GTC"), or explicitly labelled historical values (e.g. "n=107" v4/v5-era counts) rather than live drift. The dual use of the word "saturation" (M41 generator saturation, ruled out; M57 buffer-absorption saturation on descents, confirmed) is individually correct in both places but was flagged as a readability risk — no narrative claim is wrong, so no text was changed.

### Validation

`py_compile`-equivalent (Babel transpile via `build_html.js`, clean) · `build_html.js`: `REQUIRED_BLOCKS`/M94 stale-key gates both clean, wrote `xtrail_dashboard.html` (1754 KB) · jsdom 9-tab click-through (`window.MessageChannel` polyfill): all 9 tabs click cleanly, 32 inner buttons exercised, 0 console/window errors · full-tab text scan for broken-binding tells (`undefined`, `[object Object]`) confirms zero occurrences post-fix, down from one `[object Object]` and one literal "null yr" pre-fix; all remaining `NaN`/`null` substring hits (18 + 26 respectively, unchanged by this session) verified to be legitimate English usage in pipeline-authored prose ("vsag_R_pack_mohm is NaN for this leg only", "the M25 null result") or cross-element text-scrape concatenation artifacts, not broken template bindings. `drive_master.csv` MD5 unchanged throughout; `summary_arrays.json`/`summary_config.json` byte-unchanged (JSX-only session, `run_pipeline()` never invoked).

## M149 (2026-08-21) — `rfDodHistogram` fixed: restored as a reproducible `build_summary_arrays()` computation

Closes the gap disclosed at M148 ("has no reproducing code"). Same defect
class as the F-12 `powerFade` and P0-14 `sessionLedgerAudit` out-of-band
artifacts: correct numbers, hand-injected into `summary_arrays.json` during
the M146 conclusions-tab audit, but no code anywhere in the pipeline
produced the key, so an arrays-only regeneration would silently drop every
`S.rfDodHistogram` binding. Fixed the same way those were: new function
`_rf_dod_histogram()` in `compute_summary_arrays.py`, wired into
`build_summary_arrays()` immediately after `kLadderScenarios` (same raw-pass
gating: `None` when neither `raw_loader` nor `frame_loader` is supplied).

**Methodology.** Re-runs `rainflow.extract_cycles()` on every drive's raw
SoC trace (frame_loader; raw_loader fallback) under the IDENTICAL
`RF_FLOOR_PCT=1.0` amplitude floor as the per-drive M17 convention in
`compute_drive_summary_v6.py`, then bins the resulting cycle population by
depth-of-discharge. Because the floor and eligibility gate (`len(soc)>=10`)
match M17 exactly, the recomputed cycle count and k=2 damage sum reproduce
`drive_master.csv`'s own `rf_n_cycles` / `rf_damage_k2` column sums by
construction — a live regression guard against any future drift between
this function and the M17 per-drive convention, not an independent
validation.

**Verification.** On the frozen 259-drive/257-file corpus the new function
reproduces the original M146 block to full precision: `nCyclesTotal`=7034.0,
`le1PctShare`=27.65, `le2PctShare`=52.86, `maxDodPct`=40.5, `topDodDrives`
identical (same 5 drives, same order, same values), both `crossCheck` sums
identical (25.95). Confirmed via the actual pipeline module, not a
standalone re-implementation.

**Refreshed to the current 264-drive corpus** (all 264 raw files present on
disk; slim raw cache rebuilt fresh, 264/264, no `raw_cache.tar` carried into
this session — the standing constraint). New values: `nCyclesTotal`=7169.5,
`nFilesUsed`=262, `nFilesMissingSocPid`=2 (unchanged — same two files lack
the SoC PID: `20260816_124817.csv`, `20260816_144003.csv`), `le1PctShare`=
27.55, `le2PctShare`=52.72, `maxDodPct`=40.5 (unchanged — the 5 new Aug
20/21 drives set no new record), `topDodDrives` unchanged (same top 5),
`crossCheck.rfDamageK2SumRecomputed`=26.64 matching `rf_damage_k2` column
sum (26.6377) to full precision. Unlike M119-v2 (OOM-gated,
recompute-on-demand only), this is a single lightweight rainflow pass with
no model fitting, so it recomputes unconditionally on every regen rather
than carrying forward — there is no resource-ceiling reason to gate it.
`xtrail_summary.jsx`'s existing `S.rfDodHistogram` bindings are untouched
(identical block shape); the Conclusions-tab paragraph now reflects the
current corpus automatically.

### Isolation diff

True before/after isolation (pre-edit vs. post-edit `compute_summary_arrays.py`,
run back-to-back in the identical environment/raw_dir/cache, to separate the
code change from this session's raw_dir/environment differences vs. the
M148 session): `build_summary_arrays()` output differs in **exactly one
key** (`rfDodHistogram`, newly present) — zero other keys change value.
Diffing the full 105-key post-injector payload against the pre-session
(M148) artifact additionally shows `rawManifest.typedExclusions` and
`crossVehicle` differing; deep-diff confirms these are this session's
`raw_dir` (`/mnt/project`, containing files — comparison-only B/D CSVs,
e-4ORCE raws, `e4orce_master.csv`/`e4orce_ambient.csv` — that produced fuller
`typedExclusions` metadata than the M148 session's environment had, an
unrelated pre-existing pipeline behaviour) and `crossVehicle`'s wall-clock
`_meta.generated` timestamps, not anything this fix touched; confirmed by
the matched-environment isolation diff above. `drive_master.csv` MD5
unchanged throughout (`85e5184b98a926028112645fe69fcbb1`) — no master rows
touched, arrays-only regeneration per standing discipline (`build_summary_arrays`
called directly on the frozen 264-row master; `run_pipeline()` never
called).

### Validation

`py_compile` (all 14 pipeline scripts, clean) · full regen (raw+frame
loader, `recompute_m119v2=False`, `prev_arrays`=pre-session
`socHysteresisV2`) → `crosscheck_vehicles.inject()` (`nPrimary`=264,
`nAux`=9, MD5-asserted `drive_master.csv` unchanged) →
`crosscheck_events.inject()` (MD5-asserted unchanged) ·
`summary_arrays.json` top-level key set unchanged at 105/105 ·
`build_html.js`: `REQUIRED_BLOCKS`/M94 stale-key gates both clean; same
pre-existing hardcoded-literal WARN list as the M148 baseline (10 items;
`xtrail_summary.jsx` confirmed byte-unchanged, so not new drift); wrote
`xtrail_dashboard.html` (1754 KB, refreshed `rfDodHistogram` values
confirmed embedded) · jsdom 9-tab click-through (`window.MessageChannel`
polyfill): all 9 tabs click cleanly, 32 inner buttons exercised, 0
console/window errors, M119-v2 dashboard section still renders (carried-
forward block, identical shape, unaffected by this fix) ·
T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden snapshot
unchanged at 213.0 A despite n 219→264, flagged INFO-only "DRIFTED" on n,
per the test's own design, same as every session since the corpus passed
219).

## M148 (2026-08-21) — +5 Aug-20/21 drives; M119-v2 made recompute-on-demand (OOM root-caused); rfDodHistogram reproducibility gap disclosed

Routine incremental ingestion of five drives spanning Aug 20 (four legs)
and Aug 21 (one leg so far), lifting the corpus 259 → **264 drives /
7,100.8 km / 1,099.88 kWh gross throughput / GTC 523.75 / FCE 261.88 /
rf_efc 286.17**. This session's primary work, however, was diagnosing and
fixing a reproducible out-of-memory failure in the M119-v2 hazard-model
refit, and disclosing a second, pre-existing reproducibility gap
(`rfDodHistogram`) surfaced while doing so.

### Batch detail

Five legs across a two-day window (Aug 20 10:58 → Aug 21 09:19), 121.6 km /
206.48 min combined, 25.1123 kWh gross throughput, GTC 11.9583, FCE 5.9792,
rf_efc 6.4775. **D1** (`105758`, 44.6 km, urban, +26→28°C): SoC 54.5→64.5,
`sign_check ok`, `ens_outlier_v2`-clean, net corr2p −0.39/100km — the
batch's longest leg (68.59 min); clears the 80-120 km/h deficit-validity
gate (`band_80_120_s`=166.2s, `deficit_80_120_pct`=59.9%, valid=True).
**D2** (`201853`, 25.2 km, urban, +28→29°C): SoC 60.0→51.5, `sign_check
ok`, `ens_outlier_v2`-clean, net corr2p +0.36/100km; also clears the gate
(145.5s, 47.4%, valid=True). **D3** (`214927`, 23.1 km, mixed, +29→27°C):
SoC 50.0→64.0, `sign_check ok`, `ens_outlier_v2`-clean, net corr2p
−0.97/100km, the batch's only mixed-classified leg and its warmest
(`T_pack_mean_max` 40.0°C); clears the gate (171.1s, 59.3%, valid=True) —
all three of D1-D3 clear the 120s deficit-validity floor, the batch's
highest 80-120 km/h-band coverage in recent sessions. **D4** (`225027`,
3.6 km, urban, +27→26°C): a brief 8.2-minute late-evening hop, SoC
62.5→59.0, `sign_check ok`, `ens_outlier_v2`-clean, net corr2p
+1.56/100km; no 80-120 km/h band time (`band_80_120_s`=0.0, valid=False);
`n_vsag_load`=11 falls below `VSAG_MIN_LOAD`=15, so `vsag_R_pack_mohm` is
NaN for this leg only (a genuine per-drive coverage gap, not a defect).
**Aug-21 D1** (`081939`, 25.1 km, urban, +24°C constant): SoC 57.0→51.5,
`sign_check ok`, `ens_outlier_v2`-clean, net corr2p +0.61/100km,
`speed_max` 130.0 km/h with `pct_highway` 4.7%; `band_80_120_s`=104.6s
falls just short of the 120s floor (46.2%, valid=False). All five legs
`f_domain`-clean, `ens_outlier_v2`-clean throughout. Pack-mean peak
temperature climbs across Aug-20's first three consecutive legs
(35.0→38.0→40.0°C), then eases to 39.0°C on the cooler late-evening D4
leg. All five files carry the same 79-column schema as the immediately
preceding Aug-19 files (no PID-configuration change); D4 alone drops the
unconsumed rolling fuel-economy display column present on D1-D3 — a
logging-app display toggle, not a channel change. Two-pass
current-sensor offset recalibrates −0.4127 → **−0.4118 A** (n=2
domain-excluded, unchanged set; v5 single-pass −0.4104 A). Dash odometer
42,937 km as of Aug 19 → 43,060 km as of Aug 21 (+123 km) against 121.6 km
of combined OBD trip distance across all five legs — a 1.4 km (1.1%) gap,
within the study's typical dash/OBD reconciliation tolerance.

### M119-v2 made recompute-on-demand (root cause + decision)

Routine ingestion's standard full regen (`build_summary_arrays`, raw +
frame loader) was **reproducibly OOM-killed** in this session's sandbox
(≈3.9 GB RAM, no swap). Isolated across three successive repro runs before
any fix was attempted:

1. Full `build_summary_arrays()` on the 264-row corpus → OOM-killed
   (anon-rss ≈3.94 GB) partway through the array-building sequence.
2. `m119v2_model.build_m119v2()` run **standalone**, with no other array
   computation in the process → also OOM-killed at ≈3.94 GB, isolating the
   fault to M119-v2 specifically.
3. Checkpointed/traced instrumentation (external driver scripts calling
   the unmodified module's own functions — no source file touched during
   diagnosis) showed `_corpus_tables()` (per-drive raw-CSV → 1 Hz grid →
   at-risk-second table) completes cleanly at only ≈455 MB RSS
   (S=256,062 at-risk start-seconds, T=238,666 at-risk stop-seconds — both
   sane). The crash occurs immediately after, inside `run_ladder(S, k=5)`
   — i.e. somewhere in the 20 `fit_glm` calls (4-model ladder × 5
   blocked-chronological folds) that fit the complementary-log-log hazard
   GLMs on the ~230k-row complete-case sample.

**Decision:** M119-v2 (`socHysteresisV2`) refitting is no longer part of
routine ingestion. `build_summary_arrays()` gains two new parameters,
`recompute_m119v2=False` and `prev_arrays=None`. Default behaviour now
**carries the last-computed block forward unchanged** from
`prev_arrays['socHysteresisV2']` (tagged `recomputeMode:'carriedForward'`,
`currentCorpusSize:<n>`) instead of refitting on every session; a fresh
fit only happens when `recompute_m119v2=True` is passed explicitly (tagged
`recomputeMode:'fresh'`, `corpusSizeAtRecompute:<n>`), or when no prior
block exists at all (first run — computed once regardless of the flag, so
the key is never silently absent). The same flag is threaded through
`run_pipeline(recompute_m119v2=...)` and exposed as `--recompute-m119v2`
on the CLI. `xtrail_summary.jsx`'s existing `S.socHysteresisV2` bindings
are untouched — the carried-forward block has the identical shape, plus
the two new disclosure fields, so the dashboard section renders exactly as
before (jsdom-verified below).

This session's shipped `socHysteresisV2` therefore still reflects the
**real M147 fit on the 259-drive corpus** (`nDrivesCovered`=259,
`nStartAtRisk`=247,550, `nStopAtRisk`=234,785) — now explicitly tagged
`currentCorpusSize`=264, a disclosed 5-drive (1.9%) staleness gap versus
the corpus this session actually ships, pending a future session that
recomputes it on demand (ideally in an environment with more than ≈4 GB
available, since the OOM is a resource ceiling, not a bug in the modelling
code — no methodology or fitting logic was changed).

### Second finding: `rfDodHistogram` has no reproducing code (disclosed, not fixed)

While diffing `summary_arrays.json`'s top-level key set against the
pre-session artifact to confirm the M119-v2 fix was complete, `crossVehicle`
was (expectedly) absent pre-`inject()` — but `rfDodHistogram` was also
absent, and grep across every pipeline script (`compute_summary_arrays.py`,
`compute_drive_summary_v6.py`, and all `mXX_arrays.py` auxiliary modules)
found **no code anywhere that sets this key**. This is the same class of
defect previously found and fixed for `seasonalLife` (F-12) and
`sessionLedgerAudit` (P0-14): an out-of-band artifact from the M146
conclusions-tab revalidation that the documented one-command pipeline
cannot itself reproduce. Carried forward unchanged from the pre-session
artifact this session (still the M146-vintage 259-drive/257-file rainflow
DoD histogram: `nCyclesTotal`=7034, `nFilesUsed`=257, `le2PctShare`=52.86%,
`maxDodPct`=40.5%) rather than silently dropped — but **not fixed**; this
is a new open item for a future session (find/restore the M146 computation
and wire it into `build_summary_arrays`, analogous to the F-12/P0-14
fixes).

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute): archive
  16 ML/domain columns → `analyze_bytes` × 5 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 259 pre-existing
  rows → rebuild slim raw cache (264/264, built fresh — no `raw_cache.tar`
  carried into this session) → full `build_summary_arrays` (raw_loader +
  frame_loader, `recompute_m119v2=False`) → `crosscheck_vehicles.inject()`
  → `crosscheck_events.inject()` → `corpus_manifest.py`.
- **Pre-existing per-drive physical invariants: ALL ZERO** — NaN-safe diff
  of all 154 non-ML16, non-corpus-dependent master columns for the 259
  pre-existing rows (0 diffs). **ML16 restore byte-exact** (0 diffs after
  restore, NaN-safe verified; 531 cells differed from archive before
  restore, all discarded in favour of the archived values per standing
  convention). The only pre-existing-row changes are the same 12
  corpus-dependent columns that recalibrate by design with every
  ingestion (offset-applied / offset-removed / corrected-net-draw columns
  and the corpus-regression cell-spread columns).
- Config: `vehicle.odometerKm` 42,937 → 43,060; `ambientByDrive` +5; new
  `sessions`/`sessionGroups` "Aug 20" (4 drives, 96.5 km) and "Aug 21"
  (1 drive, 25.1 km) entries.
- `corpus_manifest.py` rerun this session (against a clean `raw_dir` per
  the standing `_classify()` workaround, this time also including the
  comparison-only and auxiliary e-4ORCE raw files so they classify
  correctly rather than being silently excluded from the manifest scan):
  fresh snapshot `2026-08-21_4636a5696308d2ef`, `parentSnapshot` pinned to
  the M145 snapshot `2026-08-19_87781302195383f1`. `nCanonical`=264
  matches `nMasterRows`=264 exactly, `nComparisonOnly`=2, `nAuxiliary`=9,
  `nOrphan`=0, `nMissing`=0, `oneToOneCanonical`=true, `clean`=true (264 +
  2 + 9 = 275 files on disk).

### Validation

`py_compile` (all 9 pipeline scripts, clean) · isolation diff: **only
`compute_summary_arrays.py` and `compute_drive_summary_v6.py`** changed
from the M147 baseline (the M148 recompute-on-demand gate); all other 10
files (`corpus_manifest.py`, `crosscheck_events.py`,
`crosscheck_vehicles.py`, `drive_raw_cache.py`, `ingest_e4orce.py`,
`degradation_trends.py`, `m119v2_model.py`, `xtrail_summary.jsx`,
`build_html.js`, `validate_jsdom.js`) byte-identical to the pre-session
copies · full regen (160.7s — vs. an OOM kill previously — raw+frame
loader, `recompute_m119v2=False`) → `crosscheck_vehicles.inject()`
(`nPrimary`=264, `nAux`=9, MD5-asserted `drive_master.csv` unchanged) →
`crosscheck_events.inject()` (MD5-asserted unchanged) ·
`summary_arrays.json` top-level key set unchanged at 105/105 (after
restoring `rfDodHistogram` — see above) · `build_html.js`:
`REQUIRED_BLOCKS`/M94 stale-key gates both clean; same pre-existing
hardcoded-literal WARN list as the M147 baseline (10 items — grew from the
historical 9 at M147, which added the "grew to 259 drives" narrative
literal; JSX confirmed byte-unchanged, so this is not new drift); wrote
`xtrail_dashboard.html` (1748 KB) · SSR `renderToStaticMarkup` (built a
from-scratch harness this session mirroring `build_html.js`'s own
inlining convention — no such harness existed on disk; 96,453-char output,
no throw; 264 / 43,060 / 7,100.8 all present) · jsdom 9-tab click-through
(`window.MessageChannel` polyfill): all 9 tabs click cleanly, 32 inner
buttons exercised, 0 console/window errors, M119-v2 dashboard section
still renders (carried-forward block, identical shape) ·
T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden snapshot
unchanged at 213.0 A despite n 219→264, flagged INFO-only "DRIFTED" on n,
not a failure, per the test's own design).

## M147 (2026-08-20) — M119-v2: five-variable, duration-aware engine start/stop hazard model

Upgrades the M119 SoC-hysteresis analysis from a binned empirical surface to
two **separate 1 Hz discrete-time hazard models** — a START model on
engine-off seconds and a STOP model on engine-on seconds — each predicting a
canonical debounced engine transition in the following second from five
strictly-lagged predictors: **SoC, validated speed, pack temperature, recent
demand and elapsed engine-state duration**. New module `m119v2_model.py`;
new production key `summary_arrays.json → socHysteresisV2` (additive — the v1
`socHysteresis` block is untouched and still drives its own chart). The
milestone description, per specification, is: *a five-variable, duration-aware
observational model of engine start/stop probability conditional on SoC, speed,
pack temperature, recent demand and elapsed engine-state duration — not a
reconstruction of Nissan's proprietary ECU algorithm.*

### Canonical debounced detector (shared definition, M116/M118 family)

One transition definition, run-confirmation based: a **start** is the first
second of a sustained running run (RPM > 800 for ≥ 2 s) that follows a
confirmed sustained-off run (RPM ≤ 100 for ≥ 3 s); a **stop** is the first
second of a confirmed off run (≥ 3 s) following a running second. Short
dropouts and missing (NaN) samples form no confirmed run and are never counted.
A first implementation used strict adjacency (`off[t−3:t]` immediately followed
by `on[t:t+2]`) and misfired: the RPM ramp transits the 100–800 mid-band
between the two states, so the adjacency requirement stranded the engine in the
ON state (a single urban drive reported 1 start / engine-on 99 % of the time —
physically wrong). Replaced with maximal-run confirmation, which is the correct
reading of "off ≥ 3 s *followed by* on ≥ 2 s" and tolerates the ramp; the same
drive then resolves to 22 start/stop cycles at a realistic ~27 % urban engine
duty. Disclosed here rather than silently patched, per standing convention.

### Corpus at-risk tables (259/259 drives, gated)

Built directly from raw frames (not the slim cache — the OBD-fallback speed
channel `Швидкість автомобіля` is not in `SLIM_COLS`, and v2 honours the full
VCM→OBD speed-source priority of `compute_drive_summary_v6`; 230 drives VCM,
29 OBD-fallback). 1 Hz grids with the specified carry-forward ages (SoC ≤ 5 s,
speed ≤ 2 s, pack temp ≤ 15 s requiring ≥ 3 of T1–T4), physical range gates
(pack sensors −40..80 °C after a 107 °C glitch was found; SoC 0..100; V
100..500; coolant −40..130), START demand = median discharge kW over
[t−8, t−2], STOP demand = median max(target-torque, 0) × speed **index** (not
kW) over [t−5, t−1], and `log1p` state durations.

- **START**: 247,550 at-risk seconds / **4,278 events (1.728 %)** / 63 days.
- **STOP**: 234,785 at-risk seconds / **4,277 events (1.822 %)** / 62 days.
- Common complete-case (5-var) samples: START 233,501 / 4,134; STOP 226,726 / 4,144.

### Models and chronological validation

Complementary-log-log (discrete-time hazard) GAM: intercept + restricted-cubic-
spline smooths f1..f5 (standardised inputs, train-fold-only knot placement) +
penalised reduced tensor interactions **SoC × demand, T × demand, SoC ×
duration**, fit independently for start and stop. **Random-effects disclosure**:
a full crossed day × drive binomial GAMM is not tractable on the installed
Python stack (no mgcv/lme4); the additive smooths and interactions are fit
exactly, and day/drive dependence is carried by day-clustered robust covariance
(final fit) and by **whole-day blocked chronological cross-validation** (k = 5,
contiguous day blocks, days never split across folds) for every reported
generalization metric — the operative guard against treating seconds as
independent. The four-model ladder improves **monotonically** on Brier, log
loss and PR-AUC for both models:

    START (blocked chrono CV, n=233,501 / 4,134 ev)   Brier   logLoss  PR-AUC  calSlope
      SoC only                                        0.01734 0.08758  2.47%   0.904
      + speed                                         0.01708 0.08104  5.12%   0.969
      four-variable                                   0.01704 0.08029  5.72%   0.966
      five-variable + duration                        0.01698 0.07966  6.25%   0.962
    STOP  (n=226,726 / 4,144 ev)
      SoC only                                        0.01781 0.08673  3.78%   0.902
      + speed                                         0.01774 0.08366  4.94%   0.947
      four-variable                                   0.01723 0.07522  8.50%   0.941
      five-variable + duration                        0.01714 0.07409  9.18%   0.934

Both five-variable models are well calibrated (predicted/observed events
4,121/4,134 START, 4,386/4,144 STOP). **Day-clustered bootstrap 95 % PR-AUC
intervals** (200 resamples, whole days) for the five-variable model do NOT
overlap the SoC-only intervals — START [5.72 %, 6.77 %] vs [2.16 %, 2.88 %];
STOP [8.59 %, 10.25 %] vs [3.53 %, 4.06 %] — so the improvement over SoC-alone
is not a pseudo-replication artefact. The fitted partial-dependence shapes are
mechanistically coherent: P(start) falls with SoC and rises with speed / demand
/ off-duration; P(stop) rises with SoC and falls steeply with the demand index
(the dominant STOP predictor), confirming the v1 "demand dominates SoC" finding
as a fitted regression rather than a two-band contrast.

### Sensitivity screen (tested, not part of the primary five)

Each candidate added to the full five-variable model, retained only if it
improves blocked-CV OOS log loss:

- **START**: SoC-change-since-transition (ΔlogLoss +0.000036), engine coolant
  (+0.000009), time-since-key-on (+0.000034) — **none retained** (all worsen
  OOS). Accumulated-charge is degenerate (all-zero on engine-off seconds) and
  not tested for START.
- **STOP**: SoC-change (+0.000067, not retained); accumulated-charge
  (−0.000079), engine coolant (**−0.000448**), time-since-key-on (−0.000015)
  cross the retention threshold, but only **engine-coolant temperature** is a
  non-negligible improvement (PR-AUC 9.21 → 9.66 %); the other two are within
  bootstrap noise and flagged as such. Engine thermal state gating shutdown is
  the interpretable mechanism.

### Dashboard (M147)

New section under the engine/generator control panel (after the v1
`SocHysteresisChart`): the blocked-CV ladder tables for both models with
bootstrap PR-AUC intervals, five partial-dependence small-multiples
(P(start) solid / P(stop) dashed), and twin **P(start) / P(stop) surfaces** on
SoC (x) × speed (y) with **temperature / demand / current-state-duration
selectors** and an **observed-support mask** (SoC × speed cells with < 20
at-risk seconds are greyed, never extrapolated). Every figure binds to
`S.socHysteresisV2`; nothing hand-typed.

### Wiring, provenance, invariants

- `compute_summary_arrays.build_summary_arrays` now calls
  `m119v2_model.build_m119v2(dm, raw_loader=…, raw_dir=…)` in the raw-pass
  block (guarded import; resilient to `None`), so full regens reproduce the
  block from source. This session's artefact was generated by that function and
  placed with the surgical injector `inject_m119v2.py` (splice-before-brace, no
  re-serialisation of existing content).
- **Isolation diff**: `summary_arrays.json` 104 → **105** top-level keys; the
  only added key is `socHysteresisV2`; all pre-existing keys (incl. the v1
  `socHysteresis`) byte-identical (NaN-aware). `drive_master.csv` and
  `summary_config.json` unchanged.
- **Validation**: `py_compile` (all scripts) · `build_html.js` (REQUIRED_BLOCKS
  + M94 stale-key gates pass; wrote `xtrail_dashboard.html`) · jsdom 9-tab
  click-through (9/9 tabs + 32 inner buttons incl. the new selectors clicked,
  M119-v2 section rendered, **0 console errors**).


## M145 (2026-08-19) — +3 Aug-19 drives; routine ingestion

Routine incremental ingestion of three Aug-19 drives (`20260819_123747.csv`
through `20260819_135903.csv`, 12:38→14:39), lifting the corpus from
256 → **259 drives / 6,979.2 km / 1,074.77 kWh gross throughput / GTC
511.80 / FCE 255.90 / rf_efc 279.69**.

### Batch detail

Three legs across a midday-to-afternoon window (12:38–14:39), 34.1 km /
80.62 min combined, 11.0868 kWh gross throughput. D1 (`123747`, 0.6 km,
`urban`, +22°C constant): a brief 4-minute hop, SoC 53.0→60.0, `sign_check
ok`, `ens_outlier_v2`-clean; net corr2p −19.87/100km is a per-100km
artefact of the very short distance denominator, not a real draw rate —
absolute net draw is only −0.1289 kWh over the whole leg; `n_vsag_load`=8
falls below `VSAG_MIN_LOAD`=15, so `vsag_R_pack_mohm` is NaN for this leg
only (a genuine per-drive coverage gap, not a defect). D2 (`124907`,
18.8 km, `urban`, +22→+23°C): SoC 56.0→59.0, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −0.57/100km, the batch's longest leg
(36.3 min). D3 (`135903`, 14.7 km, `urban`, +23→+24°C): SoC 57.5→60.5,
`sign_check ok`, `ens_outlier_v2`-clean, net corr2p −0.31/100km. All three
legs fully urban composition (`pct_highway` 0.0% throughout, `speed_max`
≤68 km/h), no 80-120 band time on any leg, `f_domain`-clean,
`ens_outlier_v2`-clean throughout — D2 and D3 both sit close to net-neutral
over their full-length legs, another clean illustration of the study's
central buffer-not-reservoir framing.

All three files carry the full BMS/VCM schema including the
fourth-raw-logging-PID-configuration `[BMS] Input/Output possible power
(hp)` channels (M121/M140 headroom-utilization coverage) — no
PID-configuration change vs. the immediately preceding Aug-18 files.

Two-pass current-sensor offset recalibrated −0.4126 → **−0.4127 A** (n=2
domain-excluded, unchanged set; v5 single-pass −0.4112 A). Degradation
trending remains statistically null: adjusted loaded-spread slope
−0.284 mV/month (v2 OLS; CI [−0.848, 0.226], P(slope>0)=0.128,
n_clean=240); power-fade (vreg) slope +0.692 mΩ/month T-controlled (CI
[−1.044, 2.413], P(slope>0)=0.789, n_clean=140) — both CIs straddle zero.

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute): archive
  16 ML/domain columns → `analyze_bytes` × 3 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 256 pre-existing
  rows → rebuild slim raw cache (259/259, built fresh — no `raw_cache.tar`
  carried into this session) → full `build_summary_arrays` (raw_loader +
  frame_loader) → `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`
  (crossVehicle base + M130/M131/M132 sub-blocks, re-derived against the
  259-row primary rail; e-4ORCE side untouched, nAux still 9).
- **Pre-existing per-drive physical invariants: ALL ZERO** — verified by a
  NaN-safe diff of all 154 non-ML16, non-corpus-dependent master columns
  for the 256 pre-existing rows (0 diffs) against the pre-session copy.
  (An initial diff pass using a naive `.astype(str)` NaN comparison
  falsely flagged 12 rows on `sign_check` and 1 on `ev_valid` — traced to
  pandas 3.0's newer string-dtype NaN representation not round-tripping
  through `str()`, not a real difference; re-verified NaN-safe, genuinely
  0 diffs.)
- **ML16 restore byte-exact** (0 diffs after restore, NaN-safe verified).
- The only pre-existing-row changes are the 12 corpus-dependent columns
  that recalibrate by design with every ingestion: `I_offset_A_applied` /
  `I_offset_2p_A_applied` and their derived `offset_kwh_removed` /
  `offset_2p_kwh_removed` / `net_draw_kwh_corr(2p)` /
  `energy_residual_kwh_corr(2p)` / `net_draw_per100km_corr(2p)`, plus the
  corpus-regression `cell_spread_loaded_p95_adj_mv` / `_adj_hub_mv`.
- Config: `vehicle.odometerKm` 42,902 → 42,937 (dash reading, Aug 19,
  +35 km vs. 34.1 km of combined OBD trip distance across the three legs —
  a 0.9 km / 2.6% gap, within the study's typical dash/OBD reconciliation
  tolerance); `ambientByDrive` +3 (D1 [22,22], D2 [22,23], D3 [23,24]);
  new `sessions`/`sessionGroups` "Aug 19" entries (3 drives, 34.1 km, type
  `urban`).
- `crossVehicle` block: re-derived, not carried over unmodified —
  `crosscheck_vehicles.inject()`/`crosscheck_events.inject()` read the
  full, now-259-row primary rail for their median/IQR reference stats, so
  `_meta.nPrimary` moves 256→259 (`nAux` unchanged at 9). Both `inject()`
  calls MD5-asserted `drive_master.csv` unchanged during their own
  execution. `summary_arrays.json` top-level key set unchanged (103/103).
- `corpus_manifest.py` rerun this session: fresh snapshot
  `2026-08-19_87781302195383f1`, `parentSnapshot` pinned to the M136
  snapshot `2026-08-18_e40ab0b243ed148f`. `nCanonical`=259 matches
  `nMasterRows`=259 exactly, `nOrphan`=0, `nMissing`=0,
  `oneToOneCanonical`=true, `clean`=true (259 canonical + 2
  `comparison_only` D/B-mode files + 9 `auxiliary` e-4ORCE files = 270 on
  disk).

### Validation

`py_compile` (all 8 pipeline scripts, clean) · full regen (raw + frame
loader, 259 drives) · `crosscheck_vehicles.inject()` +
`crosscheck_events.inject()` (both MD5-asserted `drive_master.csv`
unchanged) · `build_html.js` (`REQUIRED_BLOCKS` + M94 stale-key gates
pass; same pre-existing 9-item hardcoded-literal WARN list as prior
builds) · wrote `xtrail_dashboard.html` (1488 KB) · SSR
`renderToStaticMarkup` (91,641-char output, no throw; corpus/odometer/km
figures 259 / 42,937 / 6,979.2 all present) · jsdom 9-tab click-through
(`window.MessageChannel` polyfill delivering via `setImmediate`): all 9
tabs click cleanly, 0 console/window errors, thermal tab still carries the
M141/M143 sections, distribution tab still carries the M142 regime-matrix
section · isolation diff: all 9 *other* code/JSX files
(`compute_summary_arrays.py`, `corpus_manifest.py`, `drive_raw_cache.py`,
`degradation_trends.py`, `ingest_e4orce.py`, `crosscheck_vehicles.py`,
`crosscheck_events.py`, `xtrail_summary.jsx`, `build_html.js`)
byte-identical to the pre-session copies — this session's only code
change was M144's reconciliation, below · T-01/T-01b/T-02/T-03/T-04
acceptance tests all PASS (T-01 golden snapshot unchanged at 213.0 A
despite n 219→259 — flagged INFO-only "DRIFTED" on n, not a failure, per
the test's own design).

## M144 (2026-08-19) — reproducibility-hygiene reconciliation: backfill `iv_alignment_gap_s` (M138 lag)

Ground-truthed the corpus before touching anything, per standing
discipline. `CHANGELOG.md` documents `iv_alignment_gap_s` as a completed
182nd master column since M138 (2026-08-18), but the on-disk
`drive_master.csv` snapshot and `compute_drive_summary_v6.py` had both
regressed to their pre-M138 (181-column) state — the exact drift flagged
as a standing risk after M138. Reconciled both before proceeding to the
Aug-19 ingestion (M145, above — done in the same session, listed after
this entry since M145 depends on the reconciled base).

### Change

Re-added the `iv_alignment_gap_s` diagnostic to `_v5_analyze_bytes`
(median I↔V nearest-neighbor timestamp gap, computed unconstrained by
`V_ALIGN_TOL`), verbatim to the M138 specification: inserted immediately
after the `n_I_samples`/`I_sample_period_s` block, reading the
already-extracted `I`/`V` series unmutated. Validated against the M138
ground truth before trusting it corpus-wide: reproduces the documented
values on the three flagged Aug-13 files exactly (`20260813_145651.csv`
1.848s, `20260813_150341.csv` 1.720s, `20260813_144601.csv` 1.263s — all
matching M138's recorded figures to the digit).

Backfilled the column for the 256 pre-existing master rows via a
lightweight standalone extraction (same `_series`/`merge_asof` logic,
without re-running full `analyze_bytes` — avoids any risk of ML-column
jitter on a pass that only needed one new diagnostic value). Corpus-wide
distribution on the 256-row reconciled base reproduces the M138 record
exactly: n=245 non-null (11 BMS-blind drives correctly null), median
0.132s, mean 0.162s, p75 0.169s, max 1.848s. Isolation diff against the
pre-session `drive_master.csv` confirms **zero cell changes on any of the
181 pre-existing columns** — pure column addition, 181→182.

### Validation

Reproduced M138's own three-file ground truth exactly · NaN-safe isolation
diff: 0 diffs across all 181 pre-existing columns on all 256 rows ·
`py_compile` clean · this reconciliation is folded into M145's own
validation chain above (full regen, `build_html.js` gates, jsdom,
T-01–T-04) since both were completed in the same session before any
further work proceeded.


## M143 (2026-08-19) — thermal step response: pack warmup time constant (M139 residual, item 4 of the cleared batch)

Andrii's steer cleared the ordering (heat-soak → regime matrix → thermal step response) and the M142 cell-suppression choice; this is the last of the three. M139 named "thermal impulse response" as distinct from `_thermal_convergence`'s start/peak/end summary, framing it as the thermal analogue of M118's ramp-latency work — a control-systems-style step/impulse-response characterization.

**The event-scale reading does not work — checked empirically before committing to a design.** On the corpus's longest sustained-load leg (`20260619_122407.csv`, 284 km, 249 min highway), correlating a 60 s rolling mean of `|I|` against the pack-mean temperature's minute-by-minute derivative gives **r ≈ 0.06** — essentially zero. The pack thermal mass low-pass-filters transient dissipation far below the ~6.16 s (0.16 Hz) pack-temperature PID cadence established at M123; a per-acceleration or per-event impulse response is below the resolvable floor of this instrumentation, not merely noisy. Reported as a finding (`eventScaleResolvable: False`) rather than forcing a fit that the data cannot support.

**What is resolvable: the bulk first-order warmup.** Every drive's pack-mean trajectory from cold start climbs toward a load-dependent steady state in the classic first-order form T(t) = T_ss − (T_ss − T0)·e^(−t/τ). Fit on the monotone-rising window (key-on to 98% of observed rise), gated for identifiability — the failure mode caught in development: an under-observed 64 min window let T_ss run to its curve_fit bound (80°C) on a drive that never actually plateaued. Four gates, all required: real cold-start transient (rise ≥5°C); plateau **actually reached** in-window (final-15%-of-window slope ≤0.05°C/min, not extrapolated); R²≥0.90; window ≥0.9·τ.

**Corpus result.** Of 91 long-drive candidates (duration ≥1500 s), 9 pass all four gates (38 rejected `no_transient`, 34 `plateau_not_reached`, 6 `poor_fit`). **τ_warmup median 38.7 min** (IQR [28.0, 40.7], range [17.7, 48.3]); T_ss median 41.6°C from a 25.5°C median start (median rise 15.9°C); fit quality R² median 0.950 (min 0.905, n=9). Small-n by construction — most drives are either too short to observe a plateau or start already warm — but every accepted fit is a genuine first-order response, not a forced one.

**Unifying result.** The pack heats under load with τ≈38.7 min but cools when parked with τ≈18.49 h (M141, below) — an asymmetric thermal time constant, cooling ~29× slower than heating. Physically consistent: heating is driven by active internal dissipation (I²R + generator/motor waste heat) against a large thermal mass, while cooling is passive convection to ambient air through the pack enclosure — a much weaker coupling. Ties M141 and M143 into a single physical picture rather than two disconnected time constants.

**Implementation.** `_thermal_step_response(dm, raw_loader, frame_loader=None, ...)`, inserted (with `_full_datetimes`, `_regime_transition`, `_heat_soak_carryover`) between `_headroom_utilization_summary` and `_dissipation_census`; `_dissipation_census` signature re-verified intact post-edit (M116/M118/M140-class guard). Reuses `_battery_temp_traj`'s pack-mean convention (async 4-sensor 1 Hz grid, `ffill(limit=3)`, −40..80°C gate) rather than a new temperature pipeline. Wired as `arrays['thermalStepResponse']` in the raw-dependent block, immediately after `heatSoakCarryover` (both reuse the `_traj` pass already made for `thermalConvergence` — no extra raw read for M141; M143 needs its own pass since it operates on the 1 s continuous series, not the trajectory summary).

**Dashboard.** New `<Section title="Thermal Step Response — Pack Warmup τ (M143 — N identifiable fits)">` on the Thermal tab, directly below the M141 heat-soak section it forms a pair with, guarded by `{S.thermalStepResponse?.available && S.thermalStepResponse.nFits>0 && (...)}`. Per-fit rows, gate-rejection tally, and the explicit event-scale-unresolvable statement are all bound to `S.thermalStepResponse.*`; the closing paragraph computes the heating/cooling τ ratio live from `S.thermalStepResponse` and `S.heatSoakCarryover` rather than hardcoding "~29×".

**Validation.** `py_compile` clean · module functions reproduce the standalone prototype exactly (nFits=9, τ median 38.7 min, gate tallies identical) · `m141_143_arrays.py` surgical injector: 100→103 top-level keys, exactly `{heatSoakCarryover, regimeTransition, thermalStepResponse}` added, all 100 pre-existing keys byte-identical, `drive_master.csv` MD5 unchanged · `build_html.js` (`REQUIRED_BLOCKS`+M94 gates clean) → `xtrail_dashboard.html` 1428 KB · jsdom 9-tab click-through: 0 console errors, all three new sections confirmed present in live-rendered DOM on their correct tabs (one tab-boundary misplacement of the M142 section caught and corrected during this same validation pass — see M142 below) · T-01/T-01b/T-02/T-03/T-04 all PASS.

## M142 (2026-08-19) — drive-type regime transition matrix, cell-suppressed (M139 residual, item 3 of the cleared batch)

Second of the three items in Andrii's cleared order. M139 confirmed no existing code computes drive-type sequence structure — distinct from M118's RPM-plateau transitions (engine load-point, not drive class) and M119's SoC hysteresis state machine (start/stop probability, not a Markov chain over `drive_type`). Andrii's steer specified cell suppression as the reliability guard for small counts.

**Load-bearing bug caught before any corpus number was trusted.** `time_start`/`time_end` are time-of-day only (`"18:57:51.363"`, no date component) — the date lives solely in the separate `date` column. A naive `pd.to_datetime(time_start)` collapses all 256 drives onto one fictitious calendar day, which corrupts both the chronological transition order (drives get sorted by clock time instead of true sequence) and every inter-drive gap computation the same bug would poison for M141. Caught via hand-verification before trusting any output: the naive-parse gap distribution was uniformly negative (median −0.22 h, min −4.13 h) — physically impossible for gaps between two positive-duration drives — which is what surfaced the defect. Fixed with `_full_datetimes(dm)`: anchor `time_start`/`time_end` to `date`, and roll `time_end` to `date+1` when it is numerically less than `time_start` (midnight-spanning drive). Post-fix gaps are physical (median 1.40 h, p75 7.40 h, max 187.54 h ≈ 7.8 days, zero negative/overlapping gaps across 256 drives). The fix materially changed the regime matrix's own headline number: self-transition share moved from a spurious 0.58 (naive ordering) to the correct **0.7131**. `_full_datetimes` is now the shared timestamp helper both M141 and M142 depend on.

**Corpus result.** First-order Markov chain over `CLASS_ORDER` (urban/mixed/mixed_highway/highway), chronological, 3 `unknown`-type drives breaking the chain (neither valid from- nor to-state): **251 transitions**, self-transition share **0.7131** (strongest for urban, 86.2%), 7 of 16 cells suppressed (count <5, per Andrii's steer — still counted in their row's denominator, never dropped; a reliability flag, not a deletion). Clearest off-diagonal structure: highway↔mixed_highway coupling, 7 transitions each direction — fast driving clusters together rather than alternating with urban legs. The Markov **stationary distribution** (urban 75.3% / mixed 6.0% / mixed_highway 11.6% / highway 7.2%) sits almost exactly on the **empirical marginal** (74.6% / 5.9% / 11.3% / 7.0%) — the day-to-day regime sequence is close to memoryless at the whole-corpus scale, with the real persistence structure operating only at short range (within a driving session, not across days). A 12h session-reset variant (54 gap-breaks) gives a consistent picture (self-share 0.7259, same qualitative structure), included for robustness but not treated as the headline.

**Implementation.** `_regime_transition(dm, min_cell=5, max_gap_h=None)`, master-only (no raw pass), same insertion point as M141/M143. Wired unconditionally as `arrays['regimeTransition']`, immediately after `socBandReset` — the master-only Category-A-adjacent section, not the raw-dependent block, since it needs nothing beyond `drive_type`/`date`/`time_start`/`time_end`.

**Dashboard — placement error caught and corrected in this same session.** The regime-matrix `<Section>` was initially inserted at the wrong tab boundary: the anchor used (`</Section>\n</>)}` immediately preceding the `{/* ── THERMAL ── */}` comment) is unique in the file, but the tab it actually closes is **"highway vs city"**, not "distribution" — the two tabs sit adjacent and both close with the identical pattern. The jsdom 9-tab click-through caught this directly: clicking "distribution" rendered `Drive Type Distribution` / `Speed Range` / `Motor Torque` / `Buffer-Saturation Dissipation` / `Mountain-Road Pattern` / `EvTraction` correctly but never the regime matrix, while clicking "thermal" found it absent there too (it does not belong on either tab it was checked against). Traced by mapping every `tab==="..."` boundary in the file directly rather than assuming; the matrix was found sitting at the tail of "highway vs city" instead. Relocated to the true end of the **distribution** tab (immediately after the `EvTraction` Section, before that tab's own close) — the correct home, directly beneath the `Drive Type Distribution` donut charts it shares its taxonomy with. Re-validated after the move: all three new sections now confirmed on their correct tabs.

**Table rendering.** New `<Section title="Drive-Type Regime Transition Matrix (M142 — N transitions)">`, a 4×4 heatmap table (from-row × to-column), each cell showing P(next|current) and raw count, suppressed cells shown as `[count]*` in place of a probability. All figures bound to `S.regimeTransition.*` — no hardcoded transition counts or percentages.

**Validation.** `py_compile` clean · module output reproduces the standalone prototype exactly (nTransitions=251, selfShare=0.7131, 7 suppressed) both before and after the JSX relocation (a JSX move cannot affect Python output; re-checked anyway) · injector, build, and jsdom validation covered jointly with M141/M143 below and in M143's entry above · T-01–T-04 PASS.

## M141 (2026-08-19) — heat-soak carryover: inter-drive pack thermal relaxation (M139 residual, item 2 of the cleared batch; first of the three cleared for build)

First of the three items in Andrii's cleared build order. M139 found no existing code under any related name (soak time, cooldown, inter-drive carryover) — this is new ground, not a reframing of `_thermal_convergence` or `batteryVsAmbient`.

Depends on the same `_full_datetimes` date-anchoring fix documented in M142 (both detectors share the timestamp bug and its fix; discovered while building this item first, then confirmed to also affect M142's chronological ordering).

**Method.** For every consecutive chronological drive pair with pack-temperature data on both ends (reuses `_battery_temp_traj`'s `pm_end`/`pm_start` — no extra raw pass; the same trajectory computation `thermalConvergence` already makes), record the pack-mean temperature shed during the intervening park and, where the *next* drive carries a recorded ambient (`ambientByDrive`, a manual field), the retained above-ambient fraction (residual excess ÷ initial excess). Above-ambient excess is defined relative to the driving-time ambient reading, since the corpus carries no parked-environment sensor.

**Corpus result.** 245 consecutive pairs with pack-temperature on both ends (169 also carry an ambient reference). Retained-fraction by soak-gap bin: **<1h 1.00 (n=81) → 1–3h 0.89 (n=37) → 3–6h 0.70 (n=12) → 6–12h 0.10 (n=4) → 12–24h −0.08 (n=23) → 24h+ −0.14 (n=12)** — heat carryover is near-total under an hour and essentially gone by half a day; most overnight parks fully reset the pack to ambient before the next drive. Fitting a Newtonian-cooling model — regressing ln(residual excess ÷ initial excess) on gap through the origin (decay must pass through ratio=1 at gap=0), on the 119 pairs with a real initial excess (>3°C) and a recorded ambient — gives a **soak time constant τ = 18.49 h** (half-life 12.81 h, bootstrap 95% CI [8.52, 29.34] h, R²=0.47).

**Caveats disclosed in-block, not silently absorbed.** (1) The slightly-negative retained fractions at 12h+ are an expected artefact of the ambient reference, not sub-ambient cooling: the manual ambient field is recorded during driving, not through the (typically cooler, day/night-swinging) parked environment, so a fully-relaxed pack can settle a degree or two below its own next-drive's driving-ambient reading. (2) The moderate R² (0.47) reflects the unobserved parking environment (garage vs. open-air, itself unrecorded) rather than a weak physical model — the Newtonian form fits well conditional on a fixed ambient, but the ambient itself varies by parking location in a way this instrumentation cannot see.

**Implementation.** `_heat_soak_carryover(dm, traj, ambient_by_drive=None, min_excess_c=3.0, gap_bins=...)`, same insertion block as M142/M143. Wired as `arrays['heatSoakCarryover']` in the raw-dependent section, immediately after `headroomUtilization` and reusing the `_traj` computed there for `thermalConvergence`/`batteryVsAmbient`/`batteryTempRanges`.

**Dashboard.** New `<Section title="Heat-Soak Carryover (M141 — N drive pairs)">` on the Thermal tab, directly above the M143 thermal-step-response section (see M143 above for the paired placement and the joint asymmetric-τ narrative). Gap-bin table and τ/half-life/CI/R² all bound to `S.heatSoakCarryover.*`.

**Validation.** Covered jointly with M142/M143 (single injector run, single build, single jsdom pass) — see the Validation paragraph under M143 above for the full chain: `py_compile`, injector isolation diff (100→103 keys, exactly the three additive, master MD5 unchanged), `build_html.js` gates, jsdom 9-tab click-through (0 errors, all three sections confirmed on their correct tabs after the M142 relocation fix), T-01–T-04 PASS. Module output reproduces the standalone prototype exactly (nPairs=245, nPairsAmbient=169, τ=18.49h, CI=[8.52,29.34], R²=0.47).

## M140 (2026-08-18) — BMS-declared possible-power headroom utilization (M121 candidate, validated and closed)

Andrii chose to move to item 1 of the pending-work sequence: the `[BMS] Input/Output possible power (hp)` headroom-utilization idea flagged "candidate M12x, not scheduled" at M121 (2026-08-14). M121's own note specified the validation pass needed before this could enter the pipeline: "units check hp->kW, alignment tolerance choice, and confirmation the channel is populated broadly enough across the corpus to be useful." Ran that validation pass first, before writing any aggregation code — same discipline as M108(completion)'s ground-truthing and M139's audit reconciliation.

**Validation findings, in order:**

1. **Coverage.** The channel exists only from the third raw-logging PID configuration onward (2026-08-13+, per M121's own dating). Scanned all 256 raw files directly (the channel is not in `COL_MAP`, so not in the frame_loader slim cache — every check needs a real raw-bytes read): 23/256 files carry either sub-channel; of those, 20 have both the channel *and* a usable I×V power alignment (the two M120-flagged zero-throughput files, `20260813_145651.csv`/`20260813_150341.csv`, correctly contribute zero events here too, for the same underlying reason). **7.8% corpus coverage** — sparse, but usable, and honestly reported as such rather than silently extrapolated.

2. **Units.** hp→kW via the standard mechanical-horsepower constant, 0.745699872.

3. **Alignment tolerance.** The channel itself is polled at roughly 1–2% the density of ordinary BMS current/voltage within covered files (e.g. 555 non-null out of 42,666 total rows on one well-populated file) — far sparser than the pipeline's usual `V_ALIGN_TOL=1500ms` was designed for. Used a wide 2s `merge_asof(direction='nearest')` tolerance instead, explicitly disclosed as a departure from the standard tolerance rather than silently reusing it and getting mostly empty alignments.

4. **The finding that reshaped the whole approach — Output and Input are not symmetric.** `[BMS] Output possible power (hp)` (max discharge capability) is a **hard constant, 86.6758781031239 hp = 64.634 kW, on every one of the 23 covered files with zero exceptions.** This corpus's driving never moved it — maximum observed discharge utilization against that fixed ceiling across all covered files: 88.5%, never crossing it. Comparing measured discharge power against a value that never varies would only be a linearly-rescaled restatement of the discharge-power distribution already reported elsewhere in this dashboard (peak discharge kW, C-rate distributions, etc.) — so **no discharge-side "genuine headroom-utilization ratio" is promoted as a headline figure**, only descriptive stats against the fixed ceiling. `[BMS] Input possible power (hp)` (max charge-acceptance capability), by contrast, **does vary** — roughly 55 hp up to the same 86.68 hp ceiling, evidently state-dependent (SoC and/or pack temperature are the obvious candidates; not modeled this pass). This is the genuinely informative direction, and the one actually built out as a ratio.

**Corpus result** (`_headroom_utilization_summary`, raw_loader-only, date-prefiltered to 2026-08-13+ to avoid paying the raw-read cost on the ~90% of the corpus already known not to carry the channel): 1,131 aligned charging samples, 1,738 aligned discharging samples, across 20 covered files. Charge-acceptance utilization: median 14.3% of the declared ceiling, p95 48.9%, max 115.5% (peak measured 74.66 kW against a 64.63 kW ceiling on `20260814_182203.csv`). 2 of 1,131 aligned pairs exceed 100% utilization — disclosed explicitly as most plausibly a stale-match artefact of the wide 2s tolerance during a fast current transient the sparse channel had not yet caught up with, rather than a genuine BMS-limit excursion; **not clipped, reported as-is** with that caveat attached in the block's own methodology string, matching the study's standing "disclose anomalies rather than silently patch them" principle.

**Implementation.** New `_headroom_utilization_events` (per-file, raw-bytes-based, reuses `compute_drive_summary_v6`'s own `COL_MAP`/`_series`/`_asof` via a local import — same cross-module pattern already established at the `_powerfade_trend` call site — rather than reimplementing I×V alignment) and `_headroom_utilization_summary` (corpus aggregator), inserted between `_soc_hysteresis_summary` and `_dissipation_census` in `compute_summary_arrays.py`; signature-line integrity of the neighboring function explicitly re-verified immediately after the edit (`_dissipation_census(dm, raw_loader, frame_loader=None)` intact), guarding against the exact class of accidental-signature-deletion bug that bit both M116 and M118 at this same kind of insertion. Wired as `arrays['headroomUtilization']` in the raw-dependent block, alongside `bufferImpulse`/`rampLatency`/`socHysteresis`.

**Dashboard.** New standalone `<Section title="BMS Headroom Utilization (M140)">` on the Highway vs city tab, placed as a sibling immediately after the M41/M42 generator-saturation and near-limiter sections it is conceptually paired with (M121's own framing: "more authoritative than the M14 `deficit_80_120_pct` generator-saturation proxy... if it validated" — it only partly did, and the dashboard prose says so plainly rather than overselling the result). Guarded by `{S.headroomUtilization && S.headroomUtilization.nFilesCovered > 0 && (...)}`. Rendered-DOM check (not just babel/jsdom-clean, but the actual computed text) confirms the section appears on the correct tab with the live-computed ceiling value (64.634 kW) and both subsection headers present verbatim.

**Validation.** `py_compile` (all 8 pipeline scripts, clean) · isolation diff: exactly `compute_summary_arrays.py` and `xtrail_summary.jsx` changed from the M139 baseline, all other 8 scripts byte-identical · full regen (200s, raw+frame loader) → `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`; `summary_arrays.json` isolation diff vs. M139: 99→100 top-level keys, exactly one addition (`headroomUtilization`) and one change (`crossVehicle`, its four `_meta.generated` timestamps only — zero numerical content changed) · `build_html.js`: `REQUIRED_BLOCKS`/M94 gates clean, same pre-existing 9-item hardcoded-literal WARN list; wrote `xtrail_dashboard.html` (1464 KB) · jsdom 9-tab click-through: 0 errors; targeted rendered-DOM check on the highway-vs-city tab confirms all four expected strings ("BMS Headroom Utilization", "64.634 kW", "Output (discharge) ceiling", "Input (charge-acceptance) headroom") present in the live-rendered output · T-01/T-01b/T-02/T-03/T-04 all PASS · `drive_master.csv` unchanged (this milestone touches only arrays-side code and the dashboard; no master-file columns added or altered).

## M139 (2026-08-18) — §10 audit reconciliation: 2 of the 6 remaining items already have existing coverage; no code changed

Andrii asked to continue down the §10 residual list (regen opportunity-to-capture ratio, thermal impulse response, heat-soak carryover, regime transition matrix, energy-path closure residual, functional headroom index). Before writing any new detector, per the study's own "empirical verification before pipeline changes" discipline, checked each of the six names against the existing codebase — the same discipline M119 already applied once, correctly, to avoid confusing the existing "SoC hysteresis loop" chart with the new state-machine work it was building. That check found **two of the six already have real, dashboard-rendered coverage under different names**, predating the audit itself. Documenting this here rather than building duplicate detectors blind.

**Item 1: "regen opportunity-to-capture ratio" — already satisfied, closing without new code.**

`regenByZone` / `regenCaptureMeasured` / `regenByTempMeasured` (M20, 2026-07-07 basis; M22 adds the temperature stratification) already compute exactly this: for every qualifying 1 Hz engine-off deceleration sample, `ke_loss` (the theoretically recoverable kinetic energy, via M124's class-conditional mass, not the flat legacy constant) against `cap_kwh` (the electrical energy actually captured, from sign-flipped BMS current × voltage), and report `eff = cap/ke × 100` — pooled by speed zone, by 10 km/h fine bins, and by pack temperature. All three are already rendered on the dashboard (Highway vs city tab, `ZoneChart` and two companion prose blocks). **Current corpus figures**: capture efficiency rises from 45.3% in the 0–30 km/h zone (n=26,737) to 63–68% across 30–120 km/h, falling slightly to 54.7% above 120 km/h (n=86, thin); by pack temperature, 56.5% at ~20°C rising to 62.6% at ~40°C (the 10°C and 49°C bins are flagged `valid:false`, n<200, correctly withheld rather than reported unstably). This is precisely a stratified opportunity-to-capture ratio — the audit item's ask is met, just under pipeline-internal naming that predates the audit and was never cross-referenced against it.

**Item 2: "energy-path closure residual" — substantially satisfied; the deeper cross-domain closure is honestly disclosed as unmeasurable, not silently skipped.**

`energyPath` (M63, 2026-07-29) reports `partitionResidualKwh` — the charge-source four-way partition (generator-only / generator+regen / pure-regen / engine-off coast) closes against total gross charge to **0.005 kWh against 547.65 kWh** (≈1e-5 relative, as the function's own docstring states "by construction"). That is a genuine, already-computed, already-reported closure residual — just of an exhaustive accounting partition, not a full physical energy-conservation check across the fuel→wheel→battery path. The wider check (does fuel energy in equal kinetic + battery + thermal + loss out) is explicitly and individually disclosed as **structurally unmeasurable with this instrumentation** in `energyPath.unobservable`: no fuel-rate PID on the great majority of drives (MAF only on a handful of early logs, and MAF is an air-side estimate, not a fuel-energy measurement); the generator→inverter direct bus path never crosses the BMS shunt at any sample rate; and generator/inverter/motor component efficiencies each need simultaneous input+output power at nodes where only one side is instrumented. Treating "we checked, and here is precisely why it cannot close from this telemetry" as the correct closure statement for a study that never installed a second current sensor or a fuel-rate PID — matching this project's standing principle that disclosed unmeasurability is not a gap to silently patch over.

**Remaining four items — genuinely open, not attempted this session:**
- **Thermal impulse response** — `_thermal_convergence` (start→peak→end pack-temperature summary for drives >60 min) is adjacent groundwork but is a per-drive endpoint summary, not a step/impulse-response characterization (a control-systems-style rise/decay time-constant estimate, the thermal analogue of M118's ramp-latency work). Would need its own event detector (temperature response to a load step) built with the same prototype→hand-verify→sample→corpus discipline as M116/M118 — a full milestone-sized undertaking, not a quick add.
- **Heat-soak carryover** — no existing code found under any related name (soak time, cooldown, inter-drive carryover). Would need drive-to-drive gap-time joined against pack-temperature-at-start, which the corpus's timestamp data supports, but is unbuilt.
- **Regime transition matrix** — no existing code found; distinct from both M118's plateau-to-plateau transitions (RPM/load-point, not drive-type regime) and M119's SoC hysteresis state machine (SoC-band engine-start probability, not a drive-type Markov structure). Unbuilt.
- **Functional headroom index** — remains blocked on OEM evidence this study doesn't have, per the audit's own "partly feasible" marking; unchanged.

None of these three unbuilt items has a recorded "Ask:" text in this changelog the way M115/M116/M118/M119 do (only the six-word names survive from whatever the original audit table said) — building any of them from the name alone risks guessing wrong about exact scope, unlike M116–M119 which each had an explicit quoted ask to build against. Flagging for Andrii's steer before committing implementation time to any of the three, rather than guessing.

**No files changed this entry** — pure audit-reconciliation and documentation; `drive_master.csv`, `summary_config.json`, `summary_arrays.json`, `xtrail_dashboard.html`, and every pipeline script are untouched from the M138 state (MD5s identical, not re-verified here since nothing was edited).

## M138 (2026-08-18) — I×V alignment-gap diagnostic (M120 residual, item 2 of the pending-work sequence)

Closes the second item from the pending-work review: M120 (2026-08-13) documented a failure mode where I and V PIDs poll on offset schedules with a gap larger than `V_ALIGN_TOL` (1500ms), so every candidate I×V pair sits just outside tolerance, `_asof(...).dropna()` returns a zero-row frame, and the trapezoidal energy integral correctly (not a bug) sums to 0.0 — indistinguishable, without re-deriving the gap by hand, from ordinary current-PID starvation (M18: too few I samples full stop). Two candidate fixes were on record: widen `V_ALIGN_TOL` (needs a full byte-exact regression across every historical drive's I×V-aligned columns), or add a diagnostic column. Took the lower-risk path — the diagnostic does not touch any existing physics computation, so it carries no regression risk to the corpus's existing energy/throughput figures; widening the tolerance remains open for a dedicated pass if Andrii wants it.

### Change

`compute_drive_summary_v6.py`: new `iv_alignment_gap_s` column — median I↔V nearest-neighbor timestamp gap, computed **unconstrained by `V_ALIGN_TOL`**, so files with a genuine co-timing gap are distinguishable from genuinely current-starved ones. Inserted immediately after the existing `n_I_samples`/`I_sample_period_s` block in `_v5_analyze_bytes`, reading the already-extracted `I`/`V` series (both reused unmutated elsewhere in the function — `I.copy()`/`pd.merge_asof` at every other call site, so this diagnostic cannot perturb any downstream value). Purely additive: feeds no energy/throughput/domain-gating computation, not referenced anywhere in `compute_summary_arrays.py` or the JSX this session.

**Validated against the already-documented ground truth before running corpus-wide**: on the two M120-flagged files, the diagnostic reproduces the hand-derived gaps from the original finding almost exactly — `20260813_145651.csv` 1.848s (documented median 1.85s), `20260813_150341.csv` 1.720s (documented median 1.72s). Also surfaces a third file from the same batch, `20260813_144601.csv`, at 1.263s — elevated but under the 1500ms tolerance, so it was never flagged as zero-throughput, but the value confirms the whole Aug-13 session had systematically looser I×V co-timing, not just the two zero-GTC drives.

### Corpus-wide regression (full re-extraction, not incremental ingestion)

Re-ran `analyze_bytes` on all 256 primary files (chunked into six ~100s batches to fit the tool's execution window; a resumable checkpoint script tracked progress). **0 errors, 0 unexpected diffs on any pre-existing column across the full corpus** (NaN-safe comparison against the pre-session `drive_master.csv`, every column except the new one). Merged the new column into `drive_master.csv` (appended at the end, 181→182 columns): isolation diff confirms **zero cell changes on any pre-existing column or row**, row order preserved, only the new column added.

**Corpus-wide `iv_alignment_gap_s` distribution** (n=245 non-null; 11 drives have no I or V samples at all — the BMS-blind Aug-16 six-column-schema drives and similar — correctly `null`, not zero): median 0.132s, mean 0.162s, p75 0.169s, max 1.848s. The two/three Aug-13 files are unambiguous outliers against a corpus that otherwise sits an order of magnitude below tolerance.

### Bug caught while regenerating (directory hygiene, not this milestone's code)

Reused the clean `raw_only/` directory built at M137 for the `raw_dir` argument throughout (256 canonical + 2 comparison-only + 9 genuine `e4ORCE_*` captures, `e4orce_master.csv`/`e4orce_ambient.csv` excluded) — confirmed `rawManifest.typedExclusions` came back at 11 (not 13), avoiding the M137-flagged `corpus_manifest.py` `_classify()` directory-contamination defect from reappearing. That defect remains unfixed in `corpus_manifest.py` itself (still out of scope; needs its own regression pass).

### Ingestion mechanics (arrays-only regen; raw slim-frame cache reused unmodified, since raw source bytes did not change)

`build_summary_arrays()` (raw_dir=`raw_only/`, full `summary_config.json` as `session_cfg`) → `_pidCovFiles` popped before shipping `rawManifest` → `crosscheck_vehicles.inject()` → `crosscheck_events.inject()` (both re-derived against the new, larger `drive_master.csv`; MD5 self-consistency checks inside each `inject()` call passed — `904c9026587e0ae1ffee21373ed2dad9` before and after, confirming neither `inject()` call itself touched the master file even though the master's content legitimately changed from the M137 baseline via this milestone's own column addition).

### Validation

`py_compile` (all 8 pipeline scripts, clean) · isolation diff of all 9 *other* code/JSX files (`compute_summary_arrays.py`, `corpus_manifest.py`, `drive_raw_cache.py`, `degradation_trends.py`, `ingest_e4orce.py`, `crosscheck_vehicles.py`, `crosscheck_events.py`, `xtrail_summary.jsx`, `build_html.js`) byte-identical to the M137 copies — only `compute_drive_summary_v6.py` changed, as intended · `summary_arrays.json` top-level key set unchanged (99/99); deep isolation diff against the M137 baseline shows **only `crossVehicle`'s four `_meta.generated` timestamps changed — zero numerical content changed anywhere**, confirming the new column has no downstream effect on any existing metric (expected: nothing consumes it yet) · `build_html.js`: `REQUIRED_BLOCKS` gate and M94 stale-key gate both clean; same pre-existing hardcoded-literal WARN list (9 items, nothing new); wrote `xtrail_dashboard.html` (1458 KB) · jsdom 9-tab click-through: all 9 tabs click cleanly, 0 console/window errors, cross-vehicle tab retains its M133/M135 markers · T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden snapshot unchanged at 213.0 A, informational-only n drift, unaffected by this milestone).

## M137 (2026-08-18) — backfill the Aug-6 session-ledger gap (M120/M121/M123 residual); `corpus_manifest.py` directory-hygiene defect caught and worked around

Closes the smallest of the outstanding open items from the pending-work review: `sessionLedgerAudit` had carried `driveShortfall=1` / `datesUncovered=['2026-08-06']` on both the `sessions` and `sessionGroups` ledgers since M120 (2026-08-13), flagged again unchanged at M121 and M123, never picked up. Verified against `drive_master.csv` before touching anything: `20260806_155444.csv` (33.4km, mixed_highway, sign_check ok, f_domain-clean, ens_outlier_v2-clean) has been in the master since the M117 batch — only its ledger row was missing, not the drive itself.

### Change

`summary_config.json`: inserted one `sessions` row and one `sessionGroups` row named "Aug 6", positioned chronologically between the existing "Aug 4" and "Aug 8" entries, matching each list's established schema exactly (`sessionGroups` carries the extra `phase` field, `sessions` does not). Both notes are numerically checked against `drive_master.csv` before insertion per the study's session-narrative discipline: 33.4km / 0.55h, 6.0599 kWh gross throughput, GTC 2.8857, FCE 1.4428, rf_efc 1.515, SoC 54.0→64.0, +38→+36°C. Worth flagging as genuinely interesting rather than just a ledger fix: SoC rises 10 points over the leg while `net_draw_per100km_corr2p` sits near-neutral at −0.88 — a clean single-drive illustration of the study's central buffer-not-reservoir framing (large state-of-charge excursion, near-zero net energy accumulation). No other `summary_config.json` content touched — isolation diff confirms every pre-existing `sessions`/`sessionGroups` row byte-identical, pure insertion (53→54 / 36→37 rows).

### Bug caught while regenerating: `corpus_manifest.py` directory-hygiene defect

Arrays-only regen requires supplying `raw_dir` to `_audit_raw_manifest` (for the `rawManifest`/`typedExclusions` enumeration). Using the flat project directory as `raw_dir` (it holds `e4orce_master.csv` / `e4orce_ambient.csv` alongside the raw drive captures) inflated `rawManifest.typedExclusions` from 11 to 13: `corpus_manifest.py`'s `_classify()` matches any `e4orce`-prefixed basename as an auxiliary raw drive (`low.startswith('e4orce')`), so the two non-raw master/config files were misclassified as auxiliary captures. This is a **real latent defect in `_classify()`**, not an artefact of this session's data — any `raw_dir` that co-locates the e-4ORCE master/ambient CSVs with the raw captures will reproduce it. Worked around this session by building a clean 267-file `raw_only/` directory (256 canonical + 2 comparison-only + 9 genuine `e4ORCE_YYYYMMDD_HHMMSS.csv` captures, `e4orce_master.csv`/`e4orce_ambient.csv` excluded) and recomputing only the affected `rawManifest` sub-block against it — confirmed `gpsAltitudeCoverage` and `coverageMap` (both keyed off `dm['file']`/`_pidCovFiles`, not the directory listing) were unaffected throughout and came back byte-identical to the pre-session payload. `corpus_manifest.py` itself was **not modified** this session (out of scope for a one-line ledger backfill; a `_classify()` fix needs its own byte-exact regression pass against the full raw-directory enumeration, same discipline as any other core-logic change). Flagged as a standing defect for a dedicated pass: candidate fix is requiring `_DATE_DIGITS_RE` to match on the `e4orce`-prefixed branch too (i.e. `e4ORCE_YYYYMMDD_HHMMSS.csv` only), not a bare prefix test.

Also confirmed non-reproducing, no code change: the `raw_manifest.json` `integrity.nFilesOnDisk` off-by-one quirk flagged at M121 (243 vs 239+2+1=242) does not appear in the current corpus state — `nFilesOnDisk`=267 equals `sum(roles)`=267 (256+2+9) exactly once the directory-hygiene issue above is worked around. Most likely a stray file transiently present in that session's raw-directory listing, not a persistent `corpus_manifest.py` defect; not investigated further since it does not reproduce.

### Ingestion mechanics (arrays-only regen, no ingestion — `drive_master.csv` untouched)

Raw slim-frame cache rebuilt from scratch (256/256, no `raw_cache.tar` carried into this session) → `build_summary_arrays()` called with the FULL `summary_config.json` as `session_cfg` (not a stripped `{sessions, sessionGroups}` dict — `_audit_metadata_from_cfg` also reads `session_cfg['auditMetadata']` for `constantProvenance`/`determinism`; an initial pass that stripped the dict silently dropped both keys from the output, caught by the top-level key-count check before proceeding) → `crosscheck_vehicles.inject()` → `crosscheck_events.inject()` (crossVehicle base + M130/M131/M132 sub-blocks re-derived against the unchanged 256-row primary rail; e-4ORCE side untouched, nAux still 9) → `rawManifest` patched against the clean `raw_only/` directory as described above, with its internal `_pidCovFiles` key popped before shipping (per the established internal-key contract — an initial patch that skipped the pop was caught by the isolation diff below and corrected).

**`sessionLedgerAudit`, before → after:** `sessions.driveShortfall` 1→**0** (`cfgDrives` 255→256, `cfgKm` 6911.7→6945.1, `nRows` 53→54, `datesUncovered` drops `2026-08-06`); `sessionGroups.driveShortfall` 1→**0** (`cfgDrives` 255→256, `cfgKm` 6911.8→6945.2, `nRows` 36→37, `datesUncovered` now empty). `sessions.datesUncovered` retains `['2026-05-23','2026-05-31','2026-06-20']` — these are the pre-existing, already-disclosed non-date-resolvable groupings ("May 23+31", "Jun 20 AM", "Jun 20 PM"), not gaps; per the audit's own note, unresolved names are legitimate groupings, not errors, and were correctly left untouched.

### Validation

`py_compile` (all 8 pipeline scripts, clean) · full isolation diff of all 10 code/JSX files (`compute_drive_summary_v6.py`, `compute_summary_arrays.py`, `corpus_manifest.py`, `drive_raw_cache.py`, `degradation_trends.py`, `ingest_e4orce.py`, `crosscheck_vehicles.py`, `crosscheck_events.py`, `xtrail_summary.jsx`, `build_html.js`) byte-identical to their pre-session copies — this milestone touched only data artefacts (`summary_config.json`, `summary_arrays.json`, `xtrail_dashboard.html`) · `drive_master.csv` MD5 unchanged throughout (`e657b5b0c830f0c7e865d855928bed55`) · `summary_arrays.json` top-level key set unchanged (99/99); deep isolation diff confirms exactly two top-level keys changed — `sessionLedgerAudit` (10 leaf diffs, all the intended shortfall/count fields above) and `crossVehicle` (4 leaf diffs, all `_meta.generated` timestamps from the two `inject()` re-runs) — every other key byte-identical · `build_html.js`: `REQUIRED_BLOCKS` gate and M94 stale-key gate both clean; same pre-existing hardcoded-literal WARN list as prior builds (9 items — "93 drives" etc., nothing new, confirming `xtrail_summary.jsx` truly untouched); wrote `xtrail_dashboard.html` (1405 KB) · jsdom 9-tab click-through (`window.MessageChannel` polyfill, `textContent`-matched buttons, 320ms inter-click / 800ms initial settle): all 9 tabs click cleanly, 0 console/window errors, cross-vehicle tab retains its M133/M135 section markers · T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden snapshot unchanged at 213.0 A despite n 219→256, flagged INFO-only "DRIFTED" on n, not a failure, per the test's own design, unaffected by this milestone regardless since no ingestion occurred).

## M136 (2026-08-18) — +5 Aug-18 drives; corpus_manifest.py rerun

Routine incremental ingestion of five Aug-18 drives (`20260818_092516.csv`
through `20260818_150110.csv`, 09:25→15:09), lifting the corpus from
251 → **256 drives / 6,945.1 km / 1,063.68 kWh gross throughput / GTC
506.52 / FCE 253.26 / rf_efc 276.83**.

### Batch detail

Five legs across a single-day window (09:25–15:09), 44.5 km / 96.70 min
combined, 12.0732 kWh gross throughput. D1 (`092516`, 9.1 km,
`mixed_like`, +24→+25°C): SoC 46.5→61.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −2.47/100km. D2 (`111200`, 20.8 km,
`mixed_like`, +29°C): SoC 56.0→66.5, `sign_check ok`, `ens_outlier_v2`-
clean, net corr2p −0.85/100km — the batch's longest leg (39.9 min). D3
(`124141`, 2.1 km, `urban_like`, +29°C): SoC 64.0→63.0 (near-flat),
`sign_check ok`, `ens_outlier_v2`-clean, net corr2p +1.01/100km;
`n_vsag_load`=11 falls below `VSAG_MIN_LOAD`=15, so `vsag_R_pack_mohm`
is NaN for this leg only (a genuine per-drive coverage gap, not a
defect — the leg is too short/light-load for a resistance-proxy
estimate). D4 (`140544`, 9.5 km, `urban_like`, +30°C): SoC 60.5→52.5,
`sign_check ok`, `ens_outlier_v2`-clean, net corr2p +1.41/100km; the
batch's only leg with any 80-120 band time (4.7 s,
`deficit_80_120_valid`=False, below the 120 s gate). D5 (`150110`,
3.0 km, `urban_like`, +30°C): SoC 51.5→55.5, `sign_check ok`,
`ens_outlier_v2`-clean, net corr2p −1.77/100km. All five legs
predominantly-to-fully urban composition (`pct_urban` 75.0–100.0%,
`pct_highway` ≤0.1% throughout), `f_domain`-clean, `ens_outlier_v2`-
clean throughout. Pack-mean peak temperature climbs steadily across the
day's five consecutive legs (31.0→36.0→37.0→40.0→41.0°C), tracking the
ambient rise (+24/25 → +29 → +29 → +30 → +30°C) plus intra-day thermal
accumulation from back-to-back short trips.

All five files carry the full BMS/VCM schema (no PID-configuration
change vs. the immediately preceding Aug-17 files). Two of the five
(`092516`, `111200`) add the same unconsumed `Середня витрата палива
(л/100 км) 10 sec (L/100km)` rolling fuel-economy display column noted
at M134; the other three (`124141`, `140544`, `150110`) do not — a
logging-app display toggle, not a channel change, irrelevant to every
pipeline metric.

Two-pass current-sensor offset recalibrated −0.4156 → **−0.4126 A**
(n=2 domain-excluded, unchanged set; v5 single-pass −0.4111 A).
Degradation trending remains statistically null: adjusted loaded-spread
slope −0.254 mV/month (v2 OLS; CI [−0.831, 0.272], P(slope>0)=0.17,
n_clean=237); power-fade (vreg) slope +0.605 mΩ/month T-controlled (CI
[−1.261, 2.425], P(slope>0)=0.746, n_clean=138) — both CIs straddle
zero, M108 TOST pre-registration still pending Andrii's bounds.

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute):
  archive 16 ML/domain columns → `analyze_bytes` × 5 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 251
  pre-existing rows → rebuild slim raw cache (256/256, 0 misses — no
  `raw_cache.tar` was carried into this session, so the cache was built
  fresh from the full raw corpus; only the 5 new files actually
  required a CSV parse, the other 251 cache entries round-tripped
  through the existing manifest logic in ~0s each) → arrays-only
  `build_summary_arrays` (frame_loader + raw_loader) →
  `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`
  (crossVehicle base + M130/M131/M132 sub-blocks, re-derived against
  the 256-row primary rail; e-4ORCE side untouched, nAux still 9).
- **Pre-existing per-drive physical invariants: ALL ZERO** — verified
  by diffing all 152 non-ML16, non-corpus-dependent master columns for
  the 251 pre-existing rows (0 diffs) against the pre-session copy.
- **ML16 restore byte-exact** (0 diffs after restore; frozen-block MD5
  `54772779792e47d5e95e63dfc2b2d9ca`). Fresh-vs-archived diff before
  restore showed the usual sklearn-refit movement on the continuous
  scores (`iso_score` 237/251, `lof_score` 239/251 — expected, refit on
  n=256 vs n=251) plus small boundary jitter on several boolean flags
  (`drive_cluster_k3` 14, `f_mad` 12, `iso_outlier` 7, `f_iso`/`f_mad_i`
  2–3, `f_lof`/`ens_outlier`/`f_iso_i`/`f_lof_i`/`ens_extreme` 1–2);
  `f_domain`, `f_domain_2p`, `ens_invalid`, `ens_outlier_v2` all 0-diff
  before restore even — none of the five new drives destabilized a
  hard-rule pre-existing classification. Archived values retained
  throughout, per M47.
- The only pre-existing-row changes are the 12 corpus-dependent columns
  that recalibrate by design with every ingestion:
  `I_offset_A_applied` / `I_offset_2p_A_applied` and their derived
  `offset_kwh_removed` / `offset_2p_kwh_removed` /
  `net_draw_kwh_corr(2p)` / `energy_residual_kwh_corr(2p)` /
  `net_draw_per100km_corr(2p)`, plus the corpus-regression
  `cell_spread_loaded_p95_adj_mv` / `_adj_hub_mv`.
- Config: `vehicle.odometerKm` 42,856 → 42,902 (dash reading, Aug 18,
  +46 km vs. 44.5 km of combined OBD trip distance across the five legs
  — a 1.5 km / 3.3% gap, within the study's typical dash/OBD
  reconciliation tolerance); `ambientByDrive` +5 (D1 [24,25], D2 [29,29],
  D3 [29,29], D4 [30,30], D5 [30,30]); new `sessions`/`sessionGroups`
  "Aug 18" entries (5 drives, 44.5 km, type `urban`).
- `crossVehicle` block: re-derived, not carried over unmodified —
  `crosscheck_vehicles.inject()`/`crosscheck_events.inject()` read the
  full, now-256-row primary rail for their median/IQR reference stats,
  so `_meta.nPrimary` moves 251→256 (`nAux` unchanged at 9). Both
  `inject()` calls MD5-asserted `drive_master.csv` unchanged during
  their own execution (`e657b5b0c830f0c7e865d855928bed55`).
  `summary_arrays.json` top-level key set unchanged (99/99); `crossVehicle`
  sub-key set unchanged (`_meta`/`byStratum`/`cRate`/`cellSpread`/
  `eventDetectors`/`pureElectric`/`resistance`/`socWindow`/
  `turboPattern`).
- `corpus_manifest.py` rerun this session (not skipped, per the M97
  "final step" recommendation and to avoid re-accumulating the drift
  M134 last caught up): fresh snapshot `2026-08-18_e40ab0b243ed148f`,
  `parentSnapshot` pinned to the M134 snapshot
  `2026-08-18_7612d5ce081885c8`. `nCanonical`=256 matches
  `nMasterRows`=256 exactly, `nOrphan`=0, `nMissing`=0,
  `oneToOneCanonical`=true, `clean`=true (256 canonical + 2
  `comparison_only` D/B-mode files + 9 `auxiliary` e-4ORCE files = 267
  on disk). `build_summary_arrays`'s own in-memory `corpus_manifest.build()`
  call (inside `_audit_raw_manifest`, invoked with `raw_dir` supplied)
  had already independently confirmed the same 256/256 one-to-one result
  during array regeneration, before the standalone `raw_manifest.json`
  file was refreshed — the two are consistent.

### Validation

`py_compile` (all 9 pipeline scripts, clean) · arrays-only regen
(148s, 256 drives × 5 raw passes) · `crosscheck_vehicles.inject()` +
`crosscheck_events.inject()` (both MD5-asserted `drive_master.csv`
unchanged) · `build_html.js` (REQUIRED_BLOCKS + M94 stale-key gates
pass; same pre-existing hardcoded-literal WARN list as prior builds —
9 items, nothing new since `xtrail_summary.jsx` is byte-identical to
the pre-session copy) · wrote `xtrail_dashboard.html` (1457 KB) · SSR
`renderToStaticMarkup` (89,070-char output, no throw; corpus/odometer
figures 256 / 42,902 both present) · jsdom 9-tab click-through
(`window.MessageChannel` polyfill delivering via `setImmediate` — a
no-op stub does not commit React 18's initial `createRoot().render()`
— `textContent`-matched buttons, 320 ms inter-click / 800 ms initial
settle) — all 9 tabs click cleanly, 0 console/window errors,
cross-vehicle tab (captured immediately after its own click, not after
the final tab) still contains "M135" and "GTC per 100km" · isolation
diff: all 10 code/JSX files (`compute_drive_summary_v6.py`,
`compute_summary_arrays.py`, `drive_raw_cache.py`, `corpus_manifest.py`,
`degradation_trends.py`, `ingest_e4orce.py`, `crosscheck_vehicles.py`,
`crosscheck_events.py`, `xtrail_summary.jsx`, `build_html.js`)
byte-identical to the pre-session copies — this session touched only
data artefacts (`drive_master.csv`, `summary_config.json`,
`summary_arrays.json`, `raw_manifest.json`, `xtrail_dashboard.html`) ·
T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden
snapshot unchanged at 213.0 A despite n 219→256 — flagged INFO-only
"DRIFTED" on n, not a failure, per the test's own design).

---

## M134 (2026-08-17/18) — +4 Aug-17 drives; corpus_manifest.py rerun (raw_manifest.json refreshed after four ingestion-only sessions)

Routine incremental ingestion of four Aug-17 drives (`20260817_084821.csv`
through `20260817_183543.csv`, 08:48→19:33), lifting the corpus from
247 → **251 drives / 6,900.6 km / 1,051.61 kWh gross throughput / GTC
500.77 / FCE 250.38 / rf_efc 273.80**.

### Batch detail

Four legs across a morning commute and an evening block (08:48–09:12,
+22°C; 17:57–19:33, +28–29°C), 52.4 km / 47.05 min combined, 17.526 kWh
gross throughput. D1 (`084821`, 10.9 km, `urban_like`, +22°C): SoC
68.5→61.5, `sign_check ok`, `ens_outlier_v2`-clean, net corr2p
+1.10/100km. D2 (`175652`, 1.4 km, `urban_like`, +29°C) and D3
(`181818`, 1.8 km, `urban_like`, +28°C) are a pair of short evening
urban legs 15 minutes apart; both `sign_check ok`, `ens_outlier_v2`-
clean, net corr2p −3.55/+2.46 per 100km — close to net-neutral as a
pair. D4 (`183543`, 38.3 km, `mixed_like`, +28°C) is the day's dominant
leg: `sign_check ok`, `ens_outlier_v2`-clean, net corr2p +0.15/100km
(essentially exact buffer closure), speed_max 137 km/h with a brief
highway excursion (pct_highway 4.8%, pct_urban 74.5%) that clears the
`deficit_80_120` gate (26.0 s, `deficit_80_120_pct`=29.4%,
`deficit_80_120_valid`=True). All four legs `f_domain`-clean.

All four files carry the full BMS/VCM schema (no PID-configuration
change vs. the immediately preceding Aug-16 full-schema files). Three of
the four (`084821`, `175652`, `183543`; not `181818`) add one extra
column, `Середня витрата палива (л/100 км) 10 sec (L/100km)` — a
rolling-10s fuel-economy display field from the logging app, unconsumed
by any pipeline metric (not a `[BMS]`/`[VCM]` channel, not referenced by
`SLIM_COLS` or any raw pass). Not elevated to a "raw-logging PID
configuration" milestone; noted here for completeness per the study's
disclosure standard.

Two-pass current-sensor offset recalibrated −0.413 → **−0.4156 A** (n=2
domain-excluded, unchanged set). Degradation trending remains
statistically null: adjusted loaded-spread slope −0.214 mV/month (v2
OLS; CI [−0.817, 0.327], P(slope>0)=0.213, n_clean=232); power-fade
(vreg) slope +0.492 mΩ/month T-controlled (CI [−1.43, 2.435],
P(slope>0)=0.69, n_clean=134) — both CIs straddle zero, M108 TOST
pre-registration still pending Andrii's bounds.

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute):
  archive 16 ML/domain columns → `analyze_bytes` × 4 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 247
  pre-existing rows → rebuild slim raw cache (251/251, 0 misses) →
  arrays-only `build_summary_arrays` (frame_loader + raw_loader) →
  `crosscheck_vehicles.inject()` → `crosscheck_events.inject()`
  (crossVehicle base + M130/M131/M132 sub-blocks, re-derived against the
  251-row primary rail; e-4ORCE side untouched, nAux still 9).
- **Pre-existing per-drive physical invariants: ALL ZERO** — verified by
  diffing all 152 non-frozen, non-corpus-dependent master columns for
  the 247 pre-existing rows (0 diffs).
- **ML16 restore byte-exact** (frozen-block MD5 identical before/after:
  `d05204b9616bfbb4112efb2ed208fd3e`).
- **Session-tooling finding (this batch):** the invariant/diff checker
  written for this session initially reported 2,733 false-positive
  diffs across 152 columns. Root cause was the exact pandas-3.0
  `Series.astype(str)`-on-NaN artefact already documented at M52
  (`astype(str)` leaves a NaN cell as float `NaN`, not the string
  `"nan"`, so a naive `a_str != b_str` scores every NaN-containing row
  as a mismatch even when both sides are NaN). This was a defect in
  this session's ad hoc verification script, not in
  `compute_drive_summary_v6.py`/`compute_summary_arrays.py` — those
  modules were not touched (see isolation diff below). Fixed with a
  NaN-safe comparator (`(a==b) | (a.isna()&b.isna())`); re-run confirmed
  0 genuine diffs. Logged here per the project's standing disclosure
  policy for verification-tooling defects (cf. M47/M52).
- The only pre-existing-row changes are the corpus-dependent columns
  that recalibrate by design with every ingestion
  (`I_offset_A_applied`/`I_offset_2p_A_applied` and derived
  `net_draw_*_corr(2p)`/`energy_residual_kwh_corr(2p)`, plus
  `cell_spread_loaded_p95_adj_mv`/`_adj_hub_mv`).
- Config: `vehicle.odometerKm` 42,803 → 42,856 (dash reading, Aug 17,
  +53 km vs. 52.4 km of combined OBD trip distance across the four legs
  — a 0.6 km / 1.1% gap, close agreement); `ambientByDrive` +4 (D1 +22,
  D2 +29, D3–D4 +28); new `sessions`/`sessionGroups` "Aug 17" entries (4
  drives, 52.4 km, type `urban`).
- `crossVehicle` block (M127–M133): re-derived, not carried over
  unmodified — `crosscheck_vehicles.inject()` reads the full,
  now-251-row primary rail for its median/IQR reference stats, so
  `_meta.nPrimary` moved 247→251 (`nAux` unchanged at 9). Top-level
  `summary_arrays.json` key set unchanged (99 keys, identical set,
  `crossVehicle` sub-key set unchanged:
  `_meta`/`byStratum`/`cRate`/`cellSpread`/`eventDetectors`/
  `pureElectric`/`resistance`/`socWindow`/`turboPattern`).
  `drive_master.csv` MD5 asserted identical before/after by both
  `inject()` calls (isolation-diff discipline built into those
  modules).
- `corpus_manifest.py` rerun for the first time since 2026-08-14 (it
  was skipped across the M121/M123/M126/M127–M133 sessions; explicitly
  recommended as "the final step of the compact ingestion protocol" per
  the M97 note). Regenerated `raw_manifest.json` against the live,
  consolidated raw directory (251 canonical + 2 `comparison_only`
  D/B-mode files + 9 `auxiliary` e-4ORCE files = 262 on disk):
  `nCanonical`=251 matches `nMasterRows`=251 exactly, `nOrphan`=0,
  `nMissing`=0, `oneToOneCanonical`=true, `clean`=true. New
  `snapshotId` `2026-08-18_7612d5ce081885c8`, `parentSnapshot` pinned to
  the prior `2026-08-14_a8a4d9bc1d98a81c` snapshot for lineage.

### Validation

`py_compile` (all 8 pipeline scripts, clean) · arrays-only regen (187s,
251 drives × 5 raw passes) · `crosscheck_vehicles.inject()` +
`crosscheck_events.inject()` (both MD5-asserted `drive_master.csv`
unchanged) · `build_html.js` (REQUIRED_BLOCKS + M94 stale-key gates
pass; same pre-existing hardcoded-literal WARN list as prior builds —
9 items, nothing new since `xtrail_summary.jsx` is byte-identical to
the pre-session copy) · wrote `xtrail_dashboard.html` (1439 KB) · SSR
`renderToStaticMarkup` (85,621-char output, no throw; corpus/odometer
figures 251 / 6,900.6 / 42,856 all present) · jsdom 9-tab
click-through (`window.MessageChannel` polyfill, `textContent`-matched
buttons, 320 ms inter-click / 800 ms initial settle) — all 9 tabs
click cleanly, 0 console/window errors, cross-vehicle tab asserted to
retain all four M130–M132 section titles · isolation diff: all 10
code/JSX files (`compute_drive_summary_v6.py`, `compute_summary_arrays.py`,
`drive_raw_cache.py`, `corpus_manifest.py`, `degradation_trends.py`,
`ingest_e4orce.py`, `crosscheck_vehicles.py`, `crosscheck_events.py`,
`xtrail_summary.jsx`, `build_html.js`) byte-identical to the pre-session
copies — this session touched only data artefacts (`drive_master.csv`,
`summary_config.json`, `summary_arrays.json`, `raw_manifest.json`,
`xtrail_dashboard.html`) · T-01/T-01b/T-02/T-03/T-04 acceptance tests
all PASS (T-01 golden snapshot unchanged at 213.0 A despite n
219→251 — flagged INFO-only "DRIFTED" on n, not a failure, per the
test's own design).

---

## M135 (2026-08-18) — e-4ORCE cross-check: kWh-throughput framing of #1 battery cycling (the M128 handoff, actually wired in this time)

M129 explicitly deferred a kWh-throughput framing of #1 ("A kWh-throughput
framing is now available (M128 energy columns) but the canonical cycling
comparison is SoC-% and CAP-invariant"). That deferral was never picked up
by M130–M133: `crosscheck_vehicles.py`'s `_CAP_INVARIANT_READ` never
admitted `gtc`/`fce`, so `_read_invariant()` silently dropped them from
both masters before `build_cross_vehicle()` ever ran — the M128 handoff
noted in project memory was genuinely still open, not resolved by the
M129–M133 batch as a same-session status check first assumed. Confirmed
by direct inspection (`grep` for the M128 column names in both cross-check
scripts, zero hits outside the `_CAP_FORBIDDEN` guard string itself)
before writing any code, rather than trusting the CHANGELOG prose alone.

### Change

`crosscheck_vehicles.py`: added an explicit `_CAP_ADMITTED = frozenset({'gtc',
'fce'})` exemption, mirroring `ingest_e4orce.py`'s M128 pattern exactly —
`_read_invariant()`'s guard now fires for any `_CAP_INVARIANT_READ` entry
that is CAP-dependent AND not on `_CAP_ADMITTED`, so an unvetted CAP-dependent
column still cannot leak in by omission (`gross_throughput_kwh` deliberately
NOT admitted — the rate framing only needs gtc/fce). `distance_km` /
`duration_s` added to `_CAP_INVARIANT_READ` as the rate-normalization
denominators (neither is itself CAP-dependent). New `_add_kwh_rate_columns()`
helper computes `gtc_per100km` / `fce_per100km` / `gtc_perHour` on local
working copies (primary/aux as returned by `_read_invariant` are untouched);
guards `distance_km<=0` / `duration_s<=0` to NaN rather than dividing by a
non-positive denominator — this is what correctly excludes the M128-flagged
broken-distance aux drive (`20260809_073906`, 0.0 km) from the per-100km
figures while keeping it in the per-hour figure, exactly as M128 specified.

New `byStratum.batteryCycling.kwhThroughputFraming` sub-block (matched
urban/mixed, same `_stratum_compare` MWU+rank-biserial machinery as every
other M129 row — no new statistical code): `gtcPer100km`, `fcePer100km`,
`gtcPerHour`, each urban/mixed. Explicitly supplementary, not a replacement
for the SoC-% canonical framing — the note on both the JSON and the new
JSX row states this, since a kWh-cycle-count metric and a SoC-depth metric
can legitimately diverge.

**Result, matched-stratum:** urban indistinguishable (p=0.55, GTC/100km
14.96 primary → 11.87 aux); **mixed: aux significantly higher throughput
per km (GTC/100km 8.56 → 9.29, p=0.03, rank-biserial −0.82, n=15/3)** —
this is the interesting cross-check with M129: the AWD's mixed-stratum
rainflow DoD was *shallower* (M129: 5.0%→3.2%, p=0.004) while its
kWh-throughput-per-km is *higher*. Read together, both point the same
direction as the existing buffer-not-reservoir interpretation — more
frequent, shallower cycling under the AWD's extra mixed-driving demand,
not deeper cycling — but from an independent metric family (energy
throughput vs. SoC excursion depth), which is exactly the kind of
convergent evidence a second framing is for. n_aux=3–5 per cell:
descriptive/hypothesis-generating only, same caveat as the rest of
`byStratum`. `gtcPerHour` shows no significant difference in either
stratum (urban p=0.78, mixed p=0.74) — the mixed-stratum signal is
specifically a per-distance effect, not a per-time one.

`xtrail_summary.jsx`: one new row ("GTC per 100km (kWh-throughput)") added
to the existing M129 matched-stratum table (`bsMetrics`, generic
label/value pair — no new table-rendering code needed); Section title
updated to "... (M129, +M135 kWh-throughput)". Purely additive (7 lines
added, 2 lines replaced — the comment and title text itself).

### Validation

Negative test: `rogue_energy_kwh`, `gross_energy_kwh_v2`, `net_draw_kwh`,
`gross_throughput_kwh`, `cap_ah_est` all still trip the CAP-dependent guard
(forbidden-and-not-admitted=True for all five) — `gross_throughput_kwh`
deliberately excluded from `_CAP_ADMITTED` still correctly blocked. Positive
test: guard residual for `_CAP_INVARIANT_READ` is empty (gtc/fce cleanly
admitted). `py_compile` clean. `crosscheck_vehicles.inject()` +
`crosscheck_events.inject()` re-run (both still MD5-assert `drive_master.csv`
unchanged: `56766cdee9ccd8df86fae5ac3631b62f`). `build_html.js` clean, same
pre-existing hardcoded-literal WARN list. SSR `renderToStaticMarkup`: no
throw. jsdom 9-tab click-through: 0 errors, cross-vehicle tab now also
asserted to contain "M135" and "GTC per 100km". Isolation diff:
`crosscheck_vehicles.py` (+16/−7 lines, all accounted for above) and
`xtrail_summary.jsx` (+7/−2 lines) are the ONLY two files that changed
across the whole pipeline — `compute_drive_summary_v6.py`,
`compute_summary_arrays.py`, `drive_raw_cache.py`, `corpus_manifest.py`,
`degradation_trends.py`, `ingest_e4orce.py`, `crosscheck_events.py`,
`build_html.js` all byte-identical to their pre-session copies.
`summary_arrays.json` top-level key set unchanged (99/99); the ONLY
sub-key added at any depth is `crossVehicle.byStratum.batteryCycling.
kwhThroughputFraming`. T-01/T-01b/T-02/T-03/T-04 all still PASS (unaffected,
as expected for a `crossVehicle`-only change).

---

## M133 (2026-08-17) — dashboard: render M129-M132 cross-vehicle analyses on the crossVehicle tab

The `CrossVehicle()` component (M127) rendered only the original whole-corpus
blocks (`socWindow`, `cRate`, `cellSpread`, `resistance`). Four milestones of
matched-stratum and event-level cross-vehicle analysis (M129-M132) had landed in
`summary_arrays.json` but were invisible on the dashboard. This milestone adds four
new `<Section>` blocks, purple-accented and tolerant of an absent block (older
`summary_arrays.json` builds degrade gracefully, exactly like the original M127
component):

- **Matched-Stratum Comparison — #1/#2/#3 (M129).** Table of engine on-duty,
  SoC operating band, and rainflow DoD/SoC-mean, urban/mixed, primary vs aux
  median+IQR/values, Mann-Whitney p (red-flagged at p&lt;0.05).
- **Event-Level Engine & Buffer Detectors — #2/#3 (M130).** Engine on/off cycling
  table (matched); buffer-impulse M116 table (pooled rate flagged, per-event fields
  plain); ramp-latency M118 one-line summary; SoC-hysteresis M119 table for the six
  SoC bins shared by both rails.
- **Turbo / Engine Operating Map — #5 (M131).** Side-by-side urban/mixed RPM-
  occupancy tables; boost-vs-RPM table with sparse aux bins (n&lt;1000) dimmed and
  flagged.
- **Pure-Electric (Engine-Off) Movement & Energy — #4 (M132).** EV traction-share
  table (matched) and EV energy-intensity table (matched, raw kWh/100km) with MWU p.

All figures bind to `S.crossVehicle.*` (no hardcoded literals). Confound language
(pooled vs matched, reliableAux flags, n-caveats) is carried into the UI verbatim
from each payload's `_meta`/`_note`, not re-derived.

Validation chain: Babel `@babel/preset-react` transform clean; `build_html.js`
REQUIRED_BLOCKS + M94 stale-key gates pass (crossVehicle is not a required block,
so an older arrays build still renders — verified by the component's existing
null-guard pattern); jsdom 9-tab interaction harness (`window.MessageChannel`
polyfill, `textContent`-matched buttons, 320ms inter-click / 800ms initial
settle) — all 9 tabs click cleanly, 0 console errors, and the cross-vehicle tab
is asserted to contain all four new section titles. Isolation diff against the
pre-edit JSX: **0 lines removed, pure insertion** (324 diff lines, all additions).
`drive_master.csv` MD5 and `summary_config.json` unaffected (this milestone touches
only `xtrail_summary.jsx` / the built `xtrail_dashboard.html`).

## M132 (2026-08-17) — e-4ORCE cross-check: #4 pure-electric (engine-off) movement + energy

Adds `crossVehicle.pureElectric` via `crosscheck_events.py` (extended). Runs the
IDENTICAL `_ev_traction` (M53) on an enriched aux dm built on the fly (full
`analyze_bytes` rows, so every column the census reads is present) — the aux master
is unchanged. EV state = `eng_rpm <= 400`. `ev_valid` gates broken-odometer drives,
so **nValid = 7/9** (the two broken-distance drives excluded automatically). EV energy
intensity (`ev_kwh_per100km`) is compared matched-stratum against the primary
`drive_master` (read-only, MD5-guarded).

Results (all small-n; aux urban n=5, mixed n=2 after gating):
- **EV distance share (matched byStratum).** Urban: aux medianEV% 54.5 vs primary
  51.0, runs/10km 10.1 vs 9.8 — comparable. Mixed: aux 29.5 (n=2) vs primary 42.3 —
  hint of lower EV share on the AWD in mixed, consistent with its higher mixed engine
  duty (M129/M130/M131), but underpowered.
- **EV energy intensity (`ev_kwh_per100km`, raw, matched).** Urban 16.4 vs 14.8
  (MWU p=0.53); mixed 7.5 vs 8.9 (p=0.47) — **statistically indistinguishable in
  both strata**: pure-electric traction is equally efficient on both vehicles.
- Overall pooled evPctDistance 34.5 (aux) vs 31.3 (primary) and evPctTime 56.7 vs
  50.5 are flagged as pooled/confounded (primary pool includes highway, low EV share).

EV energy is RAW/uncorrected, matching the primary master (which carries no
offset-corrected EV-energy column); under the M128 shared-CAP + shared-offset basis
the offset cancels in matched-stratum differences. byStratum traction is matched;
overall figures are pooled and flagged.

Interpretation: the vehicles share pure-electric behavior and efficiency; the only
directional difference (lower AWD EV share in mixed) is the flip side of its higher
mixed engine duty — the same buffer-not-reservoir signature. This completes the
substantive recommended sequence (#1, #2, #3, #4, #5); #6 acceleration remains
deferred (AWD-confounded by construction).

Isolation: only the `crossVehicle` key changed (98 other top-level keys
byte-identical; M129 `byStratum`, M130 `eventDetectors`, M131 `turboPattern`
preserved — the latter two substantively byte-identical, differing only by their
regenerated `_meta.generated` timestamp); `run_pipeline`/IsolationForest/LOF never
invoked; `drive_master.csv` MD5 unchanged (`1e93217615b913e4488d4ac676c60576`).
Validation: `py_compile` clean; JSON strict re-parse (no NaN/Infinity); MD5 guard
passed.

## M131 (2026-08-17) — e-4ORCE cross-check: #5 turbo pattern (low/mid-boost, matched envelope)

Adds `crossVehicle.turboPattern` via `crosscheck_events.py` (extended). The aux
turbo outputs (`turboByRpm`, `rpmDistribution`) come free from the same `_RawAccum`
finalize used for M130 — no extra pass. Boost is the canonical turbo signal (MAP is
collinear, r=0.999, so not compared separately). Two comparisons:

- **rpmOccupancy (matched byStratum).** Engine operating-point (RPM) distribution
  per urban/mixed via `rpmDistribution.byClass`. **Both vehicles peak at the
  1900–2100 rpm generator load-point with near-identical shape**; the AWD differs
  only in running the engine a larger fraction of time (mixed engine-off 52.3 % vs
  58.7 %), consistent with #2/#3. Same KR15DDT load-point control strategy.
- **boostByRpm (RPM-conditioned turbo map).** `turboByRpm` per RPM bin. In the
  well-populated shared bins (<1500, 1500–2000, 2000–2500; aux n ≥ 1000, flagged
  `reliableAux`) the aux shows **~2× the mean active boost** of the primary
  (0.25/0.32 vs 0.13/0.16 bar at 1500–2000 / 2000–2500) — plausibly higher specific
  load feeding two motors, but **hypothesis-level**: aux high-RPM bins (2500+, n≤871)
  are too sparse and boost-sensor parity across vehicles is assumed. Peak boost is
  comparable in the low/mid bins.

Scope: the high-boost regime is uncovered by the aux (no highway); the comparison is
the shared low/mid envelope only. rpmOccupancy is matched (stratified); boostByRpm is
RPM-conditioned so largely stratum-robust, with sparse aux bins flagged rather than
dropped.

Interpretation: the turbo/engine operating map is **shared** FWD↔AWD; the AWD's
extra demand manifests as higher engine *duty* (and possibly higher boost-per-RPM),
not a different load-point strategy — coherent with the buffer-not-reservoir picture
from M129/M130.

Isolation: only the `crossVehicle` key changed (98 other top-level keys
byte-identical; M130 `eventDetectors` and the M129 `byStratum` + whole-corpus blocks
preserved verbatim); `run_pipeline`/IsolationForest/LOF never invoked;
`drive_master.csv` MD5 unchanged (`1e93217615b913e4488d4ac676c60576`). Validation:
`py_compile` clean; JSON strict re-parse (no NaN/Infinity); MD5 guard passed.

## M130 (2026-08-17) — e-4ORCE cross-check Tier-2: event-level engine/buffer detectors (#2, #3)

Runs the **identical** main-corpus detectors on the 9 aux frames — no
reimplementation — and injects an additive `crossVehicle.eventDetectors` sub-block.
New module `crosscheck_events.py` (kept separate from `crosscheck_vehicles.py`,
which is contractually a CAP-free master reader: the detectors import
`compute_summary_arrays`, which references CAP_KWH). Detectors consumed:
`_RawAccum.finalize` (engineOnDuration, stratified), `_buffer_impulse_summary`
(M116), `_ramp_latency_summary` (M118), `_soc_hysteresis_summary` (M119). All are
current/rpm/soc based — CAP-, mass-, and offset-independent — so the accumulator's
CAP/mass sub-products are computed and discarded. The aux frame_loader reconstructs
each frame via `ingest_e4orce._normalize_bytes` with `time` parsed to datetime64.

Results (primary → aux):
- **engineOnDuration (stratified, matched).** Urban 32.4→32.0 % on-fraction,
  5.2→4.8 starts·10min⁻¹, 23→21 s median burst (indistinguishable). **Mixed
  41.3→47.7 % on-fraction, 6.0→9.2 starts·10min⁻¹, 30→20 s median burst** — in
  mixed driving the AWD cycles its engine **more frequently, in shorter bursts, at
  higher duty**.
- **bufferImpulse (M116, pooled).** aux 60.4 vs 32.9 events/100 km, but lower
  per-event power (median 22.2 vs 35.4 kW) and shorter duration (4.7 vs 5.6 s):
  **more frequent, smaller, shorter power impulses.** The rate gap is partly the
  pooled-confound (aux has no highway); the per-event power/duration contrast is
  stratum-robust.
- **socHysteresis (M119, pooled).** aux start/stop probability-vs-SoC curves match
  the primary's shape and single-digit-% magnitude — **shared SoC-dependent engine
  trigger/stop control law** (aux sparser, no data above ~70 % SoC).

Together with M129 (shallower weighted DoD in mixed), the event-level picture is a
consistent buffer-not-reservoir signature: the AWD absorbs its extra demand through
frequent, gentle, brief engine impulses rather than deeper battery cycling, under a
shared SoC control law.

Confound discipline (in payload `_meta`): engineOnDuration is stratified (matched);
bufferImpulse/rampLatency/socHysteresis are pooled, so their RATE fields are
confounded by the aux's absent highway coverage and flagged, while per-event fields
are robust. A matched-stratum recompute of the primary pooled detectors (urban+mixed
only) is the natural refinement, requiring the primary raw cache.

Isolation: only the `crossVehicle` key changed (98 other top-level keys
byte-identical; M129 `byStratum` and the four whole-corpus blocks preserved verbatim);
`run_pipeline`/IsolationForest/LOF never invoked; `drive_master.csv` MD5 unchanged
(`1e93217615b913e4488d4ac676c60576`). Validation: `py_compile` clean; JSON strict
re-parse (no NaN/Infinity); MD5 guard passed.

## M129 (2026-08-17) — e-4ORCE cross-check: matched-stratum comparison (#2 engine cycling, #3 SoC oscillation, #1 battery cycling)

First analyses from the recommended cross-vehicle sequence. Adds a `byStratum`
block to `crossVehicle` in `summary_arrays.json` comparing the aux e-4ORCE rail
against the primary FWD corpus **within the matched urban / mixed strata only** —
the aux has no highway / mixed_highway coverage, so the pre-existing whole-corpus
blocks (`socWindow`, `cRate`, `cellSpread`) are confounded by drive-type mix and
are now explicitly flagged (`_meta.inferenceNote`) as level references only; all
inference is drawn from `byStratum`. Those four blocks are preserved byte-identical.

Method: nonparametric throughout (Mann-Whitney U two-sided + rank-biserial, aux vs
primary; aux median's percentile within the primary distribution), with the aux
side shown as its actual per-drive values. **n_aux = 5 urban / 4 mixed — every
result is descriptive / hypothesis-generating, not confirmatory.** All metrics are
CAP-invariant (%): no energy columns are read (the M128 kWh set is available for a
future kWh-throughput framing of #1 and for #4, but the canonical cycling
comparison is SoC-%). A `strataMatch` sub-block documents the speed / stationary
envelope per stratum so the within-stratum comparison is itself not confounded.

Headline results (median primary → aux; MWU p):
- **#2 engine duty (`engine_on_pct`).** Urban 28.8 → 28.9 % (p=0.44, indistinguishable);
  **mixed 41.3 → 46.2 % (p=0.036, aux higher)**.
- **#1 weighted cycling depth (`rf_dod_wmean_pct`).** Urban 4.7 → 4.4 % (p=0.31);
  **mixed 5.0 → 3.2 % (p=0.004, aux shallower)**. `rf_socmean_wtd_pct` comparable
  in both strata (shared SoC setpoint ~60–65 %).
- **#3 SoC oscillation (`soc_band`/`soc_min`/`soc_max`).** Comparable across vehicles;
  a weak mixed-stratum narrowing on the aux (band 26.5 → 22.0, p=0.12, n.s.).

Interpretation (n-limited): shared buffer-control philosophy (same SoC window and
mean setpoint); in mixed driving the AWD meets its extra demand by **raising engine
duty rather than deepening battery cycling** — a buffer-not-reservoir corroboration.
Urban shows no drivetrain-attributable difference. `rf_dod_max_pct` is identical to
`soc_band` by construction and is omitted to avoid double-reporting.

Event-level detectors (start-rate / SoC-hysteresis / buffer-impulse) are deferred to
a Tier-2 milestone: drive the **identical** `compute_summary_arrays._RawAccum` on the
9 aux frames rather than reimplementing — not built here to avoid running the
accumulator's CAP-dependent / FWD-mass-model sub-accumulators on the aux rail without
dedicated validation.

Isolation: only the `crossVehicle` key of `summary_arrays.json` changed (98 other
top-level keys byte-identical); `run_pipeline` / IsolationForest / LOF never invoked;
`drive_master.csv` MD5 unchanged (`1e93217615b913e4488d4ac676c60576`). Validation:
`py_compile` clean; JSON strict re-parse (no NaN/Infinity tokens); MD5 isolation
guard passed.

## M128 (2026-08-17) — e-4ORCE rail: CAP-invariance relaxed to emit the offset-corrected energy set

M127 admitted only CAP_KWH-invariant quantities to the e-4ORCE master because the
AWD pack capacity was treated as independently unverified. Two facts — both now
corroborated and both carried as explicit **verified:false** assumptions — remove
that barrier for cross-vehicle *energy* comparison, so the energy columns are now
emitted.

**Assumption 1 — shared pack.** The T33 X-Trail e-POWER carries the same 2.1 kWh
Li-ion pack (~1.8 kWh usable) in FWD and e-4ORCE; the AWD delta is purely the rear
MM48 motor (Nissan spec). `CAP_KWH = 2.1` therefore applies to *both* vehicles, so
the shared constant cancels in ratios / normalised forms and is a common
multiplicative factor in absolute levels. The nameplate remains `capKwhAssumed`
(verified:false); the 2.1-vs-1.8 nominal/usable fork is unchanged and inherited
identically by both rails.

**Assumption 2 — shared current-offset phenomenon (SoC-anchored corroboration).**
The IDENTICAL main-rail estimator (M13/M24 `soc_anchored_global`), run on this
rail's own 9 drives via the unmodified `analyze_bytes` extractor, reproduces the
main rail's offset in all three signatures the correction rests on:
- sign: charge-biased on **100 %** of drive-bootstrap resamples;
- magnitude: **−0.5474 A** self-estimate (main rail −0.4130 A two-pass / −0.4115 A
  M13), the main value lying **inside** the e-4ORCE drive-bootstrap 95 % CI
  **[−0.70, −0.29] A**;
- duration-signature: corr(residual, duration) = **−0.72** (main −0.86); raw
  `sum(net_draw_kwh)` = −1.06 kWh over 3.97 h (−0.50× pack) — the same
  physically-impossible net accumulation that motivated the main-rail correction.

No bench calibration is feasible for this vehicle. The rail therefore
**self-estimates its own** global offset (`offset_source='soc_anchored_global'`),
exactly as the main rail does when no calibration log is present — no value is
imported — and recomputes it every ingest, so it refines as drives are added.
`energy_residual_kwh_corr` re-centres to −0.00001 kWh by construction, confirming
the arithmetic is byte-for-byte the main-rail M13 formula. Only net_draw / residual
are corrected; `gross_*` are not re-split (offset is second-order on the sign
boundary for |I_off| ≪ typical |I|).

**Scope discipline.** Admissibility unlocks the *unit*, not the *stratum*.
Cross-vehicle energy comparison stays confined to the matched **urban / mixed**
strata — the rail has no highway / mixed_highway coverage. The two broken-distance
drives (`20260809_073906` 0.0 km; per-100 km NaN) stay barred from any per-100 km
figure; their per-time energy and the offset estimate itself remain valid because
the estimator uses ΔSoC, ∫I·V dt, time and voltage — never distance.

New / changed artefacts:
- `ingest_e4orce.py` (M128) → `e4orce_master.csv` now **9 drives × 102 cols**
  (was 76). The 26 added columns: energy (`gross_discharge_kwh`,
  `gross_charge_kwh`, `gross_throughput_kwh`, `net_draw_kwh`, `net_draw_per100km`,
  `soc_delta_kwh`, `energy_residual_kwh`), engine-state charge splits
  (`charge_eng_on_kwh`, `charge_eng_off_kwh`, `charge_eng_only_kwh`,
  `charge_dual_kwh`, `charge_pure_regen_kwh`, `charge_lowtq_engoff_kwh`), nameplate
  turnover (`gtc`, `fce`, `cap_ah_est` — inherit capKwhAssumed), power in kW
  (`peak_discharge_kw`, `peak_charge_kw`, `standstill_draw_kw`,
  `n_standstill_samples` — I·V, itself CAP-invariant, previously guard-blocked),
  and the offset-derived set (`I_offset_A_applied`, `offset_kwh_removed`,
  `net_draw_kwh_corr`, `energy_residual_kwh_corr`, `net_draw_per100km_corr`,
  `implied_offset_A_drive`).
- The `_CAP_FORBIDDEN` defect guard is **retained**, now exempting an explicit
  `_CAP_ADMITTED` set; a negative test confirms unvetted CAP-dependent names
  (`rogue_energy_kwh`, `gross_energy_kwh_v2`) still trip it, and CAP-invariant
  columns are untouched.

**Isolation.** All 76 pre-existing e-4ORCE columns are byte-identical before/after
(isolation diff: none changed) — this milestone only *adds* columns. The primary
corpus is untouched: `drive_master.csv` MD5 remains
`1e93217615b913e4488d4ac676c60576`. Validation: `py_compile` clean; ingest clean;
offset self-estimate −0.5474 A; residual_corr re-centred; segregation guard
(all rows e4orce) intact.

## M127 (2026-08-16) — e-4ORCE AWD cross-check rail: segregated ingest, external ambient covariate, `crossVehicle` dashboard tab

First analysis path for the segregated e-4ORCE AWD cross-check rail. The rail was
already recognised by `corpus_manifest.py` (role=`auxiliary`, never admissible to
the primary corpus) but had no ingest or comparison code; `ingest_e4orce.py` /
`crosscheck_vehicles.py` existed only as forward references. This milestone builds
both, plus a dashboard tab. **The primary corpus is untouched: `drive_master.csv`
MD5 is byte-identical (`1e93217615b913e4488d4ac676c60576`) before and after, and
the only key added to `summary_arrays.json` is `crossVehicle`.**

New / changed artefacts:
- `e4orce_ambient.csv` (new) — per-drive external ambient covariate (file,
  ambient_c) for the 9 e-4ORCE drives. The e-4ORCE logs carry no OBD ambient-air
  PID, so ambient is supplied externally, analogous to `calibration_ledger.csv`;
  raw CSVs are never modified. Intake-air-at-start (28.0 °C on 2026-08-07) agrees
  with the external value (27.5 °C) to 0.5 °C, cross-validating the file.
- `ingest_e4orce.py` (new) → `e4orce_master.csv` (new, 9 drives × 76 admissible
  cols). Reuses the **unmodified** `compute_drive_summary_v6.analyze_bytes`
  extractor. Two rail-specific facts handled:
  * **Dual file format.** Only `20260807_073756` is the wide primary-corpus
    layout; the other eight are a long/tidy export (`SECONDS;PID;VALUE;UNITS`,
    semicolon, CRLF, seconds-since-midnight). `_normalize_bytes` pivots long→wide,
    reconstructing canonical `"{PID} ({UNITS})"` names so `COL_MAP` and every
    downstream function apply verbatim.
  * **CAP_KWH inadmissibility.** Explicit allowlist (`_ADMISSIBLE`); every
    CAP-dependent column (`*_kwh`, `peak_*_kw`, `soc_delta_kwh`, `cap_ah_est`,
    `gtc`, `rf_efc`) is dropped before write, with a regex defect-guard that aborts
    on leakage.
- `crosscheck_vehicles.py` (new) — emits the additive `crossVehicle` block
  (CAP-invariant only): SoC operating window, transient C-rate / peak currents,
  cell spread, and internal resistance. `drive_master.csv` is read-only, MD5
  asserted unchanged; a segregation guard aborts if any `e4orce*` row appears in
  the primary master; `run_pipeline()`/IsolationForest/LOF never invoked.
- `xtrail_summary.jsx` — new `CrossVehicle` component + `"cross-vehicle"` tab
  (9 tabs total). Tolerant of an absent `crossVehicle` block (renders a notice,
  not a crash), so the key is intentionally **not** added to `build_html.js`
  REQUIRED_BLOCKS.

Resistance uses the **identical** main-corpus estimator (`_vsag_metrics`: M25b
Huber `V ~ b0 + b1·soc + b2·Id`, R = −b2, primary; v-sag rest-curve cross-check;
same `VREG_MIN_N=300` / `VREG_MIN_I_P95=40 A` thresholds and 0..500 mΩ window).
Coverage at the AWD's ~0.67 Hz BMS density: vreg 7/9, vsag 8/9; the two nulls
(`20260810_173111`, a 3-load-sample idle capture; `20260808_200116`, below the
300-sample regression floor) carry NaN — disclosed, not forced. Reported as a
temperature-annotated scatter (n=9, no binning / no trend fit).

Headline cross-vehicle result (buffer thesis, CAP-invariant): the AWD holds
essentially the same SoC operating band as the FWD corpus (aux median 23.0,
mean 20.7 % vs primary median 21.0, mean 21.4 %) while sustaining
comparable-or-higher transient C-rate (aux mean 21.9 vs primary 20.1 /h) — buffer
behaviour conserved across a heavier dual-motor platform. Rear-motor PIDs are not
on the OBD bus, so the comparison is pack / front-motor level.

Validation chain (all pass): py_compile; JSON round-trip; `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates); jsdom (9 tabs, 0 console errors,
CrossVehicle + scatter rendered); isolation diff (`crossVehicle` sole addition);
`drive_master.csv` MD5 identical; T-01…T-04 + T-01b.

## M126 (2026-08-16) — +6 Aug-16 drives; fifth raw-logging PID configuration (zero BMS telemetry on the two largest legs); `_dissipation_census` KeyError fix

Routine incremental ingestion of six Aug-16 drives (`20260816_124817.csv`
through `20260816_174235.csv`, 12:48→17:46), lifting the corpus from
241 → **247 drives / 6,848.2 km / 1,038.30 kWh gross throughput / GTC
494.43 / FCE 247.21 / rf_efc 270.34**.

### Fifth raw-logging PID configuration — zero BMS/VCM telemetry

D1 (`124817`, 63.8 km, highway) and D2 (`144003`, 108.4 km,
mixed_highway) — together 172.2 km, 91.5% of this batch's distance —
carry a **19-column reduced schema**: OBD engine PIDs (rpm, load, boost,
MAP, throttle-pedal position) and GPS (lat/lon) only. Every `[BMS]`- and
`[VCM]`-prefixed column is absent (no current, voltage, SoC, cell data,
VCM vehicle speed, motor RPM/torque, coolant/traction temps).
`n_I_samples=0` on both; `gtc`/`fce`/`rf_efc`/`gross_throughput_kwh`/
`net_draw_*`/cell-spread/resistance columns are all NaN, `f_domain` is
NaN (no residual to test, not `False`), and both rows are excluded from
ML classification (NaN feature vector) rather than flagged clean or
anomalous — the same treatment already applied to channel-lacking drives
elsewhere in the pipeline. `distance_km`, `drive_type` (D1/D2 both
`highway`/`mixed_highway`, k3 `highway_like`), speed, and engine-load
fields compute normally from GPS/OBD.

This is a harder gap than any prior partial-schema batch: the nine May
12–15 calibration-era BMS-less files were all ≤12.1 km; these two are the
**largest-distance drives in the corpus** (previous max non-BMS leg:
12.1 km). Not patched or estimated — disclosed as a genuine coverage gap,
consistent with the study's standing anomaly-disclosure policy. D3–D6
(16.0 km combined, four ordinary urban legs) have normal telemetry:
`sign_check ok`, `ens_outlier`/`ens_outlier_v2`/`f_domain` all clean, all
net-charging over the trip. D4 (10.8 km, k3 `mixed_like`) carries the
batch's only 80–120 band time (168.1 s, `deficit_80_120_valid=True`,
`deficit_80_120_pct=71.2%`) despite its `urban` `drive_type` label — a
brief 111 km/h excursion inside an otherwise short trip.

Two-pass current-sensor offset recalibrated −0.4156 → **−0.413 A** (n=2
domain-excluded, unchanged set). Degradation trending remains
statistically null: adjusted loaded-spread slope −0.146 mV/month (v2
OLS; CI [−0.77, 0.42], P(slope>0)=0.313, n_clean=228); power-fade (vreg)
slope +0.637 mΩ/month T-controlled (CI [−1.322, 2.686], P(slope>0)=0.736,
n_clean=130) — both CIs straddle zero.

### `_dissipation_census` KeyError — presence-gate fix (`compute_summary_arrays.py`)

`build_summary_arrays()` crashed on this batch: `_dissipation_census`'s
per-drive loop gated only on `'rpm' not in g or 'boost' not in g` before
unconditionally indexing `g['soc']` and `on['load']` a few lines later —
a `KeyError('soc')`, not a graceful skip, on any drive that has rpm+boost
but no BMS channel (exactly D1/D2's schema). The sibling function
`_low_speed_dissipation`, directly below it in the same file, already
handles this correctly (`need = [c for c in (...) if c in g]; if
len(need) < 4: continue`). Fixed by mirroring that pattern: the presence
gate now requires `rpm`, `boost`, `load`, **and** `soc` all present
before the block runs. A BMS-less drive is excluded from this one
SoC-ceiling-gated census (which cannot be computed without SoC by
construction) exactly as it already was from every other channel-gated
metric family — it remains in `drive_master.csv` and in every array that
doesn't need SoC. Post-fix: `dissipationCensus.nDrivesCovered=189`
(D1/D2 correctly excluded, not counted and not crashing). One-line,
isolated fix — diff confined to the added guard clause and its
explanatory comment; no other line of `compute_summary_arrays.py`
touched.

Audited the rest of the file's `'soc'`-touching raw-pass functions for
the same class of bug (unguarded column access on a per-drive raw/slim
frame): `_soc_hysteresis_grid` (M119), the `add()` per-file ingestion in
the RangeBar-family builder (~L3280), `_low_speed_dissipation`, and
`_mountain_pattern` all already gate correctly (`in df.columns` /
`in g` checks, or `col()`-style `None`-safe helpers) and were confirmed
to skip D1/D2 without error. The "vmax drive" high-speed census
(~L4878) reads `dm['speed_max'].idxmax()` for its single-drive section;
D1/D2 (120/140 km/h) don't unseat the existing 170 km/h record-holder
this batch, so that path wasn't exercised — flagged as a latent
fragility (unguarded `g['I']`/`g['V']`/`g['speed']`) for a future BMS-less
drive that *does* set a new corpus vmax, not fixed here (out of scope:
no crash on the current corpus, and speculative-column guards without a
reproducing case risk masking a real future data problem instead of
disclosing it).

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute):
  archive 16 ML/domain columns → `analyze_bytes` × 6 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 241 pre-existing
  rows → arrays-only `build_summary_arrays` (raw + frame loaders).
- **Pre-existing per-drive physical invariants: ALL ZERO** — verified by
  diffing all 151 non-frozen, non-corpus-dependent master columns for the
  241 pre-existing rows (0 diffs), in addition to the standard ML16
  byte-exact restore check.
- **ML16 restore byte-exact** (0 NaN-aware diffs on pre-existing rows;
  `hashlib.md5` on the sorted 241×16 frozen block matches pre- and
  post-ingestion).
- The only pre-existing-row changes are the corpus-dependent columns that
  recalibrate by design with every ingestion (`I_offset_A_applied` /
  `I_offset_2p_A_applied` and derived `net_draw_*_corr(2p)` /
  `energy_residual_kwh_corr(2p)`, plus `cell_spread_loaded_p95_adj_mv` /
  `_adj_hub_mv`).
- Config: `vehicle.odometerKm` 42,614 → 42,803 (dash reading, Aug 16, a
  +189 km delta against 188.2 km of combined OBD trip distance across the
  six legs — a 0.8 km / 0.4% gap, close agreement despite the D1/D2
  telemetry hole, since trip distance is GPS/OBD-derived and unaffected
  by the missing BMS channels); `ambientByDrive` +6; new `sessions` /
  `sessionGroups` "Aug 16" entries (6 drives, 188.2 km, type
  `mixed_highway`).
- No raw_cache.tar was carried into this session's Project Knowledge;
  the 247-file slim cache (`raw_cache/`) was rebuilt from scratch
  (`drive_raw_cache.add_missing`, ~46 s, 0 misses) rather than
  incrementally extended. Functionally equivalent — manifest and
  per-file schema/MD5 provenance are identical to the incremental path.
- `drive_raw_cache.check_consumer('compute_summary_arrays.py')` reports
  one pre-existing FAIL (`'[BMS] Battery Cell #01 (V)'` not in
  `SLIM_COLS`) — a known false positive from the grep-based heuristic:
  that literal is a `_audit_coverage_map`/`rawManifest` PID-channel
  tracking key (reads full raw CSVs directly, bypassing the slim cache
  entirely for that specific channel-presence check; see the M-tag
  documenting `cellVoltage` as "tracked-but-currently-unused"), not a
  `frame_loader`-path consumption. Pre-existing, unrelated to this
  session's changes, not touched.

### Validation

`py_compile` (all scripts) · arrays-only regen (187 s, 247 drives ×
5 raw passes) · `build_html.js` (REQUIRED_BLOCKS + M94 stale-key gates
pass; same pre-existing hardcoded-literal WARN list as prior builds —
nothing new) · SSR `renderToStaticMarkup` (82,636-char output, no
throw) · jsdom (8 tabs + sessions-toggle, 9 buttons, 0 console/window
errors, corpus "247 / 6,848.2 km" renders in the title and Overview
narrative) · isolation diff (only `compute_summary_arrays.py` changed
among code/JSX files — the one-line `_dissipation_census` guard;
`xtrail_summary.jsx`, `build_html.js`, `drive_raw_cache.py`,
`compute_drive_summary_v6.py`, `corpus_manifest.py`,
`degradation_trends.py` byte-identical to the pre-session copies) ·
T-01/T-01b/T-02/T-03/T-04 acceptance tests all PASS (T-01 golden
snapshot unchanged at 213.0 A despite n 219→247).

---

## M125 (2026-08-15) — SoC hysteresis (M119) chart: stacked panels instead of side-by-side

Per Andrii's request. `SocHysteresisChart()` (the twin P(start)/P(stop) probability-surface chart introduced in M119/M119.1, `xtrail_summary.jsx`) drew its two panels side-by-side in one SVG, each getting half the 760px chart width (`panelW = (W-PL-PR-G)/2`). Restructured to stack them vertically instead — each panel now spans the **full** chart width, doubling its effective horizontal resolution.

Implementation: `renderPanel` was re-parameterized from a horizontal offset (`x0`) to a vertical one (`y0`); the shared SoC x-scale (`xS`) dropped its offset parameter entirely (always starts at `PL` now, single column); the shared log-probability y-scale (`yS`) gained a `y0` parameter so each panel's y-axis is computed relative to its own vertical slot. Geometry: `panelW = W-PL-PR` (full width, was half), `ph` unchanged at 284px per panel, two panels stacked with a 40px vertical gap (`GV`), total SVG height `H = 2×(PT+ph+PB) + GV = 764` (was 362). No data-facing logic touched — same `S.socHysteresis` fields, same Wilson-CI/sparse-cell/marginal treatment, same legend and footnote text.

### Validation

Rebuilt via `build_html.js` (clean, same pre-existing hardcoded-literal WARN list as the unmodified-file control build — nothing new). jsdom click-through (8 tabs + sessions toggle, 9 buttons) — 0 console errors, `#root` non-empty throughout, identical per-tab `textContent` lengths to the pre-change build (confirms only SVG *coordinates* changed, no text/content drift). Rendered-geometry spot-check (jsdom, "highway vs city" tab where this chart lives): `viewBox="0 0 760 764"`; panel 1 ("P(engine START | off)") occupies y∈[0,362], panel 2 ("P(engine STOP | on)") occupies y∈[402,764] — clean 40px gap, no overlap; both panel titles centered at x=397 (full-width center, vs. the two off-center positions — ~223/~577 — the old side-by-side layout would have produced), confirming each panel now truly spans the full chart width. T-01 through T-04 + T-01b (data-side acceptance tests) all still PASS, unaffected as expected for a pure-JSX layout change.

---

## M124 (2026-08-15) — class-conditional vehicle-mass assumption (replaces flat VEHICLE_MASS_KG)

Per Andrii's methodology decision: the single flat `VEHICLE_MASS_KG = 1950.0 kg` constant used in the pipeline's two mass-scaled physics estimates is replaced with a `drive_type`-conditional assumption:

- `highway` and `mixed_highway` drives → **2000 kg**
- `urban` and `mixed` drives → split **50/50 between 1860 kg and 1920 kg**, with the split assigned deterministically **per drive file** (md5 digest of the raw filename, mod 2), not randomly re-drawn each session and not tied to corpus position/insertion order.

### Where it applies

`VEHICLE_MASS_KG` was used in exactly two places in `compute_summary_arrays.py`, both physics estimates that need a mass to convert an energy quantity, both already inside per-file loops with `drive_type`/filename in scope:

1. **Regen-capture KE loss** (`_RawAccum.add()`, feeds `regenByZone`, `regenByTempMeasured`, `regenCaptureMeasured`, `regenCaptureMeta`) — kinetic energy shed per qualifying engine-off deceleration step, `½·m·Δv²`.
2. **Descent-energy budget PE** (`_mountain_pattern()`, feeds `mountainPattern.descentBudget`) — potential energy released on ≥2% descents, `m·g·Δh`. The per-row mass is tagged onto each grade-resolved segment at build time (`assumed_mass_kg` column); the scalar mass used in the `netDropToSaturateM` formula is the mean assumed mass over the same population `eta` (capture fraction) was estimated on, now surfaced as `descentBudget.assumedMassKg`.

New helper `_mass_for_drive(drive_type, filename)` in `compute_summary_arrays.py`. `VEHICLE_MASS_KG` (1950 kg) is retained **only** as the fallback for `drive_type == 'unknown'` (3 zero-distance drives; no physical effect since KE/PE terms are gated on `distance/decel/grade > 0`).

**Mid-implementation correction**: the first pass threaded the human-readable per-file *day label* (`"Jul20 D2"`-style, `_day_label()`) into the mass hash instead of the raw filename. Day labels are ordinal-within-day and shift if an earlier same-day drive is added/removed/reclassified — an unstable hash key. Fixed by adding an explicit `fn` parameter to `_RawAccum.add()`, threaded from `category_B()`'s existing per-file loop, so both usage sites (regen-capture and descent-budget) now hash the same permanent identifier (the raw filename) and can never disagree on which mass a given drive gets.

### Disclosure (per project convention — every assumed constant must be disclosed, not just computed ones)

`auditMetadata.constantProvenance.VEHICLE_MASS_KG` in `summary_config.json` (the block actually read by the dashboard via `S.constantProvenance`) is **replaced**, not renamed-in-place, by `MASS_BY_DRIVE_TYPE_KG` (see archived payload below) — an in-place `_superseded` suffix on a live JSON *key* would trip `build_html.js`'s M94 stale-key gate, which scans key names, not values. The mirrored Python-side `CONSTANT_PROVENANCE` dict in `compute_summary_arrays.py` keeps the `VEHICLE_MASS_KG` key (that dict is documentation-only; it is never emitted into `summary_arrays.json`) with its note marked deprecated, plus a new `MASS_BY_DRIVE_TYPE_KG` entry mirroring the config block.

`xtrail_summary.jsx`: two prose spots that previously showed the mass — one already bound to `S.constantProvenance?.VEHICLE_MASS_KG?.value` (with a `?? 1950` fallback), one a plain hardcoded `m≈1950 kg` literal with no binding at all — are both rewritten to read `S.constantProvenance?.MASS_BY_DRIVE_TYPE_KG?.value` and render the class-conditional figures. `mountainPattern.descentBudget`'s KPI panel gains a new row showing `assumedMassKg` directly.

### Validation

Same-corpus isolation diff (241 drives, unmodified code vs. this change, both run against an identical raw-file `raw_dir` so the comparison isn't confounded by manifest-verification availability) shows exactly the five expected top-level `summary_arrays.json` keys changed — `mountainPattern`, `regenByZone`, `regenByTempMeasured`, `regenCaptureMeasured`, `regenCaptureMeta` — with sample counts (`n`) preserved everywhere except `descentBudget.n` (1915→1917: the `pe > 1 kWh` qualifying-sample gate is itself mass-dependent, so a couple of borderline samples cross the threshold — expected, not a defect). Efficiency/energy figures shift by the expected small amount (e.g. `regenCaptureMeta.speedEffMin` 9.8%→10.0%; `descentBudget.captureFraction` 0.42→0.40, `assumedMassKg`=1982.8 kg, consistent with the Carpathian mountain-trip window being predominantly highway/mixed_highway). `py_compile` clean; JSON round-trip stable for both `summary_config.json` and `summary_arrays.json`; acorn-jsx/Babel build clean (no new warnings vs. an unmodified-file control build); 8-tab + sessions-toggle jsdom click-through (9 buttons, matching the initial-render button count) — 0 console errors, `#root` non-empty throughout; T-01 through T-04 + T-01b acceptance tests all PASS (T-01's drift note is pre-existing corpus growth, 219→241 rows, unrelated to this change).

---

## M94 (2026-08-07) — stale-content relocation pass


Closes audit P1-02 (authored dashboard history is stale) and the bulk of P0-05 (mixed snapshots in production) on the JSON/CSV side. Each removal was gated on a referential-integrity check: **no key removed here is read by `compute_summary_arrays.py`, `compute_drive_summary_v6.py`, or bound as `S.*` in `xtrail_summary.jsx`.**

### Relocated — `summary_config.json` (11 top-level keys)

Removed: `_auditRemediation_M56`, `_m62LedgerReconciliation`, `cycleBySpeed_superseded`, `cycleBySpeed_superseded__note`, `engineOnDuration_superseded`, `engineOnDuration_superseded__note`, `forwardNotes`, `regenCurve_superseded`, `regenCurve_superseded__note`, `socBands_superseded`, `socBands_superseded__note`.

Superseded analysis arrays (`socBands_superseded`, `cycleBySpeed_superseded`, `engineOnDuration_superseded`, `regenCurve_superseded`) referenced only by explanatory comments; `forwardNotes` (M45–M81 audit diary, incl. nested `item4_thermalCeiling_superseded`), `_auditRemediation_M56`, and `_m62LedgerReconciliation` are narrative changelog content, not computation input.

### Relocated — `summary_config.json` nested subkeys

- `dModeEstimate._superseded`, `dModeEstimate._superseded_M77` — M77-era B-vs-D assumption values (parent `dModeEstimate` is live and rendered; only the superseded sub-records moved).
- `sessionGroups[4]._supersededNote_M60`, `riskUpdates[2]._superseded` — superseded sub-notes inside live-rendered structures (render reads only `name/km/drives/type` and `.factor` respectively; sub-notes were never accessed).
- `_m62Terminology.notSwept` updated to record that `_`-prefixed audit records were relocated here.

### Trimmed — session-note M62 ledger-reconciliation tail

1 session `note` field(s) carried an appended `—— M62 (2026-07-28, ledger reconciliation): …` correction tail; the tail was moved here and the note left with its current descriptive head.

### Relocated — `summary_arrays.json`

- `meta.efcSum_superseded` (unbound). **Kept:** `deprecated_synthetic` — this is a *live provenance mechanism*, not stale content; the audit's 'eliminate' note does not apply to the mechanism itself.

### Dropped — `drive_master.csv` (13 dead columns)

`*_v2_superseded` duplicate post-processing columns, confirmed unread by pipeline and JSX (0 references). Row count (214) and all live columns unchanged; corpus GTC (`efc.sum()`) = 471.8 verified identical before/after.

### Relocated — `xtrail_summary.jsx`

- Archived M15 deconfounding `<div>` (v4, 93-drive snapshot — superseded by the live M19 block, which remains).
- M56 external-methodology-audit remediation `<p>`.
acorn-jsx parse, Babel build, REQUIRED_BLOCKS gate, and jsdom mount all pass post-edit; compiled HTML confirmed free of both strings, live M19 retained.

### Retained despite audit flag (load-bearing — do NOT relocate)

- `riskUpdates` — rendered (`S.riskUpdates.map`) and regenerated by the pipeline.
- `dModeEstimate` (parent) — rendered (`const E=S.dModeEstimate`).
- `seasonalAssumptions` — computed input to the calendar-aging model (5 pipeline reads).
- `deprecated_synthetic` — live provenance-tracking mechanism.
- `drive_master.csv` `efc` column — **live** (7 pipeline reads: `gtcSum`, `efc_per100`, intensity, cold/warm GTC). Misnamed (holds GTC) but load-bearing; see Deferred.

### Deferred (require re-authoring / their full render harness)

1. **`efc` → `gtc` column rename** across the 7 pipeline call-sites + master header — semantic-trap fix, but a coordinated refactor, not stale-content relocation.
2. **JSX inline snapshot literals** — the new build-gate `WARN` lists them: `696 km`, `207 km`, `105 drives`, `93 drives`, `120 km`, `60 km`, `110 km`, `000 GTC`. Each should bind to `S.*` or be deleted; needs the 8-tab jsdom click-through to verify each edit.
3. **`sessions[28]` whole-note reconciliation** — the entire note is an M62 record; its text is archived below, but the live note was left in place to avoid fabricating a replacement descriptor. Replace with a current session descriptor.
4. **'All source CSVs present and reprocessed'** provenance claim (JSX) — now false given the corpus mismatch; bind to a manifest-equality check.

### Build gate added — `build_html.js` (M94)

Recursive key-based scan of both JSON artefacts; **fails the build** on any key matching `_superseded`, `_auditRemediation*`, or `_m62LedgerReconciliation` (excludes the live `deprecated_synthetic`). Plus a non-fatal `WARN` for hardcoded `NN drives|km` / `NNNN GTC|FCE` literals in the JSX. Tested: cleaned artefacts pass (0 hits); dirty control fails on injected keys while sparing `deprecated_synthetic`.


---

## Archived payloads (verbatim, reversible)

### config — removed nested key (M124): `auditMetadata.constantProvenance.VEHICLE_MASS_KG`
```json
{
 "VEHICLE_MASS_KG": {
  "value": 1950.0,
  "unit": "kg",
  "source": "curb estimate",
  "verified": false,
  "note": "Ignores payload/occupants/grade; apparent regen capture scales linearly with it."
 }
}
```
Replaced by `MASS_BY_DRIVE_TYPE_KG` (live, see `summary_config.json`) — class-conditional: `highway`/`mixed_highway` 2000 kg; `urban`/`mixed` split 50/50 between 1860 kg and 1920 kg, split assigned deterministically per drive file (md5 of filename). Confirmed unread anywhere except the two `xtrail_summary.jsx` prose spots, both repointed at `MASS_BY_DRIVE_TYPE_KG` in the same change.

### config — removed top-level keys
```json
{
 "socBands_superseded": [
  {
   "label": "City trigger (engine ON)",
   "lo": 51,
   "hi": 62,
   "color": "#3b82f6"
  },
  {
   "label": "City stop (engine OFF)",
   "lo": 59,
   "hi": 66,
   "color": "#3b82f6"
  },
  {
   "label": "Highway trigger (ON)",
   "lo": 64,
   "hi": 68,
   "color": "#f97316"
  },
  {
   "label": "Highway stop (OFF)",
   "lo": 64,
   "hi": 68,
   "color": "#f97316"
  }
 ],
 "socBands_superseded__note": "M51 (2026-07-22): SUPERSEDED, retained for methodological provenance only. This frozen four-row array rendered the Battery Operating Map until the pipeline took the key over (compute_summary_arrays._RawAccum -> arrays.socBands). By the 173-drive corpus it had drifted: city trigger 51-62 here vs 55-66 computed, city stop 59-66 vs 62-68, and the 'mixed' class was absent. buildS() spreads config before arrays, so the computed key now wins regardless; the rename removes the shadow entirely.",
 "cycleBySpeed_superseded": [
  {
   "zone": "0-20",
   "rate": 14.2,
   "color": "#ef4444"
  },
  {
   "zone": "20-60",
   "rate": 10.3,
   "color": "#f97316"
  },
  {
   "zone": "60-90",
   "rate": 5.9,
   "color": "#eab308"
  },
  {
   "zone": "90-120",
   "rate": 4.3,
   "color": "#4ade80"
  },
  {
   "zone": "120+",
   "rate": 2.9,
   "color": "#22c55e"
  }
 ],
 "cycleBySpeed_superseded__note": "M57 (2026-07-27): superseded by the pipeline-computed key of the same name in summary_arrays.json. Retained per the project's provenance convention (superseded keys are renamed, never deleted). buildS() spreads arrays AFTER config, so the computed value already wins on key collision -- the rename makes that explicit rather than implicit. Basis was undocumented; recomputation on the 194-drive corpus moved every zone (0-20: 14.2 -> 28.0, 90-120: 4.3 -> 3.5 GTC/100km).",
 "engineOnDuration_superseded": [
  {
   "label": "City short (<5km)",
   "min": 6,
   "max": 212,
   "median": 48,
   "p10": 16,
   "p90": 118,
   "onFraction": 27,
   "segsPer10min": 2.9,
   "color": "#ef4444"
  },
  {
   "label": "City long (5-20km)",
   "min": 4,
   "max": 171,
   "median": 23,
   "p10": 11,
   "p90": 93,
   "onFraction": 28,
   "segsPer10min": 4,
   "color": "#f97316"
  },
  {
   "label": "Mixed (20-50km)",
   "min": 2,
   "max": 682,
   "median": 28,
   "p10": 7,
   "p90": 84,
   "onFraction": 41,
   "segsPer10min": 5.9,
   "color": "#eab308"
  },
  {
   "label": "Highway (>50km)",
   "min": 2,
   "max": 1447,
   "median": 24,
   "p10": 6,
   "p90": 102,
   "onFraction": 60,
   "segsPer10min": 7.8,
   "color": "#22c55e"
  }
 ],
 "engineOnDuration_superseded__note": "M57 (2026-07-27): superseded by the pipeline-computed key of the same name in summary_arrays.json. Retained per the project's provenance convention (superseded keys are renamed, never deleted). buildS() spreads arrays AFTER config, so the computed value already wins on key collision -- the rename makes that explicit rather than implicit. Basis was trip-DISTANCE buckets (<5km / 5-20km / 20-50km / >50km), which M21 retired in favour of time-weighted drive_type everywhere else in this study. Its urban/highway median relationship was also inverted relative to the data (shipped: city 48s vs highway 24s; measured: urban 21s vs highway 39s).",
 "regenCurve_superseded": [
  [
   5,
   6,
   0,
   5
  ],
  [
   10,
   13,
   4,
   30
  ],
  [
   20,
   26,
   15,
   57
  ],
  [
   30,
   39,
   39,
   100
  ],
  [
   40,
   52,
   52,
   100
  ],
  [
   50,
   65,
   65,
   100
  ],
  [
   60,
   78,
   78,
   100
  ],
  [
   65,
   85,
   80,
   94
  ],
  [
   70,
   91,
   80,
   88
  ],
  [
   80,
   104,
   80,
   77
  ],
  [
   90,
   117,
   80,
   68
  ],
  [
   100,
   130,
   80,
   61
  ],
  [
   110,
   143,
   80,
   56
  ],
  [
   120,
   156,
   80,
   51
  ],
  [
   130,
   169,
   80,
   47
  ],
  [
   140,
   182,
   80,
   44
  ]
 ],
 "regenCurve_superseded__note": "M60 (2026-07-27): retired from render. This 16-row [speed_kmh, available_kW, captured_kW, ceiling_pct] series drove three MODELLED curves on the 'R - Regenerative Energy Analysis' efficiency view: available regen power at an assumed -163 Nm motor torque, the same series clipped at an assumed 80 kW BMS charge limit, and the ratio of the two ('BMS power-ceiling %'). None of the three is measured: the -163 Nm regen torque and the 80 kW clamp are external assumptions this corpus does not verify, and the '100% below ~65 km/h' segment was a power-availability artefact that was repeatedly misread as recovered energy. The view now renders only the measured KE-recovery series (summary_arrays.regenCaptureMeasured). Retained here, not deleted, per the study's supersession convention; it is no longer referenced by the JSX.",
 "forwardNotes": {
  "_provenance": "Analyst notes 2026-07-20; max-SoC finding is pipeline-verifiable (raw trace of 20260719_154351.csv).",
  "maxSoCRecord": {
   "drive": "20260719_154351.csv (Jul 19 D1)",
   "socMaxPct": 88.0,
   "mechanism": "overcharge-prevention via motored-engine dissipation",
   "evidence": "Corpus SoC record 88.0%, standalone (next 84.5%). Unique in corpus: 105 engine-on samples at SoC>=85% run in a MOTORED (fuel-cut) mode -- intake MAP ~11-14 kPa deep vacuum, calc engine load ~3%, engine 3396 rpm median / 3756 max -- vs the FUELED generation mode (MAP ~105 kPa, SoC median ~62%). Battery current during these samples is net ~0 A (oscillating +-30 A): the near-full pack refuses sustained charge, so surplus regen at ~44 km/h is dissipated as engine pumping/friction loss with no fuel consumed. corr(SoC, engine rpm)=+0.68 among motored samples -- dissipation intensity scales with buffer fullness. Every other high-SoC drive (cap 80.5-84.5%) has 0 motored samples at SoC>=85. Interpretation: 88% is an ACTIVELY DEFENDED upper ceiling of the BMS operating window, symmetric to the ~43.5% lower bound (D4 same batch) held by engine-on generation.",
   "status": "CONFIRMED (raw-trace verified)"
  },
  "hillyWindowJul20_26": {
   "period": "2026-07-20 .. 2026-07-26",
   "note": "Hilly-terrain driving expected: opportunity for sustained high-load (climbs -> generator at high fueled output) AND sustained high-recuperation on descents (long downhill regen -> buffer driven to the 88% ceiling). Watch for (a) extended motored-dissipation episodes on descents -- tests whether the ceiling holds at 88% or the mode engages more aggressively; (b) 140+ km/h coverage remains a separate gap hills will not fill; (c) thermal: sustained climbs may push traction-motor/pack peaks above the current 45.5C pack-mean / 92C motor highs.",
   "status": "PARTIAL UPDATE (Jul20-23 of 7)",
   "observedJul20_21": "First 2 of 7 days in the watch window (12 drives, 321.2km). (a) SoC ceiling: no breach -- batch max soc_max 85.5% (Jul21 D3), below the 88.0% record; no motored-dissipation episodes flagged at ceiling in this batch. (b) 140+ km/h coverage: unchanged -- batch speed_max caps at 123km/h (Jul20 D3), so the sparse high-speed regime (68s cumulative, 5 drives, longest run 27s, pre-batch) gains no new data. (c) Thermal: EXCEEDED, not just approached -- Jul20 D3 (43.3km mixed-highway/rural, 24->22C ambient, max 123km/h) sets a new corpus ceiling of 45.8C pack-mean / 51.0C T1, surpassing the prior 45.5C/50.0C record (Jul18) by 0.3C/1.0C. Consistent with sustained high-speed running rather than ambient (24->22C, unremarkable) or terrain confirmation (day's highway/rural fraction, not verified hilly from OBD alone). 5 of the 7-day window remain uncollected as of this update.",
   "observedJul23": "Fourth of seven days. (a) SoC ceiling: no breach - batch max soc_max 83.0% (D2), 5.0pp below the 88.0% record; but three of seven drives (D1 79.5, D7 82.0, D2 83.0) sit at or above the M48 ~78-80% engagement knee, the densest clustering at the knee in the window so far. (b) 140+ km/h coverage: still unchanged - batch speed_max 84km/h and pct_highway 0.0 on all seven, so the sparse high-speed regime gains nothing for a fourth consecutive day. (c) Thermal: NOT approached - 41.0C pack-mean / 45.0C T1 (D7) run 4.8C / 6.0C below the Jul 20 ceilings, on a day whose ambient fell to 10C. (d) Descent recuperation: the first clear per-drive signature of the window. D3 and D7 draw 53.2% and 50.8% of pack charge from regeneration (96th / 94th percentile of clean corpus drives >3km), D3 with engine-on at only 17.9%. This is consistent with the expected sustained-descent behaviour, but is NOT independently confirmed as terrain - see m52BaroAudit. Ceiling defence confirmed on two drives by the M48 classifier: D2 78 motored seconds (all at SoC>=80) and D7 75s (57s defence), against zero on D1 at 79.5% -- see m52KneeCensus. Three of the seven window days remain uncollected."
  },
  "m45Audit": {
   "_provenance": "M45 (2026-07-19), logged retrospectively 2026-07-22. Narrative provenance only; all figures cited are pipeline-computed.",
   "scope": "Audit of the “What This Dataset Established” Conclusions section, whose items were still hand-typed narrative snapshots while their neighbours had already been rebound (item 11 at M38, Cross-Session Confirmations at M42). Six claims checked on the then-149-drive corpus; four stale or contradicted.",
   "item3_batteryDrawFloor": "“Battery draw floor 3.6 kWh/100km” rested on net_draw_per100km_corr — the metric M35 retired as a headline for the buffer-landing-artifact reason. Under the stated conditions the corpus showed net *charging* (negative), not a 3.6 floor. Rebased to gross throughput per 100 km and bound to S.batteryDrawGross.",
   "item5_shortTripWarmup": "“Engine never reaches 80°C on trips <5km” falsified outright: 30 of 67 sub-5km trips do, up to 91°C. Bound to S.shortTripWarmup.",
   "item10_lowestNetDraw": "“Lowest net battery draw 2.76 kWh/100km, Jun19 D2” beaten by >8 later drives on the retired net-draw basis alone, before the M35 basis change. Rebased to gross throughput.",
   "basisChange": "Per user direction, “battery draw” in items 3 and 10 moves from net SoC change to gross throughput (discharge + charge cycled through the cells) per 100 km — the M35 replacement metric, consistent with ‘Largest single-drive throughput’ in _records().",
   "notRecomputed": "Item 2's peak-current examples already existed correctly as three _records() rows and were merely referenced, not recomputed. Items 7 and 8 were spot-checked: item 8 (“~8.6km chain warm-up”) reproduces exactly and was left as-is; item 7 (the reset-window claim) was left untouched pending a session-adjacency derivation — CLOSED by M59 (2026-07-27), which performed that derivation and superseded the figure; the current statement is conclusions item 7.",
   "newFunctions": "Four Category-A functions added to compute_summary_arrays.py: _battery_draw_gross, _thermal_highway_band, _short_trip_warmup, _dated_batch_summary. Category A = drive_master-derivable, no raw CSV pass.",
   "openItem": "Item 7 remains outstanding as of M49; it is the last hand-typed claim in the section.",
   "item4_thermalCeiling_superseded": "“~49°C, Jun27 D7” superseded by the already-computed-but-unreferenced tPeakC/tPeakDrive (50.0°C, Jul18 D5). Bound to S.tPeakC / S.thermalHighwayBand.",
   "item4_thermalCeiling_superseded__note": "M56 (2026-07-26, audit F-05): RESOLVED and superseded. The action described here was completed — tPeakC/tPeakDrive are computed and bound. The note itself had gone stale: it names 50.0°C / Jul18 D5, but the corpus ceiling is now 51.0°C T1 / 45.8°C pack-mean on 20260720_165307.csv (Jul20 D3), already carried in summary_arrays.meta. Retained for audit trail only; do not treat as an open item."
  },
  "m46Census": {
   "_provenance": "M46 (2026-07-20), logged retrospectively 2026-07-22. Narrative provenance only.",
   "scope": "First census of motored-engine overcharge dissipation (arrays key: dissipationCensus).",
   "mechanism": "In the series-hybrid layout the ICE couples only to the generator, never the wheels. Near the top of the SoC buffer the pack can no longer accept surplus regen, so the VCM MOTORS the engine through the generator — spun UNFUELLED, throttle shut, deep intake vacuum, calc load ~0 — dumping the surplus as pumping and friction work. Physically distinct from FUELLED generation; the two modes separate cleanly on manifold pressure.",
   "classifier": "Expressed in boost because ‘Розрахунковий наддув’ is the slim-cached channel and is a linear transform of intake MAP (MAP ≈ 101·boost + 95.2 kPa, r=0.999 on 20260719_154351). MOTORED = eng_rpm>RPM_MIN and boost<BOOST_MOTORED (~MAP<25 kPa) and calc_load<LOAD_MAX; FUELLED = eng_rpm>RPM_MIN and boost>=BOOST_FUELLED (~MAP>=40 kPa).",
   "emits": "Per-mode SoC/boost/rpm medians; motored-sample count at the buffer ceiling (SoC>=CEIL_SOC) with net pack current there (the ‘pack refusing charge’ signature, ~0 A); corr(SoC, eng_rpm) among motored samples; the per-drive ceiling-defended set; and the SoC-record drive flagged for active motored defence.",
   "coverage": "Drives lacking the boost/load channels (early minimal-column logs) contribute nothing and are reported via nDrivesCovered.",
   "supersededBy": "M48. M46's CEIL_SOC=85 gate sat ABOVE the ~78–80% engagement knee and therefore classified most of the phenomenon as absent; M48 retains M46's classifier unchanged (so the censuses stay comparable) but re-bins incidence by each drive's own SoC ceiling and reports KNEE_SOC=80 alongside. M46 is retained as the authored record of the original two-drive framing."
  },
  "m47Audit": {
   "_provenance": "M47 (2026-07-21), logged retrospectively 2026-07-22. Documented inline in compute_drive_summary_v6.py; recorded here because it revises a standing workflow assumption.",
   "scope": "Batch-ingestion audit of the surgical ML-column restore-from-archive step applied to pre-existing drives after each corpus expansion.",
   "priorAssumption": "That the four ‘hard domain rule’ columns (f_mad, f_domain, f_domain_2p, ens_invalid) would show 0 diff on restore, being deterministic threshold logic rather than stochastic sklearn fits.",
   "finding": "On the Jul20–21 batch (n=155->167, +12 drives incl. one 159.5km high-throughput leg), a same-corpus repeat run on unchanged input flipped f_domain/f_mad/ens_invalid on ~10 of 155 rows — isolated to early-corpus drives lacking HV-current-sensor coverage (NaN residual_corr; 20260513_224232.csv-era files). f_domain_2p was unaffected.",
   "rootCause": "Not isolated to a specific line. Candidates: PYTHONHASHSEED-dependent iteration order feeding tiny float-summation differences in an upstream aggregation, surfaced only for these NaN-adjacent boundary rows. Flagged as UNRESOLVED, not closed.",
   "revisedGuidance": "“Should flip zero rows” becomes “flips zero rows in typical/small batches, but a handful of NaN-residual edge rows can jitter in larger batches”. Restore continues to be applied to all 16 ML/domain columns, archived values preferred over fresh recompute for pre-existing rows.",
   "observedSince": "Jul22 batch (n=167->173): all four deterministic columns flipped 0 rows, consistent with the revised ‘typical/small batch’ expectation."
  },
  "m48Audit": {
   "_provenance": "M48 audit 2026-07-22. All figures pipeline-computed; this block is narrative provenance only.",
   "scope": "Three-item audit: thermal-pattern currency, buffer-saturation dissipation, terrain-chart validity.",
   "thermalChart": {
    "defect": "xMax/yMax were hand-typed (170/50). Curve now runs to 180 min, so the final point rendered outside the plot frame; the 50 C roof had fallen below the 51 C corpus Sensor-1 peak. Both now derived.",
    "captionDrift": "Caption described a >40 min gate the pipeline never applied, and quoted a 41-42 C plateau (actual 38.3-38.9), ~9 C intake offset (actual ~11), 89% S1 dominance (sensorSummary: 88%), and a 48 C ceiling 3 C below the master-bound S.tPeakC used elsewhere in the same dashboard.",
    "compositionArtefact": "Per-bin drive counts now emitted (nDrives). Support decays 162 drives at 0 min to 2 at 180 min; the apparent second thermal rise past ~120 min is a change in which drives are averaged, not continued heating. Region shaded and captioned."
   },
   "lowSpeedDissipation": {
    "supersedes": "M46 incidence figure. Its ceilSoc=85% gate sat above the ~78-80% engagement knee and classified most of the phenomenon as absent.",
    "threshold": "Incidence 0-9% of drives below a 75% SoC ceiling, 100% in the 77.5-80% bin; median motored duration 0 s to 227 s across the knee. Spearman rho=0.64, p=2.7e-13, n=103.",
    "modeSplit": "CRITICAL: the motored signature has two causes. Ceiling defence (SoC>=knee) is dissipation; ordinary high-speed fuel-cut coasting is not. Pooling them inflates the energy budget with events that diverted nothing.",
    "negativeControl": "Fuel-cut coast measures the within-drive reference method's upward bias (9.3 kW where nothing can be dissipating). Bias-corrected excess 3.3 kW; first-principles pumping+friction model 6.1 kW is the independent lower bound. Published as a 6.1-12.6 kW range, never a point estimate.",
    "speedRegime": "Median 48 km/h, 95% below 70 km/h, only 3.1% inside the 80-120 km/h terrain gate -- the reason the mechanism went unobserved."
   },
   "terrainChart": {
    "gateWidened": "Second steady band at 40-70 km/h added, same |dv|<1 + 3 s streak rule. The 80-120 gate admitted only ~3% of high-relief driving time and zero seconds from five of the ten highest-elevation drives.",
    "finding": "Negative-torque (descent) time is 21.3% at 40-70 km/h vs 4.6% at 80-120 -- 4.6x higher. Coverage: 16.1% / 11.2% / 27.4% combined of gridded driving time.",
    "gradeLabelsWithheld": "Grade equivalents are NOT carried to the low band. They were calibrated against 80-120 km/h road load where aero drag is ~390 N vs ~120 N at 55 km/h, so the same torque implies a materially steeper gradient. A low-speed mapping needs its own validated road-load fit.",
    "captionDrift": "Panel percentages 86.2/8.4/1.4 were hand-typed against an actual 76.9/12.9/2.2; ACC overhead prose (8.1/3.2/5 Wh/100km) disagreed with the config values rendered in the panel directly above it (12.2/4.8/7.4). All now bound."
   },
   "retraction": "The claim 'atmospheric pressure across all routes held 97-100 kPa, implying only modest elevation change (~250 m) ... consistent with no sustained mountain-grade load' is FALSIFIED. Corpus span is 90-100 kPa = ~843 m, reaching ~955 m; the Jul 18-21 batch is genuinely mountain routes.",
   "terrainAttributionHonesty": "The mountain-road framing is plausible and partly supported but NOT established. Altitude predicts dissipation time only marginally (rho=0.22, p=0.031) and does NOT significantly predict the SoC ceiling (rho=0.14, p=0.176). Totals rest on a handful of drives; both group medians are zero. Barometric altimetry is a coarse envelope (1 kPa ~ 84 m, ~3 polls/drive). GPS/DEM elevation remains the outstanding measurement.",
   "cacheSchema": "SLIM_COLS gained the barometric channel; drive_raw_cache schema v2 -> v3, full rebuild ~23 s. Reverses the M46 note that declined a bump for MAP alone.",
   "tagNote": "M47 was already taken by the batch-ingestion ML-column audit in compute_drive_summary_v6.py; this work is M48."
  },
  "m49Ingestion": {
   "_provenance": "M49 (2026-07-22). Defect found and fixed during the Jul22 batch ingestion (n=167->173).",
   "defect": "analyze_bytes emitted no ‘date’ key at all. The filename-derived date was applied only at build_master_from_raw's call site via r.setdefault('date', d). The standing batch workflow calls analyze_bytes directly and appends to the existing master, so every drive ingested that way landed with date=NaN.",
   "impact": "Not cosmetic. ‘date’ is the regressor in _spread_trend and _powerfade_trend, both of which dropna(subset=['date']) — so new rows were silently excluded from the degradation and power-fade fits while corpus counts elsewhere reported them as included. It also froze meta.dateRange / meta.loggedDates / meta.daysSpan in summary_arrays.json at the last correctly-dated batch.",
   "observed": "Jul22 batch: spread-trend n_clean 150 vs 155 corrected, power-fade n_clean 87 vs 88 corrected, meta.dateRange stuck at ‘Jul 21’ on a corpus running to Jul 22. Reported trend point estimates moved (+0.027 -> +0.107 mV/month; +1.58 -> +1.61 mΩ/month), though neither crossed into significance.",
   "detection": "Caught only by an incidental null-count diff on summary_arrays.json (14 -> 21), not by any assertion. The failure mode is silent and plausible — the emitted report looked well-formed.",
   "fix": "Two deliberately redundant halves. (a) analyze_bytes now derives date/time_start from the filename, so all ingestion paths behave identically instead of correctness depending on the entry point used; a real parsed value from the log always wins over the filename-derived one. (b) _assert_dates() guard wired into postprocess_master raises on any NaN date or missing column, because (a) cannot cover a hand-assembled master.",
   "verification": "Fixed path re-ingests the 6 Jul22 drives with no manual patching and reproduces the delivered 173x151 master exactly (0 differing columns, null-aware compare). Guard confirmed to fire on both NaN-date and missing-column masters. build_master_from_raw's setdefault calls retained as no-ops."
  },
  "m52BaroAudit": {
   "_provenance": "M52 (2026-07-23 batch, ingested 2026-07-24). Audit finding; narrative provenance only.",
   "scope": "Feasibility of barometric terrain attribution, prompted by a user report of hilly driving in the Jul 23 batch.",
   "finding": "Exact census: the barometric PID is present in 112 of 180 drives and carries 588 non-null samples across 4,034,262 raw rows = 0.0146% of rows. Median 3 samples per drive, maximum 28 (on a 203k-row, 284km drive), minimum 1. Integer-quantised to 1 kPa, which at ~92 kPa is ~90 m per LSB.",
   "consequence": "Per-drive climb/descent profiling is not achievable. A first attempt in this session on Jul 23 D1 yielded 554 m climb / 271 m descent by interpolating 14 quantised samples across 78 minutes; that is an artefact of the interpolation, is retracted, and must not be cited. No such figure was ever emitted by the pipeline -- M48 correctly refused to compute one.",
   "corpusSpanCaveat": "The pooled corpus pressure range (89-100 kPa -> nominally 111-1081 m, ~970 m span) survives as a range statistic only if the extreme samples are trusted individually. It cannot be read as terrain span: synoptic sea-level pressure varies by roughly +/-2 kPa over the ~2.5-month corpus, which alone maps to ~+/-180 m. Elevation and weather are not separable in this channel, and no drive carries enough samples to difference them out within a session.",
   "recommendation": "Terrain must be inferred from the drivetrain (regen share of charge, pure-regen kWh/km, SoC band per km, engine-on fraction) or from an external DEM joined on the logged GPS. Latitude/Longitude are present in the Jul 23 logs and in most post-June drives, so a DEM join is the viable path if terrain is to become a reported variable. If barometric altitude is wanted directly, the logger PID poll list must be reconfigured to sample it at >=0.1 Hz.",
   "status": "OPEN - DEM join not attempted; sandbox network is restricted to package repositories.",
   "priorArt": "NOT a new discovery. M48 already flagged this channel as weak and emitted lowSpeedDissipation.relief with the correct caveat: ~1 kPa (~84 m) quantisation, polled ~3x per drive, bounding \"a route elevation ENVELOPE only -- not a time-resolved altitude or road-grade trace, and no substitute for GPS/DEM elevation\". The M48 characterisation is confirmed. This note (a) puts exact corpus-wide numbers on it and (b) adds one confound M48 did not state.",
   "newConfound": "The one thing M48 did not state: the pooled corpus pressure range (89-100 kPa, nominally ~970 m) conflates ELEVATION with WEATHER. Synoptic sea-level pressure varies by roughly +/-2 kPa over a 2.5-month corpus, which alone maps to ~+/-180 m of apparent altitude. With ~3 samples per drive there is no within-session baseline to difference the synoptic term out, so even the ENVELOPE interpretation retained by M48 carries an uncontrolled weather component. The envelope should be read as an upper bound on relief, not as relief."
  },
  "m52Determinism": {
   "_provenance": "M52 (2026-07-24). Resolves the M47 open issue.",
   "scope": "The M47 finding that ~10 of 155 pre-existing rows flipped f_domain / f_mad / ens_invalid on a same-corpus repeat run, logged as UNRESOLVED and attributed to possible PYTHONHASHSEED-dependent float-summation order.",
   "test": "postprocess_master run twice within one process on an identical 180-row master, and once each in separate processes under PYTHONHASHSEED=0 and PYTHONHASHSEED=999. All 16 ML/domain columns compared cell-by-cell using repr() equality (NaN-safe).",
   "result": "0 mismatched cells in every comparison, in-process and cross-process. The pipeline is bit-deterministic under hash-seed variation.",
   "rootCause": "The M47 flips were almost certainly an artefact of the audit comparison, not of the pipeline. Under pandas 3.0, Series.astype(str) preserves missing values as NaN rather than rendering them \"nan\", so a naive (a != b) diff on a flag column scores every NaN-containing row as a mismatch - NaN != NaN. This reproduces the exact M47 signature: flips confined to early-corpus drives lacking HV-current coverage, i.e. precisely the rows carrying NaN in those columns. The same bug was hit and corrected in this session before the M52 restore; the buggy comparator reported 15/10/0/10 flips on f_mad/f_domain/f_domain_2p/ens_invalid, the NaN-safe comparator 5/0/0/0.",
   "residual": "The 5 remaining f_mad flips are genuine and expected: f_mad thresholds on corpus-wide medians and MADs, so it is deterministic but corpus-dependent and legitimately recalibrates when 7 drives are added. Restore policy is unchanged - archived values still win for pre-existing rows, per M47.",
   "revisedGuidance": "M47 revised guidance (\"a handful of NaN-residual edge rows can jitter in larger batches\") is WITHDRAWN. The correct expectation is: deterministic columns flip only where a corpus-wide statistic legitimately moves. Any audit of frozen columns must use a NaN-safe comparator; astype(str) diffs are unsafe on pandas >= 3.0."
  },
  "m52Ingestion": {
   "_provenance": "M52 (2026-07-24). Jul 23 batch ingestion, n=173 -> 180.",
   "batch": "7 drives, 156.4km, 36.10 kWh gross throughput, GTC 17.1885, 3.68h. Corpus -> 180 drives / 4817.4km / 752.84 kWh / GTC 358.49. Dashboard odometer 40401 -> 40559 (+158km; 156.4km logged, 1.6km unlogged).",
   "m49Verification": "All 7 rows carry non-null date and time_start from analyze_bytes, and _assert_dates() passed inside postprocess_master. The M49 fix holds on a second independent batch.",
   "offsetDrift": "Current-sensor offset recalibrated on the expanded corpus: v5 single-pass -0.4043 A, M24 two-pass -0.4032 A (1 pass, 3 domain-excluded drives). Continuous-correction columns recalibrate by design; the 16 ML/domain columns were restored from archive and MD5-validated byte-exact on all 173 pre-existing rows.",
   "trends": "spread_trend_v2 slope +0.144 mV/month, bootstrap CI95 [-0.669, +0.705], P(slope>0)=0.647, n_clean=160. Power fade (vreg basis, T-controlled) +0.772 mohm/month, CI95 [-1.981, +3.714], P=0.719, n_clean=92. Both remain non-significant; the spread CI has tightened substantially from the previously reported [-1.79, +0.73]."
  },
  "m52KneeCensus": {
   "_provenance": "M52 (2026-07-24). Per-drive re-run of the M48 low-speed dissipation classifier on the Jul 23 batch, params unchanged (RPM_MIN 2000, BOOST_MOTORED -0.70, LOAD_MAX 8.0, KNEE_SOC 80, MIN_EPISODE_S 5).",
   "result": "Three drives sat at or above the ~78-80% knee. Engagement was sharply bimodal: D2 (soc_max 83.0) logged 78 motored seconds, ALL at SoC>=80 -- pure ceiling defence, 4 episodes >=5s, longest 47s, median 53 km/h / 2894 rpm / -0.72 bar. D7 (soc_max 82.0) logged 75 motored seconds, 57s ceiling defence + 18s fuel-cut coast, 5 episodes, longest 30s, median 52 km/h / 2839 rpm / -0.75 bar. D1 (soc_max 79.5) logged ZERO motored seconds despite sitting on the knee. D3-D6 (soc_max 70.5-75.0) logged zero, as expected below it.",
   "interpretation": "The D1 null at 79.5% against 75-78s at 82-83% is a clean negative case at the top of the 77.5-80 bin and tightens the engagement point toward 80% rather than 78%. It is a single drive and does not by itself move the reported knee, but it is the sharpest within-session contrast the corpus has: same day, same vehicle, same B mode, 2.5pp of SoC ceiling separating 0s from 78s.",
   "terrainCrossCheck": "The highest-regen drive of the batch, D3 (53.2% of charge from regen, engine-on 17.9%), peaked at only 74.0% SoC and logged zero motoring -- its descent energy was absorbed by the buffer without reaching the ceiling. Sustained descent and ceiling defence are therefore NOT interchangeable evidence: recuperation volume alone does not imply saturation, which depends on the SoC the descent starts from.",
   "speedRegime": "Both engaged drives sit at 52-53 km/h median motored speed, consistent with M48's low-speed characterisation (corpus median 49 km/h, 95% below 70) and with the 80-120 km/h terrain gate never having seen this process."
  },
  "m53EvTraction": {
   "_provenance": "M53 (2026-07-24). New per-drive ev_* block in compute_drive_summary_v6._ev_metrics (called from analyze_bytes alongside _vsag_metrics, so the v5 byte-compat guarantee on _v5_analyze_bytes is untouched) + evTraction in compute_summary_arrays._ev_traction (category_A, master-only, no raw pass and no SLIM_COLS change) + the EvTraction component on the Distribution tab. Tag is M53: M50/M51/M52 were already taken.",
   "question": "How much of the road is covered with the ICE not turning, and what is the longest single electric run? Neither was quantified: engine_on_pct gave a time fraction per drive but no distance, no run structure and no maximum.",
   "definition": "EV state := eng_rpm <= 400 (the SAME threshold engine_on_pct uses, so the two are complementary by construction) with the vehicle moving. A run is a maximally contiguous engine-off interval; standstill inside a run does not end it, an engine start does. The M46/M48 motored-unfuelled state burns no fuel but counts here as engine ON -- this is deliberately the conservative reading of 'electric'; a zero-fuel variant would be strictly larger.",
   "method": "Distance integrated on a 1 Hz grid. Per-row .diff() is invalid on this logger (sparse PID update rate makes consecutive-row speed deltas identically zero). Integrated distance is validated per drive against the odometer delta (ev_dist_scale_k); corpus ratio 1.013 +/- 0.040, residual = odometer 0.1 km quantisation + speedometer bias. ev_dist_km is reported on the odometer scale so it sums consistently with distance_km. Energy closure independently checked: rho(dSoC x 2.1 kWh, integrated net kWh) = 0.979.",
   "result": "135 of 180 drives pass the per-drive gates; 131 after ens_outlier_v2. On that subset: 1405.1 km of 4540.4 km engine-off = 30.9% of distance but 50.7% of time (electric running concentrates at low speed). By class, median engine-off share of distance: urban 51.3% (IQR 42.4-60.3), mixed 42.4%, mixed_highway 29.1%, highway 17.6%. Longest single engine-off run 5.16 km / 312 s / 60 km/h mean / 76 km/h peak (Jul23 D3, 20260723_173055.csv).",
   "finding": "Run LENGTH is near-invariant across drive type (class medians 0.23-0.41 km); what drive type modulates is how OFTEN an electric window opens (3.1 runs/10 km on highway to 10.0 on urban). The distribution is steep: 68.7% of 2995 runs are under 0.5 km, only 0.5% exceed 3 km.",
   "bufferLimit": "Buffer-limit cross-check (M77 2026-07-31 reframing of the M53 reading). rangeKm is the UNASSISTED window budget: usable window (p05 soc_min 44.5% -> p95 soc_max 82.0% = 37.5 pp) x CAP_KWH = 0.79 kWh, divided by the pooled unassisted specific consumption 15.7 kWh/100 km (an exact ratio of summed accumulators over 340.7 km / 53.53 kWh of runs whose regen stayed below 20% of throughput) = 5.01 km. That is an UPPER BOUND on unassisted range spent end-to-end with zero regen, NOT a per-run prediction: no single run traverses the whole corpus SoC window. The original M53 reading 'predicted ~ observed (4.95 vs 5.16 km) => ENERGY-LIMITED BY THE BUFFER, not a controller threshold' is WITHDRAWN. It paired the unassisted budget with the regen-assisted runMax (5.16 km, Jul23 D3), whose OWN unassisted content is only 0.57 km (runMax.unassistedKm) -- the run is ~89% regen-carried -- so the near-match was a coincidence between incommensurable quantities. The apples-to-apples comparison is the longest genuinely-unassisted run, 2.65 km (runMaxUnassistedKm) = 52.9% of the budget (bufferLimit.budgetFractionPct): the observed unassisted ceiling reaches only about half the window. No limiting mechanism is now asserted from this cross-check. The former supporting line 'runs terminate at soc_end median 64-65.5%, i.e. on power demand not a floor' is dropped because that figure was drive-level soc_end, not per-run run-termination SoC, which the master does not carry; a per-run test is M100-class raw-pass work.",
   "caveat": "Two upward biases are acknowledged, not corrected: the +/-3 s channel alignment and the 3 s state debounce both bias engine-off upward, so every ev_* distance and time figure is an UPPER BOUND (consistent with the standing merge_asof caveat on engine-off fraction). Separately, runs at the top of the distribution recover 30-50% of throughput as regen mid-run, so the 5.16 km observed maximum is NOT a buffer-drain range; the longest genuinely unassisted run is 2.65 km (ev_nr_run_max_km). Both figures are emitted and the dashboard shows both.",
   "terrainNotAttributed": "The long runs are consistent with sustained descent but this is NOT independently confirmed. The barometric PID is 1 kPa (~83 m) quantised, which cannot resolve run-scale gradient -- independently reproduced here, consistent with forwardNotes.m52BaroAudit. Spearman rho(run distance, barometric dh) = -0.06 on the 372 runs with baro coverage, i.e. no usable signal. No terrain attribution is made.",
   "integrity": "Merge-only population: ev_* were computed and joined onto the existing master rather than re-running the full pipeline, so the 16 ML/domain columns were never recomputed and needed no surgical restore. The 151 pre-existing master columns are MD5-identical before and after. Regenerating summary_arrays.json reproduced all 58 pre-existing keys byte-stable; evTraction is the only addition.",
   "openItems": "(a) A zero-fuel variant (engine-off OR motored-unfuelled) would be the natural companion metric for a fuel-consumption argument and is not yet emitted. (b) EV_REGEN_POOR=0.20 and EV_NR_MIN_KM=0.3 are unswept choices; the buffer-limit figure's sensitivity to them is untested. (c) The gates cost 45 of 180 drives, mostly on engine-poll rate; a coarser-poll fallback estimator has not been attempted."
  },
  "m54Ingestion": {
   "_provenance": "M54 (2026-07-24). Jul 24 batch ingestion, n=180 -> 185.",
   "batch": "5 drives, 92.5km, 22.28 kWh gross throughput, GTC 10.61, 2.54h. All urban, all ens_outlier_v2-clean. Two sub-2km micro-legs + three 27-33km legs.",
   "corpus": "185 drives, 4909.9km, 775.11 kWh gross, GTC 369.10, 2026-05-11 -> 2026-07-24.",
   "procedure": "Incremental append: analyze_bytes on the 5 new files only (rainflow + statsmodels reinstalled in-env for rf_* and MixedLM trend reports); existing 180 rows' base columns preserved byte-exact from stored master (no raw re-run, avoiding the M52-documented merge_asof nondeterminism); postprocess_master regenerated all 35 corpus-derived columns across 185 rows. Base-column invariance on the 180 existing rows verified (only NaN-representation artifacts on drive_type/sign_check for sensor-sparse early drives).",
   "recalibration": "M24 two-pass offset -0.414 -> -0.4008 A (intended drift with corpus growth). Continuous-correction columns (I_offset_A_applied, corrected energy, adjusted spread) recalibrated as designed.",
   "findings": "Regen share of charge rises monotonically with leg length on the substantive legs (D3 35.9% -> D4 50.4% -> D5 51.2%), engine-on fraction falls inversely (44.9 -> 35.1 -> 32.9%). D2/D5 net-negative corrected draw (-8.38, -1.02 kWh/100km) = generator over-topping the buffer on short/low-load legs. All three long legs clip the M46 ~79-81% ceiling knee. deficit_80_120_valid False for all (zero highway).",
   "odometer": "Dashboard reading 40680 km as of 2026-07-24 (external ground truth; +121 km over the 40559 Jul-23 reading vs 92.5 km logged - the ~28.5 km gap is untracked/logger-off driving, as expected; odometerKm is not OBD-derivable)."
  },
  "m55Ingestion": {
   "_provenance": "M55 (2026-07-26). Jul 26 batch ingestion, n=190 -> 194.",
   "batch": "4 drives, 690.7km, 79.56 kWh gross throughput, GTC 37.89, 9.01h. All k3 highway_like, all ens_outlier_v2-clean. Corpus second-largest day by distance.",
   "corpus": "194 drives, 5823.5km, 894.39 kWh gross, GTC 425.90, 2026-05-11 -> 2026-07-26. Dashboard odometer 41601 km as of 2026-07-26.",
   "procedure": "Incremental append per standing workflow: analyze_bytes on the 4 new files only (rainflow + statsmodels reinstalled in-env); concat + sort on (date, time_start); postprocess_master regenerated all corpus-derived columns across 194 rows; the 16 ML/domain frozen columns restored from the stored master for the 190 pre-existing rows. MD5 byte-exactness verified on all 146 non-frozen, non-recomputed pre-existing columns: 146/146 identical.",
   "frozenRestore": "Fresh-vs-archived diff before restore: 11 of 16 columns differed. iso_score (175/190 rows) and lof_score (180/190) shifted as expected - these are continuous sklearn scores refit on n=194 rather than n=190, so movement is a genuine refit, not nondeterminism. Boolean flags moved on 1-3 rows each (drive_cluster_k3 1, iso_outlier 1, f_iso 2, f_lof 1, f_mad 3, ens_outlier 2, f_iso_i 1, f_lof_i 3, f_mad_i 1), consistent with the M47 finding that NaN-residual edge rows can jitter. Archived values retained throughout.",
   "recalibration": "M24 two-pass offset -0.4032 -> -0.4125 A (v5 single-pass -0.4134 A), 1 pass, 3 domain-excluded drives. Spread trend (OLS) +0.349 mV/month, CI95 [-0.397, +0.880], P(slope>0)=0.835, n_clean=175. Power-fade trend +0.691 mOhm/month (T-controlled), CI95 [-1.779, +3.481], P(slope>0)=0.706, n_clean=102, R_median 122.1 mOhm. Both remain statistically indistinguishable from zero; report the CI, never the point estimate."
  },
  "m55HighSpeed": {
   "_provenance": "M55 (2026-07-26). Sustained high-speed regime census - partially resolves the standing _highspeed_census open item.",
   "coverage": "All figures below bind to the pipeline-computed highSpeedCensus key (not hand-typed). The Jul 26 batch roughly doubles every high-speed band. 130+ km/h: 545s/13 drives -> 959s/15 drives, longest streak 97s (Jul16 D2) -> 115s (Jul26 D2). 140+: 114s/6 drives -> 229s/8 drives, longest streak 46s -> 53s (Jul26 D2). 150+: 20s/1 drive -> 73s/3 drives, longest streak 20s -> 24s (Jul26 D3) - this band was previously a single-drive anecdote and is now a three-drive sample, the largest relative gain in the batch. 160+ is unchanged at 11s/1 drive (Jul14 D4, the sole 170 km/h limiter run). Two Jul 26 legs reached 157 km/h.",
   "finding": "Independent pooled cross-check over the >=140 km/h seconds (ad-hoc 1s-resampled pass over 7 raw logs, n=211s - deliberately narrower than the pipeline census, which is the canonical coverage figure): the pack is NET CHARGING at these speeds, not discharging. Mean pack power -3.97 kW under the discharge-positive convention, bootstrap 95% CI [-6.45, -1.57] kW over 4000 resamples, P(mean discharge > 0) = 0.001. Instantaneous sign oscillates - 46.4% of seconds are net-discharging, p05 -40.0 / p95 +21.4 kW - but the time-mean is unambiguously replenishing. The generator therefore meets full traction demand at 140-157 km/h and retains surplus to refill the buffer.",
   "headroom": "nearLimiter is anchored on the unchanged Jul14 D4 limiter run and its headroom figures are therefore unmoved by this batch: loadHeadroomPp 13.4, boostHeadroomBar 0.38, corpus ceiling boostMax 1.53 bar over 271 samples / 31 drives. The new sustained data is consistent rather than corrective: boost over the pooled >=140 km/h seconds runs median 0.15 / p95 1.18 / max 1.31 bar against 1.50 bar seen on the same drives at lower speed, and generator rpm runs median 3697 / p95 4593 / max 4621. Both corroborate M42: the 170 km/h limiter is NOT an electrical-architecture or generator-saturation limit. saturTotalS remains 0.0 across 184 covered drives.",
   "caveats": "Coverage is materially better but still thin in absolute terms: 229s total above 140 km/h and a 53s longest unbroken hold, so true multi-minute steady-state cruise at 140+ remains uncaptured and the 160+ band is still a single 11s observation. Per-speed-bin power estimates inside the 140-150 and 150-175 bins rest on 6-45s per drive and must NOT be reported as bin-level point estimates. The _highspeed_census open item stays OPEN at reduced priority: the qualitative conclusion (no generator saturation at vmax) is now well supported by both the census and the pooled power balance; the quantitative steady-state balance at 150+ km/h is not yet resolvable."
  },
  "m80Ingestion": {
   "_provenance": "M80 (2026-08-02). Aug 02 batch ingestion, n=195 -> 197.",
   "batch": "2 drives, 7.0km, 2.16 kWh gross throughput, GTC 1.027, FCE 0.514, 0.19h. Both short urban morning commutes (drive_type=urban, k3=urban_like), sign_check ok, both ens_outlier_v2-clean. Ambient +18C. Corpus -> 197 drives / 5854.6km / 900.56 kWh gross / GTC 428.84 / FCE 214.42 / 2026-05-11 -> 2026-08-02. Dashboard odometer 41703 km as of 2026-08-02.",
   "offsetUpdate": "M24 two-pass global current-sensor offset -0.4130 A (195-drive) -> -0.4096 A (197-drive); +0.0034 A magnitude shift propagates to offset-corrected energy columns (net_draw_*_corr2p max |delta| 0.02 kWh/100km) and _adj cell-spread (<=0.2 mV on <=171 rows, rounding-boundary). Per-drive intrinsic metrics (distance, throughput, GTC, drive_type, raw spreads) unchanged on all 195 pre-existing rows.",
   "frozenMlRestore": "Standing surgical restore applied: all 16 frozen ML/domain columns (drive_cluster_k3, iso_*, lof_*, f_iso/f_lof/f_mad/f_domain, ens_outlier, f_*_i, ens_invalid/extreme/outlier_v2, f_domain_2p) restored from archive for the 195 pre-existing rows; frozen-block MD5 byte-exact (2012aa0c...). The 197-row M23 refit's borderline reshuffle (fresh ens_outlier_v2 flagged 10 vs frozen 9; 3 newly/7 unflagged vs v5 on NaN-residual edge rows per M47) discarded in favour of frozen archive values. The two new rows carry fresh (non-outlier) classifications only.",
   "aug01Reconciliation": "Housekeeping: 20260801_180617.csv (Aug 01, 194 -> 195, 24.1km) was ingested into drive_master + summary_arrays + dashboard prior to this session (meta.totalDrives already 195, dateRange to Aug 01, offset2pA -0.413) but no ingestion provenance note had been recorded; m55Ingestion (n=190->194, 2026-07-26) was the last text note. Verified fully computed on the dashboard as of this session. m55Ingestion corpus-summary text retained as-authored (describes the 190->194 batch) and is not rewritten."
  },
  "m81Ingestion": {
   "_provenance": "M81 (2026-08-02). Aug 02 afternoon/evening batch ingestion, n=197 -> 203.",
   "batch": "6 drives, 221.9km, 35.4077 kWh gross throughput, GTC 16.8609, FCE 8.4304, 3.749h. Mix of one dominant highway leg (D3 of the day, 158.1km, k3 highway_like) and five short-to-medium urban/mixed legs (7.9-22.2km); all six sign_check ok, all six ens_outlier_v2-clean. Ambient 34C midday falling to 27C by 21:34, closing an 18C intraday range together with the two already-ingested morning legs (18C) - a new corpus record for single-day ambient swing (previous: Jul 18, 14C). Corpus -> 203 drives / 6076.5km / 935.97 kWh gross / GTC 445.699 / FCE 222.849 / 2026-05-11 -> 2026-08-02. Dashboard odometer 41927 km as of 2026-08-02.",
   "offsetUpdate": "M24 two-pass global current-sensor offset -0.4096 A (197-drive) -> -0.4125 A (203-drive); +0.0029 A magnitude shift propagates to offset-corrected energy columns (net_draw_*_corr2p max |delta| 0.0044 kWh on 197 pre-existing rows) and _adj cell-spread. Per-drive intrinsic metrics (distance, throughput, GTC, drive_type, raw spreads) unchanged on all 197 pre-existing rows.",
   "frozenMlRestore": "Standing surgical restore applied: all 16 frozen ML/domain columns (drive_cluster_k3, iso_*, lof_*, f_iso/f_lof/f_mad/f_domain, ens_outlier, f_*_i, ens_invalid/extreme/outlier_v2, f_domain_2p) restored from the 197-row archive for the 197 pre-existing rows; frozen-block MD5 byte-exact (2b8ef3c7...). Pre-restoration diff check showed iso_score/lof_score differed on ~92-95% of pre-existing rows (expected sklearn nondeterminism on IsolationForest/LOF refit); zero diffs remained after restoration. ens_outlier_v2 count on the 197 pre-existing rows held at 9 (unchanged from archive); none of the 6 new drives flagged as outliers."
  }
 },
 "_auditRemediation_M56": {
  "date": "2026-07-26",
  "basis": "Deep Methodology Audit 2026-07-26 (194 drives)",
  "implemented": [
   "F-01 threshold reframed as SCENARIO_THRESHOLD_GTC (unverified, non-EOL)",
   "F-04 observed logged mix carried as explicit scenario; \"realistic blend\" -> \"selected blend\"",
   "F-05 stale literals retired from config and JSX; live values bound to pipeline",
   "F-08 schema migration efc -> gtc with deprecated alias",
   "F-09 constant provenance/uncertainty registry",
   "F-13 detector contamination sensitivity sweep published",
   "F-18 explicit eligibility/denominator matrix per metric family",
   "F-19/F-02 raw-corpus manifest with hashes, PID coverage and library versions",
   "F-03 determinism proof: canonical exclusion set exactly reproducible",
   "4.3 day-cluster bootstrap CI on the M24 current offset"
  ],
  "deferred": [
   "P1-6 controlled capacity/HPPC reference campaign (requires vehicle test protocol)",
   "P1-7 winter logging (requires calendar time)",
   "F-10 80% SOH estimate - not identifiable without a capacity baseline",
   "F-11 calendar-aging model demoted to exploratory appendix pending parked pack T/SoC",
   "P2 multi-vehicle replication"
  ]
 },
 "_m62LedgerReconciliation": {
  "tag": "M62",
  "date": "2026-07-28",
  "basis": "summary_arrays.sessionLedgerAudit (standing check, regenerates each build)",
  "fixes": [
   "sessions/Jun 12: drives 1 -> 3",
   "sessions/Jun 14: drives 2 -> 1",
   "sessions/Jul 14: 4/19.9 -> 9/65.9 (+note)",
   "sessionGroups/Jun 9-14: drives 17 -> 18",
   "sessionGroups/Jul 14: 4/19.9 -> 9/65.9 (+note)",
   "sessions: INSERTED missing \"Jul 15\" row (2 / 83.2 km)"
  ],
  "leftAlone": [
   "May 23+31",
   "Jun 20 AM",
   "Jun 20 PM"
  ],
  "leftAloneReason": "Non-date groupings that the reconciler cannot resolve to a date range. They are legitimate ways to group drives, not errors; auto-\"correcting\" them would destroy intent. They are reported as unresolvedNames so they stay visible.",
  "historicalRowsUntouched": "sessionGroup notes that record \"corpus now N drives\" are provenance of the batch they describe (167->173->180->185->190) and were NOT rewritten to the current 194."
 }
}
```
### config — removed nested subkeys
```json
{
 "dModeEstimate": {
  "_superseded": {
   "note": "M77: assumption-era values, retained per the supersession convention (never deleted)",
   "d_capture_pct": 57,
   "d_regen_kwh": 15.48,
   "extra_engine_kwh": 11.16,
   "net_delta_per100": 0.361,
   "delta_pct": 6.6,
   "net_b_advantage_wh100": 354,
   "assumed_ratios": {
    "terrain": 0.55,
    "hard_brake": 0.7,
    "gentle_liftoff": 0.3
   }
  },
  "_superseded_M77": {
   "note": "M77 values, superseded by M80 when the terrain/descent D/B ratio was measured (0.55 assumed -> 0.90 measured).",
   "d_capture_pct": 67,
   "d_capture_pct_band": [
    62,
    74
   ],
   "d_regen_kwh": 18.16,
   "d_regen_decel_kwh": 11.03,
   "d_regen_terrain_kwh": 7.13,
   "extra_engine_kwh": 8.62,
   "net_delta_per100": 0.279,
   "delta_pct": 5.1,
   "net_b_advantage_wh100": 272,
   "terrain_ratio_assumed": 0.55,
   "measured_ratios_DoverB": {
    "gentle_lt005g": 0.76,
    "moderate_005_010g": 0.8,
    "hard_gt010g": 0.75,
    "ceiling_p999": 1.0
   }
  }
 },
 "sessionGroups[4]._supersededNote_M60": "M60 (2026-07-27). Original rendered note: 'Short city errands; confirmed the highway->city SoC-band reset within ~44 hours.' Superseded by M59, which showed these drives could not bound a 44 h window (already 50-97 h past the last highway session) and derived a persistence of roughly 6 h. Text corrected rather than deleted-in-place because this note renders on the Overview tab and was the last surviving assertion of the retired figure; the old wording is preserved here only, off-screen, per the study's supersession convention.",
 "riskUpdates[2]._superseded": "M42 (2026-07-17): superseded by the computed riskDischargeShare array (matched on factor name; arrays win). M57 (2026-07-27): the row's original hand-authored detail text has been REMOVED rather than retained. It asserted a 'series-only architectural ceiling' at 120+ km/h -- a reading M41 falsified (sustained-saturation gate returns 0.0 s corpus-wide) and M42 falsified again at the limiter itself (generator still holding load and boost reserve). Because this object is a config row it was being read by future editors as an authored claim even though it never rendered. Its figures (n=35 valid, mean 49.4%, window May23-Jul13) were in any case a pre-138-drive snapshot. The correct current statement is in riskDischargeShare and in mountainPattern (M57)."
}
```
### config — session-note tails
```json
[
 {
  "idx": 27,
  "session": "session[27]",
  "tail": "—— M62 (2026-07-28, ledger reconciliation): this narrative describes D1–D4 only. Five further Jul-14 drives were ingested afterwards without this row being updated, so the count/km above previously read 4 / 19.9 km against a master holding 9 / 65.9 km. The undocumented remainder (D5–D9, 14:59–17:02) is 5 urban legs totalling 46.0 km / 1.19 h / GTC 4.9944: 3.9, 17.6, 15.7, 5.5 and 3.3 km, speed max 93 km/h, SoC bands 11.0–29.0 pp, engine-on 26.4–58.3%, pack-mean peak climbing 34.8→41.5°C across the afternoon. All five are ens_outlier_v2-clean. The earlier claim that this session “closes the observation window at Jul 14” stands for the window, not for the drive count."
 }
]
```
### config — sessions[28] whole-note reconciliation (deferred; text archived)
```json
{
 "idx": 28,
 "note": "M62 (2026-07-28, ledger reconciliation): this day had NO session row at all — two drives totalling 83.2 km were ingested and reachable in every aggregate, yet absent from the session ledger, which is why sessions summed to 186 drives against a 194-drive master. Reconstructed from drive_master.csv. D1 (16:07, 40.2 km mixed, 55.1 min): SoC 52.5→65.5% (band 27.0 pp), speed max 137 km/h, engine-on 41.3%, regen 22.9% of charge, pack-mean peak 35.5°C, net draw −0.63 kWh/100km corr2p, GTC 3.4406; 80–120 band 151.5 s — clears the M14 120 s gate at 31.4% deficit. D2 (19:43, 43.0 km mixed, 66.3 min): SoC 62.5→62.5% (band 26.5 pp), speed max 117 km/h, engine-on 34.9%, regen 21.2%, pack-mean peak 38.8°C, net draw +0.04 kWh/100km corr2p, GTC 3.6716; band 173.9 s at 41.7% deficit, also M14-valid. Both ens_outlier_v2-clean. Both were already contributing to the deficit aggregate and every corpus total — only the narrative ledger omitted them."
}
```
### config — original `_m62Terminology.notSwept`
```json
"Keys prefixed \"_\" (historical audit records such as _auditRemediation_M56) are left verbatim: they record what was written at the time and rewriting them would falsify provenance."
```
### arrays — removed
```json
{
 "meta.efcSum_superseded": 471.8
}
```
### jsx — removed blocks
```json
{
 "jsx_archived_M15": "          <div style={{padding:10,background:\"#f1f5f9\",borderRadius:8,marginBottom:10,fontSize:11,color:\"#374151\",lineHeight:1.6,border:\"1px solid #e2e8f0\"}}>\n            <strong style={{color:\"#0f172a\"}}>M15 deconfounding — archived v4 result, superseded by M19 below (figures are a 93-drive snapshot, not current):</strong> the raw loaded-cell-spread trend (+0.61 mV/month, n=93) looked like a mild uptrend — a naive read would flag possible divergence. Regressing spread_p95 on pack temperature and peak discharge current (spread_p95 = 13.66 + 0.053·T_pack + 0.064·I_peak) and re-evaluating the trend at fixed reference conditions (25°C, 99.4A median peak current) <strong style={{color:\"#22c55e\"}}>flips the sign to −0.39 mV/month</strong>. Neither slope is statistically significant (p&gt;0.5), but the flip confirms the raw uptrend was a confound from summer heat and heavier summer loads, not real degradation — the deconfounded (adjusted) column is the correct one to trend going forward, not the raw p95. <em>M57: retained deliberately as the authored record of the v4 deconfounding argument, whose <strong>logic</strong> still stands; its coefficients are not re-estimated on the current corpus (the raw slope has since moved with the added summer data, which is exactly the confound this paragraph identifies). Quote M19 below, never these numbers.</em>\n          </div>",
 "jsx_M56_remediation_para": "<p style={{marginTop:14,paddingTop:10,borderTop:\"1px solid #e2e8f0\"}}><strong style={{color:\"#ef4444\"}}>M56 (2026-07-26) — external methodology audit, remediation record.</strong> An independent deep audit of this pipeline was completed on 26 Jul 2026, against a corpus of 194 drives <em>as it stood on that date</em> (a fixed audit scope, not a live figure — it happens to coincide with the current {S.totalDrives}-drive corpus). Its headline totals were verified to reproduce exactly from drive_master.csv. The items below record what was changed in response; the full finding register is carried in summary_config._auditRemediation_M56. {/* M60 (2026-07-27): reviewed for removal and RETAINED. This paragraph is the anchor for the seven F-numbered remediation paragraphs that follow it (F-01, F-04, F-03, F-18, §4.3, F-13, F-02/F-19, F-09) and the only pointer to the finding register in the config; deleting it would orphan those identifiers and strip the provenance from the threshold-reframing and scenario-labelling decisions that the Lifespan section now depends on. Only its scope wording was clarified, because \"194 drives\" read as a live count. */}</p>"
}
```

---

## M95 (2026-08-07) — `efc` semantic-trap removal (audit "efc master alias")

Verified the `efc` column was **byte-identical to `gtc`** (max|efc−gtc| = 0.0; both sum to 471.8 = GTC, distinct from `fce`=235.9 and `rf_efc`=257.5). So this was a redundant alias, not a rename — a rename would have collided with the existing live `gtc` column.

**Changes (coupled — apply together):**
- `drive_master.csv`: dropped the redundant `efc` column (195→**181** cols after M94+M95; 214 rows unchanged; `gtc.sum()`=471.8 preserved).
- `compute_drive_summary_v6.py`: removed the alias write `r['efc']=r['gtc']`; repointed the IsolationForest feature matrices `en_cols`/`en_corr` `'efc'`→`'gtc'` (values identical ⇒ anomaly scores byte-unchanged); repointed `feats['efc_per100km']` source `s['efc']`→`s['gtc']` (feature name kept to preserve the frozen ML-column set).
- `compute_summary_arrays.py`: repointed all 7 reads to `dm['gtc']`/`g['gtc']`/`cold['gtc']`/`warm['gtc']`; renamed the internal derived column `efc_per100`→`gtc_per100` (self-contained, consumer at the CLASS_ORDER loop updated); **removed** the deprecated `efcSum` and `efcSum_superseded` emissions (the latter would otherwise regenerate and trip the M94 gate); `gtcSum` stays canonical.
- `summary_arrays.json`: removed the now-dead `meta.efcSum` alias (the JSX `gtcSum ?? efcSum` / `S.gtcSum ?? S.efcSum` fallbacks are left inert — `gtcSum` is always emitted, so they never fire and the dashboard still renders 471.8).

**Validated:** count-asserted replacements (each pattern replaced the exact expected number of times); `py_compile` on both pipeline files; numerical-invariance proof that `gtcSum`, all `*_per100`, and per-class intensity are identical under the repoint; `efc` confirmed absent from every payload; full Babel build + REQUIRED_BLOCKS + M94 stale-gate pass; jsdom mount PASS with GTC total = 471.8.

**Not covered here (external):** any consumer outside the controlled artefacts — notably the article (`E-Power стаття`) — that reads an `efc` column must switch to `gtc`. `fce` (standard EFC) and `rf_efc` (rainflow) are untouched.

---

## M97 (2026-08-07) — corpus provenance: snapshot manifest, NOT a freeze (audit P0-01)

The corpus is longitudinal and continues to grow, so freezing it (audit's literal P0-01 recommendation)
is inappropriate. The audit's underlying *reproducibility* need is met instead by an **append-only
snapshot manifest** (`corpus_manifest.py` → `raw_manifest.json`): each pipeline run stamps a
`snapshotId` (date + corpus hash) and records, per drive, SHA-256 + actual raw row count + a cross-check
against the master's recorded `n_raw_rows`. A published figure cites its snapshotId; the corpus keeps
growing.

The manifest also **detects the P0-01 defect class** (a master row built from a different-length raw
file than the one on disk — the `ROW_MISMATCH` status). Running it on the current corpus:
**214/214 master rows match their raw files exactly, 0 row-mismatches, 0 missing** — i.e. the two
shortened sessions the audit reported (`20260612_152740`, `20260726_172244`) were an artifact of the
audit's supplied ZIP export, not a live defect here. The prior `raw_manifest.json` was itself stale
(206-file snapshot); it is now regenerated at 214 with per-file SHA-256 and the integrity block.

Recommended: run `corpus_manifest.py` as the final step of the compact ingestion protocol so every
release carries a current snapshotId and fails loud on any future ROW_MISMATCH.

---

## M98 (2026-08-07) — event-level resistance estimator (audit §5.2)

Added `dcir_events.py`: state-tagged, uncertainty-bounded resistance from current-step events, an
improvement over the pooled `vreg` proxy. Established that clean HPPC DCIR is **not** extractable from
the asynchronous ~1 Hz I/V logging (0 % co-sampled; nearest gap ~0.15 s) — that needs synchronous
high-rate capture (new data). Event-level R (~20 mΩ, fast ohmic) is timescale-distinct from `vreg`
(~122 mΩ) and Nissan 0.21 Ω; levels are not cross-comparable. T/SoC/direction-controlled **trend
+2.38 mΩ/month, CI [−1.01, +5.29], P(slope>0)=0.93 — null**, corroborating the `vreg` null with a
cleaner method. Method validated by physical T-dependence (−0.53 mΩ/°C). See
`methods_resistance_events.md`. Events archived in `dcir_events_full.csv`.

---

## M99 (2026-08-07) — JSX inline snapshot-literal audit (audit P1-02)

Audited every drive/km/GTC literal the M94 gate flags. Finding: the dashboard already handles
historical counts correctly — they are labeled `(historical v4/v5-era count... current n={S.totalDrives})`
with a live-bound correction. Only ONE genuinely-misleading *unlabeled* drifting count existed
(`105 drives` in the M22 KE-capture note); removed. Also generalized a stale `194 drives` inside an
M78 JS comment. Sharpened the gate to flag drifting drive-counts and GTC/FCE totals only (dropped the
`km` clause: units like "per 100 km", thresholds like "120 km/h", and stable facts like "696 km in one
day" were noise). Residual WARN items are verified false-positives (`21 drives` = the "Jul 18–21" date
range; `1,000 GTC` = a per-1k rate unit) or correctly-labeled history (`107 drives` at n=107). Validated:
acorn-jsx OK, build + jsdom mount PASS.

---

## M100 (2026-08-07) — k×floor depth-weighting surface; k-ladder unified (audit P0-03)

Unified the M93 k-ladder with the amplitude-floor sensitivity into a single depth-weighting **exposure**
surface (`k_floor_surface.py`, `.json`, `.png`, `methods_k_floor_surface.md`) — deliberately NOT a
k×threshold crossing-year surface, which would reintroduce the EOL conversion the audit removed. Resolved
the open M93 feasibility question: recomputing `rf_damage_k` from the raw SoC trace **reproduces stored
`rf_damage_k2` to 0.00000**, so arbitrary-k damage needs only the cached SoC series. Corpus result (214
drives): mitigation-vs-FCE is 3.3× (k=1.5) → 10.0× (k=2) → 64× (k=3), and is robust to the floor
(0.5/1.0/1.5% agree to ~1–2%). The GTC threshold stays a separate hypothetical rate axis.

---

## M101 (2026-08-07) — overall capacity-fade conclusion narrative

Added a live-bound conclusion to the capacity-fade scenario view. It COMBINES the two cycling views —
flat GTC/FCE cumulation (crossing span {matrixSpanYr} = 4.4–19.2yr) and DoD^k depth weighting (3.6×–70×
mitigation, 10.9× at k=2) — which is methodologically valid because the k-ladder is a depth re-weighting
of the same throughput, not an independent axis. It explicitly does NOT combine these with calendar aging
(a third mechanism, non-additive, capped 37.6yr) and flags the depth-vs-level boundary (99.8% of k=2
damage in the >50% SoC band — shallow depth is protective, elevated SoC level is not). Ends with the
no-life-figure conclusion. All values bind to S.* (matrixSpanYr, kLadderScenarios.rungs,
dodSocLevelSensitivity, plausibilityCeilingYr); none hardcoded. Validated: acorn-jsx OK, build + gate +
jsdom mount PASS. Tab-level render of the capacity view requires the T-01..T-04 harness.

---

## M102 (2026-08-08) — `[VCM] Motor RPM` rejected as a corrupt PID

Registers `[VCM] Motor RPM (rpm)` as a **rejected raw channel**: it is present in the logs but does not
carry traction-motor mechanical speed and must never enter the working namespace. Moved out of `COL_MAP`
into a new `_REJECTED_CHANNELS` dict in `compute_drive_summary_v6.py`, so the rejection is explicit at the
ingestion boundary and the PID can never be silently re-consumed.

### Evidence — corpus-wide (209/214 FWD drives carry the channel)

- **It is the torque register, not motor speed.** Per-drive correlation of `[VCM] Motor RPM` with
  `[VCM] Target Motor Torque` (asof-aligned on the ~1.8 s round-robin poll): median **0.9975**, min 0.951,
  >0.99 on **91 %** of drives. Numerically `MotorRPM ≈ 64 × target_torque`.
- **No road-speed content.** Correlation with `[VCM] Vehicle Speed`: median **0.017**, p95|r| = 0.23. At a
  pinned 117 km/h cruise the channel swings 640→2592 while a single-speed-reduction traction motor must read
  a near-constant ~7000 rpm; it sits at 0 at standstill yet spikes to ~12000 on engine/load transients, and
  runs ~5× low in magnitude for real motor speed.
- **Systematic, not vehicle-specific.** The e-4ORCE rail shows the identical artifact (r_ttq = 0.987,
  r_spd = −0.11) — a logger / PID-definition fault, not a drive- or car-specific glitch.

Consequence: no shaft mechanical power (τ·ω), reduction-ratio recovery, or torque–RPM operating map is
derivable from this PID. This retires the P_mech current-sensor-independent energy cross-check floated in the
prior working session — that idea required a trustworthy ω, which this dataset does not contain. Preserved as
a negative result in the same spirit as the M98 DCIR-not-extractable finding.

### Not rejected — `[VCM] Motor Torque` (measured)

Distinct channel, distinct disposition. Measured `[VCM] Motor Torque` is a valid image of the same physical
quantity as `[VCM] Target Motor Torque` but decoded at **~1/256** of true N·m (corpus scale factor
target/measured: median **257.6**, IQR [256.5, 258.6] — a 2⁸ decode artifact). Currently unused; multiply by
~256 to recover measured (vs commanded) N·m. Left in `COL_MAP` with an inline note; a measured-vs-commanded
torque-tracking panel remains an available future addition.

### Referential-integrity / gate

`motor_rpm` was a dead rename — never read after `COL_MAP` (the `ev_*` engine-state metrics use `eng_rpm`,
the ICE channel, not `motor_rpm`). Removing it changes **no** computed column: `drive_master.csv` (214 rows,
all live columns, corpus GTC 471.8) is byte-identical and no arrays or JSX rebuild is required. The 5 early
SoC/fuel-only logs that never carried the PID (`20260512_111617`, `20260512_195020`, `20260512_215542`,
`20260513_180335`, `20260531_200637`) are unaffected. Confirmation statistic reproducible via a 3-column
(rpm/target_torque/speed) asof pass over the raw corpus.

## M103 (2026-08-08) — two escaped `efc`→`gtc` read-sites (completes M95)

Closes two read-sites that the M95 `efc`-alias removal missed. M95 dropped the
`efc` column (byte-identical to `gtc`; max|efc−gtc| = 0.0) and claimed to repoint
"all 7 reads," but two live reads in `compute_summary_arrays.py` survived:

1. `_seasonal_projection` — `hwy_int = clean.loc[hwy_sel, 'efc'].sum()/hwy_km`
   (highway-class cycle intensity feeding the `seasonalLife` block). Raised
   `KeyError: 'efc'` the moment `seasonalLife` was actually built.
2. cumulative-ledger loop — `for col,key in [('efc','cycleCumulative'),
   ('rf_efc','rfCycleCumulative')]`. With `efc` absent, the guard
   `if col not in ordered: continue` silently **dropped `cycleCumulative`** — a
   `REQUIRED_BLOCKS` (P0-5) and JSX-consumed key.

Both repointed `'efc'`→`'gtc'`; numerically **byte-exact** (efc ≡ gtc). No other
`efc` reads remain (grep-verified across both pipeline modules; `rf_efc`/`fce`
untouched).

**Why M95 validation missed them.** Both live only when `seasonal_cfg` is
forwarded to `build_summary_arrays` (site 1 is inside the `seasonal_cfg is not
None` branch; site 2 runs unconditionally but its output was only spot-checked as
"present"). Per the F-12 defect, the historical validation build did not forward
`seasonal_cfg`, so `seasonalLife` was never regenerated in that path and the
`KeyError` never fired; `cycleCumulative`'s silent drop was masked because the
shipped arrays predated the recompute. Surfaced here by the first full
config-forwarded `build_summary_arrays` run since M95.

**Validated:** `py_compile`; full config-forwarded `build_summary_arrays` (n=219)
completes; `cycleCumulative` restored (54 daily rows, cum GTC 482.2 = corpus GTC);
acceptance tests T-01..T-04 PASS; REQUIRED_BLOCKS + M94 stale gates PASS; jsdom
8-tab click-through 8/8, 0 runtime errors.

### Not covered here (pre-existing, non-regression)

`dodByDriveType` is absent from the n=219 arrays because the current
`compute_summary_arrays.py` has **no emission site** for it — superseded by M91
`dodSocLevelSensitivity` (which is emitted and wired). The single JSX read is
guarded (`{S.dodByDriveType && (…)}`) and it is **not** in `REQUIRED_BLOCKS`, so
its absence renders nothing rather than breaking the dashboard. The shipped
(pre-M91) arrays still carried it; this is code/artifact drift, not an M103
regression. Flag only.

## M104 (2026-08-09) — two independent bugs: M91 legend glyph escaping; ambient-array `[1]`→`[-1]` mis-index

Two unrelated bugs surfaced together during methodology Q&A and fixed in the same pass.

### 1. `SocLevelSensitivityChart` legend renders literal `\u25fc`/`\u2265`/`\u2013` text

`xtrail_summary.jsx`, the M91 "Where the k=2 damage sits" chart (lines ~884-889). The
legend bullets were written as literal `\u25fc`/`\u2265`/`\u2013` sequences directly in
JSX text content. JSX text children do not interpret backslash-escapes (that is a JS
string-literal rule, not a JSX-text rule); only HTML entities (`&lt;`, `&nbsp;`, used
correctly elsewhere in the same lines) are decoded. Confirmed via the already-built
`xtrail_dashboard.html` (compiled output contained the literal 7-character string
`"\\u25fc "`, not the glyph) and via an isolated `react-dom/server` render of the
extracted component. Every other legend/bullet in the file uses the literal glyph
(`■`, `●`) — this was an isolated 3-line regression, not a systemic pattern.

**Fix:** replaced `\u25fc`→`■`, `\u2265`→`≥`, `\u2013`→`–` (literal characters), matching
the convention at e.g. lines ~1644-1646, ~3985-3987. Underlying data was never wrong
(`corpusBandSharePctOfK2 = {lo: 0.0, mid: 0.2, hi: 99.8}`, sums to 100.0) — display only.

**Validated:** acorn-jsx parse OK; full-file Babel build OK; isolated component
re-render confirms literal `■`/`≥`/`–` now appear in the output markup.

### 2. `_battery_vs_ambient` reads `amb[1]` as "end ambient" — wrong for 3+-value entries

`compute_summary_arrays.py`, `_battery_vs_ambient` (~line 6005). `ambientByDrive` is a
manual per-drive config field, nominally `[start, end]`, but 4 corpus drives currently
carry a 3rd (interim) reading for long trips with a rise-then-fall ambient pattern
(`20260803_181923`: `[29.0, 31.0, 29.0]`; `20260804_215437`: `[21.0, 24.0, 21.0]`;
`20260808_160215`: `[29.0, 30.0, 27.0]`; `20260808_201800`: `[21.0, 19.0, 21.0]`). The
old code (`amb[1] if len(amb) > 1 else amb[0]`) always took index `[1]` as "end," which
is only correct-by-construction for exactly 2 values — for the 3-value drives it silently
read back the **interim** reading as `ambEnd`, and the true final reading (`amb[2]`) was
never read anywhere in either consumer (grep-confirmed). Downstream effect: the "Battery
vs Measured Ambient" section (`S.batteryVsAmbient`) printed a false monotonic narrative
(e.g. "amb 29.0→31.0°C" for a drive that actually went 29→31→29), and `deltaPeak`
(`bp - a1`) was computed against the wrong ambient value. `_battery_temp_ranges`'s
Cool/Mild/Hot binning (`sum(pair)/len(pair)`) was **not** affected — it already averages
all provided values regardless of count. `belowAmbient` derives only from `deltaStart`
(`amb[0]`, always correct), so its counts were also unaffected.

**Fix:** `amb[1]` → `amb[-1]`, correct for 1, 2, or N values.

**Validated on real data** (raw pass over the 4 affected files, not synthetic):

| file | ambEnd before | ambEnd after | deltaPeak before | deltaPeak after |
|---|---|---|---|---|
| 20260803_181923 | 31.0 | 29.0 | 5 | 7 |
| 20260804_215437 | 24.0 | 21.0 | 20 | 23 |
| 20260808_160215 | 30.0 | 27.0 | 7 | 10 |
| 20260808_201800 | 19.0 | 21.0 | 19 | 17 |

`py_compile` OK. Full corpus-wide `batteryVsAmbient`/`belowAmbient`/`batteryTempRanges`
regeneration (raw pass over all 219 drives, not just the 4 affected) still pending —
requires the full raw loader run; scoped to Andrii's local environment per standing
protocol, same as the deferred `build_summary_arrays` full run.

### Not done here (flagged, not actioned)

Andrii separately asked whether ambient temperature should feed the C-rate map, regen
capture rate, and engine warm-up curve. Answered narratively (C-rate and regen already
temperature-stratify via measured pack temp, which is the more correct variable than
ambient; `warmupCurve` has no temperature stratification at all, pack or ambient, and is
a genuine gap) — no code changes made pending Andrii's decision on scope.

## M105 (2026-08-09) — Nissan Technical Review No.89 (2023) cross-check added to five sections

Andrii supplied two Nissan Technical Review PDFs (No.89 2023 Special Feature 1, and
No.90) as primary-source manufacturer literature. Reviewed against the current corpus
findings and added as a static config block plus five inline citation callouts —
purely a cross-check layer; no drive_master.csv column, no raw ingestion, no pipeline
computation changed.

### What was added

`summary_config.json`: new top-level `oemTechReview` block (paraphrased, not quoted,
per copyright discipline; every figure sourced to a specific article/section/figure).
Sub-blocks: `topologyConfirmation`, `generatorMotorGap`, `fixedPointOperation`,
`engineFloor`, `maxOutputPoint`, `powerBlendingMechanism`, `evRatioWltc`,
`electricBrakeDissipationContext`, `notConfirmedByThisSource`. Arrives in `S.*` via
the existing `...config` spread in `buildS()` — no code change needed there, same
mechanism as `officialDisclosure`/`batterySupplier` (M79).

`xtrail_summary.jsx`: five inline `S.oemTechReview && (...)` callouts, all pure
additions (diff confirms zero lines modified or deleted, six insertion hunks):

1. **Architecture section (§4)** — topology confirmation (100% engine→generator,
   100% motor→wheels, Article 2 Fig. 1) plus the 116 kW generator / 150 kW front-motor
   spec gap as an independent, spec-sheet-level anchor for the buffer thesis.
2. **Engine RPM Distribution section** — the disclosed 2000 rpm best-thermal fixed
   point (Article 3 §3.1) against this corpus's independently-measured 1900-2100 rpm
   dominant mode (~62% of engine-on time, M82/M83); the disclosed ≥1500 rpm exhaust-
   design floor (Article 2 §4) against this corpus's independently-measured 1400 rpm
   fuel-state-classifier floor (M84).
3. **High-Speed Power Blending section** — Article 2's own description of the
   battery-first-then-engine torque-blending sequence (§5.2.2, Fig. 10) against the
   M41 blend-share finding; and, inside the nearLimiter panel, the disclosed 106 kW /
   4400 rpm rated max-output point (Article 3 §3.2, JDM-flagged) against the vmax-
   drive plateau.
4. **Buffer-Saturation Dissipation at Low Speed section** — Article 2's description
   of the prior-generation engine-spin dissipation mechanism AND the new electric-
   controlled brake unit added specifically to suppress it (§4). Framed explicitly as
   a **residual-mechanism caveat**: the motored signature this study still detects is
   what survives the OEM's own mitigation, not evidence the mitigation is absent —
   this callout was written to prevent the finding from being mis-read as contradicting
   the manufacturer's stated design intent.
5. **Methodology & Data Provenance section** — consolidated summary paragraph listing
   all five cross-checks plus an explicit "what this source does NOT confirm" list
   (cell chemistry, pack capacity, e-4ORCE-only torque distribution), so the citation
   cannot be read as extending this study's own capacity/chemistry/degradation figures.

### Scope discipline

Article 4 (e-4ORCE torque distribution / pitching control) is AWD-only and explicitly
marked out-of-scope for the FWD primary corpus in `oemTechReview.scope`; retained in
the config block only for eventual use against the segregated e-4ORCE cross-check rail.
The `maxOutputPoint` and `evRatioWltc` figures are flagged domestic-market (JDM) /
certification-cycle respectively and are captioned as corroborating context, not exact
EU-spec bounds — consistent with this study's existing discipline around unverified
external figures (cf. `officialDisclosure`, `batterySupplier`).

### Validated

- `acorn-jsx` parse: OK (full file).
- Babel build (`build_html.js`): OK — `REQUIRED_BLOCKS` gate and `M94` stale-content
  gate both pass unchanged; pre-existing hardcoded-literal warning list unchanged by
  this edit (all new prose binds to `S.oemTechReview.*`, none hand-typed).
- `summary_arrays.json`: MD5-identical before/after (no computed output touched).
- `summary_config.json` isolation diff: exactly one key added (`oemTechReview`);
  every other key byte-identical.
- `xtrail_summary.jsx` diff: six hunks, all pure line-additions (zero deletions,
  zero modifications to existing lines).
- jsdom 8-tab click-through (`pretendToBeVisual`, 800ms initial settle, 320ms
  inter-click delay, `dispatchEvent(MouseEvent{bubbles:true})`): all 8 tabs render
  without a thrown error; all 13 expected M105 strings (`"116 kW"`, `"2000 rpm"`,
  `"1900-2100 rpm"`, `"electric-controlled brake unit"`, `"residual"`, etc.) confirmed
  present in `#root.textContent` after the full click sequence.

### Not done here

T-01..T-04 Python acceptance tests were not run — out of scope, since no
`compute_drive_summary_v6`/`compute_summary_arrays` code or `drive_master.csv` column
was touched. Andrii's local `build_summary_arrays` full raw-loader run remains
independently pending per standing protocol (unrelated to this change).

## M106 — 2026-08-09 — Corrected raw-corpus manifest (audit P0-04)

Motivation. The independent audit (2026-08-09) found both manifest
implementations (`corpus_manifest.py`, `_audit_raw_manifest`) iterated over
`drive_master` filenames only, so any raw file absent from the master —
comparison-only D captures, the segregated e-4ORCE rail, or a stray orphan —
was structurally invisible, yet the output asserted `oneToOne=true`. The
standalone manifest was additionally stale at n=214.

Change.
- New `corpus_manifest.py` (M106): ENUMERATES the raw directory, then diffs the
  canonical set against `drive_master`. Non-canonical files are classified and
  recorded as typed exclusions, not hidden. Classification is applied to the raw
  filename BEFORE canonicalization, because `_canonical_file_name` would collapse
  `..._B_D_comparison.csv` onto a `YYYYMMDD_HHMMSS.csv` name and mask it.
  Roles: canonical | comparison_only(D) | auxiliary(e-4ORCE) | orphan | missing.
  Each record carries the release-manifest schema the audit requested:
  record_id, raw_name, sha256, bytes, rows, role, mode, exclusion_reason.
- `_audit_raw_manifest` / `build_summary_arrays`: added optional `raw_dir`; when
  supplied, orphan/missing/typed-exclusion detection is delegated to the
  enumerating `corpus_manifest`. The false `oneToOne` boolean is replaced by
  `oneToOneVerified` (null when no `raw_dir` was supplied — the property is then
  explicitly NOT checked, never silently asserted true).
- Regenerated `raw_manifest.json` against the live directory.

Verification (this session).
- Enumeration over 222 raw drives: 219 canonical, 2 comparison_only (D,
  discontinued 2026-08-09), 1 auxiliary (e-4ORCE). 0 orphan, 0 missing;
  `oneToOneCanonical=true`. `drive_master.csv` correctly excluded as a
  non-drive artifact (date-signature guard).
- Row-count agreement: 0 mismatches across all 219 canonical files vs master
  `n_raw_rows`. sha256 reproducible; matches the prior manifest hash for the
  spot-checked file.
- `py_compile` clean on both edited modules.

Not done here. Full `build_summary_arrays` raw-loader regeneration + T-01..T-04
+ Babel/jsdom/MD5 chain pending (needs the local raw slim cache). This entry
covers the manifest layer only; downstream JSON is untouched.

## M107 — 2026-08-09 — Offset object generated from the live solve + CAP sweep (audit P1/P0-05)

Motivation. `_audit_offset_uncertainty` hardcoded `pointEstimateA=-0.4125`,
which had drifted from the corpus-current two-pass solve (-0.4183). The audit
also showed the SoC-anchored offset is COUPLED to the unverified CAP_KWH, and
that the article's "all energy/cycle values are offset-corrected" claim is false
(only net draw/residuals are corrected; GTC/FCE integrate |I| and are not).

Change.
- `pointEstimateA` now reads the live `I_offset_2p_A_applied` from the master.
- New `_offset_capacity_sweep`: regenerates the two-pass solve across
  CAP_KWH in 1.7-2.5 kWh from the master alone. Uses the identity
  residual(cap) = net_draw_kwh - soc_kwh*(cap/CAP_KWH), soc_kwh = net -
  residual (exact, master-stored); Vw and integr_time_h are CAP-independent;
  the converged domain-clean set (f_domain_2p) is stable across the range.
  Reproduces the audit sweep to 4 dp; dOffset/dCap = +0.1206 A/kWh.
- New `correctionScope`: enumerates the metrics the offset IS applied to
  (net_draw_kwh_corr2p, energy_residual_kwh_corr2p, net_draw_per100km_corr2p)
  and is NOT (gross_discharge/charge/throughput, gtc, fce), with the reason
  (a constant bias sums under |I| rather than cancelling; its gross effect is
  asymmetric and needs a raw re-integration pass to quantify). Net correction
  magnitude Sum|offset_2p_kwh_removed| = 18.17 kWh.

Verification (this session). Executed against the master: pointEstimateA
-0.4183 (was -0.4125); sweep matches the audit table exactly; day-cluster
bootstrap median -0.388, CI [-0.465,-0.315] brackets the point estimate.
Module imports cleanly; py_compile OK.

## M108 — 2026-08-09 — Mixed-effects + TOST equivalence for the two nulls (audit 4.3/4.4)

Motivation. The audit required day-correct inference (repeated drives within a
day are not independent) and an explicit equivalence test, because a
non-significant slope is not evidence of absence.

Change. New standalone `degradation_trends.py` (reads master only):
- Hierarchical MIXED model (calendar-day random intercept + temperature
  covariate) for cell-spread (`cell_spread_loaded_p95_adj_mv`) and vreg
  resistance (`vreg_R_pack_mohm`).
- CLUSTER-ROBUST OLS (cluster=day) as a convergence-independent check, with a
  lag-1 residual-autocorrelation diagnostic. Primary estimator falls back to
  cluster-robust OLS when the day random-effects covariance is singular (vreg:
  too few drives/day) — flagged explicitly.
- TOST equivalence of each slope vs a pre-registration bound delta, run over
  RATIONALE-LABELLED CANDIDATE bounds (PLACEHOLDER; released delta is an
  investigator decision fixed before inspecting the result).

Result (this session).
- Cell spread: mixed slope -0.20 mV/mo (CI [-0.92,0.52]); cluster-robust -0.12
  (CI [-0.75,0.51]); lag-1 AR 0.12. Equivalence NOT established at any
  candidate bound (down to 0.10 mV/mo).
- vreg: cluster-robust slope +0.03 mOhm/mo (CI [-1.89,1.96]); mixed model
  degenerate (flagged). Equivalence NOT established at any candidate bound.
- Scientific statement: no trend detected AND degradation NOT yet bounded to
  within any physically meaningful margin over the 2.79-month window. This is
  stronger and more honest than "no detectable trend"; it does not claim the
  pack is healthy, it states the window is too short to bound the rate.

Pending. Investigator must pre-register the equivalence bounds (cell-spread
mV/month, resistance mOhm/month) before this can yield a released equivalence
statement. AR-aware / GAM season term is a next-data-volume upgrade.

## M110 — 2026-08-09 — Retract NMC chemistry identification (audit s5/s7)

Motivation. The study asserted an "NMC-family fingerprint" as if identified.
Operational voltage/current behaviour cannot uniquely identify a cathode; OEM
material discloses the pack only as lithium-ion. The audit requires retracting
the NMC identification while KEEPING the genuinely evidence-backed conclusion.

Change (data layer, generator + config).
- The defensible statement replaces the identification everywhere it is
  dashboard-bound: the 3.50-4.11 V cell window EXCLUDES LFP (LFP plateau
  ~3.2-3.3 V, ceiling ~3.6 V) and is CONSISTENT WITH a layered-oxide
  (NMC/NCA-class) cathode, but does NOT uniquely identify NMC. OEM: Li-ion.
- New machine-readable epistemic fields on officialDisclosureCorrelation.
  chemistry: lfpExcluded=true, lfpExclusionBasis, layeredOxideConsistent=true,
  nmcUniquelyIdentified=false, oemDisclosedChemistry='lithium-ion'.
- rows[7].ours (the dashboard chemistry row), the chemistry note, the
  CELL_VOLTAGE_WINDOW_V provenance note, and the config batterySupplier note
  reworded accordingly.

Verification (this session). Full raw regeneration through the completed cache;
isolation diff vs the M106/M107 baseline shows ONLY officialDisclosureCorrelation
chemistry leaves changed (5 changed + 5 added), zero collateral. py_compile OK.

Pending (JSX pass). ~17 hardcoded "NMC" prose mentions in xtrail_summary.jsx
remain; those are text-only edits deferred to the coordinated JSX batch (they do
not affect computed keys).

## Infrastructure — 2026-08-09 — Regeneration harness + cache top-up

- Raw slim cache (transported Aug 5, schema v4, 213 drives) topped up to full
  219/219 via drive_raw_cache.add_missing (6 drives: 20260806 + five 20260808),
  md5-verified; the 213 pre-existing entries confirmed current (none rebuilt).
- Full build_summary_arrays regeneration proven in-environment (~80 s) with a
  cache frame_loader + /mnt/project raw_loader. Recursive leaf isolation-diff
  vs shipped summary_arrays.json confirms the environment reproduces every
  scientific block to numeric tolerance; only intentionally-edited blocks
  (rawManifest M106, offsetUncertainty M107) differ. This establishes the
  isolation-diff validation method for all output-touching batches: edit ->
  regen -> diff vs baseline -> only intended keys change.
- Consequence: M106 (manifest), M107 (offset), M108 (degradation) and M110
  (chemistry) are now REGENERATION-VERIFIED, not merely code-correct.

## M111 — 2026-08-09 — Purge D/B (drive-mode) comparison from artifacts (Batch 3)

D/B investigation discontinued. dModeEstimate was a config-only block surfaced
via buildS's {...config} spread (never a release-pipeline computation).
- Removed config.dModeEstimate (33 keys).
- Removed the JSX `const E=S.dModeEstimate` binding and the entire "D-mode
  estimate panel" from TerrainChart (terrain torque analysis retained).
- Removed 'dModeEstimate' from the generator's kept_in_config_not_computed
  provenance list.
Verification: JS build byte-loop (baseline byte-identical to shipped first),
regen + rebuild + jsdom click-through PASS (9 tabs, 0 errors); dashboard HTML
carries no D/B strings; arrays isolation-diff shows only M110/M111 changes.

## M112 — 2026-08-09 — Schema hygiene (Batch 6, partial)

- Renamed intensityEfcPerKm -> intensityGtcPerKm (cycleLife + seasonalLife;
  efc is a deprecated byte-identical alias of gtc). No JSX bindings; generator-
  only. Isolation-diff confirms a pure key rename (4+3 add == 4+3 remove).
- Corrected the exclusion-count wording (audit F-13). Empirically
  ens_outlier_v2 == ens_invalid (invalid-only; 11 drives); the 21 intensity-
  extreme drives are RETAINED in group statistics, not excluded. The dashboard
  sentence "{exclTotal} v6 exclusions ({exclInvalid} invalid + {exclExtreme}
  intensity-extreme)" was internally contradictory and mislabelled retained
  drives; rewritten to "{exclInvalid} invalid records excluded ... {exclExtreme}
  intensity-extreme (physically valid) drives RETAINED". Generator comment fixed.
## M112 (completion) — 2026-08-10 — Correct the archetype `measured` flag; NMC/calendar-year prose sweep (audit P1)

Closes the M112 items deferred at the end of Batch 6, now that Batch 2's
removal of the life/EOL scenarios (M113/M114) has cleared the prose that
depended on the old flag values.

**`measured` flag correctness (audit P1, `compute_summary_arrays:cycleLife`):**
found via the audit's own wording — "City-heavy, Mixed use and Highway-heavy
are hand-selected assumptions but marked measured:true. Set false." Traced
the flag's construction: `scen = {...}` hand-codes each archetype's
city/mixed/highway percentage split (e.g. City-heavy = 70/20/10), and the
function's own docstring already called these "hand-chosen forward-usage
WEIGHTS" — the `basis` string already correctly said "hand-selected
forward-usage assumption" for exactly these rows, but `measured` was
hardcoded `True` for all four non-Selected rows regardless. Only "Observed
logged mix" has a workload split actually read from the corpus (`obs_mix`,
computed from real logged distance shares) — that row's `measured:True` was
and remains correct.

- Fixed: `measured` is now `name == 'Observed logged mix'` at construction,
  i.e. `True` only for that one row; City-heavy/Mixed use/Highway-heavy now
  correctly read `measured:False`. Selected blend was already `False` via
  the existing M85 override (unaffected, still applied after this fix in
  execution order).
- Cascade check: `fadeModes.capacity.rows[]` and
  `officialDisclosureCorrelation.capacityFadeAnchor.rows[]` both propagate
  `measured` directly from `cycleLife.projections[]` — fixing the one source
  correctly cascades all three locations with no separate edits needed.
- Side-effect caught and fixed: `_fade_modes`'s row-sort (`_assumption_rank`,
  M65) had used `measured` as its city-archetypes-vs-All-year-model
  discriminator; with archetypes now `measured:False` like the All-year row,
  they would have collapsed into the same sort rank and displayed out of the
  documented ascending-assumption-load order. Switched the discriminator to
  the `basis` string, which already encodes the same distinction textually
  and is unaffected by the flag fix — verified the table's row order
  (Observed → archetypes → Selected → All-year) is unchanged.
- No JSX currently reads `.measured` (grep-confirmed, zero call sites) — this
  is a backend correctness fix with no dashboard rendering change. The
  broader recommendation on the same audit line ("Scenario badges... Status
  badges: observed / derived / modeled / external / unverified") would add a
  five-value status vocabulary in place of the boolean; deferred, since it
  would be new schema surfaced nowhere in the current UI, lower priority
  than the corrected boolean's actual correctness.

**Prose sweep (residual, missed by M114 because hardcoded, not `S.*`-bound):**
found one remaining implied calendar-life year figure in the Methodology
section's "Calendar aging" paragraph — "a 12–15 yr base generic-lithium
(NMC-like, assumption...) calendar life... maps to 27–34 yr" — typed
directly into the JSX string rather than read from the (already-nulled)
`seasonalLife.calendarLifeYrShaded`, so M114's array-level retraction did not
catch it. Reworded to drop both year figures, keep the legitimate Arrhenius
rate-factor reasoning (0.40 parked / 0.44 with driving heat / 0.145 winter —
these are dimensionless factors, not years), and replace "NMC-like" with the
M110-consistent "layered-oxide... not uniquely identified" framing, with an
explicit cross-reference to why the figure is withheld (the same P0-01
standard already applied to the cycling axis). Confirmed the two remaining
raw "NMC" string matches in the JSX are citations of the Wikner (Chalmers,
2017) source material's own chemistry, not a claim about this vehicle's pack
— correctly left as-is.

Verification: py_compile clean; full regen (113 s); build 1194 KB; jsdom PASS
(9 tabs, 0 errors); T-01..T-04 all PASS; `drive_master.csv` MD5 unchanged.
Isolation diff vs the M106+M107 baseline: exactly 9 `.measured` leaves
changed (3 archetype rows × 3 cascade locations, all True→False), nothing
else newly touched beyond the previously-approved M110/M111/M113/M114 deltas.

## Infrastructure — 2026-08-09 — Node build + jsdom validation chain

- Stood up the pinned JS toolchain (react@18.2.0 + react-dom@18.2.0 UMD,
  @babel/core, @babel/preset-react, acorn, acorn-jsx, jsdom) in-environment.
- Proven: build_html.js on pristine artifacts reproduces the shipped
  xtrail_dashboard.html BYTE-IDENTICALLY (1,248,665 B); jsdom click-through
  (9 tabs) passes with zero errors. This is the JSX analogue of the arrays
  isolation-diff harness and de-risks all JSX-coupled batches.

## M113 — 2026-08-09 — Remove k-ladder → implied-cycle-life conversion (Batch 2, part 1; audit P0-01)

The audit's flagship dimensionally-invalid artifact. The Wöhler k-exponent
ladder multiplied a flat GTC crossing by the depth-reweight m(k) to yield
"implied cycle-life" in years (spanning to century scale), and asserted a false
k=1 == flat-GTC-life identity.

- Removed the KLadderScenarioChart component (implied-life-vs-k SVG, log-y,
  plotted against a calendar-aging ceiling) and its invocation block.
- Nulled the year outputs in arrays: kLadderScenarios.scenarios[].byK[].yr,
  scenarios[].flatCrossingYr, plausibilityCeilingYr, plausibilityCeilingBasis;
  added kLadderScenarios._retracted. The dimensionless relative damage
  m(k) = rungs[].mitigation is RETAINED as the legitimate exposure quantity
  (still surfaced in the fade-modes prose).
- Reworded the two residual plausibility-ceiling references.

Verification: regen + rebuild + jsdom (9 tabs, 0 errors); HTML carries no
KLadderScenarioChart / "implied cycle-life" / "calendar-aging ceiling" strings;
m(k) intact (k=2 rung mitigation 10.892); T-01..T-04 all PASS; isolation-diff
confined to kLadderScenarios year leaves + _retracted.

REMAINING in Batch 2 (next pass — the interwoven projection view): the 37.6-yr
calendar ceiling (seasonalLife.calendarLifeYrShaded), the crossing-year matrix
(fadeModes.capacity matrixSpanYr/thresholdSpanYr/workloadSpanYr + SensitivityMatrix
table), and the seasonal/scenario crossing years (seasonalYears, realisticBlend.
yearsTotal, hotTail/plating year sensitivities). These co-occur in shared prose
paragraphs in CycleProjectionChart and the Conclusions tab and require the
projection-view rewrite (keep the cumulative-GTC exposure chart, the power-fade
view, and the existing "no life figure follows" framing; remove the year numbers).

## M114 — 2026-08-10 — Retract implied-life / calendar-life YEAR outputs across the
projection view (Batch 2, part 2; audit P0-01 — completes M113)

Closes the audit's P0-01 blocker in full. A crossing "year" (accumulation rate
vs. an unverified GTC threshold) and a calendar-life "year" (an Arrhenius
factor projected to years) are life estimates this warm-season-only,
odometer-anchored observational corpus cannot support. This pass removes every
such YEAR figure from the pipeline output and the dashboard, while keeping all
underlying exposure data intact.

**Pipeline (`compute_summary_arrays.py`):** added a centralized
`_null_life_years` retraction pass, run just before `build_summary_arrays`
returns. It recursively nulls a fixed leaf set — `yearsTotal`, `yearsRemain`,
`yearsBand`, `calendarLifeYrShaded`, `matrixSpanYr`, `thresholdSpanYr`,
`workloadSpanYr`, `crossingYr`, `yrPer1kGtc`, `afWeightedYearsTotal`,
`yearsToOfficialLifeKm`, `expectedLifeYr`, `capacityFadeConditionYr`,
`observedCrossingYr`, `selectedCrossingYr`, plus the `thresholdSensitivity`
array — across the five top-level blocks confirmed (by full-corpus leaf scan
against the M106+M107 baseline) to carry any life-year leaf: `cycleLife`,
`fadeModes`, `seasonalLife` (including nested `hotTail`, `observedConstant`,
`selectedConstant`), `officialDisclosureCorrelation`, `observedMix`. Added
`arrays['_retractedLifeEol']` documenting the retraction and what is retained.
**Explicitly retained:** GTC/FCE accumulation and rates, per-class intensities
(`intensityGtcPerKm`, M112), the threshold and scenario-threshold constants
themselves (flagged `verified:false`, not deleted), dimensionless m(k)
(`kLadderScenarios.rungs[].mitigation`, M113), DoD/SoC damage shares, measured
pack thermics (`hotTail.packThermalMeasured`, `hotCycleShare`), and the
measured power-fade proxy.

**Dashboard (`xtrail_summary.jsx`):**
- Removed the projection-view 3-cell crossing-year span grid (threshold /
  workload / full-matrix spans) and the `<SensitivityMatrix/>` invocation.
  (The `SensitivityMatrix` component definition is left in place but
  uninvoked — an unexecuted arrow-function body has no runtime effect; this
  avoids a large, error-prone structural deletion for zero behavioural
  difference. Its year-bearing internals are therefore dead code, not shipped
  content.)
- The projection-chart SVG's crossing-year interval band was already
  conditionally guarded (`{fmC?.matrixSpanYr && (...)}`); with the leaf now
  null it renders nothing — no JSX change needed there, verified in jsdom.
- Reworded 11 prose passages across the charts tab (hot/cold-tail clauses, the
  M92 Observed-mix box, the calendar-aging chip, the overall capacity-fade
  conclusion) and the conclusions tab (cycle-aging floor, net revised
  position, 20k-turnover conservatism, assumption-floor bound, winter
  cold-start paragraph, threshold-linearity clause, calendar-aging Arrhenius
  clause, threshold-reframing clause) to drop every year figure while
  preserving the measured rate, the thermal/AF comparisons, and the existing
  "this study does not produce a battery-life figure" / "no crossing year is
  quoted" framing. Two stray "NMC" references caught in this pass were also
  updated to "layered-oxide" per M110.

**Verification:** babel + acorn-jsx parse clean; full regen (88 s, 219 raw
drives); build 1192 KB; jsdom PASS (9 tabs clicked, 0 render/click errors);
T-01..T-04 all PASS; `drive_master.csv` MD5 unchanged
(`5f5de61ab252680f9ee6264494dfcd9d`, byte-identical to `/mnt/project`
source — confirms no unintended mutation). Full-corpus leaf-level isolation
diff against the M106+M107 baseline: 51 changed / 65 removed / 28 added
leaves, every one traced to the already-approved M110 (chemistry retraction),
M111 (D/B config purge), M113 (k-ladder retraction), or this M114 pass — no
unaccounted drift in any other block.

Batch 2 is now complete: the k-ladder (M113) and the projection view (M114)
together retract every implied-life and calendar-life year figure the audit
flagged under P0-01, while the accumulation-rate framing, the flagged-constant
thresholds, and the "no crossing year is quoted" conclusion are unchanged and
fully exposure-grounded.

## B4 — 2026-08-10 — Document the M98 event-resistance withdrawal (audit P0-02)

Note-only remediation: confirms a null result (nothing to fix in code) and adds
the documentation the audit explicitly asked for ("if discussed as a failed
method, present it in limitations, not results").

**Finding (audit P0-02, critical):** an earlier-session exploratory method,
"M98" (`dcir_events.py`, discrete-event DCIR extraction via R = -dV/dI over
load-transition events), assumed discharge-positive BMS current against a
raw signal that is actually charge-positive — its sign convention was wrong,
and its own shipped result (646 events / 49 drives, median 19.60 mΩ,
controlled slope +2.38 mΩ/mo, CI [-1.01, 5.29]) was not reproducible from the
supplied script. The audit re-ran the identical event logic on the full
219-drive corpus under both signs to test estimator stability rather than
just correctness: legacy (wrong) sign → 2,043 events / 149 drives, 19.24 mΩ,
+1.278 mΩ/mo; physically-consistent charge-positive sign → 46,694 events /
206 drives, 79.67 mΩ, -0.521 mΩ/mo. The event population changed by >20× and
the median resistance by ~4× between the two sign choices, with the slope
changing sign. This is not a single fixable bug — the estimator's result is
unstable to a choice that should not affect it, and unsynchronized I/V
sampling (separate polling timestamps) is the likely underlying cause.
Audit-required action: **withdraw the M98 trend; do not present it as a
result.**

**Verification that nothing ships:** `dcir_events.py` and every symbol/string
containing "M98" or "dcir" were searched for across
`compute_summary_arrays.py`, `compute_drive_summary_v6.py`, `xtrail_summary.jsx`
and `build_html.js` — zero occurrences. The method was never wired into this
pipeline; there is no array key, dashboard binding, or shipped figure to
retract. "Withdrawal" here means confirming continued absence and documenting
why, not a code change.

**Documentation added:** a paragraph in the dashboard's "Methodology & Data
Provenance" section (Conclusions tab) states the finding, both audit re-run
results, and the withdrawal, and explicitly distinguishes M98 from the
retained resistance-trend measurement: the load-excited V-regression proxy
(`vreg_R` / `vsag_R`, M25/M56) already shown in the internal-resistance
callout and reported throughout as the measured, null power-fade trend. M25
is a continuous per-drive regression, methodologically unrelated to M98's
discrete event extraction, and is unaffected by this finding — the audit's
own independent estimate of it (median 121.8 mΩ on 124 load-excited drives,
T-controlled slope -0.001 mΩ/month, 95% CI [-1.926, 2.081]) matches this
study's `officialDisclosureCorrelation.resistance.ourVregPackMohm` (121.8)
to the reported digit.

Verification: babel parses clean (prose-only addition, no new `S.*` bindings,
so no regen/isolation-diff required); jsdom re-check confirms 9/9 tabs render
with 0 errors.

## T-01 fix — 2026-08-10 — Replace hardcoded golden value with invariants (audit P1)

**Finding:** `_acceptance_tests()`'s T-01 asserted `peakChargeA == 213.0`
verbatim. Audit: "Hardcodes peakChargeA==213.0, which fails legitimately as
an append-only corpus grows... Test invariants and signed golden artifacts
per snapshot; separate regression from scientific acceptance." Confirmed the
concern directly: appended a simulated 220th drive with a legitimately
higher charge peak (-250.0 A) to a scratch copy of the master and re-ran the
old test logic — it would have failed a perfectly healthy pipeline on
correctly-computed new data.

**Fix — three-part split, matching the audit's own phrasing:**
- **T-01 (invariants, corpus-size-independent, always runs):** three checks
  that hold regardless of what future drives are appended — (1) the
  sign-safe abs-max is non-negative, (2) it strictly exceeds the naive
  signed `.max()` whenever the corpus contains any charging sample at all
  (directly catches a regression to the pre-fix C-02 bug, which returned a
  near-zero value, without asserting what the correct magnitude is), (3) a
  loose physical sanity bound (0–500 A, generously above the current 213.0 A
  extremum) that catches unit/order-of-magnitude errors without breaking on
  a legitimately higher peak.
- **T-01b (live cross-check, runs when config_path is supplied, reuses the
  existing `with_raw=False` build already performed for T-03/T-04 — no
  extra full-raw regen):** asserts the test's own from-master computation
  agrees exactly with what the live pipeline actually ships in
  `meta.peakChargeA`. Two independent call sites computing the same formula
  on the same input must match; this is the internal-consistency check that
  substitutes for a hardcoded value.
- **Golden-snapshot regression (informational only, never gates the
  suite's return value):** a module-level `_T01_GOLDEN = (219, 213.0,
  '2026-08-10')` tuple, printed as an `[INFO] MATCH` / `[INFO] DRIFTED` note
  on every run. A maintainer doing a same-corpus regression check sees
  immediately if something changed; a legitimate new-drive append that
  correctly shifts the peak no longer fails the suite — it prints
  `DRIFTED -- if expected, update _T01_GOLDEN` and the run still passes.

**Verification:** py_compile clean. Ran the corrected suite against both the
real 219-drive master (PASS, golden MATCH) and the simulated 220-drive
scratch master with the injected higher peak (PASS, golden correctly
reports DRIFTED) — confirming the fix resolves the exact failure mode the
audit described. Full regen + build + jsdom (9 tabs, 0 errors) confirm this
is a test-harness-only change: isolation diff vs. the M106+M107 baseline is
byte-identical to the pre-fix checkpoint (60 changed / 28 added / 65
removed leaves, all already accounted for by M110/M111/M112/M113/M114 — zero
new deltas from this fix, as expected since `_acceptance_tests` is not part
of `build_summary_arrays`). `drive_master.csv` MD5 unchanged.

## M115 — 2026-08-10 — Coverage / observability map (audit §10, flagged "High priority")

First item from the audit's §10 "New results derivable from the existing
dataset" table — the one the audit itself prioritized above the other nine
proposed metrics/modes. Ask: "For every claim, map files/days/km and channel
availability. Prevents denominator drift and clarifies evidence gaps."

**Two coverage concepts already existed, correctly kept separate** (per
`_audit_raw_manifest`'s own docstring: "PID coverage is header-eligibility
only — see eligibility for metric denominators"): `rawManifest.pidCoverage`
(does the raw file carry the channel header at all) and
`eligibility.families` (did the downstream metric actually validate,
not-null). Both existed only as file/drive counts — neither carried days or
km, and nothing paired them side by side per channel, which is what the
audit's coverage/observability map itself asks for.

**Extended both with days/km:**
- `_audit_eligibility`: every family entry gained `days` (distinct calendar
  dates) and `km` (summed distance_km) alongside the existing `n`, via a new
  `_dims(mask)` helper applied uniformly across all eight families. Verified
  zero existing `n` values changed — isolation-diff shows 0 `eligibility.*`
  leaves in the CHANGED set, only new `.days`/`.km` additions.
- `_audit_raw_manifest`: reworked to track per-channel **file lists**
  (`_pidCovFiles`, internal-only) instead of just running counts, so days/km
  can be derived by joining against drive_master. `_pidCovFiles` is popped
  before `rawManifest` ships (would otherwise add ~1,300 filename strings
  across 7 channels with zero reader-facing value).

**New `_audit_coverage_map(dm, raw_manifest, eligibility)`:** merges the two
views per channel into rows of `{channel, headerColumn, channelPresent:
{n,pct,days,km}, metricFamily, metricEligible: {n,days,km}|null, gapNote}`.
Wired into `build_summary_arrays` and added to `build_html.js`'s
REQUIRED_BLOCKS (same raw-dependent construction pattern as
`gpsAltitudeCoverage`/`rawManifest`, which were already required).

**Caught and fixed a real mapping bug while building this** (the map doing
exactly the job it's meant to do): the first pass mapped the full per-cell
voltage array (`[BMS] Battery Cell #01 (V)`, present on only 3/219 files) to
the Cell-spread trend metric family, producing a nonsensical row — 3 files
"channel present" against 207 "metric eligible" for the same nominal family.
Traced `cell_spread_loaded_p95_adj_mv` back to its actual source in
`compute_drive_summary_v6.py`: it is built from `[BMS] Max Cell Voltage (V)`
/ `[BMS] Min Cell Voltage (V)` (a much more common pair, present on 214/219
files), NOT the rare full per-cell array. Added a new `cellMaxMin` PID
channel for the correct pairing, and kept `cellVoltage` (the full array) as
its own tracked-but-currently-unused channel — which is itself a legitimate
finding in the audit's sense: rich per-cell telemetry exists on 3 files and
nothing in this pipeline consumes it yet. Corrected result: HV current
210/219 files → 210 metric-eligible (near-exact, as expected); Max/Min cell
voltage 214/219 → 207 metric-eligible (small expected gap from outlier
filtering).

**Dashboard:** added a compact table in the Methodology & Data Provenance
section (Conclusions tab), directly under the existing F-18 eligibility
paragraph — channel | present (files/days/km) | metric-eligible
(files/days/km) | gap note — plus corpus totals (219 files / 54 days /
6,548.5 km) and a caption noting a gap between the two count columns is
itself informative (under-sampling or a validity gate, not missing data).
Explicitly scoped as not-yet-covering every eligibility family (deficit_80_120,
ev_valid, drive-type typing aren't single-channel-gated in a representable
way); those keep their existing eligibility-only reporting.

**Verification:** babel + acorn-jsx parse clean; full regen (93 s, 219 raw
drives, 93 top-level keys, +1 from 92); build 1204 KB; jsdom PASS (9 tabs, 0
errors); T-01/T-01b/T-02/T-03/T-04 all PASS; `drive_master.csv` MD5
unchanged. Isolation diff vs. the M106+M107 baseline: 143 added / 71 changed
/ 67 removed leaves — 78 from `coverageMap`, the `eligibility.*` days/km
additions, and 4 new `rawManifest.pidCoverage.cellMaxMin`/`cellVoltage`
entries are this change; the remainder trace entirely to the
already-approved M110–M114 deltas plus the pre-existing, independently-dated
`determinism` metadata fix (which carries its own explanatory `.note` and
predates this pass) — zero unaccounted drift.

**Remaining §10 items** (audit's own new-results table has ten total; this
closes the one item explicitly marked "High priority"): buffer impulse
energy/duration, generator ramp latency / load-point dwell, SoC hysteresis
*state machine* (the existing "SoC hysteresis loop" chart is a fixed-
threshold trigger/stop visualization, not the probabilistic state-transition
model the audit proposes — not yet satisfied), regen opportunity-to-capture
ratio, thermal impulse response, heat-soak carryover, regime transition
matrix, energy-path closure residual, and functional headroom index (the
audit marks this last one only "partly feasible" — needs OEM evidence this
study doesn't have).

## M116 — 2026-08-10 — Buffer impulse energy and duration (audit §10, "Feasible now")

First of the audit's three "Feasible now" §10 items. Ask: "Integrate battery
power during engine power-ramp intervals; summarize peak, area and recovery.
Quantifies the battery's transient support role without calling it generator
deficit."

**Method.** An engine-start is the cleanest, most unambiguous power-ramp
interval in this telemetry: RPM crosses from a sustained-OFF state to
running within a single ~1.3s sample step, giving an unambiguous trigger
time. Battery current is charge-positive raw (M11); flipped to
discharge-positive throughout, confirmed against a hand-inspected sample
event before writing any detection code — right at an RPM 0→1548 crossing,
discharge current visibly spikes from a ~6A baseline to ~15A over 1-2
samples, then flips to ~-13A (charging) as the engine catches up and repays
the borrowed energy: a direct telemetry illustration of this study's central
"battery as power buffer" thesis. For each detected start: `baseline` =
median discharge current in [t0-8s, t0-2s); `excess(t)` = discharge current
above that baseline in [t0-1s, t0+8s]; the impulse is the FIRST contiguous
run where excess exceeds 1.5A (not the window's global max — see below);
`peak`/`area`/`recovery` are read off that run (peak kW, dt-aware
trapezoidal Wh, peak-to-run-end seconds). Requires ≥2 above-threshold
samples and peak ≥3A to count.

**Two real bugs caught and fixed while prototyping** (validated first on a
hand-inspected event, then 4 sample drives, then 18 random drives, then the
full corpus, at each stage before trusting the numbers):
- Initial version took the window's global-max excess as the peak, which
  could — and did, on the very first test drive — pick an unrelated later
  current spike from ordinary driving instead of the actual ramp response.
  Fixed by taking the *first* above-threshold run following the trigger,
  which recovered the hand-verified sample event's own numbers
  (baseline≈6A, peak≈8.5A excess) that the global-max version had missed
  entirely.
- The engine-off confirmation check treated an *empty* pre-event RPM
  lookback (no samples in the window, not samples-that-are-zero) as
  "confirmed off," which is backwards — insufficient evidence should reject
  the candidate, not accept it. Fixed to require actual samples, all ≤100
  rpm.

**Corpus result** (`_buffer_impulse_summary`, frame_loader-only — the slim
raw cache already carries every column needed; no raw_loader fallback,
consistent with the existing `_k_ladder_scenarios` pattern): 2,211 events
across all 219 drives (33.76/100km, 6,548.5 km), median peak 35.54 kW (p95
71.94 kW), median duration 5.64s, median recovery 3.69s, median energy
26.22 Wh (p95 102.66 Wh) — 2.49% of total corpus driving time. Summed across
every event: 82.5 kWh of measured transient buffering, ~39× the pack's own
2.1kWh (unverified) rated capacity, delivered as small repeated draws rather
than any single deep discharge. Runtime: 23.5s standalone for the full
corpus (95s inside the full `_regen.py` pipeline run).

**Known limitation, documented in the block's own `methodology` string and
in the dashboard prose:** baseline is local to each specific restart and can
itself be negative (net charging) in stop-start driving following a prior
cycle's recharge tail — a real driving-pattern feature, not an artefact —
but it means an individual outlier event (max: 196.84 Wh, baseline -188A on
20260610_105454.csv) can partly reflect a coincident driver-demand
transition (e.g. braking into the restart) rather than engine-lag buffering
alone. Median/p95, not max, are the reported headline figures for exactly
this reason.

**Dashboard:** added as its own independent conditional block (`{S.bufferImpulse
&& S.bufferImpulse.nEvents > 0 && (...)}`), NOT nested inside the existing
`{S.oemTechReview && (...)}` M105 manufacturer-cross-check block it sits
next to — caught during jsdom verification that `oemTechReview` is absent
in this build environment, which would have silently hidden this new,
self-contained finding along with the unrelated OEM section if left nested.
Placed directly after the M105 paragraph (Highway vs city tab): M105 gives
the OEM's own qualitative account of the same battery-buffers-the-ramp
mechanism; this is the first quantification of it from this study's own
telemetry, framed explicitly as complementary to, not dependent on, M105.

Verification: babel + acorn-jsx parse clean (one JSX structural bug caught
and fixed mid-edit — an unmatched `</p>` left over from restructuring the
M105/M116 boundary); full regen (95s); build 1208 KB; jsdom PASS (9 tabs, 0
errors); rendered-DOM text check (tab-by-tab, since standalone HTML source
only contains transpiled JS, not computed output) confirms the paragraph
renders on the "highway vs city" tab with every figure matching the pipeline
output exactly. T-01/T-01b/T-02/T-03/T-04 all PASS. `drive_master.csv` MD5
unchanged (this is a frame_loader-only, arrays-side addition — no master-file
columns were added or touched). Isolation diff vs. the M106+M107 baseline:
exactly 23 new `bufferImpulse.*` leaves; the other 143 added leaves match the
M115 checkpoint precisely; changed/removed counts unchanged — zero
unaccounted drift.

Also caught and fixed, unrelated to the above but found while editing the
same function block: an `str_replace` during insertion accidentally deleted
the `_dissipation_census` function's signature line, leaving its docstring
as an orphaned module-level statement. `py_compile` did not catch this (it
parsed as valid-but-wrong Python); the full regen did, with a clear
`NameError`. Restored precisely and re-verified — a reminder that
`py_compile` alone is not sufficient evidence a large edit landed correctly;
the full regen is the real gate.

## M117 — 2026-08-10 — Complete the highway-threshold change (Andrii's decision;
previously interrupted, tagged "M115" in an earlier part of this session, before
that tag was independently reused for the coverage/observability map)

**Tag-collision note.** `compute_drive_summary_v6.py` already carried a
docstring dated 2026-08-10 referencing "M115" for this exact change
(highway threshold lowered from >=100 to >=90 km/h), attributed to
"Andrii's methodology decision" — but no CHANGELOG entry existed for it,
and it was never applied to the shipped `drive_master.csv`. This work
predates the visible portion of the current session (it was done, then
interrupted, before a context compaction); the M115 tag was independently
reassigned to the coverage/observability map (this CHANGELOG's actual M115)
without realizing it was already claimed. Rather than renumber the
already-shipped M115/M116 work, this completion is logged as M117.
Discovered when asked to present `drive_master.csv` and
`compute_drive_summary_v6.py` together and their MD5s/behaviour didn't
match: the code computed pct_highway with a 90 km/h cutoff while the
shipped master still reflected the old 100 km/h cutoff — a real
code/data inconsistency that would have silently corrupted classification
consistency the moment a new drive was appended under the new code against
the old master.

**What was already done, found and verified before proceeding:**
`compute_drive_summary_v6.py`'s `classify_drive_type_tw` had the threshold
already changed (90 km/h -- Ukraine's statutory open-road limit, a more
representative highway-speed cutoff for this corpus than the round 100 km/h
figure inherited from the old distance-based DIST_BINS taxonomy).
`compute_summary_arrays.py`'s own comments were already M115-aware
(consumes `drive_type` as computed, hardcodes no threshold itself — no
generator-side code change was needed for the threshold itself). A full
reprocess had already been run and completed successfully
(`build_master_from_raw`, 853s, 219/219 drives) producing
`drive_master_M115.csv`, but it was never promoted, never re-validated
downstream, and no CHANGELOG entry was written.

**Verification before promoting** (since the reprocess skipped the
established frozen-ML-column restoration step — see reasoning below):
- Row count 219/219, all columns present both sides.
- Corpus-total invariants exact: distance_km/gtc/fce sums byte-identical
  old vs. new (6,548.5 km / 482.22 GTC / 241.11 FCE).
- 8/219 drives reclassified, all `mixed_highway` -> `highway`
  (20260610_105454, 20260619_122407, 20260627_175120, 20260711_160253,
  20260726_200146, 20260801_180617, 20260802_132422, 20260804_215437),
  pct_highway rising ~10-15 points each as 90-100 km/h time now counts —
  the expected, sole direction of movement for a lowered cutoff.
- Frozen-ML-column check: canonical exclusion sets (`ens_invalid`,
  `ens_extreme`, `ens_outlier_v2` — what every downstream filter actually
  keys on) are BYTE-IDENTICAL, 0 rows differ. Component detector flags and
  continuous scores (`iso_score`, `lof_score`, etc.) drifted for a subset
  of rows -- expected and already-documented corpus-dependence (same
  phenomenon the `determinism` block's own note describes: IsolationForest/
  LOF score distributions shift with the corpus's feature values, not RNG
  nondeterminism). `drive_cluster_k3` (M16a) reassigned for 3 drives.

**Why the frozen-column restoration step was correctly skipped here, not a
gap to fix.** The established "restore 16 frozen ML/domain columns
byte-exact" convention exists to stop an ordinary new-drive APPEND from
perturbing existing rows' ML outputs when nothing about those existing
rows' underlying features changed. This is the opposite case: `pct_highway`
and `pct_urban` are themselves inputs to the `drive_cluster_k3` KMeans
features, so they genuinely changed for every one of the 219 rows (not just
the 8 reclassified ones), and forcing the old cluster assignments back
would have made the corpus internally inconsistent -- new feature values
feeding a clustering result overridden to pretend they hadn't changed. The
canonical outlier-exclusion sets, which is what the "don't let unrelated
appends perturb old exclusions" guarantee actually protects, are confirmed
unchanged; that is the correct invariant to hold here, not byte-identical
component scores.

**Promotion and full re-validation:** `drive_master.csv` replaced with the
verified reprocess output (old version preserved as
`drive_master_pre_M117_backup.csv`); full `compute_summary_arrays.py` regen
(88s); `build_html.js` (1208 KB); jsdom PASS (9 tabs, 0 errors);
T-01/T-01b/T-02/T-03/T-04 all PASS, T-01 golden snapshot still MATCHES
(peakChargeA is a corpus-current-max, independent of drive_type). Isolation
diff vs. the M106+M107 baseline: 292 changed / 168 added / 68 removed
leaves -- substantially larger than any prior single change this session,
entirely attributable to class-conditioned blocks that key on `drive_type`
(`warmupCurve`, `rpmDistribution`, `highwayVsCity`, `evTraction`,
`driveTypes`, `engineOnDuration`, `engineHoursByType`, `socBandStats`,
`driveDurationDist`, `socBands`, `efficiencyBands`, `batteryTempRanges`,
`cycleByType`, `engineStartsByType`, and the class-intensity fields already
present in `cycleLife`/`seasonalLife`/`officialDisclosureCorrelation` from
M110-M114). Corpus-total-only blocks (`meta.totalKm`/`gtcSum`/`fceSum`,
219 drives) confirmed unchanged. `bufferImpulse` (M116) and `coverageMap`
(M115) confirmed byte-identical before and after promotion -- neither is
drive_type-dependent, exactly as expected. `driveTypes` block internally
consistent: 158+15+26+17=216 classified + 3 unknown = 219 drives; per-type
km sums to exactly 6,548.5. No hardcoded "100 km/h"-as-highway-cutoff prose
existed anywhere in the dashboard to update -- the classification is a
silent pipeline input, never spelled out as a specific number in the UI.

`compute_drive_summary_v6.py` required no further changes (the threshold
edit and its docstring were already correct and complete from the
interrupted work); this entry documents completion of the DATA and
DOWNSTREAM side only. Scratch files (`_m115_reprocess.py`,
`_m115_reprocess.log`, `drive_master_M115.csv`) retained in the working
directory as the audit trail for this promotion, not restaged as
deliverables.

## M118 — 2026-08-10 — Generator ramp latency / load-point dwell (audit §10, "Feasible now")

Second of the audit's three "Feasible now" §10 items. Ask: "Segment engine
starts and RPM/load plateaus; estimate transitions conditional on speed
demand." "Direct control-strategy characterization."

**Method.** Reuses M116's engine-start trigger (RPM sustained-off ->
running within one ~1.3s sample) but asks a different question: not how
much the battery buffered, but how the generator's RPM actually settles
once it responds. RPM is quantized into 250 rpm bins — matching the
discrete-operating-point structure the M41 finding already established (the
generator steps between a handful of load-points, it does not hold a
continuously variable RPM) — and grouped into "plateaus": maximal runs of
consecutive samples in the same bin lasting >=3s. Ramp latency = time from
the trigger to the first qualifying plateau. Load-point dwell = each
plateau's own duration. A transition is the boundary between two
consecutive qualifying plateaus within the same engine-on cycle; vehicle
speed in a +-2s window around it answers "conditional on speed demand."

Deliberately no current-based eligibility gate (unlike M116) — this
detector counts every RPM-observable engine-start regardless of whether it
produced a measurable buffering signature, so its event count (3,728) is
larger than and not directly comparable to M116's (2,211); documented
explicitly in both the block's own `methodology` string and the dashboard
prose to head off a natural but wrong assumption that the two counts should
match.

**Corpus result** (`_ramp_latency_summary`, frame_loader-only, same
rationale as M116): 3,728 events across all 219 drives. Median ramp latency
1.13s (p95 10.72s); 41.8% of events register exactly 0.0s. This is a
resolution floor, not a physical claim: RPM is polled asynchronously at
native ~1.3s intervals, and the mechanical ramp can complete within a
single sample step — reported explicitly as such rather than silently
filtered out, since discarding zero-latency events would bias the reported
distribution upward. 9,197 qualifying plateaus, median dwell 8.61s (p95
56.77s). 5,469 plateau-to-plateau transitions, 5,457 with a matched speed
sample: median 101.0 km/h — transitions concentrate at highway pace,
consistent with load-point stepping being chiefly a highway-speed control
behaviour rather than a low-speed idle artefact. Runtime: 16.9s standalone
for the full corpus (102s inside the full `_regen.py` run).

**Dashboard:** added as its own independent conditional block
(`{S.rampLatency && S.rampLatency.nEvents > 0 && (...)}`), a sibling to
(not nested inside) the M116 buffer-impulse block, in the same Highway vs
city tab section — cross-references the M41 load-point-quantization finding
and explicitly flags the M116-vs-M118 event-count difference to the reader
rather than leaving it as an apparent inconsistency.

**Bug caught mid-edit, same class as M116's:** inserting the two new
functions ahead of `_dissipation_census` again accidentally dropped that
function's `def` signature line (the `old_str`/`new_str` boundary ended
right at that line and the replacement didn't re-include it) — identical
failure mode to the one caught and fixed during M116. Caught immediately
this time by grepping for the target signature right after the edit,
before running anything else; `py_compile` again did not flag it. Restored
and re-verified before proceeding.

Verification: babel + acorn-jsx parse clean; full regen (102s, 219 drives,
95 top-level keys, +1 from M117's 94); build 1211 KB; jsdom PASS (9 tabs, 0
errors); rendered-DOM text check confirms the paragraph renders on the
"highway vs city" tab with every figure matching the pipeline output
exactly. T-01/T-01b/T-02/T-03/T-04 all PASS. `drive_master.csv` MD5
unchanged from the M117 promotion (`48035ad3...`) — frame_loader-only,
no master-file columns touched. `bufferImpulse` (M116) and `coverageMap`
(M115) confirmed byte-identical to their post-M117 values; `rampLatency` is
the sole new top-level key (94 -> 95) — a clean, fully isolated addition.

## M119 — 2026-08-10 — SoC hysteresis state machine (audit §10, "Feasible now")

Third and last of the audit's "Feasible now" §10 items. Ask: "Estimate
state-dependent start/stop probabilities versus SoC, speed, temperature and
recent demand." "Replaces fixed threshold narrative with probabilistic
control map."

**Method — different shape from M116/M118.** Those are per-EVENT
(engine-start-triggered). This is per-SECOND: a 1 Hz resampled grid
(soc/speed/rpm) is built for every drive; every second the engine is off is
an "at-risk" sample for a start in the following second, every second it's
on is at-risk for a stop. Empirical P(start)/P(stop) is tabulated by 5-point
SoC bin (marginal), then stratified by a speed band (stationary <5, low
5-60, high >=60 km/h) to test whether SoC alone actually sets the trigger
point, or whether demand matters more once SoC is known.

**Corpus result** (`_soc_hysteresis_summary`, frame_loader-only): 219 drives,
234,607 at-risk-start seconds (5,645 starts observed), 208,734 at-risk-stop
seconds (5,644 stops). Marginal: P(stop) rises with SoC as expected (~0.4%
at 45%, ~9% at 75%); P(start) is noisier but roughly stable through the
mid-band. The stratified result is the actual finding: at matched SoC,
P(start) differs by up to <strong>300×</strong> between stationary and
highway speed (SoC~60%: stationary 0.04%, highway 13.2%; SoC~55%: 0.07% vs
16.7%). Demand dominates over SoC once both are known — exactly the
"replaces fixed threshold" result the audit asked for, and a clean
quantitative complement to the M41 finding that engine-on discharge in the
80-120 km/h band is control strategy, not generator saturation.

**Reliability discipline, caught and fixed before shipping:** the first
pass filtered only the *stratified* table to n>=30 per cell; the *marginal*
table was unfiltered and included bins with n=7 and n=1 sitting alongside
bins with n>80,000 — a 71%-probability figure from 7 samples would have
rendered with the same apparent weight as a well-supported one. Applied the
same n>=30 filter to both tables before regenerating; every bin now shipped
carries at least a few hundred samples.

**Scope, disclosed rather than silently narrowed:** the audit's covariate
list is SoC, speed, temperature AND recent demand. This delivers SoC
(primary axis) and speed (the one stratifying secondary axis). Temperature
and a recent-demand proxy were prototyped but not shipped — a full 4-way
split fragments the ~235k/~209k at-risk samples into cells too sparse to
trust with binned tables; that needs a regression-style model (e.g.
logistic), which is future work, not this pass. Stated explicitly in the
block's own `methodology` string and in the dashboard prose.

**Dashboard:** added as its own independent conditional block, a sibling to
(not nested inside) the M118 ramp-latency block, in the same Highway vs
city tab section, directly following the existing "SoC hysteresis loop"
fixed-threshold chart it complements — framed explicitly as answering "does
this depend on anything besides SoC" rather than replacing the chart
outright.

Verification: babel + acorn-jsx parse clean (insertion done via precise
line-index manipulation rather than str_replace, after a non-unique-match
error on the first attempt — the ramp-latency/M105 section has several
structurally-identical `)}`/`</div>` closings, so a short anchor string
matched more than one location); full regen (119s, 219 drives, 96 top-level
keys, +1 from M118's 95); build 1222 KB; jsdom PASS (9 tabs, 0 errors);
rendered-DOM text check confirms the paragraph renders on the "highway vs
city" tab with every figure matching the pipeline output exactly.
T-01/T-01b/T-02/T-03/T-04 all PASS. `drive_master.csv` MD5 unchanged
(`48035ad3...`) — frame_loader-only, no master-file columns touched.
`bufferImpulse` (M116) and `rampLatency` (M118) confirmed unchanged;
`socHysteresis` is the sole new top-level key — a clean, isolated addition.

This closes the audit's three "Feasible now" §10 items (M115 coverage map
was the fourth, separately flagged "High priority" and already done): M116
buffer impulse, M118 ramp latency, M119 SoC hysteresis. Six items remain on
the audit's §10 list at "Feasible with caveats" or "Partly feasible":
regen opportunity-to-capture ratio, thermal impulse response, heat-soak
carryover, regime transition matrix, energy-path closure residual, and
functional headroom index (needs OEM evidence this study doesn't have).

## M108 (completion) — 2026-08-11 — Lock the equivalence bounds; wire into the dashboard

Closes the last item that had been sitting open all session: TOST equivalence
testing (mixed-effects + cluster-robust OLS, previously built) was blocked on
an equivalence bound — a pre-registration decision that has to be fixed
before the result is inspected, not chosen to fit it. Andrii delegated the
specific bound selection; picked from the already-scoped candidate list with
the following reasoning, recorded here and in `degradation_trends.py`'s
module docstring for anyone re-auditing the choice:

- **Cell-spread: 0.2315 mV/month** (`reach50mV_over14yr`) — the only
  candidate anchored to a named, domain-meaningful consequence (the level at
  which BMS cell-balancing becomes a concern), not an arbitrary round number
  or an unjustified "stricter" alternative with no independent grounding.
- **Resistance: 0.5439 mΩ/month** (`oem75pct_over14yr`) — anchored to the
  same externally-sourced EU Battery Regulation Article-10 disclosure (M79)
  already cited elsewhere in this study, using the 14-year of the two offered
  horizons since it yields the *stricter* (smaller) monthly bound — consistent
  with this study's general preference for conservative, not permissive,
  equivalence criteria.

**The 14-year figure is a rate-derivation device only, not a life claim.**
Both bounds derive from "what monthly rate would carry a domain-meaningful
cumulative threshold to its consequence over a notional horizon" — the
horizon itself is never asserted as this vehicle's validated service life,
which is exactly the framing M113/M114 retracted elsewhere for the cycling
axis. TOST here tests monthly-RATE equivalence to zero; it makes no
calendar-life claim.

**Result, honestly reported:** under the locked bounds, equivalence is NOT
established for either metric at the current ~2.79-month window (cell-spread
p=0.4672, resistance p=0.3011) — the confidence intervals are still wider
than the bounds. This was already the expected outcome (flagged when the
bounds decision was first raised) and is reported as "inconclusive, window
too short," not reframed as either a drift finding or a disguised null
result. All three candidates per metric are retained in the output for
transparency; only the released one is offered as a result.

**Bug caught and fixed while wiring this in:** the degenerate resistance
mixed-effects model (day random-effects covariance singular — too few
drives per calendar day) returns `se=NaN`. Python's `json.dump` silently
emits bare `NaN`/`Infinity` tokens by default (`allow_nan=True`), which is
not valid JSON; `build_html.js`'s strict `JSON.parse` choked on it, the
build script crashed, and — because the crash happened before a new
`xtrail_dashboard.html` was written — `_jsdom_check.js` silently validated
the *previous, unrelated* M119 build instead of catching the problem,
reporting a false PASS. Caught only because the build's own exit output was
checked directly rather than trusting the jsdom PASS in isolation. Fixed
with a `_jround()` helper that maps non-finite floats to `null` at every
point a degenerate model's `se`/`ci95`/autocorrelation can produce one
(`_mixedlm`, `_cluster_ols`); re-verified zero bare `NaN` tokens in both the
standalone `degradation_trends.json` and the full `summary_arrays.json`
before re-running the build. A general lesson for this pipeline: a
raw-dependent regen success plus a jsdom PASS is not sufficient evidence a
build actually reflects new content — the build script's own exit status
must be checked, since a crash mid-chain can leave a stale-but-valid prior
artifact in place for every downstream check to pass against.

**Wired into the pipeline for the first time.** `degradation_trends.py` was
a fully standalone script all session (confirmed by grep: zero references
from `compute_summary_arrays.py` or the dashboard before this entry).
Refactored `build()` to accept an already-loaded DataFrame (not just a CSV
path), imported the module into `compute_summary_arrays.py`, and call it
inside `build_summary_arrays` right after `eligibility` — master-derived
only, no raw pass needed, so it's safe under arrays-only regeneration and
guaranteed to use the exact same `drive_master` snapshot as the rest of the
pipeline rather than a possibly-stale independent CSV re-read. Added
`degradationTrends` to `build_html.js`'s `REQUIRED_BLOCKS`, matching the
other `dm`-only always-present blocks (`eligibility`, `observedMix`).

**Dashboard:** added a paragraph in the Methodology & Data Provenance
section (Conclusions tab), directly after the M98 withdrawal writeup it
sits next to thematically (both are resistance-measurement methodology) —
states the released bounds, their rationale, the honest inconclusive
result, and the degenerate-model caveat already established for the vreg
proxy elsewhere on the page.

Verification: babel + acorn-jsx parse clean; full regen (95s, 219 drives, 97
top-level keys, +1 from M119's 96); build exit-status confirmed 0 (not just
assumed from a stale jsdom PASS, per the bug above); jsdom PASS (9 tabs, 0
errors) against the actually-rebuilt HTML; rendered-DOM text check confirms
the paragraph renders on the Conclusions tab with every figure matching the
pipeline output exactly. T-01/T-01b/T-02/T-03/T-04 all PASS. `drive_master.csv`
MD5 unchanged (`48035ad3...`) — this is an arrays-side-only addition, no
master-file columns touched. `socHysteresis` (M119), `rampLatency` (M118)
and `bufferImpulse` (M116) confirmed unchanged; `degradationTrends` is the
sole new top-level key.

This closes M108, the last item that had been open since early in this
session. Remaining open work: six §10 items at "feasible with caveats" /
"partly feasible" (regen opportunity-to-capture, thermal impulse response,
heat-soak carryover, regime transition matrix, energy-path closure residual,
functional headroom index — the last needing OEM evidence this study
doesn't have).

## M120 — 2026-08-13 — I×V timestamp-alignment gap: a newly documented
zero-throughput failure mode (found during the Aug9–13 ingestion batch)

Motivation. Routine ingestion of 16 new drives (Aug 9–13; 219→235 drives,
+36.4km, GTC 482.2→486.6) surfaced two files — `20260813_145651.csv` and
`20260813_150341.csv` — that compute EXACTLY `gross_throughput_kwh=0.0`,
`gtc=0.0`, `fce=0.0`. Distance (2.2km / 4.6km) and SoC deltas (−1.575% /
+0.630%) confirm both are genuine short trips, not empty logs, so a zero
integral needed explaining before acceptance, per the standing "empirical
verification before pipeline changes" discipline.

Finding. Both files carry non-trivial `[BMS] HV Battery Current (A)` and
`[BMS] HV Battery voltage (V)` samples (72 and 238 valid I samples
respectively, plausible magnitude, e.g. −89.35..112.35A on the first file),
so the channels are not missing — but on both files the two PIDs are
polled on offset schedules with a **uniform 1.7–2.7s gap** between any I
sample and its nearest V sample (verified by direct nearest-neighbor
timestamp-gap computation: min/median/max gap 1.69/1.85/2.67s on
145651.csv, 1.54/1.72/2.69s on 150341.csv; 0% of I samples fall within
1.5s of any V sample on either file). `_v5_analyze_bytes`'s I×V alignment
step (`pd.merge_asof(..., tolerance=V_ALIGN_TOL)`, `V_ALIGN_TOL='1500ms'`)
therefore returns a zero-row frame on both files — every candidate I×V
pair sits just outside tolerance — and the trapezoidal energy integral
correctly sums to 0.0 over an empty index. This is deterministic, correct
behaviour of the existing v5/v6 code given its stated tolerance; it is NOT
an integration bug and nothing in `compute_drive_summary_v6.py` was
changed to produce or investigate this. It is best read as a third failure
mode alongside the two already on record: M18's "current-PID starvation"
domain rule (too few I samples full stop) and ordinary short-trip
denominator inflation (M35) — this one is specifically an I/V CO-TIMING
gap, present even when both channels individually have enough samples.

Disposition (this batch). Neither file trips `f_domain`
(`|energy_residual_kwh_corr2p|` = 0.1575 / 0.0630 kWh, both under the
0.35 kWh `RESIDUAL_MAX_KWH` rule) or `ens_outlier_v2`, so both are
retained, unmodified, as valid-but-throughput-blind rows in group
statistics — consistent with this study's practice of disclosing rather
than silently patching or excluding boundary cases (cf. M88, M98). No
change was made to `V_ALIGN_TOL`, `_asof`, or any other extraction logic:
widening the tolerance would alter every historical drive's I×V-aligned
columns, which needs its own byte-exact regression pass and is explicitly
OUT OF SCOPE for a routine ingestion batch. Flagged here as an open
methodology item for a future dedicated pass (candidate: either widen
`V_ALIGN_TOL` with full regression verification, or add a
`iv_alignment_gap_s` diagnostic column so files like these are
distinguishable from genuinely current-starved ones without re-deriving
the timestamp gap by hand each time).

Ingestion mechanics (this batch, for completeness). Standard protocol:
`analyze_bytes` ×16 → append/sort → `postprocess_master` on the full
235-row frame → freeze/restore the 16 ML/domain columns for the 219
pre-existing rows (restore diff counts on the continuous score columns —
`iso_score`/`lof_score`, 218/218 — are run-to-run float jitter, expected
per M47; `f_domain_2p` showed 0 diff, also as M47 predicts) → raw slim
cache rebuilt from scratch for all 235 files (no `raw_cache.tar` was
present in Project Knowledge this session) → `summary_config.json`
updated (`ambientByDrive` ×16, `vehicle.odometerKm` 42,403→42,538 as of
Aug 13) → full `build_summary_arrays` regeneration (raw+frame loader,
`with_raw=True`; NOT `run_pipeline`, per the arrays-only-regen
convention) → four new `sessions`/`sessionGroups` day entries (Aug 9/10/
12/13) in the established narrative style, numerically checked against
`drive_master.csv` before insertion (one draft claim — "coolest ambient
since Jul 22" — was checked against the full `ambientByDrive` history,
found FALSE against several 11–18°C readings between Jul 23 and Aug 2,
and removed rather than shipped).

Verification. `sessionLedgerAudit` after the config update:
`masterDrives=235`, `cfgDrives=234` on both `sessions` and
`sessionGroups` (driveShortfall=1, `datesUncovered=['2026-08-06']`) — this
one-drive gap is a PRE-EXISTING condition (the `20260806_155444.csv`
drive from the M117 batch has no corresponding session-ledger entry; it
predates this session and was not introduced by it) and is flagged here,
not silently fixed, since adding it is outside this batch's stated scope.
Zero mismatches on named/dated rows for both ledgers. `summary_arrays.json`
regenerated clean: 97 top-level keys (unchanged count), valid JSON (the
degenerate-vreg-mixed-model `NaN`→`null` guard from M108-completion
continues to hold under the enlarged corpus). Corpus totals after this
batch: 235 drives / 6,584.9km / 1,021.85 kWh gross throughput / GTC 486.6
/ FCE 243.3 / rf_efc 266.1. Two-pass offset recalibrates −0.4183A→
−0.4137A. Degradation trends (M19 bootstrap, `compute_drive_summary_v6.py`
postprocess report) remain statistically null post-batch: adjusted
loaded-spread slope −0.297mV/month (v2 OLS, CI [−0.933, 0.304],
P(slope>0)=0.16, n_clean=219); power-fade (vreg) slope −0.001mOhm/month
T-controlled (CI [−1.926, 2.081], P(slope>0)=0.506, n_clean=124) — no
statistically detectable divergence on either axis. (Note: this study
carries at least three independently-implemented spread/resistance-trend
estimators — this M19 bootstrap, `_cell_health_trend`'s OLS/Huber in
`compute_summary_arrays.py`, and the M108 MixedLM + cluster-robust-OLS in
`degradation_trends.py` — with different n, features, and point estimates
by design; this entry cites the M19 postprocess-report numbers only and
does not attempt a cross-estimator comparison.)

Pending (not done in this batch; flagged for the next JS/build pass).
`xtrail_summary.jsx` / `build_html.js` regeneration and the full
validation chain (jsdom 8-tab, T-01–T-04, MD5 isolation-diff against the
M108-completion baseline) had not yet been run when this entry was
written — `drive_master.csv` and `summary_arrays.json` are ahead of the
shipped `xtrail_dashboard.html` until that pass completes.

## M120 (2026-08-14)

Two defects flagged by inspection, both in `xtrail_summary.jsx` /
`xtrail_dashboard.html` only (no `drive_master.csv` or
`summary_arrays.json` changes; `compute_summary_arrays.py` untouched).

1. M116 (buffer impulse), M118 (ramp latency) and M119 (SoC hysteresis
   probability surface) shipped in the M115-M119 batch as prose-only
   paragraphs under "High-Speed Power Blending & SoC Steering" — all three
   already had full `S.bufferImpulse` / `S.rampLatency` / `S.socHysteresis`
   arrays computed and bound, but no chart. Added three new components:
   `BufferImpulseChart` (KPI row + RangeBar median->p95 for peak power and
   per-event energy), `RampLatencyChart` (KPI row + RangeBar median->p95
   for ramp latency and plateau dwell), and `SocHysteresisChart` (log-scale
   P(engine start) vs SoC line chart, stratified by stationary/low/highway
   speed band from `startProbBySocSpeed`, n>=30 cells only — the same
   n-floor already stated in the M119 prose). Each renders directly under
   its corresponding paragraph in the "High-Speed Power Blending & SoC
   Steering" section.
2. The "Steady-Speed Motor-Torque Distribution (two bands) + D-mode vs
   B-mode Estimate" section title (Distribution tab, `TerrainChart`) was
   stale — the D/B-mode comparison track was discontinued (memory: "D/B
   comparison: discontinued entirely, not left unlabeled") but the title
   still advertised it. `TerrainChart` itself never contained a D/B
   comparison (that content lives, correctly, in the separately-titled
   `TorqueChart` / "Motor Torque vs Speed" section, which retains its
   factual "corpus is B-mode; D-mode would shift the plot" caveat — that is
   a dataset-mode disclosure, not the discontinued comparison analysis, and
   was left as-is). Retitled to "Steady-Speed Motor-Torque Distribution
   (two bands)".

Validation: acorn-jsx parse clean; `build_html.js` rebuild clean (same
pre-existing hardcoded-literal warning list as the unmodified baseline,
confirming nothing new introduced); jsdom 9-button-click pass, 0 runtime
errors; targeted checks confirm the three new charts render on the
"highway vs city" tab (KPI grid + RangeBar text nodes + one additional
`<svg>` for the SoC-hysteresis line chart) and that the retitled Distribution-tab
section no longer contains the string "D-mode vs B-mode Estimate".
`summary_config.json` / `summary_arrays.json` unchanged (byte-identical
inputs to the rebuild); corpus totals unaffected: 235 drives / 6,584.9 km.

## M121 — 2026-08-14 — Third raw-logging PID configuration; routine 4-drive
ingestion (235→239 drives, +6.8km)

Motivation. Routine ingestion of 4 new drives (`20260814_101007.csv`,
`20260814_102213.csv`, `20260814_121438.csv`, `20260814_122308.csv`;
10:10-10:26 at +17C, 12:14-12:29 at +18C). Andrii flagged that the raw CSV
structure changed again starting Aug 13 (added parameters, updated polling
frequency) and asked what new analysis the new parameters enable, plus a
standing instruction that any `G0X` "group" aggregate columns must be
excluded from all calculations.

Finding — schema. This is the THIRD distinct raw-logging PID configuration
recorded in the corpus (see M57 for the second, Jul 24 2026). Relative to
the Aug 9-13 files, the Aug 14 batch: DROPS `[VCM] Vehicle Speed (km/h)`,
`[VCM] HV Battery Available Charge Display (%)`, and `[VCM] Motor Torque
(N.m)` (actual, not target); ADDS `[BMS] Input possible power (hp)`,
`[BMS] Output possible power (hp)`, and nine `G0X` columns (`G01 Cell
Voltage`, `G010 Engine Thermal`, `G03 Engine air/fuel`, `G04 Pressure and
Turbo`, `G05 Throttle`, `G06 Additional`, `G07 BMS Power Limits`, `G08 BMS
Thermal`, `G09 VCM Thermal`) that are pre-aggregated composites of PIDs
already ingested individually elsewhere. Sample interval on this batch:
median 0.08-0.10s (vs ~0.07s on the immediately preceding Aug 13 files) --
a modest density change, not requalified against DT_CAP_S (5.0s) or any
alignment tolerance, since both remain far below every relevant threshold.

Disposition. NO CODE CHANGES were required. `COL_MAP` in
`compute_drive_summary_v6.py` is a positive whitelist: any raw column not
named in it (including all nine `G0X` group columns and the two new BMS
possible-power channels) is parsed by pandas but never entered into the
working namespace, so Andrii's exclusion instruction is satisfied
structurally, not by a new rule. The loss of `[VCM] Vehicle Speed` triggered
the EXISTING `speed_source` fallback (`spd is None or len(spd) < 20` ->
`obd_fallback` on `Швидкість автомобіля`) on all 4 files, exactly as
designed for exactly this situation; `speed_source='obd_fallback'` is
recorded per-row in the master, so this is visible, not silent. Loss of
`soc_vcm` and `motor_torque` (unused since M102) has no effect: both are
optional inputs consumed only by the socVcmMapping raw-frame chart, which
degrades to fewer points, not an error, for these 4 rows.

New-parameter opportunity (not implemented this batch, per "parsimony over
infrastructure"). `[BMS] Input/Output possible power (hp)` is the BMS's own
real-time dynamic power-limit computation -- an OEM-native capability
envelope, distinct from and more authoritative than the M14
`deficit_80_120_pct` generator-saturation proxy this study currently relies
on. A future M-pass could compare measured `P` (already computed per-drive)
against `Output possible power` to derive a genuine headroom-utilization
metric (fraction of BMS-declared capability actually drawn), directly
extending the buffer-not-reservoir thesis with a manufacturer-provided
reference rather than an inferred one. Flagged as a candidate, not
scheduled: needs its own validation pass (units check hp->kW, alignment
tolerance choice, and confirmation the channel is populated broadly enough
across the corpus to be useful) before it can enter COL_MAP.

Per-drive results. All 4 legs are physically unremarkable and internally
consistent. D1 (101007, 0.7km): SoC 50.0->59.5 (net charge), sign_check
not_testable (234s duration, too few qualifying engine-off samples for the
sign-check gate), n_I_samples=241. D2 (102213, 0.8km): SoC 58.5->48.5 (net
discharge), sign_check ok, n_I_samples=277 -- D1/D2 as a pair net close to
SoC-neutral (+9.5% then -10.0%) across 1.5km combined, another small
buffer-closure illustration in the style of the Aug 10/12 sessions. D3
(121438, 2.6km) and D4 (122308, 2.7km): both sign_check ok, n_I_samples
427/429; D4's SoC is EXACTLY flat (67.5->67.5) and is the batch's only
`drive_cluster_k3=mixed_like` leg (D1-D3 all urban_like), carrying the
batch's only 80-120 band time (6.2s, below the 120s `deficit_80_120_valid`
floor, so excluded from deficit statistics as designed). All 4 rows are
`f_domain`-clean and `ens_outlier_v2`-clean; D1 and D2 carry the v5-only,
absolute-magnitude `ens_outlier`/`iso_outlier` micro-trip flag, which the
intensity-normalized v6 ensemble (M23) correctly clears on both -- the
`unflagged_vs_v5` diagnostic in `postprocess_master`'s report lists exactly
these two files alongside the 15 other short/urban legs already known to
differ between the two ensembles, and `newly_flagged_vs_v5` is empty (no
regression).

Ingestion mechanics (this batch, for completeness). Standard protocol:
`analyze_bytes` x4 -> append/sort by filename (already chronological) ->
`postprocess_master` on the full 239-row frame -> freeze/restore the 16
ML/domain columns for the 235 pre-existing rows (NaN-safe diff check before
restore: `iso_score`/`lof_score` jitter on 224/225 of 235 rows, expected per
M47's stochastic-refit note; `f_domain` 0 diff, `f_domain_2p` 0 diff,
`ens_outlier_v2` 0 diff -- this batch's offset shift, -0.4137A -> -0.414A,
was too small to flip any pre-existing row across a hard threshold;
post-restore verification confirms 0 mismatches on all 16 columns) -> raw
slim cache rebuilt from scratch for all 239 files (no `raw_cache.tar` was
present in Project Knowledge this session, as in M120) -> `summary_config.json`
updated (`ambientByDrive` x4, `vehicle.odometerKm` 42,538->42,545 as of
Aug 14) -> full `build_summary_arrays` regeneration (raw+frame loader,
`with_raw=True`) -> one new `sessions`/`sessionGroups` day entry (Aug 14),
numerically checked against `drive_master.csv` before insertion ->
`corpus_manifest.py` rerun for completeness (`raw_manifest.json`,
snapshot `2026-08-14_a8a4d9bc1d98a81c`, parent `2026-08-09_0e482e6e8f1f8e21`;
`oneToOneCanonical=True`, 0 orphans, 0 missing -- this file had not been
regenerated since Aug 9 and was stale relative to the corpus even before
this batch, unrelated to today's ingestion) -> `xtrail_summary.jsx` /
`build_html.js` rebuild (JSX itself untouched this batch) -> full validation
chain.

Verification. `postprocess_master` report on n=239: two-pass offset
recalibrates -0.4137A -> -0.414A (n=2 domain-excluded, unchanged set);
adjusted loaded-spread trend -0.133mV/month (v2 OLS; CI [-0.786, 0.528],
P(slope>0)=0.35, n_clean=222; previous batch: -0.297mV/month, CI
[-0.933, 0.304]); power-fade (vreg) trend +0.462mOhm/month T-controlled (CI
[-1.529, 2.632], P(slope>0)=0.67, n_clean=126; previous batch:
-0.001mOhm/month, CI [-1.926, 2.081]) -- both point estimates moved within
their own wide CIs (as expected batch-to-batch noise in a null result); both
CIs continue to straddle zero comfortably, so the article statement "no
statistically detectable divergence on either axis" is unchanged.
`summary_arrays.json` regenerated clean: 97 top-level keys (unchanged
count), valid JSON. Acceptance harness (`compute_summary_arrays.py test`):
T-01 peakChargeA=213.0A (golden-snapshot n drifted 219->239 as expected on
corpus growth, value itself unchanged, informational only, not a failure);
T-02 rf_damage_k2 socband identity holds to 1e-05 over all 239 rows; T-03
observedConstant precision exact (0.0 deviation); T-04
dodSocLevelSensitivity shape present and sane; T-01b live cross-check
matches the test's own computation exactly -- all 5 checks PASS.
`build_html.js`: `REQUIRED_BLOCKS` gate and M94 stale-key gate both clean;
same pre-existing hardcoded-literal WARN list as the unmodified JSX baseline
(9 items, e.g. "93 drives", "000 GTC" -- confirming nothing new introduced).
jsdom: initial render non-empty (37,106 chars in `#root`), 9/9 tab buttons
found and clicked, 0 runtime errors. MD5/structural isolation diff against
the M120-shipped `xtrail_dashboard.html`: the Babel-transpiled JSX component
code is byte-identical (md5 `67a98df1...`), both inlined React/ReactDOM UMD
bundles are byte-identical, `soc_patterns.json`'s embedded payload is
byte-identical -- changes are confined to the page `<title>` (235 drives /
6,584.9km -> 239 drives / 6,591.7km) and the inlined `config`/`arrays` JSON,
exactly the isolation pattern required by the standing validation
discipline. Corpus totals after this batch: 239 drives / 6,591.7km /
1,023.82 kWh gross throughput / GTC 487.5 / FCE 243.8 / rf_efc 266.6. Dash
odometer 42,545km as of Aug 14 (+7km vs Aug 13's 42,538) against 6.8km of
OBD trip distance this batch -- close agreement, unlike the larger Aug9-13
gap, suggesting this session's driving was fully captured on OBD.

Pending. The `[BMS] Input/Output possible power` headroom-utilization idea
above (candidate M12x, not scheduled). `raw_manifest.json`'s
`integrity.nFilesOnDisk` (243) is off-by-one against the sum of its own
`roles` breakdown (239+2+1=242) -- a pre-existing minor counting quirk in
`corpus_manifest.py`'s glob-vs-classify bookkeeping, not something
introduced this batch and not something that affects `oneToOneCanonical`
(still `True`) or any downstream consumer; flagged for a future audit pass,
not investigated further here.

## M122 — 2026-08-14 — Rework M116/M118 charts from RangeBar summaries to
distributional views + explicit start-event reconciliation (audit §10
follow-up; supersedes the charts shipped in M120 2026-08-14)

Motivation. Andrii flagged the M116 (buffer impulse) and M118 (ramp
latency) charts — added in the same-dated M120 entry above — as hard to
understand: each was four `Kpi` cards plus two `RangeBar` components (a bar
spanning median→p95), which communicates a spread but nothing about
distribution SHAPE, and gave no indication that the two censuses measure
the same underlying engine-start events. Requested: reconcile the charts to
add more meaning, and have the graphics explain both the findings and the
process.

Root-cause finding. `_buffer_impulse_events`/`_ramp_latency_events`
(compute_summary_arrays.py) already compute rich per-event data — energies,
peaks, durations, latencies, dwells, plateau RPMs, transition speeds — but
`_buffer_impulse_summary`/`_ramp_latency_summary` discarded everything
except mean/median/p95/max before it ever reached the JSX, so no chart
could have shown more than two range bars regardless of front-end effort.
Separately, the M116 prose computed `totalWh/1000/2.1*100` and labelled the
result "×" — rendering "3940×" against a true capacity-turnover multiple of
39.4×; a units bug (percent computed, "×" printed), not a data error, fixed
in this pass.

Method. Added `_start_event_analytics` (new M122 block in
`compute_summary_arrays.py`, after `_ramp_latency_summary`): one
`frame_loader` pass that RE-RUNS the canonical `_buffer_impulse_events` /
`_ramp_latency_events` detectors verbatim (no re-derivation of trigger or
eligibility logic) and a new `_engine_start_triggers` helper sharing their
exact sustained-off→running trigger definition, then aggregates per-event
output into histograms, percentile ladders, and a trigger-level
reconciliation. Verified canonical-faithful before any enrichment: an
offline replay of the two existing detectors over all 239 raw files (same
`format='%H:%M:%S.%f'` time-parse as `drive_raw_cache.py`, no midnight-wrap
handling needed) reproduced the shipped `nEvents` (2224/3754), `totalWh`
(82,747.3... — see below), and every percentile in the current
`summary_arrays.json` exactly, confirming the offline frame_loader is
equivalent to the pipeline's own for these two detectors.

New data (merged additively; no existing key removed or renamed).
`bufferImpulse` gains `energyHist`, `peakKwHist` (10-Wh / 10-kW bins + a
closed overflow tail), `energyLadder`/`peakKwLadder`/`durationLadder`/
`recoveryLadder` (p10–p99), `capKwhAssumed` (2.1, unverified — disclosed
inline) and `capacityMultiple` (39.4, replacing the buggy inline
computation). `rampLatency` gains `latencyHistPos` (latencies >0s only; the
exactly-0.0s resolution-floor population is kept separate as `nZero` so it
is never conflated with the measured distribution), `dwellHist`,
`firstPlateauRpmDist` (integer-RPM counts — the discrete M41 load-point
set-points), `transitionSpeedHist`, `plateausPerEventDist`, and matching
percentile ladders. New top-level `startEventReconcile`: `nStartTriggers`
(4304, shared by both detectors by construction), `nBufferEvents`/
`nRampEvents`/`nBoth`/`nBufferOnly`/`nRampOnly`/`nNeither` (2224/3754/1901/
323/1853/227), `bufferGatePct`/`rampGatePct` (51.7%/87.2%), and a
`methodology` string stating the two eligibility gates explicitly (M116:
discharge excess ≥3A; M118: ≥1 RPM plateau ≥3s).

Findings surfaced by the new data (previously invisible behind
mean/median/p95). Per-event buffer energy is sharply right-skewed — 596 of
2224 events sit in the 0–10 Wh bin, decaying smoothly to a 131-event ≥100Wh
tail — the buffer signature the thesis argues for, now visible as a shape
rather than asserted from two numbers. `firstPlateauRpmDist` is strongly
quantized: 3125/3754 (83%) of starts land their first stable plateau at
EXACTLY 2000 rpm, a direct visual tie-in to the M41 load-point-quantization
finding. `transitionSpeedHist` concentrates at 90–120 km/h, supporting
load-point stepping as a highway control behaviour rather than a low-speed
artefact. Reconciliation quantifies what "2224 vs 3754 events" actually
means: both counts descend from the same 4304 triggers; 1901 events pass
both gates, 323 buffer-only (current spike without a sustained plateau),
1853 ramp-only (a plateau forms without tripping the 3A current gate), 227
neither.

Dashboard (`xtrail_summary.jsx`). Two new chart primitives:
`MiniHist` (categorical histogram from `{edges,counts}`, with an optional
muted `floor` bar for the ramp-latency 0.0s population) and `CatBars`
(categorical bars for the first-plateau RPM distribution). New
`EngineStartProcess` component — inserted as its own "Two views of one
event" block immediately before the existing M116 detail block, guarded by
`S.startEventReconcile && S.bufferImpulse && S.rampLatency` — rendering (a)
the reconciliation funnel as three proportional bars (triggers → ramp-gated
→ current-gated, each annotated with its %-of-triggers) plus a
both/buffer-only/ramp-only/neither breakdown, and (b) a data-bound SVG
timeline schematic of ONE median event on a shared clock: a generator-RPM
lane (latency → plateau at ~2000rpm → dwell) directly above a battery-kW
lane (impulse rise/peak/decay → recovery, with energy/peak/duration
labelled), both keyed to a single t=0 engine-start-trigger marker — this is
the "explain the process" graphic Andrii asked for, distinct from the
existing distributional charts which explain the "findings." Both
`BufferImpulseChart` and `RampLatencyChart` (the M120 RangeBar
implementations) were REPLACED, not extended: `BufferImpulseChart` now
shows the 4 KPIs + `energyHist` + a log-scale capacity-turnover strip (1
pack → 39.4×, replacing the buggy inline "×" computation with the
`capacityMultiple` binding); `RampLatencyChart` now shows the 4 KPIs +
`latencyHistPos` (0.0s floor rendered as a separate muted bar) +
`firstPlateauRpmDist` via `CatBars` + `transitionSpeedHist`.

Verification. `ast.parse` clean on `compute_summary_arrays.py`.
`summary_arrays.json` regenerated via the validated frame_loader (indent=1,
ensure_ascii=False): diffed against the pre-M122 file — every pre-existing
scalar key in `bufferImpulse`/`rampLatency` (nEvents, energyWh, peakKw,
durationS, impulseTimeFractionPct, zeroLatencyPct, rampLatencyS,
plateauDwellS, transitionSpeedKmh) is byte-identical; every OTHER top-level
key in the file is byte-identical; only the 3 intended keys
(`bufferImpulse`, `rampLatency`, `startEventReconcile`) changed. Corpus
totals unaffected (239 drives / 6,591.7 km). `build_html.js`:
`REQUIRED_BLOCKS` gate and M94 stale-key gate both clean; wrote
`xtrail_dashboard.html` 1279KB; identical pre-existing hardcoded-literal
WARN list (9 items — "93 drives" etc., all pre-existing prose in unrelated
sections, none introduced by this pass). Render validation used
`renderToStaticMarkup` (synchronous SSR) rather than the jsdom harness this
session, per the project's own documented "`createRoot` stalls under
jsdom" convention: 11 targeted checks against `App`, `BufferImpulseChart`,
`RampLatencyChart`, and `EngineStartProcess` all PASS with 0 render
errors — App renders (9/9 tab buttons present), both rewritten charts
render ≥10/≥15 histogram bars respectively and bind the correct headline
figures (39.4× capacity multiple; 2000-rpm plateau spike), and the new
process schematic renders its SVG with the reconciliation figures (4304
triggers, 1901 both-gate) and both Gen./Batt. lanes present. Built HTML
confirmed to embed all three new keys (`startEventReconcile` ×4,
`capacityMultiple` ×3, `firstPlateauRpmDist` ×3).

Not run this session (flag for next full-chain pass in Andrii's
environment): the project's own jsdom 9-tab click-through harness
(`_jsdom_check.js`) and the T-01–T-04 acceptance-test suite — this
session's SSR-equivalent checks are a substitute, not a replacement, for
that chain. `drive_master.csv` untouched (no ingestion this session).

Milestone-numbering note: this entry is tagged M122, not M120, because
M120 was already assigned twice above (the I×V-alignment-gap finding dated
2026-08-13, and the RangeBar-chart addition dated 2026-08-14 that this
entry reworks) and M121 (third PID configuration) follows it — M122 is the
correct next-available tag under the corpus's actual current ceiling.

## M123 — 2026-08-14 — +2 Aug-14 evening highway legs; fourth raw-logging PID configuration; finer BMS-current cadence

Routine incremental ingestion of two Aug-14 evening drives
(`20260814_182203.csv`, `20260814_213416.csv`), lifting the corpus from
239 → **241 drives / 6,660.0 km / 1,033.87 kWh gross throughput / GTC
492.3 / FCE 246.2 / rf_efc 269.2**. Both legs are ~34 km `mixed_highway`
(k3 `highway_like`), `sign_check ok`, `ens_outlier_v2`-clean, and net-
neutral (net_draw_per100km_corr2p −0.54 / +0.20) — a highway-scale
buffer-closure pair to complement the day's urban micro-trips. They are
the first legs in the Aug 12–14 series to carry usable `deficit_80_120`
band time (488.1 s / 420.2 s, `deficit_80_120_valid=True`).

Two-pass current-sensor offset recalibrated −0.4137 → **−0.4156 A**
(n=2 domain-excluded). Degradation trending remains statistically null:
adjusted loaded-spread slope −0.188 mV/month (v2 OLS; CI [−0.805, 0.410],
P(slope>0)=0.282, n_clean=224); power-fade (vreg) slope +0.542 mΩ/month
T-controlled (CI [−1.503, 2.626], P(slope>0)=0.696, n_clean=128) — both
CIs straddle zero.

### Ingestion provenance / invariants

- Incremental protocol (no `run_pipeline`, no full ML recompute):
  archive 16 ML/domain columns → `analyze_bytes` × 2 → append+sort →
  `postprocess_master` → restore ML16 byte-exact for the 239 pre-existing
  rows → arrays-only `build_summary_arrays` (raw + frame loaders).
- **Pre-existing per-drive physical invariants: ALL ZERO** (distance,
  gross/net throughput, GTC, FCE, rf_efc, SoC, peaks, resistances,
  temperatures unchanged on all 239 rows).
- **ML16 restore byte-exact** (0 NaN-aware diffs on pre-existing rows).
- The only pre-existing-row changes are the 12 corpus-dependent columns
  that recalibrate by design with every ingestion: `I_offset_A_applied` /
  `I_offset_2p_A_applied` and their derived `offset_kwh_removed` /
  `net_draw_kwh_corr(2p)` / `energy_residual_kwh_corr(2p)` /
  `net_draw_per100km_corr(2p)`, plus the corpus-regression
  `cell_spread_loaded_p95_adj_mv` / `_adj_hub_mv`.
- Config: `vehicle.odometerKm` 42,545 → 42,614 (dash reading, Aug 14);
  `ambientByDrive` +2 (D5 [23,23]; D6 [16,15]); the "Aug 14" session /
  sessionGroup updated 4 → 6 drives, 6.8 → 75.1 km, type urban → mixed,
  so the ledger reconciles on-date (shortfall unchanged at 1 — the
  pre-existing multi-date grouping).

### Fourth raw-logging PID configuration

The two files carry **77 columns** — a fourth distinct logger set. Vs the
Aug-14 morning set they restore `[VCM] Motor RPM` and add `[BMS] HV
Battery Current (High)/(Low)`, `[BMS] Input/Output possible power (hp)`,
and nine `G0x` group-aggregate columns. Per standing instruction the `G0x`
columns are excluded from all calculations; the `Input/Output possible
power` channels remain unconsumed (candidate for a future BMS-envelope
headroom-utilisation analysis — see M121). `[VCM] Vehicle Speed` and
`[VCM] HV Battery Available Charge Display` remain absent, so obd_fallback
speed is engaged automatically (as designed) and `soc_vcm` is unpopulated.

### Polling-frequency step-up

Row-union logging cadence rose to **~14 Hz** (median inter-row dt 0.071 s),
the union of interleaved PID groups. The per-PID cadences that actually
drive the metrics: BMS current/voltage/SoC and VCM speed/RPM at
**~1.28–1.32 Hz** (0.76 s period; `I_sample_period_s` 0.759 / 0.779 s vs
the corpus median 1.266 s — a ~1.7× finer current-integration step),
and the pack-temperature PID at ~0.16 Hz (6.16 s). The finer current step
tightens the rectangular coulomb-integration quantisation and improves
capture of sub-second buffer transients (M116-class events); it does not
alter any cross-drive comparison, since all coulometric columns already
integrate on each drive's own native Δt.

### Validation

`py_compile` (all scripts) · arrays-only regen · `build_html.js`
(REQUIRED_BLOCKS + M94 stale-key gates pass) · SSR `renderToStaticMarkup`
+ jsdom (9 tab buttons click, 0 console errors, corpus 241 / 6,660 km
render) · leaf isolation-diff (code/JSX/CHANGELOG byte-identical; only
`drive_master.csv` / `summary_config.json` / `summary_arrays.json` /
`xtrail_dashboard.html` changed).
