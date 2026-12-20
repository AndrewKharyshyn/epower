# M921 wave B spec Rev 1: population and baseline wording (rendering and config text only)

Parent: `analyses/M921_spec.md` (wave A merged as PR 592, tag M921). Source: audit items C, "Missing distance", "Generator accounting" (population names), "Health" (denominators), roadmap `docs/roadmap_m916_audit.md` M921. Rendering and `summary_config.json` text only: no payload key added or renamed, no payload generator touched, `drive_master.csv` untouched, no new figure.

## 1. Scoping result (read-only scan, 2026-12-20, current tree and `tabtext/`)
Wave A's "wave B additions" list (spec M921 section 6) was checked item by item against the tree:

| Item | Finding | Disposition |
|---|---|---|
| "13,741 samples gave the same 27 mV p95" | Rendered next to the current p95 = 28 mV (n = 95,700 paired samples, 865 drives): "same" is false, and 13,741 / 27 mV are typed literals in `xtrail_summary.jsx` L15878 | IN (B1) |
| "{analysisRows} clean drives after {canonicalExclusions} canonical exclusions" (Overview L14170, Conclusions L15385) | 876 = 878 - 2; the same word "clean" names 862 (canonical-clean with an Ah value), 864, 648 elsewhere | IN (B2) |
| Pack-energy sentence "over n={S.energyPath.n} clean drives" (L14279) | n = 862 in the dump; the word "clean" alone does not say which filter | IN (B3) |
| Config "#1 named risk ... does not yet reflect winter cold-start driving" (`summary_config.json`, health note) | Stale against 99 recorded sub-zero starts on 19 days (wave A already rewrote the winter sentences in jsx) | IN (B4) |
| 865 / 827 pair-pool denominator | No "827" pair-pool string exists in the rendered text or jsx (the only 827 in the dump is a kWh value); the 865 is bound to `S.eolBaselines.nSpreadFiles` | NO-OP, recorded |
| `tools/parked_time_budget.py` "May-November" | Already reads "one May-to-November window ... not lifetime exposure, not annualised" (a window label, not an implication that sub-zero starts are unlogged) | NO-OP, closed by wave A |
| Records July 14 caption | The SUPPORT note in `records_disclosure.py` already states that capped timeline steps are summed across log gaps and can overstate a run; the strict value is M925 | NO-OP here; strict value stays M925 |
| Config title "Loaded-minus-resting spread gap" | Label is already bound (loaded p95 minus low-current p95 = `S.eolBaselines.gapP95Mv`, rebaselined) | NO-OP |
| Energy-label fields in downloads; population row counts 876 / 862 / 864 and 650 / 648 / 646 as a table | Each rendered occurrence already states its own n in the same sentence; a unified table needs a payload key | DEFERRED (needs a key, own spec) |

## 2. Edits
- B1: remove the clause "The earlier archived baseline of 13,741 samples gave the same 27 mV p95". Replace it by "(an earlier archived baseline on a narrower early window is not comparable sample for sample)". No typed number. Old wording -> rule `M921b-archived-baseline-same`.
- B2: both sites read "{analysisRows} analysis rows ({totalRows} logged drives minus {canonicalExclusions} canonical exclusions); each figure below names its own denominator." Bound to `S.eligibility.analysisRows`, `.totalRows`, `.canonicalExclusions` (all present). Old wording "clean drives after ... canonical exclusions" -> rule `M921b-clean-drives-after-exclusions`.
- B3: "over n={S.energyPath.n} clean drives" -> "over n={S.energyPath.n} canonical-clean drives with an energy integral". Old wording -> rule `M921b-energy-n-clean`.
- B4: the config sentence is rewritten to: "it does not yet characterise the cold-start response: sub-zero starts are recorded (counts on the Charts tab) but the response curve is not established." Old wording ("does not yet reflect winter cold-start driving", "the dataset's #1 named risk") -> rule `M921b-config-cold-start-note`, scope config.
- Rules: exact-phrase, scope dom + jsx (B1, B2, B3) and config (B4), each adds its old wording per CLAUDE.md. Payload keys unchanged.

## 3. Gates
Exact-diff review (jsx diff, `language_gate.py` diff, config diff, HEAD-vs-branch tab-text diff in all modes), `semantic_gate.py` A2 (0 failed), text pins re-pinned only after the diff shows only the listed sentences (m809 / m810 / m811 as the diff dictates), new JS view test `tests/synthetic/test_m921b_wording_view.js`, `release_check.py`, `ci_local.py` or CI. Dashboard rebuilt: shown with SendUserFile and the S.* keys named; committed with its sources in one commit. No navigation aid, no intro box (owner 2026-11-29, 2026-12-17).

## 4. Falsifiers
- A rendered sentence still contains "same 27 mV", or "clean drives after" in dom text.
- Any number in the new sentences is typed (not bound to an `S.*` key).
- Any payload key changed, or `summary_arrays.json` differs from HEAD other than stamps (it must not change at all: this wave runs no pipeline).
- A text-pin diff outside the listed sentences.

## 5. Open for the Director
(1) Is "analysis rows" the right neutral name for 876, or should it stay "drives"? (2) Is B4's config rewrite acceptable without payload regeneration (config is read at build)? (3) Confirm the NO-OP and DEFERRED dispositions.

## 6. Rev 2 (Director review of 2026-12-20: go-with-changes; all applied)
- B2: "drives in the analysis basis" (not "analysis rows"; matches the MethodCard wording "analysis basis X of Y drives"). Overview: "N drives in the analysis basis (M logged drives minus K canonical exclusions)". Conclusions keeps the short form "N drives in the analysis basis after K canonical exclusions" because the same sentence already prints the logged total from S.totalDrives. The blanket "each figure below names its own denominator" is dropped (unverified).
- B3: "canonical-clean drives with complete pack-energy integrals" (the energy path filters complete gross/charge-source columns, then the canonical exclusion; the spec table's "with an Ah value" was wrong).
- B1: "(an earlier hand-typed baseline from a smaller early pool, superseded in M43, is not comparable sample for sample)"; no number. The 27 mV / 13,741 values came from a hand-typed early pool in compute_summary_arrays.py (generator comments), not from a pipeline key.
- B4: "it does not include a cold-start stress term (sub-zero starts are recorded, counts on the Charts tab, but their effect on cell ageing is not characterised by this corpus and a cold-tail response curve is not established)". The Charts tab renders the recorded sub-zero start count (checked in the dump). The first draft with "no cold-tail ..." tripped rule W2-nocold and was reworded.
- Rulings: Q1 not "analysis rows"; Q2 accepted (config text read at build, payload unchanged); Q3 NO-OP and DEFERRED dispositions confirmed.
- Result: HEAD-vs-branch tab-text diff shows exactly the five listed sentences (Overview, Conclusions x2, Charts, Health); semantic gate A2 2203 passed, 0 failed; m809 (Health), m810, m811 text pins re-pinned only after that diff. New test `test_m921b_wording_view.js` (CI list).
