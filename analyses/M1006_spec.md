# M1006 spec (M998 audit W4): laptop readability

Display only. No payload value, estimator or wording of any finding changes; no chart removed; no intro or answer box.

- Reading text in HTML style objects: minimum 11 px. SVG labels that rendered under 8 px at 1366x768: larger columns or larger labels.
- Axis titles moved clear of tick and n= labels (turnovers chart, two SoC-ceiling charts).
- Weekly fuel chart: the number of days under each week (`S.fuelWeekly.weeks[].nDays`), beside the km already shown.
- Weekly cell-spread chart: a count scale for the drive bars.
- Warm-up curve: a strip with the drives still contributing at each whole km (`S.thermalSupportLedger.timeToThreshold.curveSupport`), grey under 10.
- Address: `#tab` or `#tab/cohort`.
- Acceptance: at 1366x768, no SVG text under 8 px, no page or table overflow, on all ten tabs.
- Known remainder: two data-label overlaps (risk map points, one event diagram) are left.
