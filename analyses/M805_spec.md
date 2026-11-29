# M805 spec: discontinue the second vehicle (e-4ORCE AWD) and the Cross-vehicle tab (owner decision 2026-11-29)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Structure and wording only: no new analysis, no new payload value, no estimator. Director review required.

## 0. Owner decision (verbatim, 2026-11-29)
"I think we can discountinue second E4ORCE vehicle and its tab, isnce we do not have new drives for analysis and 9 existing drives are not giving enough data."

## 1. Verified state (disk)
- `xtrail_summary.jsx`: `function CrossVehicle()` (about lines 12548-13007, rendered only at `tab==="cross-vehicle"`, line ~15174); the tab key is in 3 lists (the hash resolver line ~13899, `tabs` line ~13913, the nav groups line ~13968, where it is the ONLY tab of the group "Data & methods"). Other mentions: the milestone ledger row "M128-M135 e-4ORCE AWD cross-check rail" (line ~755), the Conclusions entry that says the logs are "shown descriptively on the Cross-vehicle tab" (line ~15241), and the Hypotheses/limits paragraph "sparse e-4ORCE cross-validation only" (line ~15932).
- Tab lists duplicated in `validate_jsdom.js`, `dump_tabs.js` and 8 view tests (`test_cold_fixture.js`, `test_compare_lines.js`, `test_drive_calendar.js`, `test_kw_peak_view.js`, `test_m643_compare_ui.js`, `test_motored_share_view.js`, `test_probe_rank_view.js`, `test_stopgo_forest.js`); the semantic gate dumps the tab through `dump_tabs.js`.
- Pipeline: payload key `S.crossVehicle` is injected outside `compute_summary_arrays.py` (`build_html.js` staleness table, `ingest_e4orce.py`, `crosscheck_vehicles.py`, `crosscheck_events.py`, ingestion stage `crosscheck`); `semantic_gate.py` M415 basis tags and `tests/synthetic/test_exposure_readers.py` name those scripts. `raw/` e-4ORCE files and `raw_manifest.json` stay untouched (read-only).

## 2. What changes
1. Remove the tab `cross-vehicle` (render branch, the `CrossVehicle` function, tab lists in the page, `dump_tabs.js`, `validate_jsdom.js` and the 8 view tests). Tab count becomes nine; the order of the other tabs and their button texts are unchanged. Hashes: an old `#cross-vehicle` hash falls back to the default tab (the existing resolver already does this).
2. The nav group "Data & methods" has no tab left: the nav omits a group with no tabs (a one-line filter); M810 re-populates that group.
3. Wording: the ledger row M128-M135 is reworded to "e-4ORCE AWD cross-check rail (discontinued 2026-11-29; no figure of this study depends on it)" (history is kept); the Conclusions entry and the limits paragraph drop the Cross-vehicle tab reference ("the second vehicle is excluded and no cross-vehicle validation exists; it enters no estimate" stays, the pointer to the tab goes; "sparse e-4ORCE cross-validation only" becomes "no second-vehicle or multi-vehicle comparison"). Old wordings enter `language_gate.py` as rule `M805-second-vehicle-wording`.
4. Payload and pipeline stay DORMANT (proposal, Director to rule): `S.crossVehicle`, its builder scripts and ingestion stage are not deleted; the payload block is no longer rendered anywhere. Reason: deleting a stage and a staleness-gate entry changes the pipeline and `summary_arrays.json` (isolation diff, stamp dependencies) for no reader-facing benefit; a later tooling milestone may retire them with the owner's consent. A `CLAUDE.md` Owner decisions entry records the decision and the dormant state.
5. The hardcoded-literal scan, semantic gate (A2 and tab dump), language gate, jsdom validation and the view tests pass; a structure test asserts: nine tabs, no `Cross-vehicle` text on any tab (the former tab is absent), no nav group without buttons, `#cross-vehicle` falls back to Overview.

## 3. Rules
- No payload value, no pipeline script, no raw file and no `raw_manifest.json` record changes. `drive_master.csv` MD5 unchanged.
- Wording ladder unchanged; no new numeric claims.
- Tests that assert the tab list or the tab's content are updated in the same PR and listed in the CHANGELOG entry.

## 4. Questions for the Director
1. Dormant payload and stage (section 2.4) or removal in this milestone?
2. Is dropping the empty nav group until M810 acceptable, or keep a placeholder?
3. Is the ledger row kept (history) with the discontinued marker, or removed?

## 5. Director review (Rev 1: revise) and applied changes (Rev 2; section 5 overrides sections 1 to 4 where they differ)
1. Add to the change list the limits item at about line 15928 ("Fleet-wide AWD/FWD effects: the e-4ORCE AWD cross-vehicle rail is one separate, sparse vehicle ..."): reword to "no second vehicle in the study".
2. Tab list in `tools/precision_audit.js` (line 10) is updated too.
3. Paragraph at about line 15932 already says "no matched-route or multi-vehicle experiment": drop the e-4ORCE clause, no second phrase.
4. Q1 dormant approved: `crosscheck` stage, `build_html.js` staleness entry, M415 basis tag, leaf_guard m575 key and the assumptions-registry usedBy entry stay unchanged. CLAUDE.md Owner decisions entry quotes the owner verbatim and says "dormant, not rendered; retirement needs a tooling milestone with owner consent"; `docs/open_items.md` gets the same line. A test asserts that no jsx reader of `S.crossVehicle` remains.
5. Q2: a generic filter for nav groups with no tabs; no special case, no placeholder.
6. Q3: the ledger row stays with a discontinued marker, wording: "not rendered; it entered no estimate of the primary study" (not "no figure depends on it").
7. Language rule `M805-second-vehicle-wording` forbids only the retired phrases ("shown descriptively on the Cross-vehicle tab", "sparse e-4ORCE cross-validation", "e-4ORCE AWD cross-vehicle rail is one separate, sparse vehicle"); a plural-safe negative test shows the kept ledger row and "no cross-vehicle validation" still pass.
8. The Dashboard change rule applies (rendered file sent, committed with sources); `drive_master.csv` MD5 is checked before and after.
