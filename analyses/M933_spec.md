# M933 spec Rev 1: remove the "Revision tags (M-numbers)" list from the Methods & Glossary panel (structure and wording milestone; display only)

Origin: owner proposal 2026-12-17 (REMOVE the milestone history from the dashboard; history lives in `CHANGELOG.md`; `docs/roadmap_m916_audit.md` row "Methods: searchable method cards instead of the long milestone narrative"), scoped by the owner on 2026-12-21 (verbatim answer to the scope question): "Remove Revision tags (M-numbers) sections entirely. It is not needed since replaced with the Changelog." The other two readings offered (strip M-number sentences from the 66 session-ledger notes; replace all ledger notes by computed facts) were NOT chosen: the Sessions ledger (`summary_config.json` `sessionGroups` and `sessions`, standing owner decision 2026-09-30 in `CLAUDE.md`) stays exactly as it is. Type: structure and wording only: no estimator, no payload key touched or renamed, no number changes; needs this spec and a Director wording review (no blind audit).

## 1. Scope (what is removed, what stays)

Removed from `xtrail_summary.jsx` (the only place the text lives; a grep over the JSX, `summary_config.json`, the JS and Python tests and the gates found no other use):
- the constant `GLOSSARY_MTAGS` (16 rows of M-number names: M12, M17, M21, M25, ... M146),
- the glossary group `<Grp title="Revision tags (M-numbers)" rows={GLOSSARY_MTAGS}/>` of the Methods & Glossary panel,
- the footer paragraph of that panel ("M-numbers are internal revision identifiers; names above summarise the CHANGELOG entry or the dashboard's own in-context description. Full, verbatim provenance for every M-tag is in CHANGELOG.md."),
- the comment sentence above the glossary constants that says the M-tag names are drawn from CHANGELOG headings.

Stays: the groups "Abbreviations" and "Methods & statistics" of the panel; every Methods-tab section (the Sessions ledger with its notes, the diagnostic views); the Methodology and Data Provenance text, which already says that revision history and change-by-change repair notes are kept in `CHANGELOG.md`; all payload keys and their values; the milestone references that appear inside other displayed notes (out of scope).

## 2. Language gate

The OLD wording is added as rules in `language_gate.py` (scope dom and jsx) so that it cannot return: the phrase "Revision tags (M-numbers)" and the phrase "M-numbers are internal revision identifiers" (rule id `M933-revision-tags-removed`). No payload key is renamed.

## 3. Tests and gates

`test_m933_glossary_no_revision_tags.js`: the built dashboard and the JSX contain neither removed phrase nor the constant name; the groups "Abbreviations" and "Methods & statistics" are still rendered by the panel source; the Sessions ledger and the Methods-tab text are unchanged (the existing `test_m810_methods_tab_view.js` and `test_m811_evidence_links_view.js` pins must pass WITHOUT a re-pin, which shows that no tab text moved). CI list line; semantic gate; `release_check`; isolation diff (`summary_arrays.json` byte-identical: no payload change at all); CHANGELOG with the spec hash; the roadmap row is marked done.

## 4. Falsifiers

- If any tab-text pin needs a re-pin, something other than the glossary changed and the change is rolled back.
- If `summary_arrays.json` differs from HEAD, the change is rolled back.

## 5. Rev 2 (Director wording review of 2026-12-21: go-with-changes; applied)

1. Each language-gate rule holds one phrase: the old wording is two rules (`M933-revision-tags-heading`, `M933-revision-tags-footer`), with known-answer cases in `tests/synthetic/test_language_gate.py`; neither phrase occurs elsewhere in the repository, so the rules cannot trip existing text.
2. The tab dumps are taken with the glossary closed, so the new test OPENS the panel in jsdom (click on "Methods & Glossary") and asserts that exactly two group headings remain and that neither phrase nor a row of the removed list is present.
3. `GLOSSARY_METHODS` keeps "Discrete-time hazard model (M119-v2)" (a method name, not history). The removed M128-M135 row was the last e-4ORCE mention in the glossary, consistent with the M805 decision.
4. No replacement pointer is added: the owner said "entirely", and the Methodology A-J text already says that revision history is kept in `CHANGELOG.md`.
5. Falsifiers: `cohort_arrays.json` must also be byte-identical, and the `xtrail_dashboard.html` diff is limited to the glossary block. No test or gate counts glossary groups or refers to the list.
6. Follow-ups done: `docs/script_index.md` regenerated (it listed `GLOSSARY_MTAGS`); the `tools/script_index.py` writer now names its encoding; the roadmap row is marked done.
