# M819 spec: stable register keys for the spread and resistance statements; the typed Sensor-1 gap bound to the payload (roadmap F18 and F22)

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Display and wording only: no payload value, estimator or figure changes. Director review required (F22 corrects a typed figure). No article use.

## 0. Verified state (read from `xtrail_summary.jsx` and `summary_arrays.json`, M818 build)
- F18: the Conclusions statements for the cell-voltage spread trend (`spreadConclusion().short`) and the resistance proxy (`resistanceConclusion().title`) carry no per-statement evidence link, although their register items exist one to one (`<ConclusionItem ... title={spreadConclusion().title}>` and `title={resistanceConclusion().title}`). The M811 links key an item by the slug of its exact title (`regItemId(title)`), and these two titles are dynamic (they follow the payload), so no stable key exists; the M811 Director review filed this as F18. 21 evidence links on 17 statements exist today.
- F22: the Sensor-1 note above the Thermal-tab per-drive chart (line about 14180) prints a hand-typed figure: "See the 4-sensor chart above for the pack mean, which runs ~4-6 C cooler at equilibrium." The payload says otherwise or at least differently: `eolBaselines.s1Delta` (over 4,532,208 logged samples on 709 files) gives Sensor 1 a median 2.5 C above the four-sensor mean, 90th percentile 4.2 C, maximum 6.0 C, hottest in 87 % of samples; `thermalHighwayBand.gapMedianC` is 1.2 C on sustained highway legs. The typed "4 to 6" is not bound to any payload value and does not match the median. (M817 defined the pack mean as the mean of the sensors logged in each second, up to four.)

## 1. What changes
1. `ConclusionItem` takes an optional stable id `rid` (rendered as `id="reg-item-<rid>"`); an item without `rid` keeps the slug of its title (unchanged ids for the 26 items). The spread item gets `rid="spread-trend"` and the resistance item `rid="resistance-proxy"`.
2. `GeneralConclusion` `items` accepts either a title string (as now) or `{rid, title}`; the link carries `data-statement-link` (the title, for the aria-label and tooltip) and a new `data-statement-link-id` (the target id). The spread and resistance statements get one link each ("evidence"; the title only in the aria-label), so the tab has 23 links on 19 statements. The group-level links stay. No statement text, status or metric changes.
3. The Sensor-1 note's sentence is replaced by payload-bound text: "See the pack-mean chart above (the mean of the sensors logged in each second, up to four). Across {nSamples} logged samples Sensor 1 runs a median {s1Delta.medianC} C above that mean (90th percentile {p90C} C, maximum {maxC} C)." (numbers bound to `S.eolBaselines.s1Delta`; "cooler at equilibrium" is not claimed because the statistic is over all samples).
4. `language_gate.py` rule `M819-sensor1-gap-wording` records the old sentence; a REQUIRED semantic check binds the new sentence to the payload; `test_m811_evidence_links_view.js` is updated (23 links on 19 statements; every target found by its id; ids of string items equal the title slug); the text pins that change (Conclusions labels, Thermal text) are re-pinned deliberately.

## 2. Rules (frozen before the page is changed)
- Ids of the 26 existing register items are unchanged; the two new ids are unique and do not collide with group ids or slugs.
- Wording ladder: no "typical", no "measured" for logged or model-derived quantities, no battery-life wording; the new sentence says "logged samples" and states the statistic (median, 90th percentile, maximum), never "at equilibrium".
- Gates: semantic gate, language gate, jsdom, release check, the M811 view test (updated), the structure test (the statement source changes: re-pinned, diff confined to the two statement lines and the two item lines). `drive_master.csv` MD5 checked before and after. Dashboard change rule applies.

## 3. Out of scope
Other typed figures in the dashboard (a census of hand-typed ranges is a separate item), the power-fade hypothesis and study-boundary statements (no one-to-one register item), any new statistic.

## 4. Questions for the Director
1. Is the `{rid, title}` form (stable id plus dynamic title) the right way, or should the two dynamic titles become fixed?
2. The bound Sensor-1 sentence: is the median, 90th percentile and maximum over all samples the right replacement for the typed "~4-6 C cooler at equilibrium" (which statistic did the typed range come from: the 90th percentile to the maximum)?
3. Any other statement of the 22 that should get a link now, or other hand-typed figure near the two edits that should be bound in the same pass?
