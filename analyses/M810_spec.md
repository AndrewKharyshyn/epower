# M810 spec: Wave D, Data & methods: a destination for the methods, validity and session sections (audit section 1, Summary / Distribution / Records rows)

Rev 2 (section 5 overrides sections 0 to 4 where they differ). Committed BEFORE the page is changed. Author: main session (Sonnet). Structure only: no payload value, estimator or statement text changes; no guide, intro box or jump list (owner 2026-11-29). Director review required (structure and wording).

## 0. Verified state (read from `xtrail_summary.jsx` on main at M809)
- The nav group "Data & methods" has no tab since M805 (the second-vehicle tab was its only member). The nav omits an empty group, and the button "? Methods & Glossary" (`showGlossary`, `<Glossary/>`) is rendered INSIDE that group, so the glossary is currently unreachable from the page. This is a regression from M805 and is the first thing M810 repairs.
- Seven sections the M806 appendix assigned to "Data & methods" still sit in Distribution and Charts-adjacent places: `cell-spread-transient`, `cell-channel-snapshots`, `cell-observability`, `cell-spread-relaxation-sensitivity`, `declared-validity`, `check-independence`, `separate-fields` (sids in `xtrail_summary.jsx`, the first two rendered in the Distribution block, the other five in `*View` components).
- "Sessions (grouped by phase)" (phase bars from `S.sessionGroups`, a hand-curated ledger, CLAUDE.md "Session ledgers") and the per-day panel (`S.sessions`, behind "Show all N individual sessions") sit in the Overview tab, between the monthly-coverage views and the end of the page. The audit asks that the session list be a searchable in-page table under Methods, not a block on the Summary.
- Tab keys appear in four places: the hash resolver (line ~13451), `tabs` (~13465), the nav group array (~13520) and the per-tab render blocks; tests that list tabs (M774 tab-list test, `validate_jsdom.js` "9 tabs", `dump_tabs.js`).

## 1. What changes (display only)
1. New tab key `data & methods` (button text "data & methods", slug `data-&-methods` is unsafe in a hash, so the key is `methods`, the button text the capitalised key as for every other tab: "methods"). Open for the Director: key and button text (see Q1). It is the only tab of the nav group "Data & methods"; the group is drawn again and the "? Methods & Glossary" button is reachable again.
2. Moved into the new tab, in this order, with text, bindings and `sid` unchanged: (a) Sessions (grouped by phase) with its per-day panel; (b) `declared-validity`, `cell-observability`, `check-independence`, `separate-fields`; (c) `cell-spread-transient`, `cell-spread-relaxation-sensitivity`, `cell-channel-snapshots`. Components that have more than one host (e.g. a `*View` reused in Compare mode) keep their host if moving would change Compare-mode text; the implementer records each such case in section 6.
3. The per-day sessions panel gains a plain text filter (one input; rows whose date, phase or note contain the typed text stay) and the table form: one row per `S.sessions` entry with the columns the panel already shows. No new column, no new number; the existing "Show all N individual sessions" disclosure stays and the table lives inside it. The filter changes only which rows are displayed; with the box empty the DOM text equals today's text.
4. Overview loses the Sessions section (it moves, not removed); `SummaryLead` links that target it are re-pointed to the new tab (tests assert every lead link resolves).
5. Records: NOT renamed and not changed in M810 (audit "Selected drives" needs recordings with traces and coverage, which are new figures with their own specs; see roadmap F16). Question Q3.
6. `language_gate.py`: no rule needed (no wording is replaced); any new label avoids "typical", "measured" for logged quantities, "penalty", "health", "degradation", "battery life".

## 2. Rules (frozen before the page is changed)
- Character-multiset preservation: for each of Overview, Distribution, Charts, Highway vs city, Thermal, Health, Records, Conclusions, Fuel, the dumped text of the five cohort modes, minus the moved sections, equals the pre-change text minus those sections; the new tab's text equals the concatenation of the moved sections' pre-change text (non-whitespace character multiset, as in M809). The filter input adds only its label and placeholder, which the test names and removes before comparing.
- Tab order of the existing nine tabs, their keys, button text and the M801/M802 links stay valid; the new tab is appended at the end of the `tabs` list and placed in the "Data & methods" group.
- Session ledger rule (CLAUDE.md): the section title "Sessions (grouped by phase)" stays; `release_check.py` `sessionLedgerAudit` and `tools/extend_session_ledgers.py` keep passing; the rule text in CLAUDE.md that says "dashboard section" is updated to name the new host tab.
- Gates: `semantic_gate.py` (tab dumps include the new tab), language gate, `node validate_jsdom.js` (10 tabs, 0 console errors), `release_check.py`, `tools/ci_local.py`, new test `test_m810_methods_tab_view.js` (tab present in nav and reachable by hash; group drawn; glossary button reachable and opens; each moved section is a direct child of the new tab and absent from its old host; the sessions filter narrows rows and an empty filter restores them; multiset hashes). `drive_master.csv` MD5 checked before and after.
- Dashboard change rule applies (rendered file sent, committed with its sources).

## 3. Out of scope
New figures (representative drive, selected-drive traces, shared speed-band scales), renaming Records, new analyses, any cohort-mode change, the Ukrainian companion, re-sorting the other Distribution sections (F12 follow-up), removing the dormant `crossVehicle` payload.

## 4. Questions for the Director
1. Tab key and button text: "methods" (short, hash-safe) or "data & methods" (matches the group label; the group label is already visible, so the button would repeat it)?
2. Is moving the Sessions section off the Overview acceptable given the CLAUDE.md ledger rule (the rule is about the section's content being complete, not its host tab), and should the phase bars stay where they are with only the per-day table moving?
3. Should the Records rename ("Selected drives") be dropped from M810 and filed as a new-figure milestone, as proposed?
4. Are there sections in the Distribution or Health tabs, beyond the seven listed, that belong under Data & methods (the M806 appendix lists only those seven; Health's "Methods & Statistics" and "Methodology & Data Provenance" are already collapsed there)?
5. Is a plain substring filter (no ranking, no highlighting) adequate for the "searchable table" request?

## 5. Director review (Rev 1: revise) and applied changes (Rev 2)
Answers: Q1 key "methods", button text "Methods" (a raw `&` breaks `#tab-data-&-methods` selectors and the dump file names); Q2 move the whole Sessions section (the ledger rule names the section, not a host tab; no CLAUDE.md edit, which would also need the owner); Q3 yes, Records rename dropped and filed as F16 (new-figure milestone); Q4 no section beyond the seven, plus `ColdNeutralContextLine`; Q5 a substring filter is adequate if it matches only rendered fields.
R1. Section 0 corrected: all seven sections have exactly one host, Distribution (about lines 13821-13832; five via `CellObservabilityView`, `CsrSensitivityView`, `SignalValidityView`, `ChannelDependencyView`, `EngineContextFieldsView`); the group "Data & methods" is absent from the nav array (the length filter is dead code for it); the key text in 1.1 is the single key `methods`.
R2. Add `["Data & methods",["methods"]]` to the nav array and `"methods"` to the hash-resolver list and to `tabs`.
R3. `ColdNeutralContextLine` (trailing line of `separate-fields`) moves with it; `semantic_gate.py` M605 (line ~1304, `distribution__all`) is repointed to the methods dumps.
R4. Tab lists updated in `dump_tabs.js`, `validate_jsdom.js` (10 tabs), `test_m805*`, `test_drive_calendar.js`, `test_cold_fixture.js`, `test_compare_lines.js`, `test_kw_peak_view.js`, `test_motored_share_view.js`, `test_probe_rank_view.js`, `test_stopgo_forest.js`, `test_m643_compare_ui.js`, `test_soakheldout_chart.js`, `tools/precision_audit.js`, `tools/ui_scan_compare.js` (harnesses that click every non-tab button must not click the new tab).
R5. `semantic_gate.py` line ~790 (M415 ledger tag, `overview__` dumps) repointed to `methods__` dumps.
R6. The filter matches the rendered fields only (date, note, type); `S.sessions` has no phase field. The km/drives text and type colour are kept.
R7. No CLAUDE.md edit (section 2 bullet on CLAUDE.md is withdrawn).
R8. New test also asserts: `#methods` resolves, the glossary opens and closes, an empty filter gives byte-identical DOM text. Item 4 of section 1 (SummaryLead re-pointing) is moot: no lead link targets a moved section.
