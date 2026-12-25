# M957 spec (Rev 1, after Director review "revise"; wording review follows, no second spec pass): one value for one thing (display consistency)

Source: audit/self_audit_2026-12-22 (dashboard Medium 4, 13, 15, 16; spread-fit; generator check; Medium 1 naming). No new estimate; drive_master.csv unchanged; displayed figures bind to existing S.* keys.

## Changes
1. Names (Medium 1, naming part only): "gross capacity turnover (GTC)" and "full-cycle equivalent (FCE)" everywhere; standard and rainflow EFC keep their own names.
2. Regeneration (Medium 4): the two Conclusions metric lines that quote legacy `regenCaptureMeta` (50-110 km/h 60-67 %, "0-30 km/h" 10 %, which is the 0-10 bin) are bound to `regenDisplayV2.cohorts.all.strata[fast|slow]` speed rows: supported cells only, each polling group named, no pooled value, no contrast, wording "cadence-stratified native apparent KE recovery (assumed mass)", B6 FAILED note kept. The payload-only 0-10 bin is not quoted. The legacy record stays in the Regeneration tab's sensitivity view.
3. Fuel (Medium 13): one reconciliation table in the Fuel tab listing each displayed L/100 km figure with its population, n drives / days, distance and method, all bound to the existing keys; no figure changes; no ranking and no "correct" one.
4. Engine starts (Medium 15): Conclusions quotes the medians (labelled median) in place of the means.
5. EFC factors (Medium 16): each shown factor states its unit (Ah or kWh ratio); the two stale typed literals in summary_config.json are removed or bound.
6. Spread-fit record (not displayed): the interval key in `spreadFitProvenance` is renamed to say which fit it belongs to, and the M955 consistency-check exception is removed; no new interval.
7. Generator cross-check: lead with the level ratio (median 1.177, IQR, n = 82, pre-M366 basis); drop r from display, keep it in the payload.

## Left out (recorded in docs/open_items.md)
- Rebasing or removing the legacy 2.1 kWh turnover figures: owner decision (M413/M415 kept the 20,000-GTC threshold blocks legacy on purpose; M951 stage 2 will move throughput).
- Evidence-ledger energy median (evidence ledger): needs a raw re-run; own milestone (M971).

## Checks
Semantic gate and tab tests; language-gate rules for each retired wording; text pins re-pinned; deep-diff of summary_arrays.json (spread-fit key only). Director wording review. Blind check that each newly bound Conclusions value equals the value on Charts (no new estimate).

## Rev 1 changes (Director; they override the text above where they differ)
- Item 2: delete "low at crawl speeds" and "higher at higher speeds" from titles, texts, items and evidence strings. Cells fixed in advance: 10-20 km/h and the five 10 km/h cells 50-100; an unsupported cell prints "not shown", never a narrower range; one shared helper for both lines. Title: "Apparent kinetic-energy recovery is lower at 10-20 km/h than at 50-100 km/h within each polling group". Each group: drives, days, 10-20 value with 95 % day-clustered CI, min-max of the five cells and the envelope of their CIs; "groups not compared"; B6 cadence-invariance check FAILED with its failing/supported cell counts. Text ends "The ratio does not say why." Known answers: slow 52.13 [50.25, 53.94], 69.32-75.64; fast 51.94 [50.46, 53.33], 63.25-69.89.
- Item 1: legacy 2.1 kWh figures that stay name their basis; the pace tile's mix is bound, not called "pure city-heavy"; historical session notes unchanged.
- Item 3: each row gives CI or "no interval stored", the numerator (rate integral or counter), and marks 5.969 as a scenario.
- Item 4: "median per-drive" with n; the label "matched routes" becomes drive-class medians.
- Item 5: remove the literals and "by construction"; do not rebind.
- Item 6: the key becomes ci95OlsFirstStage, with a statement that slopeI has no matching interval; test_m955 updated.
- Item 7: IQR is a spread, not a CI; only the cross-validation r is dropped.
- Checks: config-hash stamp leaves may move with the config edit; listed. Blind binding check of the regeneration and engine-start values (payload against rendered text).
