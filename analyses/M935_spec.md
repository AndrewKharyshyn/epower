# M935 spec Rev 1: wording of the two legacy cell-spread notes on the Records tab (wording only; pre-registered)

Origin: `analyses/M924_spec.md` C9 ("The notes 'the defensible statistic' and 'collapses back to the ~10 mV resting baseline' go to a separate wording-only follow-up (they live in a payload leaf outside this spec)"), owner approval of the M924 follow-ups, and the roadmap wording-only follow-up of 2026-12-21. Type: wording only: no estimator, no number changes, no payload key renamed or added; needs this spec and a Director wording review (no blind audit).

## 1. What is wrong with the two notes (current tree)

The notes sit in the Records rows "Cell spread under load (per-drive p95)" and "Cell spread under load (single-sample)" (payload `records[35].note` and `records[36].note`, built by `compute_summary_arrays._records`, the "Set on: ..." suffix is appended later):
- p95 note: "Highest 95th-percentile max-min cell delta under load. A polarization/thermal artifact, not divergence -- it collapses back to the ~10 mV resting baseline within the same drive." The record (159 mV, drive 2026-12-02_07-40-12) rests on 3 loaded pairs with a median pair interval of about 360 s (M924: thin support); a collapse "within the same drive" is not shown by the data, the cause is not identified, and M924 states that a low-current condition is not electrochemical rest.
- single-sample note: "Highest single-sample cell delta under load -- a transient at a current step, shown for completeness against the p95 row, which is the defensible statistic." The p95 row is not established as "the" statistic (it carries a ranked, sampled extremum with its support), and the transient reading is one possibility.
M924 already prints the support of both rows under the Records table ("rests on 3 loaded pairs, 3 load events, thin") and the floored ranking.

## 2. Replacement wording (declared before the build; the "Set on: ..." suffix stays)

- p95 row: "Highest per-drive 95th percentile of the max-min cell delta among loaded samples, as the pipeline computes it (no minimum number of loaded pairs; the support sentence below the table states how many loaded pairs stand behind the value, and the ranking with a declared minimum is in the cell-spread support block). A high value can come from polarization, a temperature difference across the pack, timing skew between the cell readings or a difference between cells; this row does not identify which."
- single-sample row: "Highest single max-min cell delta among loaded samples: one sample at one moment, so a transient at a current step is one possible reading. Shown beside the per-drive p95 row; neither row is identified here as the preferred statistic, and the support sentence below the table states how many loaded pairs stand behind each value."

## 3. Language gate and tests

The OLD wording becomes rules in `language_gate.py` (scope dom, payload, config, jsx; one phrase per rule): `M935-cell-spread-defensible` ("the defensible statistic"), `M935-cell-spread-collapses` ("collapses back to the ~10 mV resting baseline"), `M935-cell-spread-artifact` ("A polarization/thermal artifact, not divergence"), with known-answer cases in `tests/synthetic/test_language_gate.py`. New test `tests/synthetic/test_m935_records_cell_spread_wording.py`: the generator source and the payload notes carry the new text and neither old phrase; the two records keep value, drive and disclosure; the rules detect the old phrases and do not fire on the new text. The payload notes are changed by an exact-prefix leaf splice (`tools/m935_records_wording_splice.py`: each old base string must occur exactly once at the start of the note, the rest of the note stays; deep-diff isolation: only `records/35/note` and `records/36/note` differ; idempotent). The generator source is edited so that the next ingestion regenerates the same text. The Records-tab digit-masked pins are re-pinned after a before/after sentence diff that shows only these two sentences. Semantic gate; `release_check`; CHANGELOG; the M924 spec C9 follow-up is recorded as done in `docs/open_items.md` if listed.

## 4. Falsifiers

- If the tab-text diff shows any sentence other than the two notes, the change is rolled back.
- If any payload leaf other than the two notes differs from HEAD, the change is rolled back.
- If the new wording trips an existing language-gate rule, it is reworded, never the rule.

## 5. Rev 2 (Director wording review of 2026-12-21: go-with-changes; applied)

1. Section 1 is corrected: the claim of a collapse "within the same drive" is "not shown by any computed quantity" (not "by the data"); both rows rest on the same 3 loaded pairs (the single-sample 173 mV is one of them, at the same clock), so the p95 row is no more "defensible" here; and the "~10 mV" in the old note was a typed literal bound to no `S.*` key.
2. "Loaded samples" becomes "loaded pairs" (M924: a pair with |I| above 50 A); the tab does not state the 50 A threshold and the note does not type it (stating the loaded-pair rule on the page is a follow-up).
3. The replacement p95 text is: "Highest per-drive 95th percentile of the max-min cell-voltage spread over a drive's loaded pairs, computed with no minimum number of pairs; the sentence below the table gives the number of loaded pairs behind the value and the ranking with a declared minimum. A high value can come from polarization, a temperature difference across the pack, timing skew between asynchronously polled readings or a cell-to-cell difference in state of charge or resistance; this row does not identify which." ("support block" is payload jargon and "a difference between cells" is tautological for a spread: both removed.)
4. The replacement single-sample text is: "Highest single max-min cell-voltage spread among loaded pairs: one paired sample at one moment, so a transient at a current step is one possible reading. Shown beside the per-drive p95 row; neither row is identified here as the preferred statistic, and the sentence below the table states how many loaded pairs stand behind each value."
5. The three phrase rules stay as specified (none of the phrases occurs elsewhere); the config-ledger claims at `summary_config.json` lines 1291 and 1305 are out of scope.
6. The test asserts byte equality of the `_records` base text in the generator source with the payload prefix; the space before "Set on:" is kept.
7. Added falsifiers: the old phrases have 0 hits in the source, the payload and the built page after the change; the new text trips no language-gate rule (the M564, M921 and M514 rules included; `lg.scan_text` of both texts is empty).
8. Implementation note: the first build of the p95 text said "a temperature gradient", which trips rule M438-start-strata-ctx (term "gradient" near "temperature"); the text says "a temperature difference across the pack" instead (the rule is not touched).
