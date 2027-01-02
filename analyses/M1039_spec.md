# M1039: Thermal tab design items (structure and drawing only)

Source: self audit 2026-12-31, `GENERAL_REPORT.md` section 8.3 (Thermal) and `dashboard/findings.md`. No new computation, no payload change, no figure changes. Structure-only: Director wording review, no blind audit.

## 1. Three subsections (headings only, no text, no jump list: M807)
- "Pack temperature while driving": 4 sensors and intake air; hours by pack temperature; observed range; long-highway convergence; thermal step response (warm-up tau); seasonal fits; battery vs recorded ambient; ambient per drive; coolant channels.
- "Parked: heat soak and standby draw": parasitic draws; heat-soak carryover; parked time budget.
- "BMS-reported power limits and linked SoC": possible power map; possible input power near the upper SoC limit; linked SoC episodes.
Sections move only so that each sits under its heading; none is removed or reworded.

## 2. Four-sensor trajectory chart: line ends at the 10-drive floor
Bins with `nDrives >= 10` (the project cohort floor, already used by the coolant warm-up curve) are joined by lines; bins below 10 are drawn as points only, and the S1-S4 shading stops with the lines. The existing shaded "thin support" region from `batteryThermalMeta.solidToMin` (pipeline rule: 10 % of drives) is unchanged. Added caption sentence: "Bins with fewer than 10 drives are drawn as points, not joined by a line."

## 3. BMS possible-power charts: unobserved bins leave the chart axis
A pack-temperature bin that is "not observed at this support" (in the period view: in neither logging period) is not given a chart row. It stays listed in the tables. "Held back" and "not estimable" rows stay on the chart, since they are disclosures. One added sentence under the charts: "Bins not observed at this support are left off the charts and listed in the tables."

## Director review (go_with_changes, applied)
Headings: "Temperatures while driving: pack, ambient and coolant"; "Parked and stationary: heat soak, stationary draw and SoC drift"; "BMS-reported possible power and linked SoC episodes". Chart caption names both rules (grey region under `solidMinDrives`, points under 10 drives); a test asserts every point lies past `solidToMin` in every cohort. The ladder note says the axis can skip a bin and where the bins are listed. These replace the wording in sections 1 to 3.

## Deviation
The ambient-per-drive table stays the last section of the tab (owner request, M314; pinned by `test_ambient_table.js`), so it has its own fourth heading, "Per-drive record: ambient temperature".

## 4. Held-out parking-gap charts in percent (owner request 2027-01-02)
The three observed / predicted charts (pack, coolant, oil) label points and ticks in percent instead of 0 to 1; axis title "median retained share above ambient, % (held-out)". The bin table under them and the sentence listing the medians are in percent too, one decimal (owner, same day). Display formatting only; the payload keeps fractions.

## Checks
Semantic gate, jsdom tests, re-pinned page-text hashes for the Thermal tab; no `summary_*.json` change; `drive_master.csv` MD5 unchanged.
