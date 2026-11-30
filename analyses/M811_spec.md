# M811 spec: Wave D closeout: per-statement evidence links on the Conclusions tab, final navigation and text guard, screenshots

Rev 2 (section 5 overrides sections 0 to 4 where they differ). Committed BEFORE the page is changed. Author: main session (Sonnet). Structure only: no payload value, estimator or statement text changes; no guide, intro box or jump list (owner 2026-11-29). Director review required.

## 0. Verified state (read from `xtrail_summary.jsx` on main at M810, tag M810)
- Conclusions tab: "What the evidence supports" has 12 `GeneralGroup`s and 22 `GeneralConclusion` statements (lines ~14745-14810); each group ends with group-level "Evidence:" link buttons (`data-evidence-link`) that open the closed register disclosure (`data-register-details`) and scroll to the register group (`openRegisterGroup`, `regGroupId`). M802 R1 deferred per-statement anchors ("coarse; per-statement anchors are a later step").
- The "Evidence register" has 10 `EvidenceGroup`s; items are `ConclusionItem`s with a title (about 25 titled items) and no id.
- Navigation after M810: six groups, ten tabs (`overview`, `conclusions`, `charts`, `distribution`, `highway vs city`, `records`, `fuel`, `thermal`, `health`, `methods`); `tabs` list, hash resolver and nav array are three separate literals.
- Records is unchanged (rename filed as F16).

## 1. What changes (display only)
1. `ConclusionItem` gets an id `reg-item-<slug>` derived from its exact title by one pure function (`regItemId`, lower-case, non-alphanumerics to `-`); `openRegisterItem(title)` opens the register disclosure and scrolls to the item, like `openRegisterGroup`.
2. `GeneralConclusion` gets an optional `item` prop (the exact register item title). Where a frozen mapping exists (table in 1.4) the statement ends with a small inline link "evidence: <item title>" (a button, `data-statement-link`) after the status badge; with no mapping the statement is unchanged and keeps the group link below it. The group-level links stay.
3. A resolver check at render: when `item` names a title that no register item carries, nothing is drawn for that statement (the test fails instead; a stale title never shows a dead link).
4. Frozen mapping (statement start, line ~; to register item; the others keep the group link):
   - "The traction battery is described as a power buffer" -> "The traction battery behaves as a power buffer, not an energy reservoir"
   - "Restarts are covered by brief, bounded battery impulses" -> "Each engine restart is buffered by a brief, bounded battery impulse"
   - "...of observed pack charge occurred with the engine on" -> "Pack charge by operating state: most charge arrives while the engine is on; engine-off braking is the clearest..." (full title as in the register)
   - "Total energy cycled through the cells is large relative to net discharge" -> "The gross-throughput figure carries a small, right-skewed uncertainty"
   - "The SoC ceiling is higher during highway driving" -> "Highway SoC band is higher ..." (full title)
   - "Near the top of the buffer the logged signature ..." -> "Near the SoC ceiling the data show a threshold dissipation signature ..." (full title)
   - "Engine start/stop timing is well-described ..." -> "Engine start/stop is well-described by a five-variable duration-aware hazard model"
   - "Engine runtime is associated with demand-related buffering ..." -> "Engine (generator) rotating time and its distance-normalized rate"
   - "High-speed engine-on discharge is consistent with control strategy" -> "High-speed engine-on discharge is consistent with control strategy, not generator saturation"
   - "Apparent kinetic-energy recovery ..." -> "Apparent kinetic-energy recovery proxy is lower at crawl speeds than at arterial/highway speeds"
   - "Operating regime is sequenced, not random" -> "Operating-regime sequencing is not memoryless"
   - "Between drives, a warm pack keeps part of its temperature excess" -> "Pack warm-up is fast relative to inter-drive cooling (descriptive; soak fit unvalidated)"
   - "Most cycling is shallow" -> "Cycling is dominated by shallow micro-cycles"
   - "Capacity state of health (SOH) cannot be identified" -> "Capacity fade cannot be identified from this telemetry"
   - No per-statement link (group link only): the thermal-window statement, the spread-trend statement, the resistance statement, the power-fade statement, both model-uncertainty statements, both study-boundary statements.
5. Final navigation guard (new test): six nav groups with ten tab buttons in the frozen order; every tab key resolves from `#<slug>`; no empty group; every `data-statement-link` and `data-evidence-link` target exists; the glossary button opens.
6. Final text guard (new test): the dumped text of the ten tabs in the five modes is pinned by per-tab hashes of the M810 build, so a later milestone that changes tab text must update the hashes deliberately. Added links change only the Conclusions tab text by the link labels; the test strips those labels (they are the exact item titles, so the stripped text equals the M810 text).
7. Screenshots: each of the ten tabs at 1920x1080 and at 1440x900, taken from the rebuilt dashboard in the browser pane, shown to the owner (not committed).

## 2. Rules (frozen before the page is changed)
- No statement text, status label, metric or payload binding changes (a hash over text, status and metric of all statements, as in M802 R5, must equal the pre-change value). The inline link label equals the register item title; no new prose.
- Wording ladder: none of "typical", "measured" for logged quantities, "proven", "establishes", "battery life", "degradation" in any new label (labels are existing titles; the link prefix is "evidence:").
- The battery-health statements keep their "not established" wording; they keep the group link, except the capacity statement.
- Gates: semantic gate, language gate, `node validate_jsdom.js`, `release_check.py`, the touched view tests, CI. `drive_master.csv` MD5 checked before and after. Dashboard change rule applies.

## 3. Out of scope
Records rename and selected-drive figures (F16), new figures (F3, F13, F14), statement wording passes, reordering within the register, any new tab, the dormant `crossVehicle` block.

## 4. Questions for the Director
1. Does a per-statement link (inline, after the badge) respect the owner decision of 2026-11-29 (no tab guides or jump lists)? It is statement-to-evidence traceability inside content, not navigation between topics; the Director rules.
2. Is the frozen mapping right, and are the statements left without a link correctly left to the group link?
3. Is a pinned per-tab text hash the right guard for "final hash check", given it needs deliberate updates?
4. Should the screenshots be limited to the ten tabs at two widths, or also the register opened?

## 5. Director review (Rev 1: revise) and applied changes (Rev 2)
Answers: Q1 yes if the link is inline only, with no legend, key, lead text or "jump" wording, and only on the Conclusions tab; Q2 partly (R2 to R5); Q3 no (rendered per-tab hashes change at every ingestion), so R7 replaces the pinned rendered hashes; Q4 also the register opened and the landing view after one statement link, at 1920 only.
R1. The visible link label is the fixed word "evidence" ("evidence 1", "evidence 2" where a statement has two items); the register item title is in `aria-label` and `title` only, so no register title is printed next to a hedged statement.
R2. Counts corrected: the register has 29 `ConclusionItem`s, 26 with literal titles and 3 with dynamic titles (`spreadConclusion().title`, `resistanceConclusion().title`, the "Pack capacity is assumed..." template). The mapping is written in `xtrail_summary.jsx` with the exact titles (read from the register source, HTML entities decoded, including the em dash of "Highway SoC band is higher").
R3. `GeneralConclusion` takes `items` (an array) instead of one title. Compound statements: restart impulses -> restart item + "The generator steps between discrete load points..."; gross throughput -> "Cumulative throughput and cycle-equivalents..." + "The gross-throughput figure carries a small, right-skewed uncertainty"; SoC ceiling -> "Highway SoC band is higher..." + "The highway ceiling elevation is concurrent..."; near-the-top -> "Near the SoC ceiling..." + "Operating band narrows at the highest speeds".
R4. Added 1:1 links: the thermal-ceiling statement -> "Pack thermal soft ceiling under sustained highway load"; the PR-AUC statement -> the hazard-model item; the Monte Carlo statement -> "The gross-throughput figure carries a small, right-skewed uncertainty". Result: 17 of the 22 statements carry 21 links.
R5. The spread-trend, resistance, power-fade (hypothesis) and the two study-boundary statements stay group-level: the first two because their register items have dynamic titles (no stable key), the others because no register item holds that evidence.
R6. `test_conclusions_structure_view.js` strips the `items=` prop before hashing the synthesis slice (no repin); the register slice hash is unchanged; the new buttons carry `data-statement-link`, not `data-evidence-link` (the count of 12 stays).
R7. Text guard: per-tab digit-masked hashes (numbers and dates become `#`) of the M810 build for nine tabs in five modes, plus the Conclusions tab as a masked character multiset minus the link labels; wording changes break it deliberately, ingestions that only change numbers do not. One-off check (done before the test was written): new minus M810 Conclusions text equals exactly the link labels, nothing removed, in all five modes.
R8. The new test also asserts unique `reg-item-*` ids distinct from group ids, every link target exists, hash resolution of all ten tabs. Badge differences between a statement and its register item (for example restart: derived against measured) are not changed here; they are filed as a wording-pass item with the statement wording follow-ups ("engine runtime association", "net discharge").
Item 3 of section 1 (render-time resolver) is dropped: the test fails on a stale title instead. Screenshots (Q4): ten tabs at 1920x1080 and 1440x900, the register opened, and the landing view after one statement link at 1920.
