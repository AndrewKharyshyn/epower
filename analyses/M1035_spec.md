# M1035: tab fixes from the 2026-12-31 audit (first set)

Presentation only. No value, estimator, eligibility, payload key or analysis changes; no chart removed.
Source: audit `GENERAL_REPORT.md` 8.3 and `dashboard/findings.md`.

## In scope
1. Interval charts (all tabs): a long row label wraps to three lines and a row note to two lines instead of being cut with "...". A row grows only when it needs the space.
2. Fuel, 14-day chart: the bar caption no longer sits on the tallest bar's number.
3. Fuel, stationary share: readable group names replace the payload keys ("driveType mixed_highway" becomes "Mixed-highway").
4. Fuel, warm-up trajectory: round y-axis ticks.
5. Traction supply by speed: a bin with under 100 km of logged distance gets a dashed outline, is marked "under 100 km" and the rule is stated under the chart (display rule only, same floor as the 14-day points; values unchanged).
6. Highway vs City comparison table: ordinary values in neutral text; colour stays on the column headers.
7. Charts tab: separate the overlapping labels (engine-start schematic, risk map, time-series axis caption).
8. Thermal, hours by pack temperature band: the two panel axis labels say that their horizontal scales differ.

## Not in this set (needs a computation, a new view or a design choice)
Fixed trip set for warm-up, 714-drive toggle and inferred-flow style on the energy diagram, cumulative incidence with n, intervals on heat-soak dots and on the generator split, sustained 5 / 10 s records, acquisition timeline, per-drive dots for hill drives, joint beside conditional shares, pinning all-data panels, Thermal subsections and empty ladder rows, warm-up line cut at 10 drives.

## Checks
Figures and payload unchanged; text differences against main limited to items 1, 3, 5 and 8; no new language-gate failure; no overlapping or cut labels added at 1366x768.

## Director wording review
Go with changes: dashed outline instead of fading (fading already means battery here), value labels at full strength, rule stated once by the chart. Applied.
