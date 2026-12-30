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

## Addendum 2, 2026-12-30 (written AFTER the results; documentation of the existing model, no rule changed)
Blind reproduction showed that the written specs did not define these, so they are stated here.
- Grid features (1 Hz, bin mean then forward fill): SoC 5 s, speed 2 s (VCM speed if it has at least 20 samples in the drive, else OBD), each pack sensor 15 s (mean of at least 3 of 4), current and voltage 5 s, target torque 3 s, rpm 3 s; out-of-range samples set missing before binning.
- Demand: START median of discharge kW max(0, -I*V/1000) over [t-8, t-2] (min 4); STOP median of max(torque, 0) x speed over [t-5, t-1] (min 3). Duration: seconds in the current engine state.
- Model: complete cases; z-scored predictors (logdur = log(1 + duration)); restricted cubic splines with knots at equally spaced quantiles 0.05 to 0.95 (5 soc, 5 speed, 4 temperature, 4 demand, 4 logdur); interactions soc x demand, temperature x demand, soc x logdur as products of the linear columns; unpenalised binomial complementary log-log.
- Contrast D: SoC centres 40 to 85 by 5 x speed centres 0 to 130 by 10, demand at its median (2 decimals), duration 15 s, level bands +/-2.5 C, cells with at least 20 s at both levels, RMS weighted by pooled band seconds.
- D is conditional on this specification.
