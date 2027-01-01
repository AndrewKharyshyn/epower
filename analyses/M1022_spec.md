# M1022 spec (Rev 1): the one-shot M495 held-out look (M495 Rev 3)

Status: Rev 1, committed before any held-out metric is computed. Director review of Rev 0: accept with changes 1 to 9, no second review if adopted; adopted below. Parent: `analyses/M495_spec.md` Part B with Rev 2 (A5, A6) and the M1020 alpha plan. Owner approval: chat answer of 2027-01-01, "Run it once". Status of the result: **secondary**, not alpha-controlled, out-of-time, not fully blinded.

## Fixed before the look
- Frozen fit: `analyses/M495_frozen_fit.json`, sha256 `0be2cf961ae221f460fa074462e8ab0980fdb3e10d42fc2163fd310f8aca88e4` (606 drives to 2026-10-17, master MD5 `5556a0c6c8bcde0f6c64b8b9655208ed`), applied unchanged: no refit, no new knots, no re-selection. B0 rate and B1 (socOnly) coefficients are the frozen ones.
- Freeze time: merge of the artifact, 2026-10-23T22:29:10+03:00 (commit c9173f4b).
- **Held-out set:** drives dated after 2026-10-17 **and** logged after the freeze, in the master of MD5 `9d43013775f03224b12ac0d00da2d116` (data to 2026-12-28). On the master's dates this is 342 drives on 57 days; the first is 2026-11-01, so the date rule and the freeze rule select the same drives.
- The 100-drive / 40-day floor was first met with drives to 2026-12-10. The look comes later because it waited for the M1020 registrations, which fix one look after their merge; waiting further would be optional stopping.
- One run. The result file is never overwritten; any later look is descriptive and labelled repeated.

## Blinding rules
- `tools/m318_run.py tables` prints event totals for the whole corpus, from which held-out totals follow. Its output is written to a log that is not read before the run.
- Preconditions are printed as booleans only.

## Order of the run
1. **Hard stops before any metric (the look is not consumed):** raw files match `raw_manifest.json` identity; artifact sha, `m119v2_model.py` sha and master MD5 as above; the training rows of the tables reproduce 463,303 at-risk seconds and 6,403 events (start) and 363,304 and 6,373 (stop); no held-out drive silently missing from the tables because of a read error; the training 1st and 99th percentiles recomputed by the support function equal the frozen `trainingP1P99`; the frozen mean and sum of predictions over all training rows are reproduced to 1e-9 relative. Library versions are recorded.
2. **Blind preconditions**, complete-case rows, booleans only: at least 100 drives and 40 days; at least 300 events per side; at least 15 effective day clusters (Kish, at-risk seconds per day) per side. If any fails, stop: no metric is computed.
3. Metrics per side on the held-out rows: log-loss, Brier, skill against B0 and B1, observed / expected, calibration slope and intercept, PR-AUC and lift, observed / expected by pack-temperature band, share of at-risk seconds outside the training 1st to 99th percentiles per predictor.
4. Intervals: calendar-day clustered percentile bootstrap (4,000 draws, seed 42) and the leave-one-day-out t-interval, conditional on the frozen fit. 97.5 % intervals (two sides) as a sensitivity. The embargo check of M495 A2 does not apply (no refit).

## Decision rules (M495 planning thresholds)
D1: PASS if the lower 95 % limit of skill against B0 is above 0; FAIL means skill was not shown, not that its loss is proven. D2: "within" if the observed / expected interval lies inside [0.80, 1.25], "MATERIAL" if wholly outside, else "indeterminate". D3: MATERIAL if for any one predictor the held-out share outside the training range exceeds the training share by more than 10 points.
Per side exactly one wording. "degradation flagged (planning thresholds)" if the percentile states give D1 FAIL or D2 MATERIAL. "no material out-of-time degradation detected (planning thresholds; not equivalence)" needs D1 PASS, D2 within, D3 not MATERIAL and the jackknife giving the same D1 and D2 (the jackknife can only block this wording). Otherwise "not established", naming the rule. With D3 MATERIAL the side is also labelled "extrapolation", and a flag under extrapolation is not read as degradation inside the training range.

## Reported beside the primary (no decision role; they can neither rescue nor replace the verdict)
The same metrics on the in-support seconds (all five predictors inside the training range) and on the rest; per-drive skill (drives with at least 3 events); the Part A folds for comparison.

## Disclosures
- Not fully blinded: M984 refitted the displayed hazard fit on 948 drives, recomputed its rolling-origin cross-validation there and compared the 606, 878 and 948 refits, so later-period outcomes were seen under other fits; held-out event totals are derivable from displayed counts; aggregates of these drives have been read.
- M495 Part A (training period only) had already flagged origin 2 on both sides (start: observed / expected 0.70; stop: D1 FAIL with extrapolation).
- The design was selected on data before the freeze.
- Training and held-out rows pass the same gates of `m119v2_model.py`; the sample-level quarantine of M939 does not reach this path.
- The held-out period is autumn and early winter; cold pack temperatures are expected outside the training range. The result says nothing about deep winter.

## Implementation, rehearsal and audit
`tools/m1022_heldout.py` (new; the M495 tool is sha-recorded and not edited), reusing `apply_frozen` and the `m428_oot` metric engine. Known-answer tests: a failed precondition computes no metric; an empty temperature band; each wording branch; an existing output is refused. Rehearsal: the hard-stop checks on all training rows, then the full pipeline on the last 28 days of **training** as an in-sample code test, written to another file, with no performance reading. The script and this spec are committed before the run. If the run crashes after outcomes are read, only a code fix with the same rules is allowed and it is recorded. Blind audit (`analytical-auditor`) tolerances: counts equal, point values within 1e-6, interval ends within Monte Carlo error; then a Director decision. The result is published whatever the verdict. Any dashboard paragraph is a later step bound to a new payload key; article use needs the Opus audit and the owner's sign-off.
