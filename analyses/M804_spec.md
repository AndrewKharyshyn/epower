# M804 spec: Wave D follow-up, cold-coverage wording (roadmap M804; follow-ups F9 and the M803 Director list)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Wording only: no new analysis, no new payload value, no change of a gate or threshold; every number read from an existing key or computed in the page from existing keys. Director review required (the sites below make coverage claims).

## 0. Verified state
- `cohortMeta.cold`: observed 77 drives on 18 days (2026-09-30 to 2026-11-16), `eligibleForCohortView` 77, `inferenceAvailable` true (the M310 count rule, minimum 10 drives); `routeMix` is a set of rounded percentages of the Cold drives (urban 96, highway 1, mixed-highway 1, mixed 1; the sum 99 is rounding). The M803 spec note that the mix "sums to 99 against 77 observed drives" was a misreading of percentages and is withdrawn here.
- `ambientTable.rangeC` = [-1, 38] (recorded start ambient). `records` "Battery temp min" = coldest single pack probe 1 C (drive Nov08 D1, pack mean 8 C on that drive).
- `M294.coldNote` (jsx near line 243) is a fixed string ending "below the minimum support (descriptive only, no statistics)". It is correct only while `cohortMeta.cold.inferenceAvailable` is false. It is used at about 8 places (Overview-derived text, Thermal, Distribution, the cohort notice, Conclusions limits statement).
- Stale or unverified cold claims found by grep (sites, current wording in brief): S1 `coldNote` itself; S2 Conclusions thermal-ceiling coverage "no cold-pack thermal behaviour observed" (false: the coldest probe reached 1 C); S3 the C-rate chart note "plating occurrence and winter cold-pack behaviour unmeasured"; S4 the glossary entry "Cold-pack C-rate is not observed in this corpus"; S5 the Thermal-exposure line "the cold-season tail is modeled because representative cold-pack data is absent"; S6 the Hypotheses paragraph "All six indicators above are warm-season baselines"; S7 the cohort notice "no winter inference are shown" when inference is unavailable (correct only in that branch, verify the branch condition).

## 1. Changes (proposed; the Director rules per site)
1. S1: `coldNote` branches on `cohortMeta.cold.inferenceAvailable`: available -> "{observed} observed drives on {nDaysObserved} days ({dateFrom} to {dateTo}); exploratory (M608)"; not available -> the current text. The long date list is not printed in the available case.
2. S2: "no cold-pack thermal behaviour observed" -> "the coldest pack probe logged was {Battery temp min} (drive {drive}); pack behaviour below that is not observed". Bound to the `records` row (value and drive from the payload).
3. S3: "winter cold-pack behaviour unmeasured" -> "behaviour below the coldest co-timed point ({M294.minPtT} C) is not observed"; "plating occurrence" stays unmeasured (no plating channel exists).
4. S4: glossary: "C-rate points below the {coldBelowC} C reference zone: {M294.nColdPts} of {M294.nPts} co-timed points; cold-pack C-rate is observed only above the coldest co-timed temperature" (bound).
5. S5: "representative cold-pack data is absent" -> state what is observed (Cold class on {n} drives, coldest probe, ambient floor) and that the cold-season tail beyond it is modelled. Director to rule whether the sentence stays modelled-only.
6. S6: verify by a per-indicator count of Cold-class drives in the six indicators' data; if any indicator has Cold-class drives, replace "warm-season baselines" by the bound statement; otherwise keep with a bound count. If no per-indicator count is available without a new analysis, the sentence is rewritten to a hedge-free but narrower claim ("the indicators are mainly estimated from warm and shoulder drives; Cold-class drives: {n}") and the full check is filed.
7. S7: confirm the branch is `!inferenceAvailable` only (no code change if so).
8. Conclusions cold sentence (M803 `coldCoverageSentence`): add the bound urban share "{routeMix.urban} % of the Cold drives are urban by drive type (rounded)".

## 2. Rules
- Language ladder as in M803; "recorded", never "measured", for ambient; "not established" is not "no effect"; no battery-life, health or plating-occurrence claim. OLD wordings of S2, S3, S4 and S5 are added to `language_gate.py` (rule `M804-cold-coverage-wording`, regex written with `chr(92)+"b"` or checked for control characters) with this milestone id.
- Tests: extend `test_conclusions_structure_view.js` (re-pin the hashes for the changed statements and list them in the CHANGELOG) and add a view assertion per bound sentence; semantic gate, language gate, jsdom, encoding guard, release check, full local CI mirror.
- Out of scope: any statistic, any new split, the regime permutation test (F8), the Cross-vehicle removal (M805).

## 3. Questions for the Director
1. Rule per site S1 to S7 (apply / change / drop).
2. S5: is a modelled-only cold tail acceptable with the observed Cold class stated, or must the sentence say the modelled tail is unvalidated?
3. S6: is the hedge-free narrower rewrite acceptable when no per-indicator Cold count exists, or must the claim be removed?
