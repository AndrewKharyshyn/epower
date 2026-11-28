# M801 spec: Wave D, Summary destination, first step: a plain-language lead on the Overview tab (audit section 1, "Rewrite the narrative", Summary row)

Rev 2 (section 5 overrides sections 1 to 4 where they differ; Director review of Rev 1: revise). Committed BEFORE the page is changed. Author: main session (Sonnet). Wording and presentation only: no new analysis, no new payload value, no new estimator; every number is read from an existing `S.*` key. Director review of the wording is required (the dashboard is the only reader-facing output).

## 0. Verified state (read from the repository and the rendered page)
- The Overview tab opens with the section "Dataset": a title block, five KPI cards, then two dense paragraphs ("Counts by basis", "Data health") before any finding. The audit asks for: an opening sentence stating the study, three findings in plain language, the date range, the monthly logging graphic, one example of battery buffering; the session list moves to a searchable Methods table. Tab keys, order, button text and URL hashes are fixed by M774 and stay unchanged.
- The six destination labels already exist as non-button group labels over the ten tabs (M774). This milestone does not move sections between tabs.
- Existing audited wording to reuse (not re-word): the evidence-register entries on the Conclusions tab (`ConclusionItem`), `S.cellSpreadStep.statement`, `S.cloudMonthlyCoverage` (label, `ruleLabel`, `totals`), the monthly chart already on this tab.
- Fuel: the audit's fuel headline (a fuel-logged trip of at least 2 km) has no published pooled figure (`S.fuelAnalytics.fuel01.bands` are 0.5-2, 2-5, 5-10, 10-20 and 20+ km); a pooled at-least-2-km figure would be a new aggregation and is out of scope here (follow-up).

## 1. What changes (display only)
1. A new block "What this study found" at the top of the Overview tab, above "Dataset", containing:
   - an opening sentence, bound: "This study recorded {S.nDrives or S.totalDrives} drives and {logged km} km on one front-wheel-drive Nissan X-Trail e-POWER between {first date} and {last date}." (keys from the existing header values);
   - three findings, each a heading stating the result, one sentence with one bound key figure, one caveat sentence, an evidence-status badge (`EvidenceBadge`), and a link "Read the evidence" to the Conclusions or Health tab (tab keys unchanged):
     F1 "The traction battery works as a power buffer, not an energy reservoir." Figure: gross throughput is `M294.grossOverDischarge` times gross discharge (the existing Conclusions entry; status derived). Caveat: one vehicle, May to November; a usage pattern, not a measured capacity.
     F2 "The OBD logger did not record all movement." Figure: the MyNISSAN cloud export shows at least `cloudMonthlyCoverage.totals.cloudOutsideKm` km of speed-supported movement outside the OBD logs, against `totals.obdKm` km logged (the rule is `ruleLabel`; the month-by-month chart is below). Status: limited coverage / auxiliary, not an article figure. Caveat: the cloud is an auxiliary source, with its own gaps.
     F3 "Cell-voltage spread rose late in the study; capacity loss is not measured." Figure: none typed; the sentence is `S.cellSpreadStep.statement` (published wording, which says the step date was chosen after viewing the data, the cause is unidentified and degradation is neither established nor excluded) beside the two fits of `S.cellSpreadWeekly` by name only. Status: modelled / not established. Link to the Health tab.
2. "Counts by basis" and "Data health" move behind a labelled disclosure "How we counted it" (the existing `Section` lead/collapsed pattern of M775); their text and bound numbers are unchanged.
3. A one-line "Where to look" sentence naming the six destinations as they appear in the navigation (no new links beyond tab buttons).

## 2. Rules (frozen before the page is changed)
- Every number comes from an `S.*` key (no literal); the build's hardcoded-literal scan must not gain a hit.
- Wording ladder (Director conflicts of record): no "typical", no "measured" for logged/app-calculated or model-derived quantities, "at least" for cloud movement, no battery-life, health or degradation conclusion, "cell-voltage spread" rather than "cell health", the October step "chosen after viewing the data", "not established" is not "no degradation".
- No finding without its caveat on the same screen; no status badge stronger than the existing evidence entry it restates.
- Tab keys, button text, order and URL hashes unchanged; existing tests that assert structure are kept; any wording-only assertion that must change is updated in the same PR and listed in the CHANGELOG.
- Semantic gate, language gate, jsdom validation and the view test below pass; a new JS test asserts the block's presence, the bound figures, the three links, and the absence of forbidden wording. A browser screenshot at about FullHD and a laptop width is taken before the PR.

## 3. Out of scope
Fuel finding (follow-up needing a published pooled figure), moving sections between tabs, the Conclusions, Charts, Distribution, Highway vs city, Thermal, Records, Health and Cross-vehicle rewrites (later Wave D milestones), the Ukrainian companion text, any change to a payload or tool.

## 4. Questions for the Director
1. Are F1-F3 the right three findings for a first screen, and is F3's wording (the published statement, no typed figure) acceptable?
2. Is "at least" plus the auxiliary/limited-coverage badge sufficient for F2, or must the share of movement outside the logs be shown with its definition?
3. Should the badge set be shown on the lead or only linked?
4. Is a bound-number opening sentence enough, or should the lead restate the evidence statuses legend?

## 5. Director review (Rev 1: revise) and applied changes (Rev 2)
1. F1 heading is the register title, "The traction battery behaves as a power buffer, not an energy reservoir." (not "works as"). Caveat: "One vehicle, {dates}; this interprets a usage pattern and was not tested against an alternative such as a controller SoC policy; not a measured capacity." The dates are bound, not typed.
2. F2 heading "The OBD logs do not cover all of the car's movement."; sentence "Under the counting rule below, MyNISSAN shows at least {cloudOutsideKm} km of speed-supported movement outside the OBD logs, against {obdKm} km logged in the same snapshot", with the snapshot status in the caveat and the rule (`ruleLabel`) inside a "How we calculated it" disclosure. No share is shown (the denominator is not total movement because the cloud has gaps; it would be new arithmetic).
3. F3 heading "Loaded cell-voltage spread fits a later level shift better than a steady trend; capacity loss was not measured."; the published statement is prefixed with "In the loaded p95 cell-voltage spread series: "; caveat "The shift date was chosen after viewing the data; cadence, balancing and season are not ruled out; degradation is neither established nor excluded." Never "rose", "increased" or "October level" as a fact.
4. Opening uses the same keys as the Conclusions register (`S.totalDrives`, `S.totalKm`, the date range) and says "logged", not "recorded".
5. Disclosure label "How we calculated it" (the audit's standard label) with one visible line "{analysisRows} clean drives after {canonicalExclusions} canonical exclusions."
Answers: Q1 yes with changes 1 to 3; the audit's "one example of battery buffering" is not included in this step (deviation recorded: the existing buffer-impulse register entry is linked from Conclusions; a worked example is a later Wave D item). Q2 "at least" with the badge, the snapshot status and the rule is enough. Q3 badges shown on the lead with text labels, each equal to its register entry (F1 derived, F2 limited, F3 modelled and not established). Q4 the bound sentence is enough; the legend is linked to Conclusions, not restated. Fuel stays out (the audit's "typical" breaks the wording rule and a pooled at-least-2-km figure needs its own spec with a day-clustered interval and "logged / app-calculated"). The JS test adds the headings as forbidden-wording checks ("rose", "increased", "measured degradation", "did not record").
Implementation note: the battery ratio `M294.grossOverDischarge` is a string in the register; the model accepts a numeric string. The cloud kilometres are shown rounded to whole km.
