# Battery exposure scenarios: independent analysis and prototype scenario model (2026-11-16)

Status: exploratory, independent re-analysis; nothing here is a released figure. All quantities are estimated, reconstructed or model-derived from logged
(app-reported) OBD channels; none is measured. No end-of-life or 80 % SOH date is produced (retraction M114 stands). `CAP_KWH = 2.1` and the 20,000 GTC threshold are
`verified:false`; the rated 5 Ah (Nissan Article-10, documentary, verified:false) and the legacy 2.1 kWh bases are both shown and labelled. Lithium plating is a
mechanism-level risk and is not observable from pack-level data; every "cold-charge" number below is an exposure count, not damage.
Intervals: calendar day = resampling cluster, percentile bootstrap, seed 42, 4000 draws (fewer where stated). Raw basis: `raw/` = sha256-verified originals (M366).

## 0. Data, own estimators and cross-checks

- Own extractor (`extract_1hz.py`): 665 raw files -> 1 Hz grid (absolute-second bins; current and voltage bin mean, 5 s hold; temperatures 120 s hold; the logger's 107 C sentinel values dropped).
  665 drives, 130 days, 654 drives with a current series, 657 with pack probes, 432 with the BMS charge-limit channel.
- Cross-check against the project: distance 10,795.4 km (master 10,738.8 km); throughput 5,375.1 Ah on the own zero-order-hold grid vs 5,148.08 Ah
  in `exposureVector` (linear, sign-aware rule): ratio 1.044. A linear sign-aware rule on the same grid gives 5,204.9 Ah (1.011 x project; `results/integration_rule.json`), so most of the difference is the interpolation rule across sign changes.
  **Gross throughput is integration-rule dependent at the 4 % level**; all Ah / GTC values below are on the own rule (multiply by 0.958 for the project rule).
- Sensor definition matters: Ah share at >= 35 C is 56.3 [47.3, 63.6] % on probe T1 (the project's 55.9 % is reproduced) but 45.0 [35.1, 53.1] % on the pack mean of the four probes;
  at >= 40 C: 31.4 [22.4, 39.3] % (T1) vs 13.3 [7.3, 19.1] % (pack mean). T1 reads 1.20 [1.04, 1.37] C above the pack mean.
- Odometer check (dashboard readings stored in the repo history, `results/odo_check.json`): from 2026-07-24 the logged distance is 83.6 % of the odometer distance
  (5,844 of 6,993 km). Interval 2026-10-17..11-03: odometer 467 km, logged 73.5 km. **The 14 empty days 2026-10-18..31 are unlogged driving, not a parked car**
  (the 351 h "gap" before 2026-11-01 is not a real park). Unlogged-distance factors used below: summer-pattern days 1.0791, autumn-pattern days 1.1965 (ASSUMPTION: unlogged km carry the same exposure per km).

## 1. Critique of the current exposure scenarios

1. **`cycleLife` (class x annual km x GTC/km).** One annual distance (21,132 km) times a class mix times class intensities. (a) The class is a per-drive label, but throughput is not proportional to km:
   an own per-drive decomposition gives Ah = 1.616 Ah per start + 0.3193 Ah/km + 13.58 Ah per stopped hour in autumn
   (summer 2.149 / 0.3438 / 20.49); the per-start term carries 35 % of autumn Ah and 17 % of summer Ah.
   A per-km intensity therefore understates a short-trip season and cannot represent trip count. (b) The intensities are fitted on a summer-heavy window; GTC/km (5 Ah basis) is 0.0925 [0.0842, 0.1043] in May-Aug vs 0.1198 [0.1003, 0.1525] in Sep-Nov.
   (c) "Observed logged mix" inherits the unlogged share (about 16 % of odometer km, more in autumn) and the holiday-trip weighting. (d) The scenario intervals are absent: class intensities are point values.
2. **`seasonalLife` (M28).** (a) Uniform monthly km and a two-level class mix by month; the data show a 7-fold monthly km swing and a season change in trip structure (median trip 7.3 [5.0, 10.3] km vs 2.4 [2.3, 2.4] km; drives per calendar day 2.70 [2.23, 3.19] vs 5.14 [4.30, 6.00]).
   (b) The cold throughput multiplier (1.182 in January, slope 0.6-1.6 %/C) is not supported inside the observed range: per-drive Ah/km against ambient with trip-length and speed controls has slope
   +0.15 %/C [-0.19, +0.52] below 20 C (n = 375, 89 days), i.e. throughput per km does not rise as it gets colder (down to -1 C ambient); what rises is the engine-on share
   (0.81 points per C of cooling [0.57, 1.06]). These are associations (season, route and period move together), not temperature effects.
   (c) The winter pack temperature is a class constant (city 4.0 C, highway 14.6 C in January) and `platingShare` is a 0 / 0.672 step by month, giving `platingCycleShare` 0.249.
   The sequence-aware state model below gives an Ah share below 10 C of 6.2 [4.7, 8.0] % in the normal-winter primary scenario and 14.6 [11.7, 18.1] % in the severe one: **M28 overstates the cold-cycle share several-fold** because warm restarts and in-drive warm-up are ignored.
   (d) `calendarAnnualFactor` 0.399 evaluates Arrhenius at monthly mean AMBIENT; the pack sits above ambient when parked (fitted asymptote +1.16 C summer, +3.41 C autumn) and stays warm for hours after each drive (tau 7.55 h),
   and a mean of a convex function is above the function of the mean. Year-mean pack factor in the primary scenario: 0.75 [0.70, 0.80] (Ea 50 kJ/mol), about 1.9 times the M28 value: **M28 understates the calendar thermal dose**.
   (e) Double counting: the hot-tail and the plating weights multiply the same GTC that the throughput multiplier already inflated, and `selectedConstant` carries the seasonal multiplier a second time through its mix.
3. **`kLadderScenarios` / `dodSocLevelSensitivity`.** Useful as sensitivity ladders, but (a) the DoD shape is assumed stationary forward ("forward DoD-shape ~ observed") while micro-cycle rate differs by season
   (own zig-zag half-cycles per hour 65.1 [57.0, 71.7] summer vs 31.2 [19.0, 42.2] autumn); (b) 99.8 % of the k = 2 damage sits in one SoC band, so the SoC ladder has no leverage; (c) both multiply a threshold with no provenance.
4. **`exposureVector`.** Sound as a window description. Limits: T1 only (hottest-reading probe; pack-mean shares are about 11 points lower at 35 C), end-sample attribution, window not annualised, and the unlogged 16 % is absent.
5. **`parkedTimeBudget`.** Right idea, same conclusion as here (parked hours dominate). Weaknesses: ambient = mean of two daytime-biased dash readings without a diurnal term (own fit: amplitude 5.97 C [5.11, 6.83], peak at 15.7 h;
   overnight parks see a colder ambient than either reading), a single pack-vs-ambient offset (the fitted offset differs by season), unlogged-driving gaps counted as parks (6 gaps, 255 h flagged; the October block is confirmed by the odometer), no SoC weighting, no Arrhenius dose.
6. **Common structural gaps.** No sequence structure (gaps, warm restarts), no joint (T, SoC, C-rate) exposure, no separation of calendar and cycle dose, no check against the odometer, no out-of-sample validation, no assumption-sensitivity ranking.

## 2. High-temperature exposure (logged window, summer-heavy)

| threshold (pack mean) | time share | Ah share | charge-Ah share | summer Ah share | autumn Ah share |
|---|---|---|---|---|---|
| >= 30 C | 62.3 [54.7, 68.8] % | 67.6 [60.3, 73.5] % | 66.7 [59.3, 72.7] % | 80.4 [74.6, 84.6] % | 39.1 [24.5, 50.2] % |
| >= 35 C | 38.6 [29.4, 46.9] % | 45.0 [35.1, 53.1] % | 44.0 [34.2, 52.2] % | 59.3 [49.1, 66.9] % | 13.0 [3.7, 21.4] % |
| >= 40 C | 10.3 [5.5, 15.2] % | 13.3 [7.3, 19.1] % | 12.8 [7.0, 18.5] % | 19.3 [11.7, 26.3] % | 0.0 [0.0, 0.0] % |
| >= 45 C | 0.1 [0.0, 0.2] % | 0.1 [0.0, 0.3] % | 0.1 [0.0, 0.2] % | 0.2 [0.0, 0.4] % | 0.0 [0.0, 0.0] % |

(128 days with probe data; T1-probe version in `results/descriptives.json`.) Per-drive quantiles (5 / 25 / 50 / 75 / 95 / max), summer: start [17.0, 23.5, 29.2, 35.0, 40.5, 47.5], end [20.2, 28.2, 34.0, 37.8, 42.0, 45.2], T1 max [20.0, 29.0, 36.0, 41.0, 46.0, 51.0];
autumn: start [11.0, 16.5, 21.0, 27.0, 33.8, 41.0], end [13.2, 18.5, 23.2, 30.1, 35.8, 38.8].

- **Who makes the hot tail.** By trip length: drives >= 100 km are 32 of 665 drives, carry 32 % of Ah but 56 % of the Ah at >= 35 C; trips < 3 km (336 drives) carry 2 %.
  By speed bin: 60-90 km/h holds 39 % of the hot Ah and 40-60 km/h 23 %; above 120 km/h under 1 %. By power: 5-30 kW holds 75 %.
  The hot tail is a **duration** effect (long summer trips reach thermal equilibrium), not a peak-power effect: Ah-weighted Arrhenius factor (Ea 50) rises from 0.989 (< 3 km) to 2.28 (>= 100 km).
- **Heating rate.** Own in-drive model (644 drives, 126 days): dT/dt = alpha fR(T) I^2 + (Tc - T)/tau_d with alpha = 0.0131 [0.0119, 0.0146] C per A^2 h (about 32.73 C/h at 50 A rms),
  tau_d = 0.99 h [0.92, 1.07], Tc = 23.9 + 0.22 x ambient (effective coolant-air temperature; cabin air is not logged). End-temperature MAE 0.73 C (persistence 3.21 C).
- **Hot soak after key-off.** Gaps below 1 h (n = 343): mean change 0.02 [-0.07, 0.10] C; no systematic post-drive rise at the probes.
- **SoC and charge while hot.** Mean SoC at >= 35 C 64.68 % vs 62.42 % below; charge Ah at >= 35 C and above 10 C-rate: 22.7 [17.1, 27.4] % of all charge Ah; at >= 40 C: 7.3 [4.0, 10.6] %.
- **Arrhenius indices (ASSUMPTION Ea 40-60 kJ/mol, ref 25 C).** Drive time-weighted factor: 1.47 [1.36, 1.56] / 1.65 [1.51, 1.77] / 1.87 [1.68, 2.03] for Ea 40 / 50 / 60;
  Ah-weighted: 1.55 [1.44, 1.64] / 1.76 [1.61, 1.88] / 2.02 [1.81, 2.18]. Summer vs autumn (Ea 50, time): 1.93 [1.79, 2.04] vs 1.15 [0.99, 1.29].
- **Parked-hot exposure (MODELLED; no logger while parked; outdoors per owner).** Cool-down model anchored at each key-off: 4,081.0 parked h vs 244.8 driving h; mean parked pack temperature 21.38 C;
  modelled parked hours >= 30 / 35 / 40 C: 535.1 / 168.2 / 24.6; parked factor (Ea 50) 0.88 [0.78, 0.98].
  **Parked time carries 90.1 [88.0, 91.8] % of the Arrhenius time dose of the window** (Ea 40: 91.1 [89.3, 92.7] %; Ea 60: 88.9 [86.7, 91.0] %).
  Parked SoC (hours-weighted, end-of-drive SoC): mean 60.52 %, 6.5 % of hours at >= 70 %. Caveat: this window total still contains the unlogged-driving gaps.

## 3. Low and sub-zero exposure

- **What exists.** Lowest pack-mean start 1.5 C, lowest probe 1.0 C, lowest ambient reading -1.0 C; **no sub-zero pack data**. Starts below 15 / 10 / 5 C: 68 / 13 / 1 drives
  on 33 / 10 / 1 days. Ambient below 10 / 5 / 0 C: 113 / 44 / 2 drives. Ambient source: the vehicle sensor at drive start / end only (uncalibrated).
- **Warm-up from cold (starts below 15 C: n = 68, 33 days; median trip 7.8 min).** Median rise after 5 / 10 / 20 min: 1.0 / 3.75 / 7.54 C
  (n = 55 / 21 / 8). Share of such drives that reach 15 C before key-off: 46 %; reach 20 C: 9 %
  (among those that do: median 20.9 min, 15.47 km, 7.73 Ah, 2.85 kWh throughput; censored medians).
  With tau_d about 1 h and 8-minute trips, **autumn-pattern trips end while the pack is still cold**; the pack is warmed mostly by chaining (warm restarts), not within a trip.
- **Cold-start fraction vs gap and ambient.** Table `startTemperatureByGapAndAmbient` in `results/descriptives.json`: at ambient 5-10 C the start is below 15 C in 24 % of starts after < 1 h but 88 % after 12-24 h;
  at ambient < 5 C: 46 % after < 1 h (n = 24).
- **Resistance vs temperature (own 1 s pulse proxy dV/dI, |dI| >= 20 A; reconstructed, not DCIR; n = 385 drives, 120 days, 8.5-44.0 C).** Arrhenius-in-T fit with SoC and cadence covariates:
  Ea_R = 17.58 kJ/mol [16.42, 18.66], R(25 C) = 112.0 mOhm [110.1, 113.6], local slope -2.664 mOhm/C at 25 C (project `vreg_R_pack` about -3.1; correlation of the two proxies 0.861).
  R(10 C)/R(25 C) = 1.456 [1.42, 1.49] (inside the data). **Extrapolated** (single-Ea ASSUMPTION): R(0)/R(25) = 1.914 [1.833, 1.992], R(-10)/R(25) = 2.569 [2.413, 2.722], R(-20)/R(25) = 3.528.
  The interval is statistical only; real cells usually steepen below 0 C, so the extrapolation is more likely low than high.
- **BMS derating IS visible in the data** (channel `[BMS] Input possible power`, 432 drives; fig. 9). Median limit 64.6 kW (channel ceiling) at 30-40 C, 49.0 kW at 10-15 C, 36.5 kW at 5-10 C, 37.2 kW below 5 C (one drive).
  Linear fit below 20 C (coldest probe, SoC covariate; 89,334 s on 60 days): 1.553 kW/C [1.45, 1.629], -1.01 kW per SoC point [-1.048, -0.962],
  33.92 kW at 0 C and SoC 60 % [32.72, 35.47] (about 19 C on 5 Ah); the linear EXTRAPOLATION reaches zero near -21.8 C (assumption; the real map is unknown below 1 C).
- **What charge rate the cold pack receives.** Coldest probe 5-10 C (15 drives, 10 days, 15.6 Ah charge): charge C-rate p50 / p95 / p99 / max = 3.1 / 12.99 / 16.62 / 19.14 C;
  94 % of that charge arrives with the engine running (regeneration with engine off: p99 9.87 C). At 30-40 C: 4.79 / 17.35 / 21.53 / 42.6 C.
  Peak charge power reaches 98 % of the logged limit at 5-10 C and 96 % below 5 C (share of charge seconds at >= 80 % of the limit: 11.6 % below 5 C vs 0.10 % at 20-30 C):
  **in the cold the vehicle charges up to the BMS limit, mostly from the engine, at 16-19 C peaks.** The cold pack is therefore not protected by low demand; it is protected only by the limit map.
- **Cold-charge exposure in the window.** Charge Ah with the coldest probe below 15 / 10 / 5 / 0 C: 89.11 / 17.04 / 1.46 / 0.0 Ah = 3.27 [2.03, 4.85] % / 0.63 [0.24, 1.15] % / 0.05 [0.00, 0.19] % / 0 of charge Ah
  (15 drives on 10 days below 10 C). Index (Ah x C-rate) below 10 C: 143.4. Per cold start (start < 10 C, n = 13): median 1.2 Ah charged below 10 C, peak 17.13 C, trip 2.37 km.
- **Scaling to a winter with autumn-like driving**: section 7 (scenarios S2, S3a-c).

## 4. Warm-up, cool-down, gap structure and the state model

| per calendar day | May-Aug | Sep-Nov |
|---|---|---|
| drives | 2.70 [2.23, 3.19] | 5.14 [4.30, 6.00] |
| km (logged) | 70.9 [48.0, 97.0] | 39.8 [24.2, 59.8] |
| Ah throughput | 32.8 [24.0, 42.5] | 23.8 [17.7, 31.2] |
| drive hours | 1.41 [1.07, 1.79] | 1.22 [0.94, 1.54] |
| starts after >= 4 h | 0.79 [0.66, 0.91] | 1.34 [1.14, 1.54] |
| starts with pack < 15 C | 0.05 [0.01, 0.12] | 0.89 [0.59, 1.26] |
| engine starts | 56.3 [39.7, 74.0] | 32.0 [21.0, 45.2] |
| median trip km / min | 7.3 [5.0, 10.3] / 17.7 [14.5, 22.3] | 2.4 [2.3, 2.4] / 7.9 [7.5, 8.4] |
| trips < 3 km | 31.1 [24.8, 37.8] % | 67.8 [61.3, 73.8] % |
| Ah per km | 0.463 [0.421, 0.522] | 0.599 [0.501, 0.763] |
| gap quantiles 10/25/50/75/90 %, h | [0.13, 0.37, 1.47, 8.42, 20.15] | [0.08, 0.15, 0.46, 4.58, 11.83] |
| gaps < 10 min | 14.8 [10.7, 18.9] % | 29.7 [25.8, 33.5] % |
| gaps >= 12 h | 20.7 [17.6, 24.4] % | 9.4 [7.4, 11.8] % |
| Ah in warm restarts (< 10 min) | 11.3 [7.0, 16.2] % | 19.5 [13.0, 27.4] % |
| km share below 60 km/h | 28 % | 49 % |

(Calendar days 113 / 70, logged days 74 / 56; empty days counted as zero here, which the odometer contradicts for 2026-10-18..31; weekday and hour-of-day tables in `results/descriptives.json`.)

- **Cool-down (park) model.** dT/dt = (A_eff(t) - T)/tau_p, A_eff = reconstructed daily-mean ambient + diurnal term + offset; closed form. Fit on 369 gaps >= 0.5 h (126 days): tau_p = 7.55 h [6.94, 8.26] (project 7.87 h),
  offset +1.16 C [0.33, 1.97] summer, +3.41 C [2.57, 4.2] autumn; MAE 0.97 C, bias -0.29 C (fig. 10).
  The pack asymptote above the dash ambient in autumn (+3.4 C) is unexplained (sensor bias, sheltered parking or underbody heat): it is the main lever of winter cold exposure after the weather itself.
- **Out-of-sample by season (the test the winter will repeat).** All sub-models fitted on May-Aug only, then run freely through Sep-Nov without re-anchoring (360 drives): start-temperature MAE 2.09 C (bias -0.91 C), end-temperature MAE 1.92 C;
  predicted Ah share below 15 C 7.0 % vs observed 7.9 %; at >= 35 C 9.8 % vs 11.8 %. Summer-fitted park model on autumn gaps >= 6 h: bias -2.07 C (the season offset).
  Full-window free run (665 drives, one initial temperature): start MAE 1.93 C, end MAE 1.8 C; Ah share >= 35 C 38.9 % simulated vs 44.4 % observed, below 15 C 1.97 % vs 2.54 %. **The state model is biased low at both tails by a few points of Ah share** (it smooths peaks); scenario tails inherit this.
- **SoC while parked.** Start SoC minus previous end SoC: -1.13 points for gaps < 1 h, -3.45 for 6-24 h (BMS re-estimate / standby draw); the parked SoC used below is the key-off value (assumption).

## 5. Dynamics stress

| per 100 km | May-Aug | Sep-Nov |
|---|---|---|
| charge episodes > 10 C / > 20 C | 179 [160, 204] / 25.7 [22.7, 28.7] | 189 [163, 224] / 22.2 [16.6, 29.7] |
| discharge episodes > 10 C / > 20 C | 147 [132, 167] / 22.1 [19.1, 25.9] | 139 [120, 163] / 13.9 [10.8, 17.3] |
| engine starts | 79.4 [71.8, 90.0] | 80.5 [70.3, 94.4] |
| hard accelerations (> 2 m/s2) | 11.7 [9.2, 15.3] | 14.3 [9.9, 20.6] |
| micro half-cycles (own zig-zag, 0.05 Ah) | 130 [118, 144] | 96 [73, 113] |
| **per drive hour** | | |
| charge episodes > 10 C / > 20 C | 89.6 [80.2, 97.7] / 12.9 [10.7, 14.8] | 61.8 [51.6, 71.5] / 7.3 [4.5, 10.4] |
| engine starts | 39.8 [36.0, 43.3] | 26.3 [21.5, 31.0] |
| engine-on time share | 45.5 [40.8, 49.0] % | 35.8 [30.1, 41.1] % |
| median peak charge / discharge C per drive | 22.4 [21.6, 23.4] / 24.4 [21.5, 26.9] | 18.4 [17.9, 19.2] / 15.9 [15.0, 17.4] |
| I rms, A | 33.61 | 28.58 |

C-rates on the rated 5 Ah basis (verified:false), native per-second extremes. Engine-on = logged rpm > 400. Episode counts depend on the logger cadence (regime mix by season: {'fast': {'autumn': 159, 'summer': 69}, 'slow': {'autumn': 201, 'summer': 224}}); cadence strata in the JSON.

- Episodes (all 665 drives): 19,571 charge episodes above 10 C (median 2 s, p95 9 s, max 37 s; 74 % with the engine on; SoC p5-p95 53.0-72.0 %; 51 % at pack mean >= 35 C, 1.9 % below 15 C);
  2,679 above 20 C (peak max 42.6 C; median speed 87 km/h); 2,159 discharge episodes above 20 C (median 1 s).
  Engine-start buffer impulse (max discharge current within 2 s of an rpm onset): median 56.1 [51.1, 60.9] A.
- **What scales with what.** Per-km rates of charge episodes, engine starts and hard accelerations do not differ between the seasons within their intervals (they follow the speed/acceleration pattern); per-hour rates fall in autumn because more time is spent stopped or slow. Discharge episodes above 20 C per 100 km are lower in autumn (22.1 [19.1, 25.9] vs 13.9 [10.8, 17.3]), as is the engine-start impulse (median 66 [64, 69] vs 44 [37, 50] A): peak discharge follows high-speed driving (and partly the logger cadence).
  Ah per km by speed bin is the same in both seasons (1-20 km/h: 1.194 vs 1.2372; 60-90 km/h: 0.4273 vs 0.393; 90-120 km/h: 0.1978 vs 0.1736):
  **throughput per km is a speed-bin property (7-fold from 1-20 to 90-120 km/h); the season changes the speed-bin and trip-length mix, not the per-bin intensity.** Trip-length-driven: per-start Ah, warm-up count, time below temperature thresholds, hot tail (long trips). Speed/acceleration-driven: C-rate episodes, engine starts per km, micro-cycles per km.
- SoC window (drive time): p1-p99 48.0-78.0 % summer, 47.5-79.5 % autumn; time at SoC >= 75 %: 2.2 % vs 6.7 %.

## 6. Missed factors

| factor | PID / column | computable now | size seen here | implementation |
|---|---|---|---|---|
| Parked calendar exposure at pack T | gaps, key-off T, dash ambient | yes (modelled) | 90 % of the Arrhenius time dose | state model of this study; replace dash ambient by hourly reanalysis by date |
| Time at SoC x T (calendar) | end-of-drive SoC x parked path | yes (modelled) | parked mean SoC 60.52 %; SoC term moves the dose by the gamma assumption (sec. 7) | SoC-weighted parked dose; report gamma 0-2 ladder |
| Unlogged driving | odometer readings in config history | yes | 16 % of km since 2026-07-24; 84 % in 2026-10-17..11-03 | odometer-interval factor; mark gaps with odometer km as "not parked" |
| Integration rule of gross throughput | current samples | yes | 4.4 % (hold vs linear sign-aware) | report both rules as a bracket |
| Probe choice (T1 vs pack mean vs coldest) | 4 probes | yes | 11 points of Ah share at 35 C; T1 +1.2 C | exposure by hottest AND coldest probe |
| Cell temperature gradient | probe spread | yes | mean spread 2.98 [2.67, 3.32] C; p95 of drive maxima 9.0 C | gradient-hours as an exposure axis |
| I^2 R heat / current rms | current, R(T) proxy | yes (model) | 23.77 kWh in the window, 97.0 W mean while driving, 1.2 % of throughput energy | already inside the thermal model |
| Charge acceptance / BMS limits | Input / Output possible power | yes (432 drives) | limit falls 1.553 kW per C below 20 C | derating map by (T, SoC); binding-share monitor in winter |
| Regen-while-cold vs engine-charge-while-cold | current, rpm | yes | 94 % of charge below 10 C is engine-on | split the cold index by source |
| Idle / HVAC / standstill load | speed = 0 current | yes | standstill 2.0 % (summer) / 3.5 % (autumn) of Ah; engine-on share at standstill 8 % vs 17 % | per-stopped-hour Ah term by ambient |
| Coolant / intake temperatures | HV coolant, battery intake air, engine IAT | partly | HV coolant at start tracks pack start (r = 0.808); battery intake air on 270 drives only (-100 sentinel later) | use as Tc input where present |
| Battery fan / heater state | not logged | no | unknown | look for a fan-duty PID; else infer from tau_d changes |
| Altitude / grade | GPS altitude | 53 drives only | median range 145 m | grade-resolved regen only on those drives |
| Calendar age | registration 2024-08-07 | yes | 824 days old; the window is 22 % of the pack's life | state it; first two winters are unobserved |
| Day / night, weekday | clock | yes | night (21-06 h) Ah share 14 % / 10 % | kept implicitly by whole-day resampling |
| Driver style | speed derivative | yes | correlation of positive kinetic energy per m with Ah/km: 0.462 | covariate in the per-drive throughput model |
| Micro-cycle depth spectrum | cumulative Ah | yes | median half-cycle 0.178 Ah (3.6 % of 5 Ah) | depth histogram per season as exposure |
| Self-heating by resistance growth | R(T) x I^2 | model only | R doubles from 25 to 0 C (extrapolated) | inside the thermal model (fR) |
| Logger cadence | sampling period | yes | episode counts and R proxy shift with cadence (R: -2.944 % in slow regime) | cadence covariate everywhere |

## 7. Adjusted scenario model (prototype, `scenario_model.py`)

**Design.** (a) Whole calendar days are the resampling blocks (drive sequence, clock times, gaps, per-slice current statistics stay intact). Pools: summer-pattern = May-Aug days (85 eligible days, 267 drives), autumn/cold-season pattern = Sep-Nov days (55 days, 353 drives).
Excluded days: {'ambiguous logging': 21, 'missing channels': 8, 'unlogged (odometer)': 14} ("ambiguous logging" 2026-05-19..06-08 is an ASSUMPTION; "unlogged" follows the odometer). Season map of the primary scenario: Jun-Aug summer pattern, May and Sep half/half, Oct-Apr autumn pattern (owner statement).
(b) Climate: the repo's own monthly normals (`seasonalLife.assumptions.monthlyTempC`, Kyiv, user-supplied external climatology; no external lookup was made), interpolated to the day; each source day keeps its own anomaly. The reconstructed window ambient is -0.97 C vs those normals on average.
(c) Temperature transform of a source day placed in a target month: ambient shift = target daily mean - source daily mean, applied to every ambient reading of that day; pack temperature from the state model (park: tau_p, diurnal term, offset by season, winter offset = autumn fit; drive: I^2 fR(T) heating + relaxation to Tc = c0 + c1 x ambient);
R(T) scaling of the heat through the fitted Ea_R; throughput per km NOT raised in the cold by default (kappa = 0, data) with the M28 range as sensitivity; charge derating = the logged limit map linearly extrapolated in temperature, charge above the cap kept at the capped rate (exposure-conservative); the driving itself (speeds, currents, SoC) is unchanged.
Engine-on share is not transformed (it rises about 0.8 points per C of cooling in the data; its throughput consequence is inside kappa). (d) Annual distance: the primary scenario tilts the day draw (exponential tilt on day km) so that the expected distance equals the odometer lifetime mean 21,132 km; the untilted version gives 26,165 [18,367, 35,864] km.

**Replay validation.** The observed eligible day sequence replayed with simulated (not read) pack temperature: Ah share >= 35 C 39.4 % simulated vs 45.0 % observed; below 15 C 1.87 % vs 2.56 %;
cycle Arrhenius factor (Ea 50) 1.787 vs 1.766; starts below 15 C 65 vs 63.

**Scenario grid** (mean [2.5 %, 97.5 %] over 4000 day-block draws; the interval holds estimation and one-year realisation variability, NOT assumption uncertainty). Scenario notes:
- `S0_window_annualised_asLogged`: naive annualisation of the logged May-Nov window: every month draws from ALL 183 window days (no exclusion), no temperature transform, no odometer calibration (this is what the current blocks extrapolate from)
- `S1_autumn_like_year`: all months use the Sep-Nov day pool with the monthly normal ambient (untilted)
- `S2_balanced_owner_expected`: PRIMARY: Jun-Aug summer-pattern days, May and Sep half/half, Oct-Apr autumn-pattern days (owner statement), repo monthly normals, unlogged-distance factor, day draw tilted so that the expected annual distance equals the odometer lifetime mean 21,132 km
- `S2u_balanced_untilted`: as S2 without the tilt to the odometer lifetime mean (pool days drawn uniformly)
- `S2b_balanced_loggedBasis`: as S2u without the unlogged-distance factor (logged distance only)
- `S3a_mild_winter`: S2 with Dec-Feb +4 C (Nov, Mar +2 C): Jan mean about +1 C
- `S3b_cold_winter`: S2 with Dec-Feb -6 C (Nov, Mar -3 C): Jan mean about -9 C
- `S3c_severe_winter`: S2 with Dec-Feb -12 C (Nov, Mar -6 C): Jan mean about -15 C
- `S4_hot_summer_plus3`: S2 with Jun-Aug +3 C
- `S5_high_km_25k`: S2 with the day draw tilted towards long-distance days (exponential tilt on day km) to 25,000 km per year
- `S6_low_km_12k`: S2 tilted towards short-distance days to 12,000 km per year
- `S7_summer_like_year`: all months use the May-Aug day pool with the monthly normal ambient (contrast case)

| metric | S0 | S1 | S2 | S2u | S2b | S3a | S3b | S3c | S4 | S5 | S6 | S7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| annual km | 21,439 [14,930, 29,195] | 21,899 [13,107, 33,344] | 21,100 [15,442, 27,815] | 26,165 [18,367, 35,864] | 22,925 [16,124, 31,284] | 21,100 [15,442, 27,815] | 21,100 [15,442, 27,815] | 21,100 [15,442, 27,815] | 21,100 [15,442, 27,815] | 24,958 [17,781, 33,918] | 12,042 [9,683, 14,752] | 34,579 [22,648, 48,780] |
| drives per year | 1,322 [1,109, 1,541] | 2,808 [2,450, 3,172] | 2,240 [1,981, 2,516] | 2,280 [2,016, 2,551] | 1,944 [1,720, 2,173] | 2,240 [1,981, 2,516] | 2,240 [1,981, 2,516] | 2,240 [1,981, 2,516] | 2,240 [1,981, 2,516] | 2,272 [2,009, 2,547] | 2,111 [1,859, 2,374] | 1,234 [991, 1,478] |
| Ah throughput | 10,683 [8,124, 13,554] | 13,082 [9,824, 17,010] | 12,374 [10,068, 14,974] | 14,174 [11,311, 17,504] | 12,345 [9,842, 15,229] | 12,374 [10,068, 14,974] | 12,374 [10,068, 14,974] | 12,374 [10,068, 14,974] | 12,374 [10,068, 14,974] | 13,751 [10,982, 16,854] | 8,729 [7,424, 10,147] | 16,311 [11,784, 21,378] |
| GTC, 5 Ah rated basis | 2,137 [1,625, 2,711] | 2,616 [1,965, 3,402] | 2,475 [2,014, 2,995] | 2,835 [2,262, 3,501] | 2,469 [1,968, 3,046] | 2,475 [2,014, 2,995] | 2,475 [2,014, 2,995] | 2,475 [2,014, 2,995] | 2,475 [2,014, 2,995] | 2,750 [2,196, 3,371] | 1,746 [1,485, 2,029] | 3,262 [2,357, 4,276] |
| FCE, 5 Ah rated basis | 1,068 [812, 1,355] | 1,308 [982, 1,701] | 1,237 [1,007, 1,497] | 1,417 [1,131, 1,750] | 1,234 [984, 1,523] | 1,237 [1,007, 1,497] | 1,237 [1,007, 1,497] | 1,237 [1,007, 1,497] | 1,237 [1,007, 1,497] | 1,375 [1,098, 1,685] | 873 [742, 1,015] | 1,631 [1,178, 2,138] |
| GTC, 2.1 kWh legacy basis | 1,844 [1,402, 2,343] | 2,257 [1,693, 2,937] | 2,135 [1,738, 2,585] | 2,447 [1,951, 3,023] | 2,131 [1,698, 2,630] | 2,135 [1,738, 2,585] | 2,135 [1,738, 2,585] | 2,135 [1,738, 2,585] | 2,135 [1,738, 2,585] | 2,373 [1,894, 2,910] | 1,504 [1,279, 1,750] | 2,818 [2,034, 3,695] |
| FCE, 2.1 kWh legacy basis | 922 [701, 1,171] | 1,128 [846, 1,469] | 1,067 [869, 1,292] | 1,223 [976, 1,512] | 1,065 [849, 1,315] | 1,067 [869, 1,292] | 1,067 [869, 1,292] | 1,067 [869, 1,292] | 1,067 [869, 1,292] | 1,187 [947, 1,455] | 752 [639, 875] | 1,409 [1,017, 1,848] |
| GTC per km (5 Ah) | 0.1005 [0.0895, 0.1141] | 0.1225 [0.0980, 0.1526] | 0.1183 [0.1041, 0.1339] | 0.1095 [0.0956, 0.1265] | 0.1088 [0.0953, 0.1257] | 0.1183 [0.1041, 0.1339] | 0.1183 [0.1041, 0.1339] | 0.1183 [0.1041, 0.1339] | 0.1183 [0.1041, 0.1339] | 0.1113 [0.0972, 0.1277] | 0.1454 [0.1344, 0.1566] | 0.0953 [0.0846, 0.1084] |
| Ah share, pack < 10 C, % | 0.2 [0.1, 0.5] | 5.8 [4.0, 8.2] | 6.2 [4.7, 8.0] | 5.3 [3.9, 7.1] | 5.1 [3.7, 6.8] | 2.9 [2.0, 4.0] | 10.9 [8.6, 13.7] | 14.6 [11.7, 18.1] | 6.2 [4.7, 8.0] | 5.5 [4.1, 7.3] | 9.1 [7.2, 11.3] | 2.2 [1.4, 3.1] |
| Ah share, pack < 0 C, % | 0.00 [0.00, 0.00] | 0.05 [0.01, 0.12] | 0.05 [0.01, 0.12] | 0.05 [0.01, 0.10] | 0.04 [0.01, 0.10] | 0.00 [0.00, 0.00] | 1.13 [0.74, 1.60] | 4.03 [3.04, 5.24] | 0.05 [0.01, 0.12] | 0.05 [0.01, 0.11] | 0.09 [0.02, 0.18] | 0.04 [0.01, 0.11] |
| Ah share, pack >= 35 C, % | 38.2 [25.9, 49.5] | 9.6 [2.5, 17.6] | 19.3 [11.7, 27.6] | 23.9 [15.0, 33.3] | 25.1 [15.9, 34.9] | 19.5 [11.8, 27.7] | 19.0 [11.4, 27.3] | 18.8 [11.1, 27.0] | 21.6 [13.8, 30.1] | 22.9 [14.2, 31.9] | 8.3 [3.8, 13.7] | 40.7 [28.2, 52.1] |
| hot-tail Ah >= 35 C | 4,131 [2,275, 6,449] | 1,307 [261, 2,843] | 2,408 [1,271, 3,786] | 3,419 [1,860, 5,366] | 3,127 [1,696, 4,916] | 2,432 [1,285, 3,815] | 2,370 [1,237, 3,719] | 2,340 [1,215, 3,675] | 2,698 [1,506, 4,130] | 3,175 [1,713, 5,009] | 733 [309, 1,267] | 6,749 [3,552, 10,634] |
| hot-tail Ah >= 40 C | 1,886 [736, 3,393] | 103 [0, 370] | 965 [342, 1,794] | 1,478 [547, 2,692] | 1,368 [505, 2,493] | 966 [342, 1,794] | 965 [342, 1,794] | 965 [342, 1,794] | 1,110 [404, 2,045] | 1,353 [506, 2,488] | 203 [19, 484] | 2,601 [1,064, 4,477] |
| charge Ah, pack < 10 C | 15 [4, 31] | 414 [355, 474] | 420 [361, 478] | 414 [355, 474] | 346 [296, 396] | 209 [161, 257] | 716 [645, 784] | 947 [870, 1,022] | 420 [361, 478] | 416 [357, 474] | 435 [377, 495] | 186 [137, 238] |
| charge Ah, pack < 0 C | 0 [0, 0] | 3 [0, 7] | 3 [0, 7] | 3 [0, 7] | 2 [0, 6] | 0 [0, 0] | 83 [58, 108] | 272 [236, 309] | 3 [0, 7] | 3 [0, 7] | 3 [0, 7] | 3 [0, 8] |
| charge Ah, pack < -10 C | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 5.4 [1.1, 11.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| cold-charge index < 10 C, Ah x C (derated) | 129 [32, 265] | 3,443 [2,962, 3,928] | 3,485 [3,000, 3,953] | 3,443 [2,962, 3,928] | 2,877 [2,475, 3,283] | 1,737 [1,339, 2,135] | 5,952 [5,395, 6,504] | 7,873 [7,271, 8,470] | 3,485 [3,000, 3,953] | 3,452 [2,973, 3,927] | 3,593 [3,107, 4,076] | 1,804 [1,284, 2,370] |
| same, no derating | 129 [32, 265] | 3,450 [2,969, 3,938] | 3,492 [3,007, 3,961] | 3,450 [2,969, 3,938] | 2,883 [2,482, 3,291] | 1,738 [1,339, 2,136] | 6,008 [5,441, 6,563] | 8,121 [7,498, 8,734] | 3,492 [3,007, 3,961] | 3,460 [2,979, 3,939] | 3,598 [3,112, 4,083] | 1,836 [1,299, 2,428] |
| cold-charge index < 0 C, Ah x C (derated) | 0 [0, 0] | 21 [0, 56] | 22 [0, 57] | 21 [0, 56] | 18 [0, 47] | 0 [0, 0] | 674 [470, 886] | 2,095 [1,823, 2,373] | 22 [0, 57] | 21 [0, 56] | 23 [1, 58] | 25 [0, 81] |
| charge Ah above the extrapolated limit | 0.0 [0.0, 0.2] | 4.0 [1.9, 6.7] | 3.7 [1.7, 6.4] | 4.0 [1.9, 6.7] | 3.3 [1.5, 5.6] | 0.9 [0.2, 2.2] | 24.1 [16.4, 32.9] | 78.6 [60.5, 97.8] | 3.7 [1.7, 6.4] | 3.9 [1.8, 6.6] | 3.2 [1.5, 5.4] | 7.6 [2.5, 14.6] |
| starts with pack < 15 C | 135 [83, 196] | 862 [741, 981] | 877 [763, 993] | 860 [740, 979] | 719 [619, 819] | 762 [653, 876] | 981 [860, 1,099] | 1,041 [916, 1,165] | 875 [761, 992] | 864 [746, 980] | 913 [805, 1,028] | 269 [206, 341] |
| starts with pack < 0 C | 0 [0, 0] | 14 [5, 24] | 14 [5, 25] | 14 [5, 24] | 11 [4, 20] | 0 [0, 1] | 132 [101, 165] | 330 [274, 385] | 14 [5, 25] | 14 [5, 25] | 16 [6, 28] | 12 [3, 23] |
| Ah while pack < 15 C | 202 [111, 305] | 1,821 [1,649, 1,989] | 1,832 [1,662, 1,998] | 1,820 [1,649, 1,988] | 1,522 [1,379, 1,662] | 1,415 [1,252, 1,578] | 2,314 [2,128, 2,495] | 2,697 [2,478, 2,908] | 1,831 [1,660, 1,998] | 1,823 [1,656, 1,994] | 1,855 [1,682, 2,027] | 872 [689, 1,053] |
| cycle Arrhenius factor, Ea 50 | 1.755 [1.542, 1.957] | 1.128 [0.957, 1.296] | 1.291 [1.137, 1.449] | 1.396 [1.218, 1.568] | 1.422 [1.239, 1.599] | 1.323 [1.172, 1.478] | 1.250 [1.093, 1.411] | 1.216 [1.056, 1.382] | 1.332 [1.173, 1.496] | 1.373 [1.203, 1.545] | 1.018 [0.911, 1.128] | 1.726 [1.520, 1.915] |
| cycle dose, 25 C-equivalent Ah, Ea 50 | 18,851 [12,943, 25,931] | 14,907 [9,533, 21,848] | 16,044 [11,689, 21,052] | 19,877 [14,079, 26,552] | 17,643 [12,460, 23,497] | 16,441 [12,006, 21,502] | 15,534 [11,270, 20,488] | 15,110 [10,930, 19,996] | 16,547 [12,085, 21,693] | 18,964 [13,525, 25,257] | 8,912 [6,941, 11,151] | 28,342 [18,411, 39,995] |
| calendar dose driving, 25 C-eq. h, Ea 50 | 791 [566, 1,059] | 717 [483, 1,020] | 704 [531, 901] | 857 [625, 1,131] | 757 [551, 998] | 724 [548, 923] | 678 [510, 872] | 657 [492, 849] | 725 [549, 927] | 821 [603, 1,073] | 421 [339, 511] | 1,113 [738, 1,554] |
| calendar dose parked, 25 C-eq. h, Ea 50 | 6,977 [6,454, 7,515] | 5,798 [5,475, 6,155] | 5,882 [5,584, 6,195] | 5,969 [5,660, 6,300] | 5,969 [5,660, 6,300] | 6,125 [5,823, 6,446] | 5,589 [5,297, 5,892] | 5,362 [5,077, 5,660] | 6,257 [5,943, 6,585] | 5,950 [5,638, 6,279] | 5,640 [5,345, 5,942] | 6,174 [5,693, 6,644] |
| parked dose, SoC-weighted (gamma 1) | 7,771 [7,202, 8,377] | 6,500 [6,154, 6,882] | 6,563 [6,226, 6,924] | 6,662 [6,321, 7,024] | 6,662 [6,321, 7,024] | 6,835 [6,492, 7,201] | 6,233 [5,901, 6,586] | 5,978 [5,654, 6,321] | 6,979 [6,625, 7,356] | 6,640 [6,296, 6,997] | 6,286 [5,958, 6,618] | 6,868 [6,329, 7,412] |
| year-mean pack Arrhenius factor, Ea 40 | 0.893 [0.833, 0.956] | 0.763 [0.718, 0.814] | 0.769 [0.731, 0.809] | 0.789 [0.747, 0.834] | 0.787 [0.745, 0.830] | 0.797 [0.759, 0.837] | 0.733 [0.697, 0.773] | 0.705 [0.668, 0.744] | 0.804 [0.765, 0.844] | 0.785 [0.743, 0.829] | 0.723 [0.692, 0.756] | 0.832 [0.764, 0.901] |
| Ea 50 | 0.890 [0.815, 0.969] | 0.736 [0.680, 0.798] | 0.746 [0.700, 0.796] | 0.773 [0.719, 0.828] | 0.769 [0.716, 0.824] | 0.776 [0.729, 0.826] | 0.710 [0.665, 0.758] | 0.682 [0.637, 0.729] | 0.791 [0.743, 0.842] | 0.766 [0.715, 0.821] | 0.688 [0.649, 0.727] | 0.830 [0.745, 0.916] |
| Ea 60 | 0.897 [0.807, 0.994] | 0.717 [0.651, 0.792] | 0.734 [0.678, 0.794] | 0.767 [0.701, 0.836] | 0.763 [0.698, 0.830] | 0.765 [0.708, 0.826] | 0.698 [0.644, 0.756] | 0.671 [0.618, 0.728] | 0.790 [0.732, 0.852] | 0.759 [0.697, 0.825] | 0.662 [0.617, 0.709] | 0.842 [0.739, 0.946] |
| parked share of calendar dose, % | 89.8 [87.1, 92.3] | 89.0 [85.5, 92.0] | 89.3 [87.0, 91.5] | 87.5 [84.4, 90.3] | 88.8 [85.9, 91.4] | 89.5 [87.1, 91.6] | 89.2 [86.8, 91.4] | 89.1 [86.6, 91.4] | 89.6 [87.3, 91.8] | 87.9 [85.0, 90.6] | 93.1 [91.8, 94.2] | 84.8 [80.3, 89.1] |
| mean parked pack T, C | 21.2 [20.0, 22.4] | 18.0 [17.1, 18.9] | 17.9 [17.2, 18.7] | 18.2 [17.3, 19.0] | 18.2 [17.3, 19.0] | 18.9 [18.2, 19.7] | 16.4 [15.6, 17.3] | 14.9 [14.1, 15.8] | 18.5 [17.8, 19.3] | 18.1 [17.3, 18.9] | 17.3 [16.6, 18.0] | 18.3 [16.9, 19.6] |
| parked hours < 0 C | 0 [0, 0] | 52 [12, 105] | 55 [15, 111] | 52 [12, 105] | 52 [12, 105] | 1 [0, 6] | 491 [348, 648] | 1,173 [995, 1,351] | 55 [15, 111] | 53 [13, 106] | 61 [17, 123] | 170 [55, 344] |
| parked hours >= 30 C | 821 [584, 1,080] | 480 [281, 706] | 615 [449, 801] | 683 [501, 877] | 683 [501, 877] | 629 [457, 820] | 604 [439, 787] | 598 [435, 779] | 856 [637, 1,090] | 667 [489, 860] | 435 [285, 605] | 868 [628, 1,118] |
| engine starts | 17,110 [12,345, 22,460] | 17,639 [11,571, 25,150] | 17,531 [13,305, 22,405] | 20,844 [15,534, 27,179] | 18,251 [13,614, 23,718] | 17,531 [13,305, 22,405] | 17,531 [13,305, 22,405] | 17,531 [13,305, 22,405] | 17,531 [13,305, 22,405] | 20,066 [15,011, 25,922] | 10,906 [8,823, 13,251] | 27,143 [18,713, 36,593] |
| charge episodes > 10 C | 38,898 [28,278, 50,997] | 41,198 [27,810, 58,034] | 41,168 [31,688, 51,913] | 48,587 [36,610, 62,715] | 42,539 [32,063, 54,805] | 41,168 [31,688, 51,913] | 41,168 [31,688, 51,913] | 41,168 [31,688, 51,913] | 41,168 [31,688, 51,913] | 46,846 [35,429, 59,956] | 26,283 [21,348, 31,973] | 63,129 [44,261, 84,654] |
| charge episodes > 20 C | 5,322 [3,530, 7,482] | 4,874 [2,450, 8,198] | 5,003 [3,380, 7,062] | 6,286 [4,154, 9,020] | 5,531 [3,668, 7,903] | 5,003 [3,380, 7,062] | 5,003 [3,380, 7,062] | 5,003 [3,380, 7,062] | 5,003 [3,380, 7,062] | 5,980 [3,958, 8,559] | 2,671 [1,966, 3,531] | 9,074 [5,861, 12,897] |
| discharge episodes > 20 C | 4,294 [2,911, 5,900] | 3,039 [1,546, 4,975] | 3,769 [2,628, 5,121] | 4,673 [3,203, 6,442] | 4,147 [2,846, 5,699] | 3,769 [2,628, 5,121] | 3,769 [2,628, 5,121] | 3,769 [2,628, 5,121] | 3,769 [2,628, 5,121] | 4,460 [3,044, 6,123] | 2,004 [1,453, 2,636] | 7,898 [5,340, 10,900] |
| coldest start of the year, C | 3.5 [1.0, 6.8] | -2.9 [-4.3, -1.3] | -2.9 [-4.3, -1.3] | -2.9 [-4.3, -1.3] | -2.9 [-4.3, -1.3] | 0.9 [-0.4, 2.4] | -8.7 [-10.2, -7.0] | -14.5 [-16.2, -12.8] | -2.9 [-4.3, -1.3] | -2.9 [-4.3, -1.3] | -3.0 [-4.3, -1.4] | -4.2 [-7.7, -1.6] |

Ah by pack-temperature bin and by SoC bin for every scenario: `results/scenario_grid.csv` (metrics `ah_T_*`, `ah_SoC_*`); fig. 1-4.

**Reading.**
- Distance: the naive annualisation of the window (S0) gives 21,439 [14,930, 29,195] km; the untilted balanced year 26,165 [18,367, 35,864] km (above the odometer lifetime mean 21,132: the Sep-Nov pool of 55 eligible days contains one multi-day long trip, and the unlogged factor adds 20 %); the interval (-30 % / +37 %) shows that **annual distance is not identified by a half-year window**, which is why the primary scenario is anchored on the odometer.
- Throughput: on the same 21,132 km the balanced year needs 2,475 [2,014, 2,995] GTC (5 Ah) = 2,135 [1,738, 2,585] GTC (2.1 kWh basis), i.e. 0.1183 GTC/km against 0.1005 for the window annualisation: the autumn-pattern months raise the per-km intensity by 18 %.
- Comparison with the current blocks (2.1 kWh basis; own integration rule is 1.044 x the project rule, so divide own values by it): `cycleLife` 1,696-2,380 GTC/yr (observed mix 1,753), `seasonalLife` 1,839-1,976; S2 on the project rule: 2,045 [1,664, 2,476].
  The point value for the owner-expected year is above the observed-mix row by 17 % and above the M28 mid by 8 %, **but the day-block interval contains both current values**: on annual throughput the current blocks are not contradicted, they are unsupported (no interval, and right for partly wrong reasons: M28 adds a cold multiplier the data do not show, while it misses the per-start term of short trips and the unlogged km).
  They **overstate the cold-cycle share** (M28 24.9 % of cycles below 10 C vs 6.2 [4.7, 8.0] % here; 10.9 [8.6, 13.7] % in a cold and 14.6 [11.7, 18.1] % in a severe winter), **overstate the hot share for a full year** (Ah at modelled pack mean >= 35 C: 38.2 [25.9, 49.5] % for the annualised window vs 19.3 [11.7, 27.6] % in S2; the state model reads about 6 points low at this tail, observed window 45 %) and **understate the calendar thermal dose** (M28 factor 0.399 vs 0.75 [0.70, 0.80]).
- Cold charge: a normal winter with autumn-like driving multiplies the window's cold-charge index (annualised S0: 129 [32, 265] Ah x C below 10 C) by about 27; charge below 0 C goes from zero observed to 3 [0, 7] Ah per year (cold winter 83 [58, 108], severe 272 [236, 309]).
  With the linearly extrapolated limit map only 3.7 [1.7, 6.4] Ah per year would exceed the cap in S2 (78.6 [60.5, 97.8] in the severe winter): with the extrapolated map the index below 10 C is 3,485 [3,000, 3,953] against 3,492 [3,007, 3,961] without any cap in S2, and 7,873 [7,271, 8,470] against 8,121 [7,498, 8,734] in the severe winter: the logged demand already sits at or below the limit, so derating as extrapolated barely changes the exposure count. Mechanism-level risk (plating) is not assessed.
- Calendar: parked time carries 89.3 [87.0, 91.5] % of the Arrhenius time dose in every scenario; +3 C in summer raises the year factor by 6 %, a severe winter lowers it by 9 %.
- Distance scenarios: 12k vs 25k km changes GTC by 1.58x for 2.07x the distance (GTC/km 0.145 vs 0.111): extra distance comes as long trips with low per-km turnover but a larger hot tail (3,175 [1,713, 5,009] vs 733 [309, 1,267] Ah >= 35 C).

**Global sensitivity to assumptions** (S2, one fixed day sequence; 5,376 model runs; uniform ASSUMPTION ranges listed in `results/sensitivity.json`; fig. 5-8). Total-order Sobol indices (largest four) and the spread of each output over the assumption ranges:

| output | mean [2.5 %, 97.5 %] over assumptions | dominant assumptions (total-order index) |
|---|---|---|
| gtc_5Ah_rated | 2,647 [2,393, 2,939] | f_a 0.39, kappa 0.36, w_off 0.18, winter_shift 0.05 |
| calendarDose_hEq | 6,743 [5,757, 7,778] | tau_p 0.56, c1 0.21, winter_shift 0.15, kappa 0.03 |
| calendarDose_SoCweighted_hEq | 6,658 [5,371, 8,152] | tau_p 0.35, gamma 0.35, winter_shift 0.09, c1 0.09 |
| cycleDose_AhEq | 1.913e+04 [1.544e+04, 2.398e+04] | c1 0.35, Ea_age 0.34, w_off 0.15, kappa 0.14 |
| coldChargeStress_AhxC_lt10 | 4,788 [976.3, 9,308] | winter_shift 0.58, tau_p 0.11, kappa 0.06, off_w 0.04 |
| coldCharge_ah_lt0 | 68.22 [0, 276.4] | winter_shift 0.68, tau_p 0.22, off_w 0.13, EaR 0.03 |
| ahShare_T_lt10 | 0.0733 [0.0158, 0.13] | winter_shift 0.61, tau_p 0.14, off_w 0.05, EaR 0.03 |
| ahShare_T_ge35 | 0.2528 [0.1755, 0.3321] | c1 0.84, w_off 0.10, EaR 0.07, tau_p 0.06 |
| warmups_Tstart_lt15 | 747.2 [522.3, 961.2] | winter_shift 0.31, tau_p 0.28, w_off 0.18, f_a 0.17 |

Reading: winter ambient dominates every cold output, followed by the parked time constant and the winter parking offset; the charge-derating multiplier and the R(T) extrapolation are minor for the index as defined (they matter for mechanism, not for the count);
the hot share is governed by the in-drive coolant-air slope c1 (cabin air is unlogged); annual GTC by the unlogged-distance factor and the cold-throughput slope kappa; the calendar dose by tau_p, c1 and winter ambient. The ageing activation energy Ea changes the cycle dose strongly but the year-total calendar dose little (hot and cold halves of the year offset around the 25 C reference).
For the cold outputs the assumption spread (e.g. cold-charge index 976-9,308) is several times wider than the day-block interval (3,000-3,953): **the scenario uncertainty is structural, not statistical.**

**Predictive layer for the observable proxies** (`predictive.py`, `results/predictive.json`). Model: ln R = a + (Ea_R/R)(1/T - 1/Tref) + b SoC + c cadence + beta t + delta step(2026-09-30).
- Own pulse proxy, 385 drives / 120 days: trend -6.6 %/yr [-16.2, +2.7] without the step; with the step: trend -1.0 %/yr [-12.8, +11.2], step -2.6 % [-5.9, +0.3]. No trend is established and none is excluded (window too short).
- Loaded p95 cell spread (master column): trend +11.0 mV/yr [+6.7, +15.9] without the step, +3.8 [+0.2, +7.5] with it (step +3.5 mV [+2.2, +5.1]): 65 % of the apparent trend is absorbed by the step at the logger-change date. Model-derived association; cause unidentified.
- Hold-out by month (fit May-Aug, predict Sep-Nov resistance): mean log error -0.46 % [-2.19, +1.27]; but +5.78 % in the 5-15 C band (n = 18): the summer-fitted Arrhenius slope already under-predicts the coldest data, a first sign that one activation energy will not hold below 10 C.
- Identification: correlation of calendar time with cumulative Ah 0.9899, with Arrhenius-weighted cumulative Ah 0.9693; variance inflation of the time term when cumulative Ah is added: 99.3. **Calendar and cycle ageing cannot be separated on one vehicle by regression**; only their sum is estimable, and the step shares variance with it (correlation 0.7305).
- Power: day-residual sd 5.5 %, lag-1 autocorrelation 0.194. Minimum detectable resistance trend (80 % power): 16.6 %/yr now with the step (11.45 without); 7.61 %/yr at one year (4.09 without the step); 1.99 %/yr at two years.
- Proposed form for the full year: a state-space model per proxy, y_t = f(T_t, SoC_t, I_t, cadence_t) + x_t + step_t + e_t, with latent x_t driven by the exposure doses of this study, x_t = x_(t-1) + beta_cal dDoseCal_t + beta_cyc dDoseCyc_t + w_t; because the two doses are collinear, fit beta on ONE combined dose with the split fixed by a prior ratio ladder (e.g. 30/50/70 % calendar) and report the ladder; a shared latent across resistance and spread; predictive intervals for the proxies only.
  What the full year adds: temperature range down to sub-zero (identifies R(T) curvature, the limit map and the parking offset), decorrelation of temperature from calendar time (the season returns: correlation of time with 1/T is 0.5317 now), a second pass through the same temperatures (May 2027 vs May 2026 at matched T is the cleanest trend test), and distance from the step date. What remains unidentified: calendar vs cycle split, capacity fade (no observable), cell-level behaviour, and any effect of the unlogged 16 %.

## 8. Recommendations (ranked) and what to pre-register now

1. **Anchor distance and coverage on the odometer.** Record the dash odometer at every ingestion (already standing) and add a per-interval logged-share stage; mark gaps that contain odometer km as "not parked". Largest single bias found (16 % of km; one false 351 h park).
2. **Parked temperature.** Add hourly reanalysis ambient by date (free, retroactive to 2024-08-07, covers the two unobserved winters) and a cheap in-car logger near the pack for 2-4 weeks per season to calibrate the offset (+1.2 / +3.4 C here) and tau_p. Parked time is about 90 % of the calendar dose and the offset is the second lever of cold exposure.
3. **Replace class x km by the day-block sequence model** with the state model; report the joint exposure (Ah by pack T, SoC, C-rate; parked hours by T and SoC), calendar and cycle dose separated, both capacity bases, odometer-anchored distance, and the assumption tornado beside every scenario.
4. **Cold monitoring from the first frost:** per drive the charge-limit map by (coldest probe, SoC), the share of charge seconds at >= 80 % of the limit, charge Ah and Ah x C below 10 / 5 / 0 / -10 C split engine-on vs regeneration, and the warm-up curve. Keep the limit PIDs in the logging profile at the highest affordable rate (they are sparse: 120 s hold here).
5. **Reference drive protocol** (monthly, same route, after >= 12 h park, noted ambient): gives matched-condition resistance / spread points and a clean cold-start warm-up curve; the cheapest gain in trend power.
6. **Report throughput as a bracket of integration rules** (hold vs linear sign-aware, 4.4 %), and exposure by pack mean, hottest and coldest probe.
7. **Fix the logging profile for the whole winter** (no PID-set or unit change; if unavoidable, log the date as a pre-declared step).
8. **Validation plan:** hold-out by month (done here for Sep-Nov: start MAE 2.09 C); rolling-origin predictive checks each ingestion; update triggers below.

**Pre-register now (before winter data), so that winter is a true out-of-sample test** (frozen in `results/thermal_params.json`, `results/scenario_results.json`):
- Frozen parameters: tau_p 7.55 h, offsets +1.16 / +3.41 C, alpha 0.01309, tau_d 0.987 h, Tc = 23.88 + 0.220 A, Ea_R 17.58 kJ/mol, limit map 33.92 + 1.553 T -1.01 (SoC - 60) kW.
- Predictions to score on Dec-Feb drives (day-clustered): (P1) free-run start-temperature MAE <= 3 C and |bias| <= 2 C; (P2) Ah share below 10 C within the S2-S3b band for the realised ambient; (P3) resistance proxy at 0 C = 1.914 x R(25) [1.833, 1.992] (expected to FAIL high if the slope steepens);
  (P4) charge limit at coldest probe 0 C and SoC 60 %: 33.92 kW [32.72, 35.47], at -10 C: 18.4 kW; (P5) Ah per km at matched trip length and speed not higher than in autumn (kappa = 0) against the M28 alternative +6..16 % per 10 C;
  (P6) peak charge C-rate below 0 C <= the limit-map value; (P7) engine-on share +0.8 points per C of cooling.
- Update triggers: a prediction outside its band on >= 10 drives / 5 days; any pack reading below 0 C (first sub-zero data: refit R(T) and the limit map with a curvature term); a change of the logged-share factor by more than 5 points; the 2027-02-11 and 2027-05-11 looks (N-01).
- Decision rule: predictions are scored before any refit; refits are reported as new versions with the old predictions kept.

## Limits

One vehicle, one driver, one half-year; summer-heavy; parked temperature never logged; ambient from an uncalibrated vehicle sensor at drives only; cabin / coolant-air temperature and fan state unlogged; state model biased low at both temperature tails by a few points of Ah share; day anomalies treated as exchangeable across months; driving behaviour assumed unchanged in the cold
(owner expectation, untested); unlogged driving assumed to resemble logged driving; all thresholds are analysis bands, not identified BMS or damage thresholds; capacity bases and the 20,000 GTC threshold are verified:false; no ageing, life or SOH statement is made.

## Files (all under `analyses/exposure_scenarios_2026-11-16/`)

`extract_1hz.py`, `common.py`, `build_drives.py`, `build_slices.py`, `thermal.py`, `thermal_model.py`, `descriptives.py`, `scenario_model.py`, `sensitivity.py`, `predictive.py`, `make_report.py`;
`results/`: `drives.csv`, `crate_events.csv`, `pulse_R.csv`, `warmup_cold_starts.csv`, `slices.npz`, `validation.json`, `odo_check.json`, `thermal_params.json`, `descriptives.json`, `scenario_results.json`, `scenario_grid.csv`, `scenario_draws.npz`, `sensitivity.json`, `predictive.json`;
`figures/`: fig1-fig11 (SVG).

![fig1](figures/fig1_ah_by_pack_temperature.svg)
![fig2](figures/fig2_annual_gtc.svg)
![fig3](figures/fig3_cold_charge_stress.svg)
![fig4](figures/fig4_calendar_af.svg)
![fig5](figures/fig5_tornado_cold_charge.svg)
![fig6](figures/fig6_tornado_calendar.svg)
![fig7](figures/fig7_tornado_gtc.svg)
![fig8](figures/fig8_tornado_hot_share.svg)
![fig9](figures/fig9_bms_charge_limit.svg)
![fig10](figures/fig10_cooldown_validation.svg)
![fig11](figures/fig11_month_structure.svg)
