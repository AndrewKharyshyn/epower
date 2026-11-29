# M802 spec: Wave D, Conclusions destination: synthesis first, evidence register behind a labelled disclosure with cross-links (audit section 1, "Rewrite the narrative", Conclusions row)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Presentation and ordering only: no new analysis, no new payload value, no new estimator; every number stays bound to its existing `S.*` / `M294.*` key. Director review of the wording and structure is required.

## 0. Verified state (read from `xtrail_summary.jsx`, `tab==="conclusions"`)
- Section 1 "What Was Observed and What Remains Inferred" holds the evidence register: 11 `EvidenceGroup`s with about 33 `ConclusionItem`s (status badge, bound metric, text, coverage and caveat lines). It is the first thing on the tab and is about 200 lines long.
- Section 2 "General Conclusions" holds the short synthesis: about 23 `GeneralConclusion`s in `GeneralGroup`s, each with a status; its lead says "The register above is the evidence".
- Followed by "Methods & Statistics" (collapsed), "Cycle-Exposure Scenarios and Lifespan Boundaries", "Cross-Session Confirmations", "Degradation Hypotheses and Monitoring Indicators", "Open Questions", "Methodology & Data Provenance" (collapsed). These are not touched here.
- The audit asks: state the finding in plain language, link each conclusion to its evidence, say what remains uncertain, draw repeated quantities from one result.

## 1. What changes (display only)
1. Order: "General Conclusions" moves above the register and is retitled "What the evidence supports" with a plain lead: "Each statement below is one conclusion, the kind of evidence behind it (label) and a link to the register entry that holds the figures and caveats." The statement texts, statuses and metrics are NOT reworded in this milestone (they carry the audited ladder; wording changes are a separate Director item).
2. The register Section is retitled "Evidence register" and becomes a labelled disclosure ("Show the evidence register") using the existing `Section collapsed` pattern (M775). Its legend of status labels stays visible above the synthesis (one place, not two), and the opening paragraph keeps the bound corpus sentence.
3. Cross-links: each `GeneralGroup` gets "Evidence:" followed by one or more buttons naming the register group(s) it rests on (static mapping group title to register group id; button text is the register group title). A click opens the register disclosure and scrolls to that group (`data-register-group` ids). No new payload key; the mapping is a constant in the JSX covering all existing groups, with a test that every GeneralGroup has at least one link and every link target exists.
4. The register paragraph "Corpus at build time ..." is unchanged.

## 2. Rules (frozen before the page is changed)
- No text of any `GeneralConclusion` or `ConclusionItem` changes; only titles of the two Sections, the two lead paragraphs, order, the disclosure and the links.
- Every number stays bound; the hardcoded-literal scan gains no hit.
- Wording ladder: no "typical", no "measured" for logged or app-calculated or model-derived quantities in new text, no battery-life, health or degradation conclusion; "not established" is not "no degradation".
- Tab keys, button text, order of tabs and URL hashes unchanged. The M801 lead link "Read the evidence" and "Conclusions tab" stay valid.
- Tests asserting order or titles on this tab are updated in the same PR and listed in the CHANGELOG. Semantic gate, language gate, jsdom validation pass; a new JS test asserts the order, the disclosure, the link mapping completeness, and that texts are byte-identical to before (hash of the concatenated statement texts recorded before the change). Browser screenshot before the PR.

## 3. Out of scope
Rewording statements, the Methods/Scenarios/Cross-session/Hypotheses/Open-questions sections, moving sections to other tabs, new analyses, the Ukrainian companion text.

## 4. Questions for the Director
1. Is synthesis-first with the register behind a disclosure the right structure, or must the register stay open?
2. Is a static group-level link mapping sufficient for "link each conclusion to its evidence", or must each statement link to an individual entry?
3. Is leaving statement wording unchanged acceptable for this step, with a separate wording pass later?

## 5. Director review (Rev 1: revise) and applied changes (Rev 2; section 5 overrides sections 0 to 4 where they differ)
R1. Correction of section 0: the register has 10 `EvidenceGroup`s (about 33 items), not 11. Mapping of the 12 `GeneralGroup`s to register groups (each GeneralGroup gets at least one link, none fabricated): System architecture -> Architecture & control behaviour; Battery buffering & energy flow -> Energy flow & battery buffering; SoC control -> SoC management; Engine & generator behaviour -> Engine & generator operation; High-speed power blending -> High-speed operation; Regenerative braking -> Regenerative braking; Driving-condition effects, Model performance & uncertainty, Study boundaries & transferability -> Validation, uncertainty & evidence limits (coarse; per-statement anchors are a later step); Thermal behaviour -> Thermal behaviour; Cycling & depth of discharge -> Cycling & depth of discharge; Battery-health evidence -> Battery-health indicators.
R2. The status legend and a one-line caveat stay above the synthesis: "Each statement is qualified: open the evidence register for coverage, counts and intervals. A label is an evidence tier, not a confidence level." The battery-health group keeps its "not established" statements visible; no new text says stable, no degradation or battery life; no "typical", "measured", "proven" or "establishes" in new text.
R3. The register is collapsed by default and opens on a link click or on the URL hash `#register`; a jsdom test asserts both.
R4. Frozen statements promoted by the reorder that need a wording pass (filed here as numbered Director items W1 to W4, to be done in a separate wording milestone, referenced in the CHANGELOG entry): W1 the regime-persistence statement carries the "measured" tier although kappa is a derived statistic; W2 "Winter cold-start driving ... is not yet captured" is stale after the cold cohort (M608); W3 "only sparse second-vehicle cross-validation" conflicts with the owner decision that there is no second vehicle; W4 the legend line "Measured (recorded by the logger)" must say that fuel quantities are logged/app-calculated. Q3 is accepted on this basis.
R5. The byte-identity test hashes the text AND status (and metric expression text) props of all statements, not only the text.
Answers: Q1 yes with R2 and R3. Q2 group-level links are enough for this step. Q3 yes, conditional on R4.

## 6. Implementation record
Deviation from R3: the URL hash `#register` is not implemented (the hash carries the tab slug since M774); a link click opens the register (tested). The structure test is `test_conclusions_structure_view.js`.
