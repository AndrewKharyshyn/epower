# M801 spec: Wave D, Summary destination, first step: a plain-language lead on the Overview tab (audit section 1, "Rewrite the narrative", Summary row)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Wording and presentation only: no new analysis, no new payload value, no new estimator; every number is read from an existing `S.*` key. Director review of the wording is required (the dashboard is the only reader-facing output).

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
