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
