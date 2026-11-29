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

## 5. Director review (Rev 1: revise) and applied changes (Rev 2; overrides sections 0 to 4 where they differ)
R1 The same stale W2 claim recurs in the register entry "Pack capacity is assumed ..." and it said "single-season" and "All measured inputs": fixed (title bound to the date range; "logged inputs"; the bound cold-coverage sentence). R2 W2 sentence bound: "The Cold thermal class is observed on {cohortMeta.cold.observed} drives on {nDaysObserved} days ({dateFrom} to {dateTo}) and is exploratory. No drive has a recorded start ambient below {ambientTable.rangeC[0]} C, so behaviour below that ambient is not established." The urban-mix mention is NOT added: `cohortMeta.cold.routeMix` sums to 99 against 77 observed drives, which needs its own check before any share is quoted. R3 The second-vehicle register entry is removed; the limits statement reads "the second vehicle is excluded and no cross-vehicle validation exists (its logs are shown descriptively on the Cross-vehicle tab and enter no estimate)". R4 "confirmed by" became "supported by", and the text says the drive-type labels are classified, not observed. R5 `language_gate.py` rule `M803-conclusions-wording` carries the OLD wordings (winter not yet captured, highest-priority gap, single-season, sparse second-vehicle cross-validation, consistent with the primary vehicle). Answers: Q1 derived (applied to the synthesis statement and the register entry); Q2 accepted with R2; Q3 remove the entry (done).
Follow-ups filed by the Director (not in this milestone): `M294.coldNote` renders "below the minimum support (descriptive only, no statistics)", which contradicts `inferenceAvailable` and is used at about 8 places (needs its own wording milestone); check the claim "no cold-pack thermal behaviour observed" against the pack-temperature data; whether the regime permutation test is day-blocked; whether the Cross-vehicle tab should stay (owner question); the cold `routeMix` total (99) against 77 observed drives.
Also fixed (same stale wording, Degradation Hypotheses section 'What this dataset cannot show'): 'winter behaviour ... is the highest-priority gap' -> 'behaviour below the recorded start-ambient floor is not established'. Follow-up: 'All six indicators above are warm-season baselines' in the same paragraph is unverified against the Cold cohort.
