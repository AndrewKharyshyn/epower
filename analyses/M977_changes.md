# M977 changes: plainer wording, part 1

Source: `xtrail_summary.jsx` (spec `analyses/M977_spec.md`). Wording only. Numbers are shown as their source expressions (`S.*` keys or variables read from them); the bindings are unchanged.

## Overview

### Dataset, Odometer card

- Before: ``` {`dash reading as of ${S.odometerAsOf}; external, not derivable from the logs`} ```
- After: ``` {`read from the dash as of ${S.odometerAsOf}; it cannot be worked out from the logs`} ```

### Dataset, Logged share card

- Before: ``` the odometer includes pre-logging km, and ${S.kmLoggedAfterOdometerDate} km of the logged total were logged after that reading`} ```
- After: ``` the odometer also counts km driven before logging began, and ${S.kmLoggedAfterOdometerDate} km of the logged total came after that reading`} ```

### Dataset, counts by basis

- Before: ``` Energy metrics that integrate the battery current: {ci.n} drives ```
- After: ``` Energy figures, which are added up from the battery current: {ci.n} drives ```

- Before: ``` Drives eligible for engine-off (EV) run analysis (ev_valid): {ev.n} on ```
- After: ``` Drives that can be used to study engine-off (EV) running (ev_valid): {ev.n} on ```

- Before: ``` Gross capacity turnover (GTC) counts the energy cycled through the battery, charge plus discharge, divided by the selected reference capacity. ```
- After: ``` Gross capacity turnover (GTC) is all the energy that went into and out of the battery, divided by the selected reference capacity. ```

### Distance by month, lead

- Before: ``` MyNISSAN shows at least {f(head.cloudOutsideKm,0)} km of speed-supported movement outside those logs. ```
- After: ``` MyNISSAN shows at least {f(head.cloudOutsideKm,0)} km of movement outside those logs, counted only where a speed reading supports it. ```

### Distance by month, legend

- Before: ``` possible extra distance: also counts the odometer rise across cloud gaps longer than 35 s, where it is unknown whether the car was driven or logged (a how-we-count choice, not a confidence interval) ```
- After: ``` possible extra distance: also counts the odometer rise across cloud gaps longer than 35 s. For these gaps it is unknown whether the car was driven or logged. This is a counting choice, not a confidence interval ```

### Distance by month, days without rows

- Before: ``` The cloud export has rows only while the car is in use, so an empty square is a day without cloud rows, normally a day the car stood still. It is not a data failure. ```
- After: ``` The cloud export has rows only while the car is in use. An empty square is a day without cloud rows, normally a day the car stood still. It is not a data failure. ```

### Distance by month, how we calculated it

- Before: ``` It is not added to the bars, because it may include logged driving. The possible extra distance (range) adds it to the MyNISSAN value; it is not a bound or an interval, because driving that the cloud did not register (for example during a delivery interruption) cannot be excluded. ```
- After: ``` It is not added to the bars, because part of it may already be in the OBD logs. The possible extra distance (range) adds it to the MyNISSAN value. This range is not a bound or an interval: the cloud may not have registered some driving (for example during a delivery interruption), and that cannot be excluded. ```

- Before: ``` In the logged drives the same rule reproduces the OBD distance only partly (last column of the table). The earlier cross-check (M739) found the cloud distance of logged drives relative to OBD to differ by {f(100*B.m739Reference.aggregateSignedDifferenceRelative,1)}% in aggregate [ ```
- After: ``` For the logged drives, the same rule finds only part of the OBD distance (last column of the table). An earlier cross-check (M739) compared the two distances for logged drives. The cloud distance differed from OBD by {f(100*B.m739Reference.aggregateSignedDifferenceRelative,1)}% overall [ ```

- Before: ``` %] and by more in the shortest-length stratum ( ```
- After: ``` %], and by more for the shortest group of drives ( ```

- Before: ``` Rule settings varied: padding, time shift, speed-support window, speed floor and step-gap ({B.gridCombinations} combinations). The 25 s step-gap setting is shorter than the 30 s cloud sampling interval, so it moves nearly every step into the long-gap class; the table therefore shows the range with and without it. ```
- After: ``` We varied these rule settings: padding, time shift, speed-support window, speed floor and step gap ({B.gridCombinations} combinations). The 25 s step-gap setting is shorter than the 30 s cloud sampling interval, so it turns nearly every step into a long gap. The table therefore shows the range with and without it. ```

### Logged distance against the dash odometer

- Before: ``` Between the dash readings of {D.window.from} and {D.window.to} the odometer advanced {T.dashKm} km and the logged drives of those days cover {f(T.loggedKm)} km: the logged share of dash-odometer distance is {pc(T.share)} ({D.nIntervals} intervals, {D.nDrives} drives on {D.nLoggedDays} logged days). The dash distance not in the logs, {f(T.notInLogsKm)} km, also contains any difference between the app and dash distance scales and the reading-day ambiguity; it is not a measurement of driving without the logger. The logged total is below the distance driven in this window. ```
- After: ``` Between the dash readings of {D.window.from} and {D.window.to} the logs cover {pc(T.share)} of the distance on the dash odometer ({D.nIntervals} intervals, {D.nDrives} drives on {D.nLoggedDays} logged days). The odometer advanced {T.dashKm} km, and the logged drives of those days cover {f(T.loggedKm)} km. The remaining {f(T.notInLogsKm)} km are not a measurement of driving without the logger. They also contain any difference between the app and dash distance scales, and the one-day uncertainty about when the dash was read. The logged total is below the distance driven in this window. ```

### Logged distance against the dash odometer, chart note

- Before: ``` Light bar: dash-odometer advance; dark bar: logged km. * one end of the interval is a reading derived from a neighbouring reading and interval, not read from the dash. The interval shares run from {pc(D.shareRange&&D.shareRange[0])} to {pc(D.shareRange&&D.shareRange[1])}; this is the raw range including reading-day ambiguity (one day), not an uncertainty. Counting the reading day in the following interval instead gives {pc(D.followingDayConvention&&D.followingDayConvention.share)} ({f(D.followingDayConvention&&D.followingDayConvention.loggedKm)} km). This table starts at {D.window.from}; the all-time logged km / dash ODO figure on this page has a different window. ```
- After: ``` Light bar: km added on the dash odometer; dark bar: logged km. * One end of this interval was not read from the dash; it was derived from a neighbouring reading and interval. The interval shares run from {pc(D.shareRange&&D.shareRange[0])} to {pc(D.shareRange&&D.shareRange[1])}. This is the raw range, including the one-day uncertainty of the reading day; it is not an uncertainty interval. If the reading day is counted in the following interval instead, the share is {pc(D.followingDayConvention&&D.followingDayConvention.share)} ({f(D.followingDayConvention&&D.followingDayConvention.loggedKm)} km). This table starts at {D.window.from}; the all-time logged km / dash ODO figure on this page covers a different window. ```

### Logged distance, app-distance counter

- Before: ``` the app distance counter advances within logged drives by {f(W.odometerAdvanceKm)} km (logged distance {f(W.loggedKm)} km); a further {f(W.unloggedGapKm)} km of counter advance lies in {W.nGapSteps} gaps between consecutive logged drives (anomaly and R1-adjacent steps excluded). The counter advances almost only while logging, so it does not show driving outside the logs. ```
- After: ``` the app's distance counter rose by {f(W.odometerAdvanceKm)} km during logged drives (logged distance {f(W.loggedKm)} km). It rose by a further {f(W.unloggedGapKm)} km in {W.nGapSteps} gaps between consecutive logged drives (anomaly and R1-adjacent steps are left out). The counter rises almost only while logging, so it does not show driving outside the logs. ```

### Battery Operating Map, note

- Before: ``` The pooled sample is every qualifying engine run (above 400 rpm and long enough to pass the minimum-start filter) in all {S.totalDrives} drives. Drives are split into city, mixed and highway, as on the Comparison tab. The median is printed below each bar. The pp figure between the trigger and stop labels is the loop width, the stop median minus the trigger median. ```
- After: ``` The sample is every engine run above 400 rpm that is long enough to pass the minimum-start filter, in all {S.totalDrives} drives. Drives are split into city, mixed and highway, as on the Highway vs city tab. The median is printed below each bar. The figure in percentage points (pp) between the trigger (engine starts) and stop labels is the loop width: the stop median minus the trigger median. ```

### Battery Operating Map, reading

- Before: ``` City driving has the wide loop. The engine lets the battery fall to {ct.lo}–{ct.hi}% before it starts, then recharges it to {cs.lo}–{cs.hi}%. Highway driving has a narrow loop: the engine starts at {ht.lo}–{ht.hi}% and stops at {hs.lo}–{hs.hi}%. Under sustained load the controller therefore keeps the battery in a narrow band and cycles the engine around it. It does not run long charge-and-hold blocks. ```
- After: ``` City driving has the wide loop. The battery falls to {ct.lo}–{ct.hi}% before the engine starts, and the engine stops at {cs.lo}–{cs.hi}%. Highway driving has a narrow loop: the engine starts at {ht.lo}–{ht.hi}% and stops at {hs.lo}–{hs.hi}%. Under sustained load the controller therefore keeps the battery in a narrow band and switches the engine on and off around it. It does not charge the battery in long blocks and then hold it. ```

### Battery Draw Spectrum

- Before: ``` Why gross: the e-POWER controller steers SoC back toward a target band during every trip. A net figure (discharge minus charge) therefore mostly shows where the battery happened to end up, and it drifts toward zero on longer drives however hard the battery worked. Bands span the 10th to 90th percentile within each drive class, with the median marked. Raw minimum-to-maximum ranges are not used, so a few near-zero or negative-net trips do not stretch the low end. ```
- After: ``` Why gross: the e-POWER controller steers SoC back toward a target band during every trip. A net figure (discharge minus charge) therefore mostly shows where the battery ended up. On longer drives it drifts toward zero, however hard the battery worked. Each bar covers the 10th to 90th percentile of its drive class, with the median marked. The full minimum-to-maximum range is not used, so a few trips with near-zero or negative net energy do not stretch the low end. ```

### Observed drives, boundary drive

- Before: ``` Boundary drive {o.file} (ambient readouts at the Cold limit; {o.physicalRegime} by the time-weighted mean) is assigned to {o.assignedRegime.charAt(0).toUpperCase()+o.assignedRegime.slice(1)} by owner decision (2026-10-13). ```
- After: ``` One drive sits on the boundary: {o.file}. Its outside-temperature readings are at the Cold limit, and its time-weighted mean is {o.physicalRegime}. It is assigned to {o.assignedRegime.charAt(0).toUpperCase()+o.assignedRegime.slice(1)} by owner decision (2026-10-13). ```

- Before: ``` Descriptive only; route mix and season are confounded.</>} ```
- After: ``` Descriptive only: route mix and season change together with the thermal class and are not separated here.</>} ```

### Cohort support

- Before: ``` Cohort support (descriptive support accounting, not an interval; the leave-one-day-out range is descriptive, not a confidence interval; the two metrics use different eligible sets (gross: drives with an energy integral; fuel: drives with a logged, app-calculated fuel rate); the effective numbers weight each drive or day by its share of the cohort km, the weights of the distance-weighted metrics). ```
- After: ``` Cohort support. This table shows how much data stands behind each thermal class. It is a description, not an interval; the leave-one-day-out range is also descriptive, not a confidence interval. The two metrics use different drives: gross needs an energy integral, fuel needs a logged, app-calculated fuel rate. The effective numbers weight each drive or day by its share of the cohort km, the same weights as in the distance-weighted metrics. ```

### Cohort support, sensitivity

- Before: ``` Sensitivity to the boundary assignment: with the physical threshold class ({ra.map( ```
- After: ``` Sensitivity to the boundary assignment: if the class followed the temperature threshold alone ({ra.map( ```

- Before: ``` The displayed cohorts keep the assigned class (shoulder by owner decision, M426; cold by physical threshold, sensitivity shown). Cold stays exploratory: a small number of days is not independent winter exposure, and Cold is not compared with the other cohorts here (trip mix, season and temperature differ together between the rows; they are not separated here). ```
- After: ``` The displayed cohorts keep the assigned class (Shoulder by owner decision; Cold by the threshold is shown here as a sensitivity). Cold stays exploratory: a small number of days is not independent winter exposure. Cold is not compared with the other cohorts here, because trip mix, season and temperature differ together between the rows and are not separated. ```

### What this study found, buffer

- Before: ``` `The pack is turned over about ${I.gtcPer1000km} times per 1,000 km (gross throughput divided by the ${I.capRef} capacity reference), while the median drive uses a state-of-charge band of ${I.socBandPp} percentage points.`, ```
- After: ``` `The battery is turned over about ${I.gtcPer1000km} times per 1,000 km: this is charge plus discharge, divided by the ${I.capRef} capacity reference. The median drive uses a state-of-charge band of ${I.socBandPp} percentage points.`, ```

- Before: ``` `One vehicle, ${I.dateRange}; this interprets a usage pattern and was not tested against an alternative such as a controller SoC policy; the turnover scales with the capacity reference.`}); ```
- After: ``` `One vehicle, ${I.dateRange}. This interprets a usage pattern; it was not tested against an alternative such as a controller SoC policy. The turnover figure scales with the capacity reference.`}); ```

### What this study found, fuel (range shown)

- Before: ``` `Fuel-logged trips of about 2 km or more: pooled (distance-weighted) ${d1(F.range[0])} to ${d1(F.range[1])} L/100 km, logged / app-calculated, depending on the pre-registered distance threshold (1.5 to 2.5 km) and fuel quantity. This is a range of point estimates, not an interval (${basis}). ${mid}`, ```
- After: ``` `Fuel-logged trips of about 2 km or more used ${d1(F.range[0])} to ${d1(F.range[1])} L/100 km (pooled, weighted by distance; logged / app-calculated). The value depends on the pre-registered distance threshold (1.5 to 2.5 km) and on the fuel quantity used. This is a range of point estimates, not an interval (${basis}). ${mid}`, ```

### What this study found, fuel (single figure shown)

- Before: ``` `Fuel-logged trips of about 2 km or more: pooled (distance-weighted) ${d1(F.est)} L/100 km, 95% interval ${d1(F.ci[0])} to ${d1(F.ci[1])}, logged / app-calculated (${basis}). ${mid}`, ```
- After: ``` `Fuel-logged trips of about 2 km or more used ${d1(F.est)} L/100 km, 95% interval ${d1(F.ci[0])} to ${d1(F.ci[1])} (pooled, weighted by distance; logged / app-calculated; ${basis}). ${mid}`, ```

### What this study found, cloud

- Before: ``` `Under the counting rule below, MyNISSAN shows at least ${fmt(Math.round(I.cloud.outsideKm))} km of speed-supported movement outside the OBD logs, against ${fmt(Math.round(I.cloud.obdKm))} km logged in the same snapshot.`, ```
- After: ``` `MyNISSAN shows at least ${fmt(Math.round(I.cloud.outsideKm))} km of movement outside the OBD logs, against ${fmt(Math.round(I.cloud.obdKm))} km logged in the same snapshot. Under the counting rule below, movement counts only where a speed reading supports it.`, ```

### What this study found, cell-voltage spread

- Before: ``` "Loaded cell-voltage spread fits a later level shift better than a steady trend; capacity loss was not measured.", ```
- After: ``` "Cell-voltage spread under load fits a later level shift better than a steady trend; capacity loss was not measured.", ```

- Before: ``` `In the loaded p95 cell-voltage spread series: ${I.stepStatement}`, ```
- After: ``` `The spread is the gap between the highest and the lowest cell voltage; the series uses its 95th percentile (p95) under load in each drive. ${I.stepStatement}`, ```

- Before: ``` "The shift date was chosen after viewing the data; cadence, balancing and season are not ruled out; degradation is neither established nor excluded."}); ```
- After: ``` "The shift date was chosen after viewing the data. Logger sampling rate (cadence), cell balancing and season are not ruled out as causes. Degradation is neither established nor excluded."}); ```

## Conclusions

### What the evidence supports, lead

- Before: ``` "Each statement below is one conclusion, the kind of evidence behind it (its label) and a link to the register group that holds the figures and caveats." ```
- After: ``` "Each statement below gives one conclusion, a label for the kind of evidence behind it, and a link to the figures and caveats." ```

### What the evidence supports, caveat

- Before: ``` Each statement is qualified: open the evidence register for coverage, counts and intervals. A label is an evidence tier, not a confidence level. Corpus at build time: ```
- After: ``` Every statement has limits: open the evidence register for coverage, counts and intervals. A label is an evidence tier, not a confidence level: it says what kind of evidence there is, not how certain the statement is. The record at build time: ```

- Before: ``` canonical exclusions. Each statement carries its evidence tier:</p> ```
- After: ``` canonical exclusions. The labels are:</p> ```

- Before: ``` Derived: computed from logged channels by a stated rule or selection. Modelled: taken from a fitted model whose assumptions and fit quality are stated. ```
- After: ``` Derived: calculated from the logged data with a stated rule or selection. Modelled: taken from a fitted model, with its assumptions and fit quality stated. ```

### Statements, System architecture

- Before: ``` {`The traction battery is described as a power buffer, not the vehicle's energy source: fuel is the energy source, the generator converts it, and the pack is consistent with smoothing power delivery through repeated shallow charge–discharge on this logged data (one vehicle, ${S.dateRange}; not tested against an alternative such as a controller SoC policy).`} ```
- After: ``` {`The traction battery is described as a power buffer, not the vehicle's energy source. Fuel is the energy source, and the generator converts it. In this logged data the pack is consistent with smoothing power delivery through repeated shallow charge and discharge (one vehicle, ${S.dateRange}; not tested against an alternative such as a controller SoC policy).`} ```

- Before: ``` {`Engine restarts coincide with brief, bounded battery discharge impulses on ${S.startEventReconcile?.bufferGatePct}% of start triggers, and engine speed steps through discrete plateaus consistent with discrete generator load points; impulses occupy ~${S.bufferImpulse?.impulseTimeFractionPct}% of time.`} ```
- After: ``` {`On ${S.startEventReconcile?.bufferGatePct}% of engine-start triggers, the battery gives a brief, bounded discharge impulse at the same time. These impulses take up ~${S.bufferImpulse?.impulseTimeFractionPct}% of the time. Engine speed moves in steps between plateaus, consistent with the generator using discrete load points.`} ```

### Statements, Battery buffering

- Before: ``` {`${M294.engOnPct}% of observed pack charge occurred with the engine on; ${M294.engOffBrakePct}% occurred during engine-off braking; a further ${M294.overlapPct}% overlapped braking and engine-on, where the physical generator/regen split is unidentified. Net SoC change is a poor work metric because the buffer usually lands near where it started.`} ```
- After: ``` {`${M294.engOnPct}% of the observed pack charge came while the engine was on, and ${M294.engOffBrakePct}% came during engine-off braking. The engine-on share includes ${M294.overlapPct}% that came while the car was also braking; there the split between generator and regeneration is unidentified. Net SoC change is a poor measure of battery work, because the battery usually ends near where it started.`} ```

- Before: ``` (charge/discharge ${M294.chargeOverDischarge}); this is arithmetic for any pack with nearly balanced charge and discharge and is not evidence of buffer use; its Monte Carlo sensitivity range for alignment choices (not a confidence interval) is small and skewed upward; it does not cover the choice of integration rule, which moves the total by about ${integrationRuleShift()} %.`} ```
- After: ``` (charge/discharge ${M294.chargeOverDischarge}). This is arithmetic for any pack with nearly balanced charge and discharge and is not evidence of buffer use. The Monte Carlo sensitivity range for alignment choices (not a confidence interval) is small and skewed upward. It does not cover the choice of integration rule, which moves the total by about ${integrationRuleShift()} %.`} ```

### Statements, SoC control

- Before: ``` {`The SoC ceiling is higher during highway driving; in subsequent urban drives ${M294.socFirstElevH != null ? `an elevation is resolved within ${M294.socFirstElevH} h` : "no elevation is resolved at any tested window"}${M294.socLowerH.length ? `, and within ${M294.socLowerH.join(" h and ")} h the ceiling is lower than the baseline (unadjusted p)` : ""}; no time course is established. This is consistent with demand-triggered adaptation; non-significance does not prove a reset mechanism.`} ```
- After: ``` {`The SoC ceiling (the upper end of the band in use) is higher during highway driving. In later urban drives ${M294.socFirstElevH != null ? `a raised ceiling is resolved within ${M294.socFirstElevH} h` : "no raised ceiling is resolved at any tested window"}${M294.socLowerH.length ? `, and within ${M294.socLowerH.join(" h and ")} h the ceiling is lower than the baseline (unadjusted p)` : ""}. No time course is established. This is consistent with a controller that adapts to demand; a non-significant result does not prove a reset mechanism.`} ```

- Before: ``` "Near the top of the buffer the logged signature is consistent with the engine being motored to dissipate surplus regen (the unfuelled state is inferred, not measured), and the operating window narrows at the highest speeds." ```
- After: ``` "Near the top of the SoC range, the logs are consistent with the engine being turned without fuel to use up surplus braking energy (the unfuelled state is inferred, not measured). At the highest speeds the battery works in a narrower SoC window." ```

### Statements, Engine & generator

- Before: ``` "Engine start/stop timing is well-described by a five-variable model of SoC, speed, temperature, recent demand and state duration, which predicts better than SoC alone, though the absolute skill is low — a behavioural description, not the manufacturer's algorithm." ```
- After: ``` "A model with five inputs (SoC, speed, temperature, recent demand and time in the current engine state) predicts engine starts and stops better than SoC alone. Its absolute skill is low. It describes behaviour; it is not the manufacturer's algorithm." ```

- Before: ``` `Engine rotating time (logged engine speed above 400 rpm; rotating, not necessarily fuelled) is ${S.engineRuntime.totals.supportedOnPer10kKm.toFixed(1)} h per 10,000 km of RPM-supported time (95% day-clustered interval ```
- After: ``` `The engine rotates (logged engine speed above 400 rpm; rotating, not necessarily fuelled) for ${S.engineRuntime.totals.supportedOnPer10kKm.toFixed(1)} h per 10,000 km of RPM-supported time (95% day-clustered interval ```

### Statements, Engine & generator (two places)

- Before: ``` The manufacturer states a generator-only role; dependence on demand or road speed is not tested here.` ```
- After: ``` The manufacturer states a generator-only role. Whether the time depends on demand or road speed is not tested here.` ```

### Statements, High-speed power blending

- Before: ``` "High-speed engine-on discharge is consistent with control strategy — transient blending plus SoC steering — rather than generator saturation; no event meets the declared sustained-saturation screen and calculated-load headroom was still logged at the top speed reached." ```
- After: ``` "At high speed the battery sometimes discharges while the engine runs. This is consistent with control strategy (short power blending plus SoC steering), not with a generator at its limit. No event meets the declared sustained-saturation screen, and the calculated engine load still showed headroom at the top speed reached." ```

### Statements, Regenerative braking

- Before: ``` "Apparent kinetic-energy recovery is the energy returned to the battery divided by the kinetic energy of the speed drop (assumed mass; no correction for grade or losses). The ratio does not say why." ```
- After: ``` "Apparent kinetic-energy recovery is the energy put into the battery divided by the kinetic energy the car lost while slowing (assumed mass; no correction for grade or losses). The ratio does not say why it changes with speed." ```

### Statements, Driving-condition effects

- Before: ``` "Operating regime is sequenced, not random: same-type drives cluster together above the independence baseline across the logged period." ```
- After: ``` "The order of drive types is not random: across the logged period, drives of the same type follow each other more often than they would if each drive were independent." ```

### Statements, Thermal behaviour

- Before: ``` the hottest probe stayed within an observed band under sustained highway load (not a thermal limit), with a small, consistent probe-to-mean gradient.`} ```
- After: ``` the hottest probe stayed within an observed band under sustained highway load. This band is not a thermal limit. The gap between the hottest probe and the pack mean was small and consistent.`} ```

- Before: ``` "Between drives, a warm pack keeps part of its temperature excess above ambient across multi-hour gaps. The first-order cooling fit summarises these pairs and depends on the mix of gap lengths. Its in-sample R² is negative (held-out errors are on the Thermal tab), so no cooling time constant is claimed as a pack property." ```
- After: ``` "Between drives, a warm pack stays partly warmer than the outside air, even after gaps of several hours. A simple first-order cooling fit summarises these gaps and depends on the mix of gap lengths. Its R² is negative on the data it was fitted to (held-out errors are on the Thermal tab), so no cooling time constant is claimed as a pack property." ```

### Statements, Cycling

- Before: ``` "Most cycling is shallow. If deeper cycles are weighted more heavily (generic k=2), the weighted cycle sum is far below the flat cycle count. This is a scenario only: k is not validated for this pack, and it does not show that the throughput convention is conservative." ```
- After: ``` "Most cycling is shallow. If deeper cycles count more (a generic weighting, k=2), the weighted sum is far below the plain cycle count. This is a scenario only: k is not validated for this pack, and the result does not show that the throughput convention is conservative." ```

### Statements, Model performance

- Before: ``` "Rare events are scored with PR-AUC (precision-recall area) and calibration, using cross-validation on blocks of whole days so that seconds from one day are not split between folds. Predictive skill describes behaviour; it is not causal proof." ```
- After: ``` "Engine starts and stops are rare events, so the model is scored with PR-AUC (precision-recall area) and calibration. Cross-validation uses blocks of whole days, so seconds from one day are never split between training and test data. Predictive skill describes behaviour; it is not causal proof." ```

### Statements, Study boundaries

- Before: ``` {`This is single-vehicle observational telemetry over ${M294.dateRange} (${M294.regimesObserved} regimes analysed; Cold: ${M294.coldNote}), with an assumed pack capacity; the second vehicle is excluded and no cross-vehicle validation exists (no second-vehicle result enters any estimate); it makes no fleet-level or causal claims and quotes no end-of-life year.`} ```
- After: ``` {`This study observes a single vehicle over ${M294.dateRange} (${M294.regimesObserved} regimes analysed; Cold: ${M294.coldNote}), with an assumed pack capacity. The second vehicle is excluded: no second-vehicle result enters any estimate, and no cross-vehicle validation exists. The study makes no fleet-level or causal claims and quotes no end-of-life year.`} ```

### Evidence register, intro

- Before: ``` An evidence register: each entry is one finding, its bound key figure(s), what it means, and an explicit evidence-status label, with its coverage and caveats. ```
- After: ``` In this evidence register, each entry is one finding: its key figures, what it means, its evidence label, and its coverage and caveats. ```

### Register, high-speed discharge

- Before: ``` {`The 80–120 km/h joint share (battery discharging while the engine turns, as a share of all band time: mean ${S.deficitMeanPct}%, ${S.deficitValidN} eligible drives) decomposes into transient power blending and SoC steering at a partial engine load. No event meets the declared sustained-saturation screen. At the ${S.nearLimiter?.vmaxKmh}\u00A0km/h corpus ceiling (${S.nearLimiter?.drive}) calculated engine load ```
- After: ``` {`Between 80 and 120 km/h, the battery discharges while the engine turns for a mean ${S.deficitMeanPct}% of the time in that band (${S.deficitValidN} eligible drives). This time splits into short power blending and SoC steering, at a partial engine load. No event meets the declared sustained-saturation screen. At the highest speed logged, ${S.nearLimiter?.vmaxKmh}\u00A0km/h (${S.nearLimiter?.drive}), calculated engine load ```

- Before: ``` {`80–120 km/h statistic gated on \u2265120 s band time (${S.deficitValidN} drives); the sustained >140 km/h hold that would most stress the buffer remains uncaptured.`} ```
- After: ``` {`Only drives with \u2265120 s in the 80–120 km/h band count (${S.deficitValidN} drives). A sustained hold above 140 km/h, which would stress the buffer most, has not been captured.`} ```

### Register, engine-restart impulse

- Before: ``` at those events the pack discharges a short impulse around the engine start. These impulses occupy only ${S.bufferImpulse?.impulseTimeFractionPct}% of driving time — frequent but individually small. Triggers that do not pass the gate are not described by this entry.`} ```
- After: ``` at those events the pack gives a short discharge around the engine start. These impulses take up only ${S.bufferImpulse?.impulseTimeFractionPct}% of driving time: they are frequent, but each one is small. This entry does not describe triggers that do not pass the gate.`} ```

- Before: ``` "Median/p95 are the headline figures; a rare large single event can coincide with a driver-demand transition rather than engine-lag buffering alone." ```
- After: ``` "The median and p95 are the main figures. A rare large event can coincide with a change in the driver's demand, not only with the battery covering engine lag." ```

### Register, generator load points

- Before: ``` {`Engine-start ramps resolve into discrete RPM plateaus (${S.rampLatency?.nPlateaus?.toLocaleString("en-US")} plateaus), consistent with the load-point quantization the blend analysis inferred independently. Plateau-to-plateau transitions cluster around ${S.rampLatency?.transitionSpeedKmh?.median} km/h.`} ```
- After: ``` {`After a start, engine speed settles on separate RPM plateaus (${S.rampLatency?.nPlateaus?.toLocaleString("en-US")} plateaus). This is consistent with the load-point steps that the blend analysis inferred independently. Moves from one plateau to another cluster around ${S.rampLatency?.transitionSpeedKmh?.median} km/h.`} ```

### Register, two start detectors

- Before: ``` "Both detectors share one restart definition and differ only in their downstream eligibility gate (a battery-current excess vs a sustained RPM plateau). Their differing event counts are a gate difference, not two unrelated phenomena." ```
- After: ``` "Both detectors use the same definition of an engine start. They differ only in the check that follows: one looks for extra battery current, the other for a sustained RPM plateau. Their event counts differ because of this check, not because they detect two unrelated things." ```

### Register, cumulative throughput

- Before: ``` "Gross throughput divided by pack capacity gives gross capacity turnovers (GTC); a full cycle is one discharge plus one charge, so full-cycle-equivalents (FCE) ≈ GTC ÷ 2. Rainflow counting on the raw SoC trace derives a matching cycle total from an independent signal path." ```
- After: ``` "Gross throughput divided by pack capacity gives gross capacity turnovers (GTC). A full cycle is one discharge plus one charge, so full-cycle equivalents (FCE) ≈ GTC ÷ 2. Rainflow counting on the raw SoC trace gives a matching cycle total from an independent signal path." ```

### Register, throughput uncertainty

- Before: ``` "A Monte Carlo jointly propagating I/V-alignment tolerance, ADC quantization and integration-gap truncation gives a narrow interval, skewed upward because gap-truncation and most alignment error can only add energy, never remove it." ```
- After: ``` "A Monte Carlo simulation varies three things together: the tolerance for pairing current with voltage, the step size of the logged values (ADC quantization) and the cut-off at logging gaps. The resulting interval is narrow. It is skewed upward because the gap cut-off and most of the pairing error can only add energy, never remove it." ```

- Before: ``` "Quantifies numerical/alignment uncertainty in the integral only — not model, capacity or sensor-bias uncertainty." ```
- After: ``` "This covers only the numerical and alignment uncertainty of the integral, not model, capacity or sensor-bias uncertainty." ```

### Register, lowest battery work

- Before: ``` {`Minimum gross throughput per 100 km among ${S.batteryDrawGross?.floorWarmHwy?.n} warm-engine drives at sustained 65–90 km/h (${S.batteryDrawGross?.floorWarmHwy?.drive}, ${S.batteryDrawGross?.floorWarmHwy?.ctx}). This is a battery-work floor, not a fuel-economy figure; the logged fuel rate is app-calculated (not an ECU measurement) and covers only a subset of drives.`} ```
- After: ``` {`This is the lowest gross throughput per 100 km among ${S.batteryDrawGross?.floorWarmHwy?.n} warm-engine drives at sustained 65–90 km/h (${S.batteryDrawGross?.floorWarmHwy?.drive}, ${S.batteryDrawGross?.floorWarmHwy?.ctx}). It is a floor for battery work, not a fuel-economy figure. The logged fuel rate is app-calculated (not an ECU measurement) and covers only a subset of drives.`} ```

### Register, highway SoC band

- Before: ``` "Consistent with the controller holding more headroom at speed so the pack can cover transient deficits; the design intent of the controller is not identified." ```
- After: ``` "This is consistent with the controller keeping more charge in reserve at speed, so that the pack can cover short power shortfalls. The design intent of the controller is not identified." ```

### Register, ceiling after highway driving

- Before: ``` {`Ordering all drives on wall-clock time, hours-since-highway does not predict the later urban ceiling monotonically (Spearman \u03C1=${S.socBandReset?.rhoHoursVsCeiling}). ${M294.socFirstElevH != null ? `An elevation is resolved in urban drives within ${M294.socFirstElevH} h of highway driving.` : `No ceiling elevation is resolved in later urban drives at any tested window.`} ```
- After: ``` {`With all drives in time order, the hours since highway driving do not predict the later urban ceiling in a steady (monotonic) way (Spearman \u03C1=${S.socBandReset?.rhoHoursVsCeiling}). ${M294.socFirstElevH != null ? `A raised ceiling is resolved in urban drives within ${M294.socFirstElevH} h of highway driving.` : `No raised ceiling is resolved in later urban drives at any tested window.`} ```

- Before: ``` A non-significant later window does not prove a reset or controller memory; the data fit demand-triggered adaptation.`} ```
- After: ``` A non-significant later window does not prove a reset or a controller memory. The data fit a controller that adapts to demand.`} ```

### Register, operating band at high speed

- Before: ``` {`Pooled time-sample SoC percentiles by speed band (${S.socBySpeedMeta?.nDrives} drives) tighten as speed rises: the fast-highway band shows the narrowest window, consistent with the buffer being worked hardest at sustained high load.`} ```
- After: ``` {`The SoC range, taken over all time samples in each speed band (${S.socBySpeedMeta?.nDrives} drives), gets narrower as speed rises. The fast-highway band has the narrowest window, consistent with the buffer being worked hardest at sustained high load.`} ```

### Register, SoC ceiling signature

- Before: ``` {`Near the top of the buffer the pack's charge acceptance is expected to fall, and the logged engine-speed/torque signature is consistent with the controller motoring the engine to dissipate surplus regen as pumping loss (~${S.lowSpeedDissipation?.energy?.ceilingDefence?.divertedWh} Wh attributed by the classifier). Incidence climbs with the drive's own SoC ceiling — a threshold behaviour, not a passive high-water mark. The unfuelled state itself is inferred: no injector data are logged, and the logged fuel rate is app-calculated (air-flow based), so neither confirms it.`} ```
- After: ``` {`Near the top of its SoC range the pack is expected to accept less charge. The logged engine speed and torque are consistent with the controller turning the engine without fuel, so that surplus braking energy is lost as pumping work (~${S.lowSpeedDissipation?.energy?.ceilingDefence?.divertedWh} Wh attributed by the classifier). This happens more often in drives with a higher SoC ceiling: it is a threshold behaviour, not a passive high-water mark. The unfuelled state is inferred. No injector data are logged, and the logged fuel rate is app-calculated (air-flow based), so neither confirms it.`} ```

### Register, start/stop model

- Before: ``` "A per-second model conditioning on SoC, speed, pack temperature, recent demand and elapsed engine-state duration substantially out-predicts SoC alone under grouped contiguous day-block k-fold cross-validation, and is well-calibrated (slope ≈ 1). Rare events, so PR-AUC — not accuracy — is the honest scorecard." ```
- After: ``` "For each second, the model estimates the chance of a start or stop from SoC, speed, pack temperature, recent demand and the time already spent in the current engine state. It predicts substantially better than SoC alone when tested on held-out blocks of whole days, and it is well-calibrated (slope ≈ 1). Starts and stops are rare, so PR-AUC is the right score, not accuracy." ```

- Before: ``` "An observational description of the car's behaviour, not a reconstruction of Nissan's proprietary control algorithm. Predictive skill is not causal proof." ```
- After: ``` "This describes how the car behaves. It does not reconstruct Nissan's proprietary control algorithm. Predictive skill is not causal proof." ```

### Register, engine rotating time

- Before: ``` "Per the manufacturer-stated topology the 1.5 L unit drives a generator only. Rotating time (logged engine speed above 400 rpm; rotating, not necessarily fuelled) is reported per distance so it is comparable as the corpus grows, with a day-clustered interval for the rate. Dependence on demand or road speed is not tested here." ```
- After: ``` "The manufacturer states that the 1.5 L engine drives a generator only. Rotating time means a logged engine speed above 400 rpm: rotating, not necessarily fuelled. It is given per distance so that it stays comparable as more drives are added, with a day-clustered interval for the rate. Whether it depends on demand or road speed is not tested here." ```

### Register, regenerative braking

- Before: ``` "Apparent kinetic-energy recovery is charge-direction energy at the battery terminals (from logged current and voltage) divided by assumed-mass ½m·Δv². The ratio does not say why." "Not corrected for grade, friction braking, aero or rolling losses, so it is not a closed energy balance. A balance needs the GPS-altitude grade channel, present on later drives." ```
- After: ``` "Apparent kinetic-energy recovery is the energy that goes into the battery at its terminals (from logged current and voltage), divided by the kinetic energy lost, ½m·Δv² with an assumed mass. The ratio does not say why it changes with speed." "There is no correction for grade, friction braking, air drag or rolling losses, so this is not a closed energy balance. A balance needs the road grade from GPS altitude, which only later drives have." ```

### Register, shallow cycles

- Before: ``` {`Rainflow decomposition of ${S.rfDodHistogram?.nCyclesTotal?.toLocaleString("en-US")} cycles across ${S.rfDodHistogram?.nFilesUsed} SoC-covered drives shows most cycles are tiny: ${S.rfDodHistogram?.le2PctShare}% of counted cycles have DoD \u22642% and the deepest reaches ${S.rfDodHistogram?.maxDodPct}%. ```
- After: ``` {`Rainflow counting finds ${S.rfDodHistogram?.nCyclesTotal?.toLocaleString("en-US")} cycles across ${S.rfDodHistogram?.nFilesUsed} drives with SoC data. Most are tiny: ${S.rfDodHistogram?.le2PctShare}% of counted cycles have a depth of discharge (DoD) \u22642%, and the deepest reaches ${S.rfDodHistogram?.maxDodPct}%. ```

- Before: ``` against ${S.fceSum?.toFixed(1)} full-cycle equivalents (FCE) — a depth-weighting scenario, not a measured mitigation.`} ```
- After: ``` against ${S.fceSum?.toFixed(1)} full-cycle equivalents (FCE). This is a depth-weighting scenario, not a measured mitigation.`} ```

- Before: ``` "The weighting exponent is generic and not fitted to this pack. It is a scenario, not evidence that the flat GTC convention is conservative, and not a basis for a longer life estimate." ```
- After: ``` "The weighting exponent is generic and not fitted to this pack. The result is a scenario. It does not show that the flat GTC convention is conservative, and it is not a basis for a longer life estimate." ```

### Register, highway pack temperature

- Before: ``` with Sensor 1 running a median ~${S.thermalHighwayBand?.gapMedianC}\u00B0C above the mean of the probes present (up to four per second). Observed exposure only: no applicable pack-specific thermal margin is established by these logs.`} ```
- After: ``` and Sensor 1 runs a median ~${S.thermalHighwayBand?.gapMedianC}\u00B0C above the mean of the probes present (up to four per second). This is observed exposure only: these logs do not establish a thermal margin for this pack.`} ```

### Register, warm-up and cooling

- Before: ``` {`Fitted first-order warm-up responses give a median rise time of tens of minutes, while inter-drive pairs still keep part of the temperature excess above ambient after multi-hour gaps. The warm-up \u03C4 rests on ${S.thermalStepResponse?.nFits} of ${S.thermalStepResponse?.nCandidates} gated candidates. The soak time constant is a Sen-slope summary with fit R\u00B2=${S.heatSoakCarryover?.tauFitR2} over ${S.heatSoakCarryover?.tauFitN} pairs; a negative in-sample R\u00B2 means the through-origin line is worse than a free-level mean (held-out errors are on the Thermal tab). ```
- After: ``` {`The pack warms up in tens of minutes (median rise time of the fitted first-order responses). Between drives, it still keeps part of its extra warmth above the outside air after gaps of several hours. The warm-up time constant \u03C4 rests on ${S.thermalStepResponse?.nFits} of ${S.thermalStepResponse?.nCandidates} gated candidates. The soak (cooling) time constant is a Sen-slope summary with fit R\u00B2=${S.heatSoakCarryover?.tauFitR2} over ${S.heatSoakCarryover?.tauFitN} pairs. A negative in-sample R\u00B2 means that this through-origin line fits worse than a simple average (held-out errors are on the Thermal tab). ```

- Before: ``` "Few clean fits survive the gating; treat the constants as order-of-magnitude descriptors." ```
- After: ``` "Few clean fits pass the checks, so read the constants as orders of magnitude only." ```

### Register, motor temperature

- Before: ``` {`Pooled across ${S.motorTemp?.nDrives} equipped drives, motor temperature correlates more strongly with battery/coolant temperature than with vehicle speed, and runs ~${S.motorTemp?.deltaMeanC}\u00B0C above the pack mean. This is an association, compatible with a shared coolant environment. The loop topology and the motor's thermal limit are not identified, so no margin-to-limit is claimed.`} ```
- After: ``` {`Across the ${S.motorTemp?.nDrives} drives with this channel, motor temperature correlates more strongly with battery/coolant temperature than with vehicle speed. It runs ~${S.motorTemp?.deltaMeanC}\u00B0C above the pack mean. This is an association, compatible with a shared coolant environment. The layout of the cooling circuit and the motor's thermal limit are not identified, so no margin to a limit is claimed.`} ```

### Register, short-trip warm-up

- Before: ``` "The share of short trips that cross 80°C coolant is reported here; the determinants of warm-up (dwell time, idling, traffic, ambient temperature) are not tested." ```
- After: ``` "This is the share of short trips in which the coolant crosses 80°C. What drives the warm-up (dwell time, idling, traffic, ambient temperature) is not tested." ```

### Register, speed ceiling

- Before: ``` "At the corpus top speed the logged calculated load and boost still showed headroom — consistent with, not a demonstration of, a programmed limiter, and not a demonstrated electrical-architecture limit; generator output is not metered." "140+ km/h reached only in brief excursions; a sustained high-speed hold remains the chart's main gap." ```
- After: ``` "At the highest speed logged, the calculated load and boost still showed headroom. This is consistent with a programmed speed limiter but does not demonstrate one. It does not demonstrate an electrical-architecture limit either. Generator output is not metered." "140+ km/h was reached only in brief stretches; a sustained high-speed hold is still the main gap." ```

### Register, cell-spread trend

- Before: ``` "The temperature/current-controlled spread trend is a "+spreadDir()+" conditional slope (95% interval excludes zero; season-confounded, not a capacity or SOH change), and a formal equivalence test does not establish stability"+spreadProcNote():"The temperature/current-controlled spread trend is indistinguishable from zero, and a formal equivalence test does not establish stability either"} ```
- After: ``` "After adjustment for temperature and current, the spread trend is a "+spreadDir()+" conditional slope (95% interval excludes zero; season-confounded, not a capacity or SOH change). A formal equivalence test does not establish stability"+spreadProcNote():"After adjustment for temperature and current, the spread trend cannot be told apart from zero. A formal equivalence test does not establish stability either"} ```

- Before: ``` -month window is simply too short to separate genuine stability from a slow drift.`} ```
- After: ``` -month window is too short to separate genuine stability from a slow drift.`} ```

### Register, cell-spread trend caveat (shared text)

- Before: ``` "A conditional proxy slope under the published temperature/current adjustment, confounded by season, cadence and sampling design; it is not measured capacity fade or diagnosed cell deterioration, and broader sensitivities are reported in Methods."+stepXref()}; ```
- After: ``` "This proxy slope depends on the published temperature/current adjustment and is confounded by season, cadence and sampling design. It is not measured capacity fade or diagnosed cell deterioration. Broader sensitivities are reported in Methods."+stepXref()}; ```

### Register, resistance proxy

- Before: ``` A power (resistance) proxy can be monitored with this design; capacity SOH cannot. Resistance rise is a plausible functional limit for a hard-worked buffer, but that is a hypothesis, not an observation.`} {`A load-excited regression proxy, not an isolated DC-internal-resistance measurement (V and I are on separate polling timestamps). ```
- After: ``` This design can track a power (resistance) proxy, but not capacity SOH. A rise in resistance may be what limits a hard-worked buffer, but that is a hypothesis, not an observation.`} {`This is a regression proxy from drives under load, not an isolated DC-internal-resistance measurement (voltage and current are logged at different moments). ```

### Register, capacity fade

- Before: ``` "The pack never leaves its observed SoC window in normal use, so passive OBD logging cannot give a coulomb count between relaxed-OCV anchors. Physical full capacity and capacity fade are therefore not identified; the apparent scale of the logged SoC is estimable (capacity basis). Hypothesis: a BMS that rescales its own SoC with age would also mask fade. Testing it needs OEM BMS documentation or a controlled full-window capacity test." ```
- After: ``` "In normal use the pack never leaves its observed SoC window. Passive OBD logging therefore cannot count the charge between two rested reference points (relaxed-OCV anchors). Physical full capacity and capacity fade are not identified; only the apparent scale of the logged SoC can be estimated (capacity basis). Hypothesis: a BMS that rescales its own SoC with age would also hide fade. Testing it needs OEM BMS documentation or a controlled full-window capacity test." ```

### Register, order of drive types

- Before: ``` {`Drive-type regime clusters above the independence baseline (mutual information ${S.regimeTransition?.persistence?.mutualInfoNats} nats), supported by a G-test, a label-permutation test (neither day-clustered) and a day-blocked permutation test; the drive-type labels are classified, not observed. Same-type drives follow each other more than chance — a description of usage sequencing, not a causal mechanism.`} ```
- After: ``` {`Drives of the same type follow each other more often than chance (mutual information ${S.regimeTransition?.persistence?.mutualInfoNats} nats). Three tests support this: a G-test, a label-permutation test (neither is day-clustered) and a day-blocked permutation test. The drive-type labels are classified, not observed. This describes the order of use, not a causal mechanism.`} ```

### Methods & Statistics, intro

- Before: ``` Grouped and collapsed by default; expand for the technical set. Additional methods not yet run are marked as recommendations. Currency disclosure: methods whose outputs are carried forward from an earlier corpus snapshot are not re-run on every build — currently {( ```
- After: ``` The methods are grouped; open a group to read it. Additional methods not yet run are marked as recommendations. Results not re-run on every build: some outputs are carried forward from an earlier set of drives. Currently these are: {( ```

- Before: ``` Method descriptions below describe the implemented procedure; a carried-forward result reflects the earlier subset. ```
- After: ``` The descriptions below give each method as implemented; a carried-forward result reflects the earlier set of drives. ```

### Method card, trapezoidal integration

- Before: ``` "Power (I×V) is integrated over each drive's own irregular sample times using the trapezoid rule, not a fixed-rate assumption." "OBD channels are asynchronously polled at ~1 Hz with jitter; integrating on native timestamps avoids resampling bias." ```
- After: ``` "Power (I×V) is added up over time with the trapezoid rule, using each drive's own irregular sample times instead of an assumed fixed rate." "The logger reads the OBD channels one after another, at ~1 Hz and with some jitter. Using the original sample times avoids resampling bias." ```

- Before: ``` "It cannot recover energy during logging gaps; a maximum integration-step cap bounds how much a single gap can contribute." ```
- After: ``` "It cannot recover energy during logging gaps. A cap on the step length limits how much a single gap can add." ```

### Method card, day-block cross-validation

- Before: ``` Each fold holds out one block and trains on the other four -- which can include later-dated days, not only earlier ones." "Same-day drives are not independent (repeated sessions, shared conditions); day-grouping stops that pseudo-replication from flattering the error estimate. This is NOT a rolling-origin / forward-chaining scheme, since training data can postdate the held-out block -- it is not evaluated as extrapolation-to-the-future." ```
- After: ``` Each fold holds out one block and trains on the other four, which can include later days as well as earlier ones." "Drives on the same day are not independent (repeated sessions, shared conditions). Grouping by day stops this repetition from making the error look too small. This is NOT a rolling-origin / forward-chaining scheme: the training data can be later than the held-out block, so it does not test prediction of the future." ```

- Before: ``` "It validates prediction under similar conditions, not extrapolation to unseen regimes (e.g. winter), and it does not by itself demonstrate forward-in-time forecasting skill -- that needs a forward-only (rolling-origin) split. One is shown above: ```
- After: ``` "It tests prediction under similar conditions, not under conditions the model has not seen (e.g. winter). On its own it does not show skill at forecasting later periods; that needs a forward-only (rolling-origin) split. One is shown above: ```

### Method card, Markov transitions

- Before: ``` "A first-order transition matrix over drive-type regimes, summarized by observed-vs-expected same-state agreement (Cohen's κ) and mutual information." "Tests whether one drive's type predicts the next beyond chance." ```
- After: ``` "A table of how often each drive type follows each other type (a first-order transition matrix). It is summarised by Cohen's κ, which compares observed with expected same-type pairs, and by mutual information." "It tests whether one drive's type predicts the next better than chance." ```

### Method card, G-test and permutation test

- Before: ``` "A G-test of independence and a permutation test that reshuffles the drive-type labels to build a null distribution." "Tests whether persistence exceeds what the marginal frequencies give." ```
- After: ``` "A G-test of independence, and a permutation test that reshuffles the drive-type labels to show what chance alone would give." "They test whether drive types repeat more often than their overall frequencies would give." ```

- Before: ``` Day-blocked (M813): ${fmtPperm( ```
- After: ``` Day-blocked: ${fmtPperm( ```

### Method card, Monte Carlo

- Before: ``` "Thousands of draws jointly perturb alignment tolerance, ADC quantization and gap-truncation to propagate them into the energy total." "The released figure otherwise quotes only one uncertainty source." ```
- After: ``` "Thousands of simulated runs vary three inputs together and carry them into the energy total: the alignment tolerance, the step size of the logged values (ADC quantization) and the cut-off at logging gaps." "Without it, the released figure would quote only one source of uncertainty." ```

- Before: ``` "It captures numerical/alignment uncertainty only, not capacity, model or sensor-bias uncertainty." ```
- After: ``` "It covers numerical and alignment uncertainty only, not capacity, model or sensor-bias uncertainty." ```

### Method card, scenario envelope

- Before: ``` "Explicit what-if parameters (assumed mass, duty-cycle mix, planning threshold) are swept as labelled deterministic scenarios." "These are analyst choices, not sampled quantities, so they are kept separate from probabilistic uncertainty." ```
- After: ``` "What-if inputs (assumed mass, duty-cycle mix, planning threshold) are varied as labelled deterministic scenarios." "These inputs are chosen by the analyst, not sampled, so they are kept separate from probabilistic uncertainty." ```

- Before: ``` "A scenario spread is a choice artefact and must not be read as a credible probability interval." ```
- After: ``` "The spread comes from the choices made. It must not be read as a credible probability interval." ```

### Method card, evidence labels

- Before: ``` "Readers must be able to tell a direct observation from an inference at a glance." ```
- After: ``` "Readers can see at a glance what was observed directly and what was inferred." ```

- Before: ``` "A label cannot upgrade evidence; a modelled or scenario result stays that regardless of confidence." ```
- After: ``` "A label cannot make evidence stronger. A modelled or scenario result stays modelled or a scenario, whatever the confidence in it." ```

### Method card, coverage vs eligibility

- Before: ``` "Coverage = drives where a channel is physically present; eligibility = drives where the dependent metric actually validated." "A metric on a subset must state its own denominator, not inherit the headline drive count." "Per-family denominators and a channel coverage/eligibility map." "Presence of a channel does not imply the derived metric is valid on that drive." ```
- After: ``` "Coverage = drives whose file contains the channel. Eligibility = drives on which the metric that uses the channel passed its validity checks." "A metric based on a subset must state its own number of drives, not the headline drive count." "A separate drive count for each metric family, and a map of channel coverage and eligibility." "Having a channel does not mean that the metric is valid on that drive." ```

### Cycle-exposure scenarios, legacy basis

- Before: ``` The cycle, calendar and k-ladder scenarios of this section extrapolate from trip classes times an assumed distance in one May-to-November window: they carry no interval and are unsupported as a basis for annual exposure. They are superseded as a scenario basis by a day-block replay model (payload block exposureScenarios), which replays the logged days with a pack-temperature model and anchors the distance on the dashboard odometer. ```
- After: ``` The cycle, calendar and k-ladder scenarios of this section multiply trip classes by an assumed distance, using one May-to-November window. They carry no interval and are unsupported as a basis for annual exposure. A day-block replay model (payload block exposureScenarios) now replaces them as the scenario basis. It replays the logged days with a pack-temperature model and ties the distance to the dashboard odometer. ```

### Degradation hypotheses, framing

- Before: ``` No degraded-pack observation exists in this corpus, so none of the consequences below is measured. Mechanism statements are literature-style expectations (“consistent with …; requires … to confirm”). The watch thresholds in the six-indicator list (35 mV, ≥20 mV, 15 pp) are unvalidated screening heuristics chosen for monitoring, not OEM limits and not calibrated on failing packs. ```
- After: ``` No degraded pack has been observed in this corpus, so none of the consequences below is measured. The mechanism statements are what the literature would lead one to expect (“consistent with …; requires … to confirm”). The watch thresholds in the six-indicator list (35 mV, ≥20 mV, 15 pp) are unvalidated screening values chosen for monitoring. They are not OEM limits and are not calibrated on failing packs. ```

- Before: ``` In a battery-electric vehicle the 80%-of-nameplate line defines end of life because usable range is proportional to capacity. In the series-hybrid e-POWER, the HV battery is described here as a power buffer, not an energy reservoir: propulsion energy originates from fuel, is converted by the generator, and reaches the traction motor through the pack and/or directly across the HV DC bus (an architecture description; the direct path is not observable with the pack shunt). Hypothesis: capacity fade need not reduce range in such a design. Whether a pack well below 80% nameplate remains fully functional depends on BMS limits that are not documented here and is unverified. ```
- After: ``` In a battery-electric vehicle, 80% of the nameplate capacity marks the end of life because usable range is proportional to capacity. The e-POWER is a series hybrid, and its HV battery is described here as a power buffer, not an energy reservoir. The energy comes from fuel, the generator converts it, and it reaches the traction motor through the pack, directly across the HV DC bus, or both (an architecture description; the direct path is not observable with the pack shunt). Hypothesis: capacity fade need not reduce range in such a design. Whether a pack well below 80% of nameplate still works fully depends on BMS limits that are not documented here, and is unverified. ```

- Before: ``` A functionally relevant limit for a power buffer is plausibly a power figure (hypothesis): the point at which the pack can no longer source or sink the transient power the controller demands within its voltage and temperature limits. That point could arrive before or after 80% capacity depending on how internal resistance grows and how far cells diverge; neither the limits nor the growth rates are known for this pack. ```
- After: ``` For a power buffer, the limit that matters is plausibly a power figure (hypothesis): the point at which the pack can no longer deliver or absorb the short bursts of power that the controller asks for within its voltage and temperature limits. That point could come before or after 80% capacity, depending on how internal resistance grows and how far the cells drift apart. Neither the limits nor the growth rates are known for this pack. ```

### Degradation hypotheses, capacity fade

- Before: ``` % SoC window, an 80%-nameplate pack holds roughly 20% less energy for the same SoC span, so the buffer fills and empties faster for a given power transient. The controller could compensate by running the engine-generator more often. Candidate symptoms: more frequent start-stop cycling, poorer fuel economy, more NVH intrusion, shorter pure-electric creep and glide windows. ```
- After: ``` % SoC window, a pack at 80% of nameplate holds roughly 20% less energy for the same SoC span, so the buffer fills and empties faster for the same burst of power. The controller could compensate by running the engine-generator more often. Candidate symptoms: more frequent engine starts and stops, poorer fuel economy, more noise and vibration, and shorter electric-only creeping and gliding. ```

### Degradation hypotheses, power fade

- Before: ``` Generally attributed in the literature to SEI growth, electrolyte depletion, and contact resistance. As resistance rises, terminal voltage sags more deeply per unit current; to hold a given power P = V·I the system draws more current, which raises I²R loss and deepens the sag until the BMS caps current at the voltage floor. ```
- After: ``` The literature generally attributes it to SEI growth, electrolyte depletion and contact resistance. As resistance rises, terminal voltage sags more for the same current. To hold a given power P = V·I the system draws more current. This raises the I²R loss and deepens the sag until the BMS caps the current at the voltage floor. ```

### Degradation hypotheses, power delivery

- Before: ``` Under a demand step the battery supplies the transient peak before the generator spools — that boost is the instant-torque character. As resistance rises, terminal voltage sags more deeply per unit current; deliverable peak combined power falls and the first one to two seconds of any demand step blunt noticeably. At sustained high speed the battery supplements the generator continuously, so a weakened pack reaches its voltage floor sooner and the BMS derates — shortening how long high speed can be held. On re-examination, the ${S.nearLimiter?.vmaxKmh ?? "—"} km/h ceiling has now been reached ```
- After: ``` When the driver asks for more power, the battery supplies the first peak before the generator spools up; that boost gives the instant torque. As resistance rises, terminal voltage sags more for the same current. The peak combined power then falls, and the first one to two seconds of any demand step become noticeably weaker. At sustained high speed the battery supplements the generator continuously, so a weakened pack reaches its voltage floor sooner. The BMS then limits power, which shortens how long high speed can be held. The ${S.nearLimiter?.vmaxKmh ?? "—"} km/h ceiling has now been reached ```

- Before: ``` kW mean battery draw above 150 km/h — consistent with a programmed speed limiter, not a demonstrated electrical-architecture limit, so the earlier claim that pack fade would directly lower attainable top speed is downgraded to unproven. What power fade would measurably erode first is transient step response and 140+ km/h dwell tolerance; the sustained regime itself remains uncaptured ( ```
- After: ``` kW mean battery draw above 150 km/h. This is consistent with a programmed speed limiter, not a demonstrated electrical-architecture limit, so the earlier claim that pack fade would directly lower the top speed is downgraded to unproven. Power fade would first weaken the response to a sudden power demand and the time that 140+ km/h can be held. The sustained regime itself has not been captured ( ```

### Degradation hypotheses, regenerative braking

- Before: ``` During regen, higher resistance drives terminal voltage toward the charge-voltage cap faster, so the BMS truncates regen current sooner. On this FWD vehicle (single front traction motor), reduced regen torque shifts more deceleration to the friction brakes and the blended deceleration becomes less linear. A compounding fuel penalty follows: less energy recovered in braking means the generator must replenish more from fuel. The present observed SoC ceiling near ${S.eolBaselines?.socWindow.maxPct}% already reserves regen headroom; a faded pack would force a lower SoC ceiling to preserve acceptance, narrowing the usable band further.` ```
- After: ``` During regen, higher resistance pushes terminal voltage to the charge-voltage cap faster, so the BMS cuts regen current sooner. This FWD vehicle has a single front traction motor, so less regen torque means more work for the friction brakes, and the blended deceleration becomes less even. It also costs fuel: when braking recovers less energy, the generator must make up more from fuel. The present observed SoC ceiling near ${S.eolBaselines?.socWindow.maxPct}% already leaves room for regen. A faded pack would need a lower SoC ceiling to keep accepting charge, which would narrow the usable band further.` ```

### Degradation hypotheses, thermal feedback

- Before: ``` Resistance rise produces more I²R heat per unit current, so a degraded pack runs hotter for an identical drive. Elevated temperature accelerates calendar aging by the Arrhenius relation, which raises resistance, which raises heat — a positive feedback loop. ```
- After: ``` Higher resistance produces more I²R heat for the same current, so a degraded pack runs hotter on an identical drive. Higher temperature speeds up calendar aging (the Arrhenius relation), which raises resistance, which raises heat again: a feedback loop. ```

### Degradation hypotheses, BMS limits

- Before: ``` Cells age unevenly; the pack's charge and discharge current limits are set by the most-stressed cell — max cell voltage during charge, min cell voltage during discharge. As spread grows, the weakest cell reaches its limit first and the BMS derates the entire pack to protect it: usable power and usable SoC window both shrink faster than average-cell capacity would suggest. Separately, as capacity fades the coulomb-counting reference and the OCV–SoC map drift. If the BMS does not adaptively re-anchor on rest OCV and re-learn capacity, displayed SoC and the VCM available-charge display will diverge from true state, and generator-on thresholds will trigger off-optimum. ```
- After: ``` Cells age unevenly. The most-stressed cell sets the current limits of the whole pack: the highest cell voltage during charge, the lowest during discharge. As the spread grows, the weakest cell reaches its limit first and the BMS limits the entire pack to protect it. Usable power and the usable SoC window then both shrink faster than the average cell capacity would suggest. Separately, as capacity fades, the reference for counting charge and the map from rest voltage (OCV) to SoC drift. If the BMS does not re-learn both, the displayed SoC and the VCM available-charge display will move away from the true state, and the generator will start at less suitable points. ```

### Degradation hypotheses, indicator 1

- Before: ``` An earlier hand-typed baseline from a smaller early pool, superseded in M43, is not comparable sample for sample). ```
- After: ``` An earlier baseline from a smaller early pool is superseded and is not comparable sample for sample). ```

### Degradation hypotheses, what this dataset cannot show

- Before: ``` remains uncaptured as a hold: 140+ km/h has been reached only transiently ( ```
- After: ``` has not been captured as a hold: 140+ km/h has been reached only briefly ( ```

- Before: ``` And because V and I are logged on separate polling timestamps in this export, a precise DC internal-resistance figure cannot be isolated; the voltage-sag proxy is order-of-magnitude only, so the resistance axis must be tracked through voltage-sag-under-matched-load and the vreg proxy trend rather than a single absolute number. ```
- After: ``` Voltage and current are logged at different moments in this export, so a precise DC internal-resistance figure cannot be isolated. The voltage-sag proxy is order-of-magnitude only. Resistance must therefore be tracked through the voltage sag under matched load and the trend of the vreg proxy, not through a single absolute number. ```

### Open questions, mountain terrain

- Before: ``` m corpus span, retiring the earlier &ldquo;no sustained mountain-grade load&rdquo; claim. Road grade is no longer unmeasured: {S.gpsAltitudeCoverage?.nFiles} drives now carry a GPS-altitude channel, and the terrain analysis uses it to resolve ```
- After: ``` m corpus span, so the earlier &ldquo;no sustained mountain-grade load&rdquo; claim no longer holds. Road grade is now available: {S.gpsAltitudeCoverage?.nFiles} drives carry a GPS-altitude channel, and the terrain analysis uses it to resolve ```

- Before: ``` The residual gap is coverage, not capability — the channel logs in contiguous bursts with long off-gaps, and the highest-relief drives of the trip fall in those gaps, so grade-resolved seconds are real but not representative of the steepest driving. Sustained uphill loading specifically remains under-sampled; the strong evidence so far is descent-side (buffer saturation, section below). ```
- After: ``` The remaining gap is coverage, not capability: the channel logs in bursts with long gaps between them, and the trip's drives with the most height change fall in those gaps. The seconds with a known grade are real, but they do not represent the steepest driving. Sustained uphill load is still under-sampled; the strong evidence so far comes from descents (buffer saturation, section below). ```

### Open questions, driving-mix bias

- Before: ``` until then the gap between the two scenarios is a scenario-choice artefact, not evidence about the pack. ```
- After: ``` until then the gap between the two scenarios comes from the choice of scenario and is not evidence about the pack. ```

## Charts

### Regeneration bars (added sentence)

- Before: ``` as a share of the KE the car lost while slowing, using an assumed vehicle mass. Choose a polling group ```
- After: ``` as a share of the KE the car lost while slowing, using an assumed vehicle mass. The bars count only the energy that goes into the battery while the car slows; energy the battery gives out during the same slowdown is not subtracted. Choose a polling group ```
