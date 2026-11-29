# M803 spec: Wave D, wording pass W1-W4 filed by the M802 Director review (Conclusions tab)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Wording only: no new analysis, no new payload value; every number read from an existing key. Director review required (tier change and owner-fact conflict).

## 0. Verified state (read from `xtrail_summary.jsx` and `summary_arrays.json`)
- W1: the regime-persistence synthesis statement and its register entry ("Operating-regime sequencing is not memoryless") carry status "measured"; the quantities (self-transition share, kappa, mutual information, G-test, permutation test) are statistics computed from classified drive labels.
- W2: the synthesis statement "Winter cold-start driving, the highest-priority gap, is not yet captured and may be added ... as a future extension" is stale: `cohortMeta.cold` shows 77 observed Cold drives on 18 days (2026-09-30 to 2026-11-16) and the logged start ambient reaches -1 C (`ambientTable.rangeC` = [-1, 38]).
- W3: two statements mention a second vehicle: the limits statement ("with an assumed pack capacity and only sparse second-vehicle cross-validation") and the register entry that says a handful of second-vehicle logs are used "where signals and conditions are comparable ... consistent with the primary vehicle". Owner decision on record: the second vehicle is excluded from the study; the Cross-vehicle tab exists.
- W4: the legend line "Measured (recorded by the logger)" lived in the old General Conclusions lead; M802 replaced that lead, so the line is already gone from the tab. Verify by grep that no remaining string defines "Measured" as logger-recorded for app-calculated quantities.

## 1. Changes
1. W1: status "measured" -> "derived" for the synthesis statement and the register entry (text and metric unchanged).
2. W2: replace the statement with a bound one: "The Cold thermal class is observed on {cohortMeta.cold.observed} drives on {nDaysObserved} days ({dateFrom} to {dateTo}); logged start ambient reaches {rangeC[0]} C. Mid-winter driving is not observed in this window, so deep-cold behaviour is not established." Status limited (unchanged).
3. W3: limits statement: delete "only sparse second-vehicle cross-validation"; say "assumed pack capacity and no validation on a second vehicle". The register entry about second-vehicle logs: add "descriptive context only (Cross-vehicle tab), not validation" while keeping its figures; status unchanged. Question 3 below asks whether the entry should instead be removed.
4. W4: verification only; if a stray definition remains it is fixed.

## 2. Rules
- Language ladder: no "typical", "measured" for logged/app-calculated/model-derived quantities, no battery-life or health conclusion, "not established" is not "no degradation"; add the OLD wordings as `language_gate.py` rules with this milestone id (standing M326 rule): the W2 "highest-priority gap ... not yet captured", the W3 "sparse second-vehicle cross-validation".
- Tests: update `test_conclusions_structure_view.js` hashes (the statement hashes change on purpose; the new hashes are recorded in the CHANGELOG with the list of changed statements) and add view assertions for the new W2 sentence bound to the payload and for the two tier badges.
- Gates: semantic, language, jsdom, encoding guard, release check, full local CI.

## 3. Out of scope
Other Conclusions statements, the other tabs, any change to a payload or tool.

## 4. Questions for the Director
1. Is "derived" the right tier for the regime-persistence statistics, or "modelled" (G-test and permutation test)?
2. Is the W2 sentence acceptable (bound dates, ambient floor, "not established" for deep-cold)? Should "mid-winter" be defined by a bound criterion?
3. W3: reword as above, or remove the second-vehicle register entry and statement altogether given the owner decision that the second vehicle is excluded?
