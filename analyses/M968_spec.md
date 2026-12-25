# M968 spec (Rev 0): apply the registered M622 temperature-control switch

Status: Rev 0, before any code. Source: docs/open_items.md ("OPEN, from M953"); rule registered in analyses/M622_spec.md section 3 and R4, implemented by tools/m634_winter_controls.py (retention). Due before the 2027-02-11 month-9 look.

## Facts (payload S.powerFadeTemperatureControls, master 878 drives; script-written)
- resistanceProxyS0 and resistanceProxyS1: on the day-blocked CV (K=10, seed 42) T-quad has a lower paired fold-wise RMSE than the primary T-arr by more than one SE; challenger T-quad, consecutive 7, switchTriggered true.
- T-spl has the lowest mean RMSE but is not eligible (temperature support).
- cellSpread: no challenger; T-arr stays.
- The dashboard discloses the unapplied switch as a recorded deviation (power-fade view and one further sentence).

## Change
1. The primary temperature control becomes per metric: T-quad for resistanceProxyS0 and resistanceProxyS1, T-arr for cellSpread. Each block records primary, and a switchRecord {from, to, registeredRule, appliedAt M968, masterMd5 at application, consecutive at application}.
2. Not retroactive: no earlier released figure is recomputed; no M622 look has happened yet, so no look result is affected.
3. The retention rule continues against the new primary; the counter restarts when the primary changes. Restated: "consecutive" counts consecutive distinct corpus states (master MD5), which is how ingestions are identified; a re-run on the same corpus does not count.
4. A further switch is again a milestone decision, never automatic in the display.
5. Unchanged: the equivalence test, its locked delta and S0/S1 OLS formulas (R1); every specification stays shown; all slopes and intervals are the same numbers.
6. Wording: the quadratic form is the primary because it predicts better out of sample, not because of its sign or interval. The deviation sentence is replaced by the switch record. Where a "not every interval spans zero" style statement depends on the primary, it must hold under the primary and T-arr both (amends section 3 for the resistance metric), so the switch cannot by itself strengthen or weaken a claim silently. Old deviation wording is added to language_gate.

## Accept / reject
Blind audit reproduces the CV comparison (fold RMSE differences and SEs) and the T-quad slopes and day-bootstrap intervals from drive_master.csv and powerfade_density.csv. Deep-diff: only the primary / retention / switchRecord leaves change. Director decides wording and whether the article-facing trend statement changes (article use still needs the Opus audit and Andrii's sign-off).

## Falsification
If the blind audit does not reproduce that T-quad beats T-arr by more than one SE, the switch is not applied and the difference is reported.

## Rev 1 (Director review 2026-12-25: accept with changes; no owner decision needed; supersedes conflicting text above)
- P3 counter: count distinct raw corpora (raw_manifest corpusHash), not master MD5s (M930c and M939 re-issued the master with no new drives). Record both counts in the switch record; verify the counts by script; test: new MD5 with the same raw corpus does not increment.
- Claim safeguard (replaces point 6 second sentence): any "excludes zero" or "includes zero" statement must hold under T-arr AND T-quad AND the current primary, for all metrics.
- Disclosure: on S0 the primary interval moves from excluding zero (T-arr) to including it (T-quad); on S1 both include zero. Show both forms; say the result depends on the temperature form and the trend is not established; never "no trend".
- The switch record keeps the label "recorded deviation" (M622 section 3) and stores the T-quad vs T-arr paired difference, its SE and the fold RMSEs.
- A triggered switch is applied or logged as a deviation before the next look, never declined because of a slope or interval. The primary is frozen at each look's data cutoff.
- Code: the primary is per metric and read from the payload, so an ingestion cannot revert it. UI: the disclosure and the deviation sentence at both sites bind to primary / switchRecord (must not vanish when switchTriggered becomes false, nor claim "Arrhenius retained"); update the JS test.
- Deep-diff allowlist: primary, switchRecord, retention.bySpec / challenger / consecutive / switchTriggered / rule, scriptSha256, stamp. Slopes, intervals and fold RMSEs identical.
- Escalation (M622 section 5) tracks T-arr and the new primary. M622_spec.md is not edited (sha pinned). Headline stays linear-T; TOST unchanged.
- Limits: CV clips held-out temperature (no test of cold extrapolation); no supported cell below 10 C; successive corpora overlap, so consecutive counts are not independent evidence.
