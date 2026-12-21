# M938 spec Rev 1: the July ledger note, "T-controlled trend remains null" (wording only; pre-registered)

Origin: recorded follow-up of `analyses/M937_spec.md` section 5. Type: wording only (no estimator, no number change, no payload key renamed or added); needs this spec and a Director wording review; no blind audit.

## 1. Finding

Probe (script over `summary_config.json`): one occurrence, line 1291 (July day, D1 note): "vreg_R_pack 132.4mΩ vs ens-clean median 124.5mΩ (M25 proxy; T-controlled trend remains null, CI [−7.24, +5.52] mΩ/month)." "Remains null" can be read as "there is no trend". The interval is wide (about ±6 mΩ/month around zero), so the data do not separate a null trend from a modest one; this is the TOST "not established" is not "no degradation" rule of CLAUDE.md (language discipline).

## 2. Change

Replace "T-controlled trend remains null, CI [−7.24, +5.52] mΩ/month" with: "the T-controlled monthly trend is not distinguishable from zero, CI [−7.24, +5.52] mΩ/month, which does not establish that there is no trend". Both CI bounds, the unit and every other sentence stay. Digits are compared before and after (the new sentence adds no digit).

## 3. Gate and tests

Old wording as rule `M938-ledger-trend-null` (phrase "T-controlled trend remains null"; scope config and dom), with a case in `tests/synthetic/test_language_gate.py`. The Methods tab text diff (HEAD vs new) must show exactly this one sentence; Methods digit-masked pins re-pinned. Payload byte-identical to HEAD. `sessionLedgerAudit` green, semantic gate, `release_check`, CHANGELOG.

## 4. Falsifiers

Any other changed sentence in the tab-text diff, any payload leaf difference, any digit difference in the note, the new text tripping an existing rule (reworded, never the rule), or the new gate case passing on HEAD: rolled back.

## 5. Rev 2 (Director wording review 2026-12-21: go-with-changes; applied)

1. Replacement text (deviation from section 2, which followed the 'indistinguishable' framing that M408 retired): "the T-controlled monthly trend of this estimated proxy is not resolved in this window, CI [−7.24, +5.52] mΩ/month; this does not establish that there is no trend". The minus sign (U+2212) and the unit glyph stay byte-identical; no digit is added. Never 'null', 'no trend', 'stable', 'indistinguishable' or 'measured' for this slope.
2. The slope interval is not a TOST: no 'equivalence' wording.
3. Gate cases: the new sentence passes every RULE (M408, M547 included) and the M938 rule fails on HEAD.
