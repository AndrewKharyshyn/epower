# M814 spec: worked buffering example on the Summary lead (roadmap F3; audit "one example of battery buffering")

Rev 1. Committed BEFORE the page is changed. Author: main session (Sonnet). Display only: no new analysis, no new selection, no payload or pipeline change. Director wording and structure review required.

## 0. Verified state (read from `xtrail_summary.jsx` and `summary_arrays.json`)
- The Summary lead ("What this study found", the end of the Overview tab) has findings F1 buffer, fuel (M812), cloud coverage and spread; it states the buffer finding in words and a gross-throughput ratio but shows no single drive. M801 deferred "one example of battery buffering" to a later Wave D item.
- `S.exampleTraces` (M795 Rev 2, selection frozen at the recorded master) holds three single-drive windows. T7 is a 300 s window of one fast-polled clean drive (August 2026), chosen by a fixed rule: the window starts 30 s before the first engine rotation above the 400 rpm cutoff; eligible when, while rpm > 400, the logged pack power is above +1 kW for at least 20 s and below -1 kW with target torque at or above zero for at least 20 s; the eligible window whose engine-rotation seconds are closest to the median is shown (`selection.T7`: 178 candidates, 107 eligible, median and chosen engine-rotation seconds 178). The payload carries rpm, pack power, coolant, torque and speed per second, `dischargeSeconds` 36, `chargeSeconds` 95, `engineRotationSeconds` 178, `month`, and `limits`.
- T7 is drawn today by `ExampleTrace which="T7"` inside "Engine Rotation, Pack Flow, Coolant and Combustion Proxy as Separate Fields" (now on the Methods tab), titled "Three different signals in one drive: engine rotation, pack power and coolant", with three panels (rpm, pack power, coolant). Its purpose there is to show that rotation, pack power and coolant can differ.
- The rule selects windows where the pack both discharges and charges while the engine rotates: that is by design the buffering pattern, so the window is illustrative, not a random or representative draw.

## 1. What changes (display only)
1. A second drawing of the SAME T7 data, `ExampleTrace which="T7" variant="buffer"`, with two panels (engine rpm with the 400 rpm cutoff line, logged pack power with the zero line; the coolant panel is omitted) and its own title and caption. The Methods-tab T7 drawing is unchanged.
2. Placement: inside the Summary lead, directly below the findings grid, one block with a plain heading and the chart; no new section, no guide, no jump list (owner 2026-11-29).
3. Heading and caption (proposed; the Director gives the final wording; every number bound to `S.exampleTraces.traces.T7` and `selection.T7`): heading "One drive: the pack charges and discharges while the engine runs"; caption "One drive from {month}, chosen by a fixed rule to show the pattern; not an average or representative drive and not evidence about how often it occurs. In this 300 s window the logged pack power was positive (discharge) for {dischargeSeconds} s and negative (charging) for {chargeSeconds} s while the engine rotated above the 400 rpm cutoff for {engineRotationSeconds} s. Engine rotation above the cutoff is not combustion and not electricity generation; pack power is the logged current times the logged voltage."
4. The existing T7 limits stay with the drawing (frozen selection, 1 s alignment of nearest samples within 3 s with gaps drawn as breaks, relative seconds and the month only per the owner decision of 2026-11-28).
5. If `S.exampleTraces.traces.T7` is absent the block is not drawn (no placeholder).

## 2. Rules (frozen before the page is changed)
- No payload value, selection rule or estimator changes; the T7 selection stays frozen (it is not re-run at ingestion; `--check` reports a stale selection).
- Wording ladder: no "typical", no "representative", no "measured" for logged or model-derived quantities, no "demonstrates", "proves" or "confirms" in the caption; the example "does not test how often" the pattern occurs.
- Tests: a view test (block drawn under the lead with two panels, the 400 rpm and zero reference lines, no coolant panel, caption bound to the payload, absent when T7 is absent), `test_summary_lead_view.js` updated, the M810 and M811 pins re-pinned deliberately (Overview text changes), a `semantic_gate.py` REQUIRED check for the caption, a language-gate check on the new text. Browser check at FullHD and a laptop width before the PR.
- Dashboard change rule applies (rendered file sent, committed with sources). `drive_master.csv` MD5 checked before and after.

## 3. Out of scope
A new selection rule, a second example drive, an overlay of several drives, any statistic about how often the pattern occurs (a new analysis), moving the Methods-tab T7, the Ukrainian companion.

## 4. Questions for the Director
1. Is T7, a window selected by a rule that requires both discharge and charge while the engine rotates, an acceptable "worked example of buffering" if it is labelled as chosen to show the pattern (not typical), or must the example be selected by a rule independent of the pattern?
2. Is the two-panel variant (rpm, pack power) correct, or should speed or torque also be shown?
3. Heading and caption wording (item 1.3), and whether the chart belongs under the findings grid or beside the buffer finding.
4. Is a duplicate drawing of T7 (Methods tab and Summary) acceptable, or should the Methods-tab drawing link to the Summary one?
