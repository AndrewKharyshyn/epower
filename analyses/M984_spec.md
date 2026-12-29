# M984: M119-v2 refit and pack-temperature ladder re-derivation after the M983 ingestion

Pre-registered 2026-12-28, before any refit on the M983 corpus was run. Owner instruction (Andrii, chat 2026-12-28): "M119 and M119-v2 to be updated within this ingestion." This is the separate owner decision that `socHysteresisV2.prospectiveProtocol` and `tempLadderMonitor.policy` require for a refit.

## Scope
- M119 (`socHysteresis`, including `startRatioClustered`) is recomputed by the ingestion arrays build itself (M983). No action here.
- M119-v2 (`socHysteresisV2`): refit on the full M983 master with `m119v2_model.build_m119v2`. Predictors, detector, link, knots rule, folds, seeds and eligibility are unchanged.
- Rolling-origin sensitivity (`sensitivity.rollingOrigin`, M222.1): recomputed on the same corpus.
- Ladder: `tools/m318_run.py tables`, `tools/m320_ladder.py run` (4000 draws, seed 42) and `apply`, then `tools/m321_ladder_monitor.py rebase` and `update`.
- Carried unchanged, with their own basis: `outOfTimeEvaluation` (M428), `rollingOriginEvaluation` and `prospectiveProtocol` (M495), `bootstrap`, `deferredBacklog`. `analyses/M495_frozen_fit.json` is not edited.

## Controls
- C1 (code and environment): refit on the first 606 master rows against the published carried 606-drive block.
- C2 (new data): refit on the first 878 master rows (the pre-ingestion corpus). C2 against C1 is the effect of drives 607-878; the M983 refit against C2 is the effect of the new drives.

## Gates (a failure stops the splice and goes to the Director)
- G1: C1 reproduces the published at-risk seconds and event counts for both sides exactly. Any difference in fitted values is reported with its size.
- G2: every adopted fit converges.
- G3: the M320 support gates are applied unchanged to the ladder.
- G4: leaf guard reports no unexpected loss; new rules are bound to the exact 606 to 948 transition.
- G5: blind audit reproduces drive, day, at-risk and event counts and the pooled P50 pack temperature per side.
- G6: the sha256 of `analyses/M495_frozen_fit.json` equals `prospectiveProtocol.frozenFitSha256` before and after.

## Reading rules
- Every level is model-derived and associational, confounded with season, date and pack age.
- A level that moves between C1, C2 and the M983 refit is reported with all three values.
- Forbidden: "validated", "corrected", "confirmed", "no temperature effect".
- The M495 prospective evaluation of the frozen 606-drive fit is not run here. It stays possible, because the frozen artifact and the held-out rule do not change.
- No figure from this milestone enters the article without the Opus audit and Andrii's sign-off.

## Addendum, 2026-12-29 (before any refit on the M983 corpus; Director condition)

Trigger: the M321 ladder monitor on the M983 corpus returned `warn-newspec`, warningSetHash `0872c5208eb05033dfbeee01d0e126e50c82315bd3c5872634d3b938bdd48903`, codes W1:start:P5, W1:start:P50, W1:stop:P5, W2:start:5, W2:stop:10, W3:start, W3:stop (information: W3i:start, W3i:stop). Cold candidates pass the level gate at 5 C on the start side and 10 C on the stop side. The carried 606-drive ladder is not evaluated below 9 C. Under the M608/M616 stop rule this spec is the required new spec; the Director reviewed the trigger (`analyses/M983_director_ruling.json`).

Owner wording (verbatim, chat 2026-12-28): "M119 and M119-v2 to be updated within this ingestion." The sequencing (M983 ingestion with the carried block, then M984 refit on the same branch and pull request) is the main session's choice, not the owner's.
