# M958 spec: coverage and distance (self-audit H1, N3)

## Defect
Overview, "Continuity of the app-distance counter": "between-drive logged share 99.3 %" and monthly share bars. The counter is the logger app's own distance counter, which advances almost only while logging, so the share is near 1 by construction and says nothing about driving outside the logs.

## Estimand
Logged share of dashboard-odometer distance between the owner's dash readings: share = logged km / dash advance, per interval between consecutive readings and pooled (ratio of sums) from the first to the last reading.
- Readings: analyses/M713/odometer_readings.json (tracked; 15 readings, 2026-07-24 to 2026-12-14) plus the current summary_config.json vehicle reading when newer. Reading date = end of day.
- Logged km: sum of drive_master.csv distance_km on days d with from < d <= to. All drives (no outlier exclusion: distance is not an energy quantity).
- Not a sample estimate: a census ratio over a fixed window. Reported with n intervals, n readings, the window dates and the range of interval shares; no CI.
- Known limits, shown with the figure: reading-day ambiguity (one interval is above 100 %); dash readings are integer km; app distance and dash distance are on scales that differ by about 1 %; coverage before 2026-07-24 is not covered by this table.
- Known-answer check: tools/exposure_odometer.py (speed-integral km, a separate frame) gives 6884.1 of 8257 km, 83.4 %. Disagreement above 1 point between the two is reported, not tuned.

## Payload and display
- New block S.dashOdometerCoverage (compute_summary_arrays.py; spliced now by tools/m958_splice.py): window, nReadings, intervals[{from,to,dashKm,loggedKm,share}], total{dashKm,loggedKm,share}, shareRange.
- Overview: the monthly between-drive share bars are REPLACED by interval bars of logged km against dash advance (same chart count, owner rule: no chart cuts). The 99.3 % percentages are removed from the reader view. The counter-continuity facts that stand (number and km of gaps between consecutive logged drives) stay, labelled as counter gaps, not as a coverage measure. betweenDriveLogging payload keys are unchanged.
- One sentence beside it: figures built from logged km understate distance driven; annual exposure from logged km is a lower bound unless it uses the dash odometer.
- Distance scale (N3): the audit's 1.8 % below GPS is exploratory and is NOT published. Only the cloud-against-logged distance difference already in the payload may be referred to; nothing is rescaled.
- The KPI "logged km / dash ODO" (all-time) is unchanged.
- language_gate: the old wording "between-drive logged share is" becomes a forbidden phrase (M958).

## Accept / reject
Blind audit reproduces every interval and the total exactly (integer km; logged km to 0.1). Semantic gate equality of display and payload. Director decides wording.

## Director changes (spec review and result go/no-go), applied
- No CI: stated deviation from the CI rule (census of a fixed window). Two readings are derived (marked *); unused readings in session notes (07-26, second 08-02, 09-30) are interior and would not move the total.
- The "annual exposure is a lower bound" sentence is NOT shown (a season-extrapolated annual value is not a strict bound); the understatement sentence is limited to distance totals in the window.
- The following-day convention [from, to) is shown as one clause (payload followingDayConvention), as an alternative convention.
- Fresh artifact stamp for the new block.
