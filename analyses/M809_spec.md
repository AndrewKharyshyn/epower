# M809 spec: Wave D, Battery health: result first, sensitivity checks behind one labelled disclosure (audit section 1, Health row)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Structure only: no new analysis, no payload value, no estimator, no text of any panel changes, no number typed. No guide, intro box or jump list (owner decision 2026-11-29, M807). Director wording and structure review required.

## 0. Audit row and verified state
Audit (Health -> Battery health): "Show cell spread, the resistance proxy and capacity evidence with their distinct meanings. Place sensitivity checks and monitoring assumptions in expandable in-page notes." Verified in `xtrail_summary.jsx` (`tab==="health"`, line ~14620):
- Section 1 "Battery-health evidence status (all-data)" (`HealthStatusCard`) already shows the three distinct indicators (cell-voltage spread trend, resistance proxy, capacity SOH "unavailable / apparent SoC scale only") plus the cool-pack exposure row, each with an evidence level and interval. It stays first and unchanged.
- Section 2 "Risk Assessment" (scenario severity labels; its own note says "not validated Nissan limits and not observed failures"). Unchanged.
- Section 3 "Cell-Spread Health Indicators at N km (v6; no direct capacity SOH)" stacks, in this order: data-provenance notice (amber), Result box (green), secondary robustness cross-check, DependencePanel, SerialDependencePanel, FewClusterNote, WindowCaveatPanel, CellSpreadWeeklyView, CellSpreadStepView, EarlyLateContrastView, ExposureVectorView, SteadyLoadCheck and an "Example check on four drives of Jun 19" paragraph. The result and the weekly chart sit under five sensitivity panels, so a reader meets the checks before the finding.

## 1. What changes (display only, one section)
1. Order inside Section 3: Result box first; then the amber data-provenance notice, `FewClusterNote` and `WindowCaveatPanel` (caveats that qualify the result stay visible on the same screen, never collapsed); then `CellSpreadWeeklyView` and `CellSpreadStepView` (the two result displays).
2. One disclosure `Notes` titled "Sensitivity checks and robustness (how firm the result is)" directly after them, closed by default, containing in their existing order and unchanged: the secondary robustness cross-check, `DependencePanel`, `SerialDependencePanel`, `EarlyLateContrastView`, `ExposureVectorView`, `SteadyLoadCheck` and the example-check paragraph. Children stay in the DOM, so view tests that locate them still pass.
3. No new text except the disclosure title. The section title, every panel's text, the status card and the Risk Assessment are unchanged.

## 2. Rules (frozen before the page is changed)
- "Not established" stays visible: the status card and the amber/green boxes are not moved into the disclosure. No new wording says stable, no degradation or battery life.
- Text preservation: the sorted multiset of whitespace-separated tokens of the five `health__*.txt` dumps (every mode) is identical before and after, except the added disclosure title tokens; checked by a script recorded in the CHANGELOG (the order changes, so a byte hash cannot be used).
- Tab keys, order of tabs, other tabs unchanged. Semantic gate, language gate, jsdom validation and existing health view tests pass; new JS test `test_m809_health_structure_view.js` (CI list): the Result box precedes the weekly chart, the three caveat blocks are outside the disclosure, the five checks sit inside it, the disclosure is closed by default, no forbidden wording in the title.
- Dashboard change rule applies; `drive_master.csv` MD5 checked.

## 3. Out of scope
New figures (a resistance-proxy or capacity chart), rewording, the Risk Assessment, the monitoring-indicators list on Conclusions, the ingestion-gated items.

## 4. Questions for the Director
1. Are the provenance notice, `FewClusterNote` and `WindowCaveatPanel` correctly classed as result caveats that stay visible, and the other five panels as sensitivity checks that may be disclosed?
2. Is the disclosure title worded correctly ("how firm the result is" implies no verdict)?
3. Should `CellSpreadStepView` (a post hoc step model whose date was chosen after viewing the data) stay outside the disclosure, as a result display, or move into it?
