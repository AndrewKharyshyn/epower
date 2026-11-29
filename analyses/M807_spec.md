# M807 spec: Wave D, Fuel destination: a reader guide on the Fuel tab (audit section 1, Fuel row)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Structure and wording only: no new analysis, no new payload value, no estimator, no number typed. Director wording review required. Same mechanism as M806 (`READER_GUIDES`, `ReaderGuide`, `Section sid`).

## 0. Verified state (read from `xtrail_summary.jsx`, `tab==="fuel"`, line ~13858, and `tabtext/fuel__all.txt`)
- The tab opens with `FuelBasisBanner` (what the fuel data are, coverage chart by month, status table) and a one-line cross-link to Charts and Distribution, then 8 top-level `Section`s: Generator to Traction Electrical Energy (inside `GeneratorTractionRecon`, model-derived), SoC-Balanced Fuel Consumption (accumulator subset), Cold-start fuel-rate association, Fuel data consistency (rate integral versus counter), Fuel consumption versus trip length, Fuel use across trips and over time, Fuel used while stopped, Warm-up fuel trajectory.
- No section has an id and the tab has no statement of what it answers or a jump list. The order follows build history, not reader questions.
- The banner already states the wording ladder for fuel: "logged/app-calculated", "not an ECU measurement", "No fuel cost is shown" (FUEL-13 rejected).

## 1. What changes (display only)
1. Explicit stable `sid` on the 8 sections (`gtr-electrical`, `soc-balanced-fuel`, `thermal-fuel-penalty`, `fuel-agreement`, `fuel-vs-trip-length`, `fuel-distribution-trend`, `fuel-states`, `fuel-warmup`). `GeneratorTractionRecon` renders its `Section` with `sid="gtr-electrical"`.
2. `<ReaderGuide tab="fuel"/>` as the first child of the Fuel tab (above the banner). Intro (static, no figures): "This tab shows what the logger's fuel data are and how much of the record has them, how consistent the two logged fuel signals are, how fuel use varies with trip length, over time and by driving state, and how fuel energy relates to the battery energy model. Fuel quantities are logged or app-calculated by the logger app; generator, traction and efficiency quantities are model-derived. No fuel cost is shown."
3. Jump groups (entries are the rendered h2 titles, verbatim, hidden when not rendered):
   - "Is the fuel data usable?": fuel-agreement.
   - "How much fuel is used": fuel-vs-trip-length, fuel-distribution-trend, fuel-states.
   - "Fuel and battery energy (model-derived)": gtr-electrical, soc-balanced-fuel.
   - "Warm-up and cold start (thermal; relates to the Temperature tab)": fuel-warmup, thermal-fuel-penalty.
4. A three-line key (no "measured"): "Fuel rate (L/h) and fuel counter (L) = values the logger app (Car Scanner) calculates from the car's data; they are logged, not an ECU measurement." "Fuel energy = logged litres times an assumed lower heating value; it is an energy-accounting figure, not an efficiency verdict." "Model-derived = reconstructed by the study's model, with its assumptions stated in the section."
5. No section is collapsed, moved or reworded. Moving the thermal fuel sections to Temperature is part of M808 (F12).

## 2. Rules (frozen before the page is changed)
- No existing text, number, status or payload binding changes. A hash test over the 5 `fuel__*.txt` dumps (with `[data-reader-guide]` removed by `dump_tabs.js`) equals the pre-change hash, recorded below before the edit.
- Wording ladder: no "typical", no "measured" for logged, app-calculated or model-derived quantities (the key says "not an ECU measurement", which the existing banner already uses), no fuel cost, no efficiency or battery-life conclusion. Guide buttons avoid the words show, expand, more, details (the dump script clicks them).
- Tab keys, button text, order and hashes unchanged; the M801/M802/M806 links stay valid.
- Semantic gate, language gate, jsdom validation, existing fuel view tests pass. New JS test `test_m807_fuel_guide.js` (CI list): guide present in ALL and Compare modes, every rendered section of the tab has a sid and appears in exactly one group, titles verbatim, hidden entries, click scrolls, wording ladder, text hash.
- Dashboard change rule applies; `drive_master.csv` MD5 checked before and after.

## 3. Out of scope
Moving sections (M808), a pooled at-least-2-km fuel figure (F2/M812, own spec, blind audit), fuel cost, rewording section text, the Ukrainian companion.

## 4. Questions for the Director
1. Is the grouping by reader question acceptable, with the thermal fuel sections kept in place and labelled as relating to Temperature?
2. Is the three-line key worded correctly (logged/app-calculated, no "measured", no efficiency claim)?
3. Should the guide sit above or below `FuelBasisBanner` (the banner states data coverage, which a reader needs before reading any fuel figure)?

## 4a. Pre-change hash (recorded before the page is changed)
sha256 over the 5 `tabtext/fuel__*.txt` dumps (sorted; each preceded by the name `tabtext` + backslash + file name), 2026-11-29, from the M806 build: `e9de2e8c0b3aa0025dddf9e2dbe62d29053adf8f18dee4753b2f3a554d6caa97`.
