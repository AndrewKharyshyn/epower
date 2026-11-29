# M807 spec: remove the reader guide ("What this tab answers" and "Jump to") and do not add it to Fuel (owner decision 2026-11-29)

Rev 2. Supersedes Rev 1 (a Fuel reader guide, Director-reviewed, never implemented). Structure only: no payload value, pipeline script, estimator or statement text changes.

## 0. Owner decision (verbatim, 2026-11-29)
"\"What this tab answers\" is a useless part and should be removed and not be added. I do not need \"Jump to\" sections an any tab. This is not a simplification of the narratives."

## 1. What changes
1. The `ReaderGuide` component, the `READER_GUIDES` constant and the four `<ReaderGuide tab=.../>` uses (Charts, Distribution, Highway vs city, from M806) are removed. No guide, intro paragraph, key or jump list is added to Fuel or to any later tab (M808 to M811 follow this).
2. Tests removed: `test_m806_reader_guide.js` and its CI list line; `dump_tabs.js` no longer strips `[data-reader-guide]`.
3. Kept (inert, invisible): the optional `sid` prop on `Section` and the `sec-<sid>` ids on 47 sections; they add no text and no behaviour. Their removal would be a separate tooling change.
4. The three-line charge/discharge/SoC key that M806 placed in the guide is removed with it; if the owner wants a definition of those terms on the page, it needs its own request.
5. The owner remark "this is not a simplification of the narratives" is recorded: the audit's request to simplify the narrative is NOT met by navigation aids; narrative simplification (plain-language findings, fewer dense paragraphs) remains the goal and is a separate matter for later milestones.
6. Second owner request, same day (verbatim): "\"What this study found\" section should be moved to the end of the Overview tab." `SummaryLead` is rendered after `CohortSupportBlock`, the last element of the Overview tab, instead of first; its text, bindings and links are unchanged. `test_summary_lead_view.js` now asserts the lead comes after Dataset and is the last section. M801 spec item 1 (block above "Dataset") is superseded by this.

## 2. Verification (frozen)
- The dumped tab text of Charts, Distribution and Highway vs city (15 files) and of Fuel (5 files) hashes to the pre-guide values (`2eca3f5e9de19cbb7f63715cdfe1041ffc4b0cbcbf5436e45536f8c64a774e21` and `e9de2e8c0b3aa0025dddf9e2dbe62d29053adf8f18dee4753b2f3a554d6caa97`), i.e. the page text is exactly as before M806; the rendered page contains no `data-reader-guide` and no "What this tab answers".
- Semantic gate, language gate, jsdom validation, release check and the local CI mirror pass. `drive_master.csv` MD5 unchanged.
- Dashboard change rule applies (rendered file sent, committed with sources).
