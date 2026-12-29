# M986 (proposed id; M984/M985 reserved) spec draft: weekly fuel consumption with season and ambient, Fuel tab

Status: Rev 2 (Director: approve with changes, no re-review if all adopted; all 15 adopted, section 'Rev 2' below OVERRIDES the text above it). Design and spec only until the M983 PR is merged; then this file goes to
`analyses/M986_spec.md` and is committed before the script is run.

## Owner request (verbatim)
"Can we add a new chart to the Fuel tab that would show the dynamic of the average fuel consumption (for example, per week or
you suggest the better format). I think that a linear diagram would be sufficient. I want to see how the average consumption
changes depending on the season and the average ambient temperature."

## Disclosure
Before this spec was written, per-week and per-month support AND pooled point estimates were computed exploratorily from
`S.fuelAnalytics.trips` (948-drive corpus). No interval and no standardised value has been computed. No threshold below may be
chosen to change what those points show.

## What exists already
`fuelAnalytics.fuel11.trend` holds 14-day (and 7-day) non-overlapping windows of pooled L/100 km, shown in the section "Fuel use
across trips and over time" (with km and the share of km in trips under 5 km). It shows no ambient temperature and no season.
The new chart must not silently contradict it (same trips, same counter).

## Data and eligibility (unchanged from M337)
Trips of `fuelAnalytics.trips`: canonical-clean, fuel counter usable, no counter reset. 647 of 948 drives; counter columns start
2026-08-12; data end 2026-12-28. Litres = logged/app-calculated counter. No distance floor in the primary (it is "average
consumption" of the logged fuel); km >= 2 is a sensitivity. Ambient = `seasonal_drive_master.ambient_time_mean_c` (driver-recorded),
km-weighted over the same trips (all 647 matched). Thermal class = the trip's `cohort` (warm / shoulder / cold).

## Exploratory support seen
20 calendar weeks with data, 1 week (2026-10-19) empty; trips per week mostly 25-45, days mostly 6-7; first week partial (37 % of its
km logged with fuel), last week 1 day (Dec 28), week of Oct 26 1 day. Weekly km ranges 33 to 1139; share of km in trips < 5 km ranges
0 to 61 % and visibly moves with the weekly rate (route mix confounds season). Months: Aug 72 trips/18 days, Sep 172/30, Oct 102/17,
Nov 169/30, Dec 132/27.

## Proposed estimands
Unit on the x axis: calendar week, Monday anchor, trip start date (the trend windows anchor 2026-08-10).
E1 (primary): pooled weekly L/100 km = 100 * sum(litres) / sum(km).
E2 (beside E1, to separate route mix): trip-length-standardised weekly rate = sum_b w_b * r_b(week), bands b = km <5, 5-20, >=20,
w_b = whole-set km share of band b (fixed, one reference for all weeks); a week lacking any band has no E2 point (gap, no
imputation). Director: keep E2, change bands, or drop.
Companions (same trips, per week): km-weighted ambient mean; km share by thermal class; km; trips; days; share of km in trips < 5 km.
Secondary: the same per calendar month (table under the chart); E1 with km >= 2.

## Interval and support rules (the project's existing M337 rule)
Day-clustered percentile bootstrap, seed 42, 4000 draws, ratio of sums (E2: resample days, recompute each band ratio, apply fixed w_b;
a draw lacking a band is dropped and the dropped share is stored). >= 7 days: interval; 5-6 days: interval marked low-cluster; < 5:
point only, hollow marker, not joined to the line. With at most 7 clusters per week the percentile interval is likely too narrow: the
chart note says so. Weeks under the existing trend chart's km floor are hollow too. No interpolation over empty weeks.

## No test, no claim
Descriptive. No slope, no regression line, no fitted temperature relation, no TOST, no between-class test. Wording: "thermal class",
"season, route mix, trip length and period move together", never a temperature effect; fuel "logged/app-calculated". No article figure.

## Display
New Section in the Fuel tab. Three stacked panels on one shared week axis (no dual y axis): (a) L/100 km, E1 line with intervals, E2
as a second dashed line; (b) ambient, km-weighted weekly mean, line; (c) km per week as bars with the < 5 km share. Background shading
by the week's largest-km thermal class. Below it a small scatter: weekly E1 against weekly ambient, marker colour by class, no fit
line. Monthly table. Not filtered by the cohort toggle (the chart is the season view). Director: keep the scatter and this toggle rule?

## Implementation
`tools/fuel_weekly.py` writes `S.fuelWeekly` (additive leaf splice, deep-diff: only that key), reusing the loaders and bootstrap of
`tools/fuel_analytics.py`; carries driveMasterMd5 and script sha; added to the ingestion post-steps so it is recomputed with
`fuelAnalytics` (no stale carry). Known-answer test under `tests/synthetic/` (hand-computed weeks, gap, low-cluster, E2 missing band).
All chart figures bind to `S.fuelWeekly`.

## Acceptance
Reconciliation: sum of weekly litres and km equals the eligible-trip totals; weekly trips total 647 (at this corpus). Blind audit
(from raw CSVs, drive_master, ambient records only): E1 and E2 within 0.01 L/100 km, interval ends within 0.05, ambient within 0.1 C,
support counts exact. Any miss stops publication for a Director ruling.

## Rev 2 (overrides anything above)
1. Disclosure correction: `fuelAnalytics.fuel11.trend.windows7` ALREADY holds E1 weekly with intervals (same trips, Monday anchor 2026-08-10, 20 windows).
2. E1 weekly and its CI are taken from windows7 (or exact equality asserted). They are not recomputed differently.
3. Week axis kept. The monthly table (E1, CI, days, ambient) is the main season reading. August and December marked partial.
4. E2 monthly only (no weekly E2 line). Bands <5, 5-20, >=20 km; w_b and the reference corpus are stored.
5. E2 needs >=3 trips on >=2 days per band; no CI if >5 % of draws are dropped. Name: "trip-length-standardised", never route-corrected.
6. Every weekly CI labelled "approximate, at most 7 days"; the 5-6 day low-cluster mark kept.
7. Store and flag the largest single-day km share (>50 %); never clip a CI silently (one December week has a very wide interval).
8. Hollow and unjoined if < 5 days or < 100 km; the line breaks there and at empty weeks.
9. Scatter: solid weeks only, no fit or correlation; note "route mix differs between weeks"; < 5 km share in the tooltip.
10. Shade by a class only if it has >= 50 % of the week's km, else "mixed"; define the class; it is not the calendar season.
11. Ambient: km-weighted over fuel-logged trips, driver-recorded, not weather; no imputation; missing km reported.
12. Not filtered by the cohort toggle; the section prints "all data, not filtered".
13. Reconcile the existing trend text "no seasonal reading": the new chart is descriptive; no seasonal effect is estimated.
14. State: logged/app-calculated, not SoC-corrected, starts 2026-08-12, no full year. Forbid "because of cold", "winter penalty", "trend" (add gate rules where needed).
15. Acceptance: trips equal `reconciliation.analysisEligible` (647 only for this corpus). Fix the RNG recipe and day order (that of tools/fuel_analytics.py) for the 0.05 CI tolerance. The blind audit also covers monthly E2 and ambient.

## Hand-over
Implementation waits for the M983 PR to be on main. Then: branch from origin/main, copy this to analyses/M986_spec.md (check the id is still free), commit, write tools/fuel_weekly.py.

## Post-audit additions (Director ruling after the blind audit; deviations from Rev 2)
- Flat-counter sensitivity `zeroLitre`: drives from the first fuel-logged day with counter flat and rate never above 0, counted as 0 L; monthly values with day-clustered interval and the largest weekly shift. E1 stays primary.
- Excluded-drive counts by reason are stored and printed.
- "Few long trips" marker on the standardised value when a month has under 10 trips of 20 km or more (display rule, chosen after the results were seen).
- The km >= 2 monthly sensitivity and the thermal-class thresholds are shown.
