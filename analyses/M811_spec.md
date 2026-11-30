# M811 spec: Wave D closeout: per-statement evidence links on the Conclusions tab, final navigation and text guard, screenshots

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Structure only: no payload value, estimator or statement text changes; no guide, intro box or jump list (owner 2026-11-29). Director review required.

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
