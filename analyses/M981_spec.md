# M981 spec (Rev 1): text and display

Rev 1 applies the Director ruling below to Rev 0. The tables show the ruled text.

Source: `docs/next_steps_plan.md` (M981), `docs/open_items.md` (lines from M977, M961, M956, M876), `audit/self_audit_2026-12-22/` (hand-off sections 3 and 9; plan items M956 and M965).
Owner 2026-12-26: "I would suggest wording simplification instead for easier understanding."
Basis: 878 drives, `drive_master.csv` MD5 `9a77e3e105f98f5d389be104f2c580a1`, tree at `e6a5f3a3` (M980 merged). All line numbers refer to that tree; `jsx` = `xtrail_summary.jsx`.

**Stated openly.** The numbers in items 3 and 5 were computed read-only (scratch `audit/tmp/m981/`, local) before the rules below were written.

## Director ruling (GO, no re-review if applied verbatim)

1: accept the 15 statements with: A1 keep 'with no documented basis'; A4 'timing tiers' not 'steps'; A5 'short bursts of battery power added to the generator (power blending)'; A6 'tend to get wider'; A9 'neighbouring discrete load points'; A15 'the estimated start rate (standardised over SoC bins) at high speed...'.
2: accept. readerBasis must not hide a caveat: show 'note X2 from an earlier version of the per-drive table, same drives'. Add a test that only hashes, M-codes and their labels are removed from the live strings; any other lost word fails.
3 load: new key S.highSpeedEngineLoad, definition as specified in the spec; remove all three '38%/43%' literals and the 'indistinguishable ... unused generator headroom' wording; state that differenceOfMeans resamples both arms by the same days; Text 1 accept; Text 2: replace 'Most of these seconds are far below...' with '95% of these discharge seconds are at or below {p95}%; the saturation screen requires more than 85%'; add 'no difference of the means is resolved' (only if the CI of the difference includes 0; otherwise STOP and report). Never 'same', 'identical' or 'headroom'. All numbers bound to the key, none typed. The key is computed by a pipeline script wired into the ingestion stages and published only subject to a blind audit done by someone else after you.
3 SoC: withdraw 'rises monotonically with SoC above ~63%' including 'signature of steering toward the setpoint'; do not print 0.61/0.47/0.36; replace 'designed control strategy, not an architectural shortfall' with 'consistent with a control strategy; generator reserve is not logged'.
4: accept; close the open item; put 'not drawn' on both the below and above counts.
5: accept; add 'The fitted curve below holds the other inputs at their medians and ends at {xEnd}% SoC, so it can differ from these pooled bins.'
Follow-up to check: 'median 9-17 A' on Highway vs city appears to come from the same three M41 drives: verify; label it (or bind it) and report.
Every replaced/withdrawn wording gets a language_gate.py rule with id M981. Do not touch summary_config.json or any freeze/registry-pinned file.

## Summary

| Item | Still present? | Action | Gate |
|---|---|---|---|
| 1 Plainer wording, other tabs | Yes | 15 listed statements | Director wording review |
| 2 Internal codes and hashes | Yes | 43 code edits, 19 hash edits | Director wording review |
| 3 "about 38% engine load" | Yes, in 3 displayed places, and it does not reproduce | New payload key; **the displayed value changes** | Spec review, blind audit, Director |
| 4 Out-of-range counts on cohort charts | Not on the shipped dashboard | One line in the companion page generator | Test only |
| 5 "P(stop) rises with SoC" | Yes, and wrong above 75% SoC | Sentence bound to the existing key | Director wording review |

Items 1, 2, 4 and 5 can ship without item 3 if its audit is late.

## Scope limits

- Only the statements listed here change. No chart, row, section or figure is removed; no intro box or jump list; laptop layout only.
- Numbers, intervals, n, limits and required wording stay. Payload keys are not renamed.
- Not edited: files pinned by a freeze or registry record. `summary_config.json` is listed in `analyses/M832/freeze.json`, so its long Health texts (for example the M56 and M62 passages) are left for after the scoring.
- Not edited: `B6`, "raw/ = sha256-verified originals (M366)" and "not M299-reproducible" (required or owner-decided labels), the Methods tab except C4, and the provenance section of Conclusions (`jsx:16474`, `16506`, `16507`), where the fingerprints are the subject.
- Left for a later part: milestone codes inside payload-generated text (Records notes, Fuel refresh notes, `heatSoakGapSensitivity.basis`, `cloudCrossChecks`), and codes on tabs not listed below.

## Item 1. Plainer sentences

`{...}` expressions are bindings and stay as they are. A and B edits on the same line are applied together.

| Id | Tab | Line | Old | New | Gate phrase |
|---|---|---|---|---|---|
| A1 | Charts | 1639 | `` view was previously a hand-maintained block in summary_config.json with no documented basis, authored on an early corpus and never regenerated — it was wrong by −16% to +94% against the {_cbsm?.nDrives ?? "—"}-drive recompute. It is now pipeline-computed on the same gross-throughput basis as the drive-type view: `` | `` view used to be typed by hand from early drives, with no documented basis, and was never updated. Its values were wrong by −16% to +94% against the {_cbsm?.nDrives ?? "—"}-drive recompute. It is now calculated from the logs on the same gross-throughput basis as the drive-type view: `` | view was previously a hand-maintained block in summary_config.json with no documented basis, authored on an early corpus and never regenerated — it was wrong by −16% to +94% against the |
| A2 | Charts | 1888 | `` this view was a hand-maintained config block bucketed by trip <em>distance</em> — a basis M21 retired everywhere else — and its figures had the urban/highway relationship inverted. It is now pipeline-computed on drive_type, consistent with every other conditioned view in this dashboard. `` | `` this view used to be typed by hand and grouped by trip <em>distance</em>, which the views split by drive type no longer use. Its figures had urban and highway the wrong way round. It is now calculated from the logs by drive type, like the other views split by drive type. `` | — a basis M21 retired everywhere else — and its figures had the urban/highway relationship inverted. It is now pipeline-computed on drive_type, consistent with every other conditioned view in this dashboard. |
| A3 | Charts | 4739 | `` the three reference lines were hand-typed, and one — a &ldquo;30.5C engine-only ceiling&rdquo; — had gone stale: engine-only and dual-channel peaks are now the <em>same</em> event ({S.cRateRefLines?.enginePeakDrive ?? "—"}), so the map was drawing two separately-labelled ceilings for one number. Lines and axis bounds are now derived from the master with headroom. `` | `` the three reference lines used to be typed by hand, and one of them (a &ldquo;30.5C engine-only ceiling&rdquo;) was out of date. The engine-only and dual-channel peaks are now the <em>same</em> event ({S.cRateRefLines?.enginePeakDrive ?? "—"}), so the map showed two labelled ceilings for one number. The lines and axis limits are now calculated from the per-drive table, with some space above the highest value. `` | ), so the map was drawing two separately-labelled ceilings for one number. Lines and axis bounds are now derived from the master with headroom. |
| A4 | Charts | 4740 | `` the x-position first used the drive's hottest T1 reading anywhere in the drive (M239 replaced it by the T1 at the current-peak sample, and kept the drive maximum for drives without a T1 sample within 3 s). Since M567 the A and C views use the same timing tiers as the kW view (T1 at the sample nearest the current-peak sample: `` | `` the x-position first used the hottest T1 reading anywhere in the drive. It was then changed to the T1 at the current peak, and the drive maximum was kept only for drives without a T1 sample within 3 s. Now the A and C views use the same timing tiers as the kW view (T1 at the sample nearest the current-peak sample: `` | the x-position first used the drive's hottest T1 reading anywhere in the drive (M239 replaced it by the T1 at the current-peak sample, and kept the drive maximum for drives without a T1 sample within 3 s). Since M567 the A and C views use the same timing tiers as the kW view (T1 at the sample nearest the current-peak sample: |
| A5 | Charts | 5178 | `` drops to {highLabel} at 90+ km/h as transient power-blending draws the pack down, and the SoC band is lower at these speeds (M41). The window also `` | `` drops to {highLabel} at 90+ km/h, where short bursts of battery power added to the generator (power blending) draw the pack down and the SoC band is lower. The window also `` | at 90+ km/h as transient power-blending draws the pack down, and the SoC band is lower at these speeds (M41). The window also |
| A6 | Charts | 5178 | `` once motor demand approaches generator output the BMS holds the pack in a narrow window and lets it settle <em>lower</em>, not higher. Boxes are the IQR with the median; whiskers are min/max (p0/p100) of the pooled per-sample SoC, not Tukey fences, so they widen with bin sample count. `` | `` once motor demand comes close to generator output, the BMS holds the pack in a narrow window and lets it settle <em>lower</em>, not higher. Boxes show the IQR with the median. Whiskers show the lowest and highest SoC of all samples in the bin (p0/p100, not Tukey fences), so they tend to get wider when a bin has more samples. `` | , not higher. Boxes are the IQR with the median; whiskers are min/max (p0/p100) of the pooled per-sample SoC, not Tukey fences, so they widen with bin sample count. |
| A7 | Distribution | 8111 | `` <strong style={{color:"#0f172a"}}>M86:</strong> Total row sums this table's four classes ({totalDrives} of {S.totalDrives} logged drives) rather than the full corpus. `` | `` The Total row adds up the four classes of this table ({totalDrives} of {S.totalDrives} logged drives), not all logged drives. `` | logged drives) rather than the full corpus. |
| A8 | Distribution | 8379 | `` is itself <strong style={{color:"#0f172a"}}>two</strong> distinct governed setpoints separated by a genuine valley, not one smeared low-load band: M218 split it the same way M205 tightened the 2000rpm bin below (&plusmn;25 `` | `` is in fact <strong style={{color:"#0f172a"}}>two</strong> separate governed setpoints with a real valley between them, not one wide low-load band. It was split in the same way as the 2000 rpm bin below (&plusmn;25 `` | distinct governed setpoints separated by a genuine valley, not one smeared low-load band: M218 split it the same way M205 tightened the 2000rpm bin below ( |
| A9 | Distribution | 8379 | `` two adjacent rungs on the generator's discrete load-point ladder (M41/M118) rather than one continuously-smeared band. The dominant peak itself is a true spike, not a shoulder — M205 tightened its bin from the original 1900-2100 split (which put an edge exactly on the mode; obsolete pre-M205 bin definition) to 1975-2025. `` | `` two neighbouring discrete load points of the generator rather than one wide band. The highest peak is a true spike, not a shoulder. Its bin was narrowed to 1975-2025; the original 1900-2100 split put a bin edge exactly on the peak and is no longer used. `` | two adjacent rungs on the generator's discrete load-point ladder (M41/M118) rather than one continuously-smeared band. The dominant peak itself is a true spike, not a shoulder — M205 tightened its bin from the original 1900-2100 split (which put an edge exactly on the mode; obsolete pre-M205 bin definition) to 1975-2025. |
| A10 | Highway vs city | 8716 | `` M116, M118, M147, and M187 all read the <strong> same</strong> {trg.toLocaleString("en-US")} engine-start triggers (RPM sustained-off&rarr;running); the {" "}headline counts differ only because each applies a different downstream gate. `` | `` Four analyses start from the <strong> same</strong> {trg.toLocaleString("en-US")} engine starts (RPM off for a sustained time, then running). {" "}Their headline counts differ only because each one then applies its own further condition. `` | headline counts differ only because each applies a different downstream gate. |
| A11 | Distribution | 9712 | `` gate sat above the engagement point</strong> and so classified most of the phenomenon as absent — it found `` | `` gate was set above the point where the effect begins</strong>, so it missed most cases. It found `` | and so classified most of the phenomenon as absent — it found |
| A12 | Distribution | 9753 | `` motored samples fall inside the highway terrain gate, which is why that chart was blind to it and why M48 added the {S.terrainCoverage?.lowBand} band. `` | `` motored samples fall inside the highway terrain gate. That is why that chart could not show it, and why the {S.terrainCoverage?.lowBand} band was added. `` | motored samples fall inside the highway terrain gate, which is why that chart was blind to it and why M48 added the |
| A13 | Distribution | 12308 | `` Debt and event set are M116's verbatim; recovery is integrated from the cumulative-net-discharge peak `` | `` The debt and the events are exactly those of the buffer-impulse analysis; recovery is added up from the cumulative-net-discharge peak `` | Debt and event set are M116's verbatim; recovery is integrated from the cumulative-net-discharge peak |
| A14 | Distribution | 12767 | `` Target (not the M102-invalid actual) motor torque is the command signal. `` | `` The motor torque used here is the target (command) signal, because the actual-torque channel was found not valid. `` | Target (not the M102-invalid actual) motor torque is the command signal. |
| A15 | Highway vs city | 14801 | `` return <>at the same SoC (standardised over SoC bins), the estimated start rate at high speed `` | `` return <>the estimated start rate (standardised over SoC bins) at high speed `` | at the same SoC (standardised over SoC bins), the estimated start rate |

## Item 2a. Internal codes out of reader text

| Id | Tab | Line | Old | New | Gate phrase |
|---|---|---|---|---|---|
| B1 | Charts | 1638 | `` time-weighted drive_type (M21: % of moving time at highway vs. urban speed), not trip distance.{ `` | `` time-weighted drive type (% of moving time at highway vs. urban speed), not trip distance.{ `` | time-weighted drive_type (M21: % of moving time at highway vs. urban speed), not trip distance.{ |
| B2 | Charts | 1639 | `` M57 (2026-07-27):</strong> the <em>By Speed Zone</em> `` | `` Earlier version of this view (replaced 2026-07-27):</strong> the <em>By Speed Zone</em> `` | M57 (2026-07-27) |
| B3 | Charts | 1888 | `` M57 (2026-07-27):</strong> this view `` | `` Earlier version of this view (replaced 2026-07-27):</strong> this view `` | M57 (2026-07-27) |
| B4 | Charts | 2377 | `` gross from drive_master.csv · rainflow from M17 (v5) `` | `` gross from the per-drive table · rainflow from the cycle-counting step `` | gross from drive_master.csv · rainflow from M17 (v5) |
| B5 | Charts | 3419 | `` observed pace, v5 accounting (${daysIncl} days, highway-heavy — M238: not the Capacity-fade tab's lifetime-avg-mileage figure) `` | `` observed pace (${daysIncl} days, highway-heavy; not the lifetime-average-mileage figure of the Capacity-fade view) `` | days, highway-heavy — M238: not the Capacity-fade tab's lifetime-avg-mileage figure) |
| B6 | Charts | 4732 | `` M358 (F21.r1) — axes: `` | `` Axes: `` | M358 (F21.r1) — axes: |
| B7 | Charts | 4739 | `` M58 (2026-07-27):</strong> the three `` | `` Earlier version of the reference lines (replaced 2026-07-27):</strong> the three `` | M58 (2026-07-27) |
| B8 | Charts | 4740 | `` M239 / M567 (timing of the temperature): `` | `` Timing of the temperature: `` | M239 / M567 (timing of the temperature): |
| B9 | Charts | 4914 | `` (M173, all cold+warm drives, native drive-type class; `` | `` (all cold and warm drives, by drive type; `` | (M173, all cold+warm drives, native drive-type class; |
| B10 | Charts | 5178 | `` SoC-steering setpoint (M41 finding) — both `` | `` SoC-steering setpoint — both `` | SoC-steering setpoint (M41 finding) — both |
| B11 | Charts | 5420 | `` of distance engine-off (M53) `` | `` of distance engine-off `` | of distance engine-off (M53) |
| B12 | Charts | 4149 | `` the legacy extraction (M440), which `` | `` the legacy extraction, which `` | the legacy extraction (M440), which |
| B13 | Charts | 3537 | `` to the extraction rule (M440, stage MB): expand `` | `` to the extraction rule: expand `` | to the extraction rule (M440, stage MB): expand |
| B14 | Distribution | 7784 | `` Duration distribution by drive type (M74) `` | `` Duration distribution by drive type `` | Duration distribution by drive type (M74) |
| B15 | Distribution | 8110 | `` ensemble-clean means (M18: IsolationForest + LOF + MAD-z + domain rules; per-drive averages exclude ensemble-flagged outliers). Condition class = time-weighted drive_type (M21: % `` | `` means without flagged outliers (flagged by a set of methods: IsolationForest + LOF + MAD-z + domain rules). Condition class = time-weighted drive type (% `` | ensemble-clean means (M18: IsolationForest + LOF + MAD-z + domain rules; per-drive averages exclude ensemble-flagged outliers). Condition class = time-weighted drive_type (M21: % |
| B16 | Highway vs city | 8720 | `` The full chain (M221) joins all four `` | `` The full chain joins all four `` | The full chain (M221) joins all four |
| B17 | Highway vs city | 8725 | `` Ramp/plateau gate (M118) — `` | `` Ramp/plateau gate — `` | Ramp/plateau gate (M118) — |
| B18 | Highway vs city | 8727 | `` Current gate (M116) — `` | `` Current gate — `` | Current gate (M116) — |
| B19 | Highway vs city | 8740 | `` Handoff gate (M147) — `` | `` Handoff gate — `` | Handoff gate (M147) — |
| B20 | Highway vs city | 8743 | `` Recovery gate (M187) — `` | `` Recovery gate — `` | Recovery gate (M187) — |
| B21 | Highway vs city | 8759 | `` (M116, orange) `` | `` (orange) `` | (M116, orange) |
| B22 | Highway vs city | 8759 | `` (M118, blue) `` | `` (blue) `` | (M118, blue) |
| B23 | Highway vs city | 8860 | `` generator jumps to (M41 quantization) `` | `` generator jumps to `` | generator jumps to (M41 quantization) |
| B24 | Distribution | 9442 | `` engine-off distance share (M432, audit F04). `` | `` engine-off distance share. `` | engine-off distance share (M432, audit F04). |
| B25 | Distribution | 9598 | `` withdrawn</strong> {" "}(M77): this cross-check `` | `` withdrawn</strong>: {" "}this cross-check `` | (M77): this cross-check |
| B26 | Distribution | 9697 | `` k="Knee (M48)" `` | `` k="Knee" `` | k="Knee (M48)" |
| B27 | Distribution | 9698 | `` k="M46 gate (superseded)" `` | `` k="Earlier gate (superseded)" `` | k="M46 gate (superseded)" |
| B28 | Distribution | 9714 | `` where M48 finds `` | `` where the present rule finds `` | where M48 finds |
| B29 | Distribution | 9779 | `` Manufacturer cross-check (M105) — `` | `` Manufacturer cross-check — `` | Manufacturer cross-check (M105) — |
| B30 | Distribution | 11498 | `` trip-end tolerance (M437). `` | `` trip-end tolerance. `` | trip-end tolerance (M437). |
| B31 | Distribution | 11507 | `` Longer fill limits (M648). `` | `` Longer fill limits. `` | Longer fill limits (M648). |
| B32 | Distribution | 11516 | `` start-temperature terciles (M438). `` | `` start-temperature terciles. `` | start-temperature terciles (M438). |
| B33 | Fuel | 11756 | `` split (M226.3)? `` | `` split? `` | split (M226.3)? |
| B34 | Distribution | 11962 | `` classified engine time</strong> (M203) — `` | `` classified engine time</strong> — `` | of all classified engine time (M203) |
| B35 | Distribution | 12263 | `` 120s endpoint (M221): `` | `` 120 s endpoint: `` | 120s endpoint (M221): |
| B36 | Distribution | 12520 | `` (M206-aligned) as `` | `` as `` | (M206-aligned) as |
| B37 | Distribution | 12533 | `` governed setpoint (M205)</div> `` | `` governed setpoint</div> `` | governed setpoint (M205) |
| B38 | Thermal | 12928 | `` meets the M751 support rule `` | `` meets the support rule `` | meets the M751 support rule |
| B39 | Distribution | 14672 | `` Within-day order test (M223.2). `` | `` Within-day order test. `` | Within-day order test (M223.2). |
| B40 | Distribution | 14677 | `` Day-blocked test (M813). `` | `` Day-blocked test. `` | Day-blocked test (M813). |
| B41 | Fuel | 7460 | `` Mix standardisation (M639): `` | `` Mix standardisation: `` | Mix standardisation (M639): |
| B42 | Thermal | 15107 | `` from the raw log (M33). `` | `` from the raw log. `` | from the raw log (M33). |
| B43 | Thermal | 15122 | `` joined in the pipeline (M33). `` | `` joined when the data are processed. `` | joined in the pipeline (M33). |

`semantic_gate.py` anchors to change with B24, B30 and B32: lines 157, 217 and 254. `tests/synthetic/test_language_gate.py:85` quotes the B39 title as an allowed example; it still passes, and the example should follow the new title.

## Item 2b. Hashes out of reader text

The full value moves to a hover `title` on the same words, so provenance is kept on the page and in the payload.

New pure helper in `jsx`, display only:

```js
function readerBasis(s){ return String(s||"")
  .replace(/note X2 from the identical drive set on master [0-9a-f]{8}/g,"note X2 from an earlier version of the per-drive table, same drives")
  .replace(/;? ?M\d+[a-z]? DEM manifest sha256 [0-9a-f]+(?:\.\.\.)?/g,"")
  .replace(/\bmaster (?:MD5 )?[0-9a-f]{8}(?:\.\.\.)?(?:, M\d+[a-z]?(?: stage)?)?/g,"")
  .replace(/ ?\bsha256 [0-9a-f]{8,64}(?:\.\.\.)?/g,"")
  .replace(/\bthe M\d+[a-z]? snapshot\b/g,"the snapshot")
  .replace(/\(\s*[;,]?\s*/g,"(").replace(/ ?\(\)/g,""); }
```

Rev 1: the Rev 0 helper also removed the note X2 caveat and "re-run of the snapshot". Now only hashes, milestone codes and their labels leave, and `test_m981_reader_text.js` fails on any other lost word. "basis: refreshed on 878 drives (master 91c147b1, M930a; note X2 from the identical drive set on master 68d11898)" becomes "basis: refreshed on 878 drives (note X2 from an earlier version of the per-drive table, same drives)".

| Id | Tab | Line | Old | New | Gate phrase |
|---|---|---|---|---|---|
| C1 | Charts | 3550 | `` This block is computed on demand ({String(R.masterMd5).slice(0,8)}, {R.cohorts.all.nDrives} drives with qualifying steps) `` | `` <span title={`data version ${R.masterMd5}`}>This block is computed on demand</span> ({R.cohorts.all.nDrives} drives with qualifying steps) `` | rule M981-hash |
| C2 | Charts | 3743 | `` This section is {String(D.masterMd5).slice(0,8)}, {D.cohorts `` | `` <span title={`data version ${D.masterMd5}`}>This section covers</span> {D.cohorts `` | rule M981-hash |
| C3 | Thermal | 4414 | `` MyNISSAN export store {String(P.storeDigest).slice(0,12)}, role `` | `` <span title={`store digest ${P.storeDigest}`}>MyNISSAN export store</span>, role `` | rule M981-hash |
| C4 | Methods | 6095 | `` hand-curated declarations (graph {String(B.inputs.graphSha256).slice(0,8)}, claims {String(B.inputs.claimsSha256).slice(0,8)}); `` | `` <span title={`dependency graph ${B.inputs.graphSha256}; claims ${B.inputs.claimsSha256}`}>declarations written by hand</span>; `` | rule M981-hash |
| C5 | Thermal | 6506 | `` , method {B.methodVersion}, master {String(B.provenance&&B.provenance.masterMd5).slice(0,8)}.</p> `` | `` , <span title={`data version ${B.provenance&&B.provenance.masterMd5}`}>method {B.methodVersion}</span>.</p> `` | rule M981-hash |
| C6 | Overview | 6572 | `` {B.status}. Spec {B.spec}, sha256 {String(B.specSha256).slice(0,12)}.</p> `` | `` <span title={B.status}>{readerBasis(B.status)}</span>. <span title={`sha256 ${B.specSha256}`}>Spec {B.spec}</span>.</p> `` | rule M981-hash |
| C7 | Highway vs city | 7196 | `` spline knots and baselines (SHA-256 {String(PP.frozenFitSha256).slice(0,12)}); it is `` | `` spline knots and baselines <span title={`SHA-256 ${PP.frozenFitSha256}`}>(fingerprint recorded)</span>; it is `` | rule M981-hash |
| C8 | Thermal | 15335 | `` Basis: {G.registeredMasterMd5.slice(0,8)}… ({G.staleness.corpusDrives} drives; carried: `` | `` <span title={`data version ${G.registeredMasterMd5}`}>Basis</span>: {G.staleness.corpusDrives} drives (carried: `` | rule M981-hash |
| C9 | Overview | 4390 | `` <div>{X.basisLabel\|\|C.basis}; {C.status}.</div> `` | `` <div><span title={X.basisLabel\|\|C.basis}>{readerBasis(X.basisLabel\|\|C.basis)}</span>; {C.status}.</div> `` | rule M981-hash |
| C10 | Thermal | 4426 | `` Ambient note {A.basisLabel\|\|C.basis}. Timestamp note {T.basisLabel\|\|C.basis}; {C.status}. `` | `` Ambient note <span title={A.basisLabel\|\|C.basis}>{readerBasis(A.basisLabel\|\|C.basis)}</span>. Timestamp note <span title={T.basisLabel\|\|C.basis}>{readerBasis(T.basisLabel\|\|C.basis)}</span>; {C.status}. `` | rule M981-hash |
| C11 | Thermal | 4414 | `` ({P.notes.X1.basisLabel}) `` | `` ({readerBasis(P.notes.X1.basisLabel)}) `` | rule M981-hash |
| C12 | Thermal | 4414 | `` ({P.notes.X2.basisLabel}) `` | `` ({readerBasis(P.notes.X2.basisLabel)}) `` | rule M981-hash |
| C13 | Thermal | 4414 | `` ({P.notes.X3.basisLabel}) `` | `` ({readerBasis(P.notes.X3.basisLabel)}) `` | rule M981-hash |
| C14 | Thermal | 4414 | `` ({P.notes.X4.basisLabel}) `` | `` ({readerBasis(P.notes.X4.basisLabel)}) `` | rule M981-hash |
| C15 | Overview | 4370 | `` {X.note}. {X.basisLabel\|\|C.basis}; {C.status}. `` | `` {X.note}. <span title={X.basisLabel\|\|C.basis}>{readerBasis(X.basisLabel\|\|C.basis)}</span>; {C.status}. `` | rule M981-hash |
| C16 | Fuel | 7461 | `` {Z._staleness}.</div> `` | `` <span title={Z._staleness}>{readerBasis(Z._staleness)}</span>.</div> `` | rule M981-hash |
| C17 | Distribution | 1956 | `` {B.basis}; {B.status}.</div> `` | `` <span title={B.basis}>{readerBasis(B.basis)}</span>; {B.status}.</div> `` | rule M981-hash |
| C18 | Thermal | 15319 | `` Basis: {G.basis}. `` | `` Basis: <span title={G.basis}>{readerBasis(G.basis)}</span>. `` | rule M981-hash |
| C19 | Overview | 13054 | `` with its own gaps (${I.cloud.status}). `` | `` with its own gaps (${readerBasis(I.cloud.status)}). `` | rule M981-hash |

- C19 as built: the call to `summaryLeadModel` passes `readerBasis(cm.status)`, because the model is tested on its own; the rendered text is the one in the table.
- C19 has no `title`; the full status stands on the same tab at C6.
- C11 to C14: put the four full labels in the `title` of C3 as well.
- Gate rule `M981-hash` (regex, scope `dom` only, because the payload keeps the hashes): `\bmaster (?:md5 )?(?=[0-9]*[a-f])(?=[a-f]*[0-9])[0-9a-f]{8}\b` (a letter is required, so that a date such as 20260610 in a file name does not match).
- `test_m927_signal_lookup_view.js:24` expects the digest and the full labels in the text. Change it to check the `title` for the full values and the text for `readerBasis(...)`.
- Unit test for `readerBasis`: the seven live strings, plus a string without a hash (unchanged).

## Item 3. Engine load in the 80-120 km/h band

**Where it is displayed.**
1. Conclusions, `jsx:16205`: "at about 38% engine load" (typed).
2. Health, `S.riskDischargeShare.detail`, typed in `compute_summary_arrays.py:18955-18962`: "averages ~38% (p95 ~43%) -- indistinguishable from engine-on CHARGING seconds".
3. Records, note of "Deepest 80-120 km/h engine-on discharge share", typed at `compute_summary_arrays.py:1808-1809`.

`_provenance.current_basis_recompute.dischargeDecomp` (`:19262`) is a dated record of a three-drive check and stays.

**Finding.** The value comes from three drives (M41). On the current corpus, with the definitions of `_m41_decompose` (`compute_drive_summary_v6.py:463`):

| Engine-on seconds, 80-120 km/h, drives with at least 120 s in the band | Mean load % (95% CI) | p95 % |
|---|---|---|
| Pack discharging | 39.54 [39.06, 40.18] | 51.75 |
| Pack charging | 39.47 [39.08, 39.98] | 43.75 |
| Difference of means | 0.07 [-0.20, 0.49] | |

121 drives, 57 days, 21.8 h discharging. All drives with any band time: 39.63 [39.15, 40.26], 186 drives, 88 days.
So "about 38%" is below the interval, and "p95 ~43%" fits the charging seconds, not the discharging ones. No difference of the means is resolved, but the discharging p95 is 8 points higher (point values, no interval), so "indistinguishable" is too strong.

**Second finding, same payload sentence.** It also says that the discharge probability "rises monotonically with SoC above ~63% (0.85-0.90 at SoC 70-80% vs 0.33-0.43 in the 60-65% target band)". A read-only count over the drives with a band share (point values, not audited) does not show this. The claim rests on the same three drives. Ruled: withdrawn, with "the signature of steering toward the setpoint". The Highway tab repeated the claim; see the Director decision below.

**New key** `S.highSpeedEngineLoad`, written by a new `tools/high_speed_engine_load.py`:
- Population: drives with `deficit_80_120_valid` true and a logged calculated load. Seconds: speed 80 to 120 km/h, engine on by the one rule (rpm > 400), pack discharging (`Id > 0`) or charging (`Id < 0`); native current samples, step cap 5 s, 3 s nearest alignment.
- Rev 1: `differenceOfMeans` resamples both arms by the same days (stated in `definition` and in text 2). Self-check: discharge and steady seconds must reproduce `deficit_80_120_s` and `steer_s_80_120` of the master for every drive.
- Rev 1, follow-up: `steadyDischargeCurrent` = `{medianA, medianKw}` with `{est, ci95, iqr}`, `hours`, `nDrives`, `nDays` (steady part of the M41 split).
- Leaves: `discharge` and `charge` = `{meanPct, ci95, p50Pct, p95Pct, hours, nDrives, nDays}`; `differenceOfMeans` = `{est, ci95}`; `loadCoverage`; `definition`; `masterMd5`; `scriptSha256`.
- Mean = time-weighted over pooled seconds. Interval = percentile bootstrap over calendar days, seed 42, 4000 draws. p50 and p95 from 0.5-point bins (centre of the bin), no interval.
- Rebuild takes about 70 s with 6 processes. Splice: additive, leaf level, with a deep diff. Expected changed leaves: the new key, `riskDischargeShare.detail`, the one Records note, and stamps. Anything else stops the splice.
- `compute_summary_arrays.py` reads the numbers from the key when it writes texts 2 and 3; if the key is missing, the load clause is left out, never typed.
- Ingestion: one stage in `tools/ingest_stages.json`, before the stage that writes those two texts; test line in the CI list.

**Text.**
- 1, old: `` transient blending at about 38% engine load. ``
  new: `` transient blending, at a mean calculated engine load of {H.discharge.meanPct.toFixed(1)}% (95% CI {lo} to {hi}, day-clustered; {H.discharge.nDrives} drives, {H.discharge.nDays} days). `` with `H = S.highSpeedEngineLoad`.
- 2, old: `` Calc engine load during these discharge seconds averages ~38% (p95 ~43%) -- indistinguishable from engine-on CHARGING seconds, i.e. unused generator headroom ``
  new: `` During these discharge seconds the calculated engine load averages {mean}% [{lo}, {hi}] (p95 {p95}%). In engine-on charging seconds it averages {meanC}% (p95 {p95C}%); the difference of the means is {est} points [{lo}, {hi}]; no difference of the means is resolved (day-clustered 95% intervals; both arms are resampled by the same days; {nDrives} drives, {nDays} days). 95% of these discharge seconds are at or below {p95}%; the saturation screen requires more than {SATUR_LOAD_PCT}% ``
- 3, old: `` calc engine load during these seconds averages ~38% (p95 ~43%) ``
  new: `` over all qualifying drives, calculated engine load during such seconds averages {mean}% (p95 {p95}%) ``

"Unused generator headroom" is dropped from text 2 because generator reserve is not logged, as Conclusions already says.
Gate: `W6-literal38` (`language_gate.py:144`) covers `jsx` only because the payload still held the literal; extend it to all scopes. Add phrases "at about 38% engine load" and "engine load during these seconds averages 38".
Blind audit: reproduce the four means, both p95 values and the intervals from raw. Known-answer test on a synthetic drive.

## Item 4. Out-of-range counts on cohort charts

`nBelow` / `nAbove` (M961) are in `cohort_arrays.json` only. `xtrail_summary.jsx` and `build_html.js` do not read that file, so **no chart on the shipped dashboard drops these values**. The cohort charts of the dashboard that were checked (speed zones, RPM, SoC by speed, regeneration by temperature, trip distance) have open end bins, and the drive-duration boxes show the full range.
The histograms are drawn only by the companion generator `build_seasonal_dashboard.py` (`distOverlay`, line 233). Its output `seasonal_dashboard.html` is not tracked, and no gate or ingestion stage builds it.

| Metric (all drives) | In the bins | Below | Above |
|---|---|---|---|
| Trip distance, 0-50 km | 825 | 0 | 53 |
| Stationary share, 0-50% | 844 | 0 | 34 |
| Mean moving speed, 0-100 km/h | 873 | 0 | 2 |
| Start pack temperature, SoC span, ambient | all | 0 | 0 |

**Change.** In the `distOverlay` legend:
old: `` ■ ${c} (n=${per[c].hist.n}) ``
new: `` ■ ${c} (n=${per[c].hist.n}${per[c].hist.nBelow?`; ${per[c].hist.nBelow} below the range, not drawn`:""}${per[c].hist.nAbove?`; ${per[c].hist.nAbove} above the range, not drawn`:""}) ``
No payload change. Then close the open item with this finding.

## Item 5. Engine-stop sentence

`jsx:14798`, Highway vs city. Old: `` binned by SoC alone, P(stop) rises with SoC and P(start) is choppier. ``
`S.socHysteresis.stopProbBySoc` (5-point bins, `socBin` = lower edge): 0.00% at 40-45, 0.21, 0.57, 0.84, 1.76, 3.55, then the highest value 4.55% at 70-75, then 2.02% at 75-80 and 1.68% at 80-85. The 85-90 bin has 176 seconds.

New (existing key, no payload change; bins with n >= 200, the chart's own support rule):

```jsx
binned by SoC alone, {(()=>{ const B=(S.socHysteresis.stopProbBySoc||[]).filter(b=>b.n>=200); if(B.length<2) return "too few SoC bins are supported to describe a pattern";
  const p=B.reduce((x,y)=>y.prob>x.prob?y:x), i=B.indexOf(p), z=B[B.length-1], q=b=>`${(100*b.prob).toFixed(2)}% in the ${b.socBin}-${b.socBin+5}% bin`;
  const up=i>0&&B.slice(1,i+1).every((b,k)=>b.prob>=B[k].prob);
  return `the chance of an engine stop in the next second, P(stop), ${up?`rises from ${q(B[0])} to`:"has"} its highest value, ${q(p)}${i<B.length-1?`, and is lower above that (${q(z)})`:""}`; })()}. P(start) goes up and down across the bins, with no single direction. The fitted curve below holds the other inputs at their medians and ends at {xEnd}% SoC, so it can differ from these pooled bins.
```

These are point values; the text after it already says that the Wilson intervals are too narrow. Gate phrase: "P(stop) rises with SoC and P(start) is choppier".
`jsx:9387` ("P(stop) rises from ... by ...") describes the fitted model, is bound to `medianProfileCaptionStats`, and stays.

## Follow-up: "median 9-17 A, about 3-6 kW" (Highway vs city)

Verified read-only from raw (`audit/tmp/m981/amps.py`): it is a typed figure of the three M41 drives and does not reproduce there either. Steady discharge medians: 7.2 A (Jun19 D1) and 5.5 A (Jul16 D4); Jun27 D3 (2.2 km) has no steady seconds in the band. It is bound to `S.highSpeedEngineLoad.steadyDischargeCurrent` (blind audit applies).

## Director decision on the High-Speed Power Blending paragraph (merge GO after these; no re-audit if no new number is displayed)

Found while applying the ruling: the paragraph "three signs argue against saturation" repeated the withdrawn SoC claim, and its acceleration claim does not reproduce from raw. Decision, applied verbatim:
- High-Speed Power Blending: the sentence "This does not look like the generator running out of capacity (generator saturation)." is dropped. The three signs are replaced by: "no event meets the declared saturation screen (below). Mean calculated engine load is {d}% in these discharge seconds and {c}% in engine-on charging seconds; the difference is {est} points (95% CI {lo} to {hi}, day-clustered; {n} drives, {days} days){only if the CI includes 0: ', so no difference of the means is resolved'}. This does not show that the two are equal. Generator output and reserve are not logged, so a generator limit is not excluded." Bound to `S.highSpeedEngineLoad`; without the key the load sentences are left out.
- "Steps in demand, not a steady 80-120 km/h hold, draw on the battery." and ", and the logged calculated load leaves room that the controller does not use in discharge seconds" are deleted. "So the steps..." becomes "On this drive, the steps...".
- "SoC steering" becomes "steady low-current discharge" in the section title (sid kept), the paragraph, Overview, Conclusions, Methods-type text, the risk detail and the Records note (without "toward the ~62% setpoint"). The example-trace caption reads "It shows steady low-current discharge and coarse load steps in one trace." Dated provenance is exempt.
- `generatorTractionRecon.limitations[5]` and its producer `tools/m373_p2_splice.py`: "reports no event on the declared saturation screen; generator reserve is not logged". Recorded Director addition to the allow-list.
- p95 is displayed as "about 52%" and "about 44%"; the payload keeps the values. Medians keep "time-weighted median", the CI, "middle half" and n.
- No acceleration or SoC-slope value or direction is stated.
- Gate: seven more M981 rules. The rule for "SoC steering" covers displayed text only and lets the name "SoC-steering setpoint" pass (SoC-by-speed chart on Charts, not on the Director's list).

## Work order and checks

1. Director review of this spec: the wording tables, and the two rulings of item 3.
2. Apply items 1, 2, 4 and 5. Each replaced sentence gets its rule in `language_gate.py` with an `M981-` id; the phrases in the tables hit the old text and do not hit the edited source or the payload.
3. Item 3: script, test, splice, blind audit, Director.
4. `node build_html.js`, `node dump_tabs.js`, `semantic_gate.py`, the jsdom tests; re-pin the digit-masked tab pins (`test_m810_methods_tab_view.js`, `test_m811_evidence_links_view.js`) after reproducing the HEAD pins.
5. Before/after list in `analyses/M981_changes.md`. `drive_master.csv` MD5 unchanged. Update `docs/open_items.md`, including the part left for later.

**Trial already done (scratch copy, not in the repo).** With all A, B, C and E edits applied, the dashboard builds and renders without console errors. Compared with the current render, the digit runs that disappear are only those of the removed codes, dates and hashes. The new text causes no new `language_gate.py` hit in any tab or mode, and no `master <hash>` remains in the rendered text of the "all" view.

**Stop conditions.** A number, interval or n disappears from the rendered text (compare the digit runs per tab before and after; the listed hashes, dates and codes are the only allowed losses); a payload leaf outside the expected list moves; the blind audit does not reproduce the means within 0.1 points.
