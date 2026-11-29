# M806 spec: Wave D, Battery & driving destination: a reader guide on Charts, Distribution and Highway vs city (audit section 1, Charts / Distribution / Highway vs city rows)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Structure and wording only: no new analysis, no new payload value, no estimator, no number typed. Director wording review required.

## 0. Verified state (read from `xtrail_summary.jsx`)
- The three tabs hold about 17 (Charts), 23 (Distribution) and 16 (Highway vs city) top-level `Section`s, each opening with a letter-or-number title ("C", "E", "P", "R", "0" to "4", "S") in an order that follows the build history, not a reader question. A new reader sees no statement of what the tab answers and no way to jump to a topic.
- `Section` (line ~274) has a `collapsed` prop (M775) that keeps children in the DOM inside a `<details>`, so view tests that locate elements inside a collapsed section still find them; it has no `id`.
- The audit asks for: plain-language opening per destination, a home per reader question, thermal figures to Temperature, fuel figures to Fuel, same-speed-band comparisons on shared scales, above-130 km/h coverage shown. Moving sections between tabs and the shared-scale and coverage charts are separate milestones (thermal sections: M808; fuel sections: M807; new figures need their own specs). This milestone only adds the guide and the default-collapsed state of the exploratory tail.

## 1. What changes (display only)
1. `Section` gets an optional `id` derived from the string title (slug; nothing for a non-string title); no visual change.
2. A `ReaderGuide` component at the top of each of the three tabs: a plain "What this tab answers" paragraph (static words, no figures) and a "Jump to" list grouped by reader question; each entry is a button that scrolls to the section and, for a collapsed section, opens it. The groups are a constant in the JSX (title to group), with the tab test asserting that every top-level section of the tab appears in exactly one group and every link target exists (so adding a section fails the test until it is grouped).
   - Charts: "How the battery is used" (C, R, 0, 1, 3, 4, S, P), "How the engine runs" (E, 2 is thermal and is listed under "Moves to Temperature in M808"), "Fuel sections (move to Fuel in M807)".
   - Distribution and Highway vs city: groups named by question in the spec appendix table below; thermal and fuel sections are listed under their destination note and stay where they are.
3. The words "charge", "discharge" and "SoC" get a three-line plain-language key on the Charts guide (charging = energy into the pack, discharging = energy out of the pack, SoC = the display of the pack's stored-energy state as logged by the BMS; static definitions, no number, "logged" not "measured").
4. Sections whose title already says exploratory, thin, subset, case study or illustrative are collapsed by default behind the existing labelled disclosure ("Show the method and evidence"); their content and text are unchanged.

## 2. Rules (frozen before the page is changed)
- No existing text, number, status or payload binding changes; a text-hash test over the three tab sources (excluding the guide and the `collapsed`/`id` props) must equal the pre-change hash.
- Wording ladder: no "typical", no "measured" for logged, app-calculated or model-derived quantities, no battery-life, health or degradation wording; "logged" or "app-calculated" for fuel.
- Tab keys, button text, order and hashes unchanged; the M801 and M802 links stay valid.
- Semantic gate, language gate, jsdom validation pass; view tests that locate elements in sections that become collapsed still pass (children stay in the DOM). New JS test: guide present on all three tabs, every section grouped, every link target exists, a click opens a collapsed target, texts unchanged. Browser screenshots at FullHD and laptop width before the PR.
- Dashboard change rule applies; `drive_master.csv` MD5 checked before and after.

## 3. Out of scope
Moving sections between tabs (M807 Fuel, M808 Temperature), new charts (representative drive, shared speed-band scales, above-130 km/h coverage), rewording section text, new analyses, the Ukrainian companion.

## 4. Questions for the Director
1. Is a static guide plus jump list (no reordering of the sections) acceptable as the Battery & driving step, with reordering and the new figures filed as follow-ups?
2. Is collapsing exploratory/thin/subset/case-study sections by default acceptable, or must they stay open?
3. Is the plain-language key for charge, discharge and SoC worded correctly (no "measured", no capacity claim)?

## 5. Director review (Rev 1: revise) and applied changes (Rev 2; section 5 overrides sections 0 to 4 where they differ)
R1. Counts (read from the rendered DOM, ALL mode, 2026-11-29): Charts 10 sections, Distribution 33 (4 already collapsed), Highway vs city 7. Conditional sections (socPatterns, gradeClassShares, regimeTransition) and the *View components render only when their data exist.
R2. Charts has no fuel section now; the group "Fuel sections" is dropped.
R3. Frozen title-to-group table (appendix A below) and guide paragraphs (appendix B). Distribution gets the group "Data & methods".
R4. Ids: an explicit stable `sid` prop on `Section` (rendered as `id="sec-<sid>"`), never derived from a title (several titles are template strings with counts or payload text). The group constant is keyed by sid. The prefix `sec-` cannot collide with `tab-` or `reg-`.
R5. The test enumerates the rendered sections of each tab in ALL and Compare modes: every rendered section carries a sid and is in exactly one group; an entry whose target is not rendered is hidden by the guide (never fails). The guide is static and identical in all cohort modes; it shows only entries whose section is rendered in the current mode.
R6. Charts "S" (Illustrative; amber box: not a degradation basis, not regenerable) is never collapsed. Before collapsing a candidate the implementer inspects its tile; a section whose children open with a caveat or limitation box stays open. Candidates by title (status word stays in the visible h2): Distribution: Cell-Spread Transient / Relaxation (exploratory), VGT-A Tracking & Air-Path Map (subset), High-SoC Regen Reduction (thin), Energy-Shifting Behaviour (exploratory), Barometric / Air-Density Compensation (exploratory), HV Aux/Climate Load vs Ambient (exploratory), Selected cell-channel snapshots (case study). The outcome (collapsed or kept open, and why) is written to the implementation record in this file.
R7. Each collapsed section gets its own `collapsedLabel` ("Show the exploratory analysis", "Show the thin-support analysis", "Show the subset analysis", "Show the case study").
R8. The text-preservation test hashes the `dump_tabs.js` output of the three tabs in all five modes (15 files, sorted names plus bytes). Pre-change hash: `2eca3f5e9de19cbb7f63715cdfe1041ffc4b0cbcbf5436e45536f8c64a774e21`. Before hashing, the guide text and the new `collapsedLabel` strings are removed by exact-string substitution (the guide root has `data-reader-guide`; guide buttons carry `data-guide-link` and their text avoids the words show, expand, more and details, which the dump script clicks, capped at 150).
R9. A browser check (screenshot at FullHD) confirms a chart inside an opened, previously collapsed section renders at full width.
Answers: Q1 yes, with reordering, the representative-drive figure, shared speed-band scales and the above-130 km/h coverage as follow-ups (F12 to F14 in `docs/roadmap.md`). Q2 yes under R6. Q3 the key is replaced by: "Charging = energy flowing into the high-voltage battery (from the generator or from regenerative braking). Discharging = energy flowing out of it to the motor and auxiliaries. SoC (state of charge) = the battery management system's own estimate, in percent, reported over OBD and logged; it is not the driver-display percentage and not a capacity figure." Guide entries quote section titles verbatim; the guide makes no thesis, health or life claim and uses none of "typical", "measured", "proves", "confirms".

### Appendix A: groups (sid: title)
Charts. "How the battery is used": cycle-rate (C), regen (R), bms-vcm (0), soc-by-speed (3), architecture (4). "Battery limits and exposure scenarios": crate-risk (1), turnover-scenarios (P; the group name implies no ageing result), soc-patterns (S). "How the engine runs": engine-cycling (E). "Thermal (moves to Temperature in M808)": warmup-curve (2).
Distribution. "Driving mix": drive-type, speed-range, driving-state-taxonomy, departure-arrival, engine-off-travel, regime-transition, mountain-road, grade-class-shares. "Battery energy flow": torque-speed, steady-torque, buffer-saturation, crawl-stopgo, accel-decel, net-pack-recovery, high-soc-regen, energy-shifting. "Engine behaviour": rpm-speed-sync, engine-start-contexts, operating-point-state-machine, start-timing, vgt-air-path. "Thermal and environment (move to Temperature in M808)": coolant-oil-warmup, barometric, aux-climate-load. "Data & methods": cell-spread-transient, cell-channel-snapshots, cell-observability, cell-spread-relaxation-sensitivity, declared-validity, check-independence, separate-fields.
Highway vs city. "Compare drive classes": cmp-typed, cmp-urban-warm-shoulder, cmp-all-data. "High-speed driving": high-speed-blending, bms-headroom, turbo-pattern, rpm-distribution.

### Appendix B: guide paragraphs (static; no figures)
Charts: "This tab shows how the traction battery and the engine are used while driving: how much energy passes through the battery per 100 km, how the engine cycles, how much energy braking returns and where the state of charge sits at different speeds. Each section keeps its own caveats."
Distribution: "This tab describes how the car was driven (drive types, speeds, stops, grades) and how the battery and engine behaved in those states. Signal-validity and cell-channel sections are listed under Data & methods."
Highway vs city: "This tab compares drive classes and thermal cohorts and shows engine and battery behaviour at high speed. Each section keeps its own caveats."

## 6. Implementation record
- `Section` has an explicit `sid` (47 sections of the three tabs carry one; `id="sec-<sid>"`). `ReaderGuide` and the constant `READER_GUIDES` (between the `M806-GUIDE` markers) implement appendix A and B; entry text is the rendered h2 (verbatim); entries hide when the section is not rendered.
- R6 outcome: the seven collapse candidates (Cell-Spread Transient, VGT-A, High-SoC Regen Reduction, Energy-Shifting, Barometric, HV Aux/Climate Load, Selected cell-channel snapshots) all open with an amber status/caveat box inside the tile, so NONE was collapsed (rule: a section with a caveat box stays open); items 4 and 7 of section 1 are therefore not applied and no browser width check was needed.
- Text preservation: `dump_tabs.js` removes `[data-reader-guide]` nodes from the dumped clone; the 15 dumps of the three tabs hash to the pre-change value (the hash covers the file names written with a backslash separator, as computed on the Windows machine; `test_m806_reader_guide.js` uses the same convention).
- Test: `test_m806_reader_guide.js` (in the CI list): grouping completeness in ALL and Compare modes, verbatim titles, hidden entries, scroll on click, wording ladder, text hash.
