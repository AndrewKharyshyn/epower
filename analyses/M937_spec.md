# M937 spec Rev 1: the two M935 leftovers (wording only; pre-registered)

Origin: `analyses/M935_spec.md` Rev 2 (Director review R1, R2, section 5 and the M935 CHANGELOG "Out of scope" list): (a) the config-ledger claims of an artifact that is "not divergence" (`summary_config.json` lines 1291 and 1305), (b) the tab never states what a "loaded pair" is. Type: wording only (no estimator, no number changes, no payload key renamed or added); needs this spec and a Director wording review; no blind audit.

## 1. (a) The config-ledger notes (Sessions section; hand-curated per-day notes)

Probe (script over `summary_config.json`, `xtrail_summary.jsx` and the payload for "not divergence"): two config occurrences, none in the jsx or the payload.
- Line 1291 (a July day, D1 note): "Loaded cell spread p95 28.6mV raw (rank 6/93) but 22.9mV after M15 T/I adjustment (rank 27/93) -- a load/temperature artifact of the deep SoC swing, not divergence." This is the same kind of claim M935 removed from the Records note: the cause of a high loaded spread is stated as known and as excluding divergence, while no computed quantity in the ledger separates the two. The two values are the facts and stay.
- Line 1305 (D1 note of the next day): "vreg_R_pack 151.2mohm (87th pct, ens-clean median 124.6mohm) -- a cool-start/low-pack-T artifact (M25 R is strongly T-dependent), not divergence." This is a pack-resistance proxy claim, not a cell-spread claim; it rests on the documented temperature dependence of the proxy (M25) but still states "not divergence" as a conclusion about one drive. Director to rule: reword or leave.

Proposed replacement, minimal and keeping the numbers: line 1291: "... after M15 T/I adjustment (rank 27/93); the adjustment is model-based and the cause of the spread is not identified from these two values." Line 1305 (if reworded): "... a cool-start/low-pack-T reading (the M25 proxy is strongly T-dependent); a single drive does not identify the cause." The ledger structure, dates, numbers and every other sentence are untouched (the session-ledger audit `sessionLedgerAudit` compares numbers, not prose); the Sessions tab text differs in exactly these sentences.

## 2. (b) The loaded-pair rule on the page

The support sentence under the Records table (`xtrail_summary.jsx` block `data-cell-spread-support`, M924) uses "loaded pairs" without defining them. Add one sentence, every number read from `S.cellSpreadSupport.rule` (`pairToleranceMs` 300, `currentToleranceMs` 1500, `loadedAboveA` 50): "A loaded pair is a Vmax reading and a Vmin reading taken within {pairToleranceMs} ms of each other, with the nearest current reading (within {currentToleranceMs} ms) above {loadedAboveA} A in magnitude." Placed directly after "Cell spread under load, with support:". No key is added, no number typed. The Records notes added by M935 say "loaded pairs" too; the sentence under the table defines it.

## 3. Language gate and tests

Old wording as rules (language gate, scope config and dom): `M937-ledger-load-artifact` (phrase "a load/temperature artifact of the deep SoC swing, not divergence"), and, if line 1305 is reworded, `M937-ledger-coolstart-artifact` (phrase "a cool-start/low-pack-T artifact (M25 R is strongly T-dependent), not divergence"), with cases in `tests/synthetic/test_language_gate.py`. A js test `test_m937_loaded_pair_sentence.js` (jsdom): the sentence renders on the Records tab with the three values equal to the payload rule, and the old phrases are absent from the built page and the config. The Sessions and Records digit-masked pins are re-pinned after a before/after sentence diff that must show only these sentences (Sessions tab: the one or two ledger sentences; Records: the new definition sentence). Semantic gate, `release_check`, CHANGELOG.

## 4. Falsifiers

- Any other changed sentence in the tab-text diff, or any payload leaf difference: rolled back (the payload must be byte-identical to HEAD).
- The new text trips an existing rule: reworded, never the rule.
- The rendered numbers differ from `S.cellSpreadSupport.rule`: fixed at the source.

## 5. Rev 2 (Director wording review 2026-12-21: go-with-changes; applied)

1. Line 1291: replace everything from "but 22.9mV" to the end of that sentence with: "22.9mV after the model-based M15 T/I adjustment (rank 27/93); these two values do not identify the cause of the raw spread." All four numbers and "M15 T/I adjustment" stay; the live text has an em dash, not the "--" quoted in section 1, and the edit matches the real bytes.
2. Line 1305 is reworded (ruling): "\u2014 consistent with a cool start / low pack temperature (the M25 R proxy is strongly T-dependent); one drive does not separate temperature from other causes." The documented T-dependence supports "consistent with" but not "artifact" or "not divergence" for one drive.
3. The loaded-pair sentence (placed after "Cell spread under load, with support:"): "A loaded pair takes each Vmax reading with the nearest Vmin reading within {pairToleranceMs} ms, and counts as loaded when the nearest current reading within {currentToleranceMs} ms of that Vmax reading is above {loadedAboveA} A in magnitude." (the producer keys the pair on the Vmax sample: `compute_summary_arrays.py` lines 4358-4367). The 900 A current-artifact gate is not in `S.cellSpreadSupport.rule` and is not typed on the page.
4. Both rules stay (scope config and dom); editing the ledger prose is acceptable (`sessionLedgerAudit` checks coverage and numbers; the notes are kept, M933).
5. Falsifiers added: zero digit difference in both ledger notes (digits compared before and after), `sessionLedgerAudit` green, and the new gate tests fail on HEAD.
Recorded follow-up (out of scope): in the line 1291 note "T-controlled trend remains null" can read as "no trend".
