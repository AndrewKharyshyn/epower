# M1020 pre-registered spec (Rev 1): circuit-model resistance estimator, alpha plan, claims registry

Status: Rev 1, written before any project code for this estimator was run and before any freeze. Director review of Rev 0: accept with changes 1 to 10, no second review if applied as written; applied below. Origin: general audit of 2026-12-31 (items Reg 1, D4, D7). No released figure, payload key or dashboard figure changes in this milestone. Corpus at writing: 948 drives, master MD5 `9d43013775f03224b12ac0d00da2d116`, data to 2026-12-28.

Wording: a **circuit-model resistance estimator**, model-derived, never measured resistance or DCIR; "not established" is not "no degradation"; no outcome is attributed to ageing; never "equivalence established" or "confirmed by" M948 or M622.

## 0. What has been seen (disclosure)
The audit of 2026-12-31 fitted an exploratory model (`audit/self_audit_2026-12-31/science/ecm.py`) on drives to 2026-12-14. **Its R0, its repeatability and its monthly slope came from the model with two RC terms (10 s and 80 s); the one-RC R0 was never stored.** The poor repeatability it reported was for R0 + R10 + R80. It also found a lower held-out voltage error with one 10 s term than with a static model, and monthly slopes that differ in sign between the two logger cadences. Its fit covered 421 of the 864 development drives. The agent and the owner have read these results. The single 10 s term and R0 as the quantity were chosen after seeing them. Drives from 2026-12-15 to 2026-12-28 (70 drives, 13 days) are ingested and already feed the displayed resistance-proxy trend; no circuit-model fit has been run on them.

## 1. Part A: the estimator (registered, secondary)
- Per drive, from raw CSVs through the shared quarantine (`sample_bounds.py`, SoC through `soc_spike.py`).
- **Current at a voltage stamp:** linear interpolation between the two bracketing current samples; no value if either is more than 2.0 s away (the M948 rule).
- **Gaps:** charge q is the trapezoid integral of current with nothing added across a current gap over 5 s. The low-pass state is reset at the drive start and after every such gap, and voltage samples in the 30 s after a reset point are not used.
- Model: V = a + k q + d t + R0 I + R1 LP(I, 10 s). LP is a first-order low-pass on the current-sample grid, step capped at 60 s. Least squares, one trimming pass (keep |residual| < 4 x 1.4826 x median |residual|), refit. A rank-deficient fit makes the drive ineligible. Logged current is negative on discharge, so R0 and R1 are positive for a resistive pack.
- Quantity: **R0** in mOhm. R1 and R0 + R1 are stored and never used for a trend. Split-half repeatability (alternate 5-minute blocks) of R0, R1 and R0 + R1 is reported at the freeze, with no decision role.
- Eligible drive: `ens_outlier_v2` False (a missing flag is not eligible); the four temperature probes, current, voltage and SoC present; at least 300 used voltage samples spanning at least 480 s; 20 < R0 < 600 mOhm. Exclusions counted by reason. The estimator therefore covers longer trips only.
- Covariates per drive, over the used samples: mean of the four probes (T), mean SoC, ln RMS(I) (M948 uses ln RMS of current steps), median voltage sampling step, median current-bracket width.
- Map, response ln R0, weights 1 / (eligible drives that day). Always in: 1000/T_K - 1000/298.15, a linear month term (days since 2026-05-11 / 30.44) and the **median voltage step**. Candidate terms: squared temperature term, SoC, ln RMS(I). Choice by the M948 rule (day-blocked 10-fold CV, seed 42, fewest terms within one standard error; the month coefficient is never consulted).
- Development set: eligible drives among the same source list as M948 (`analyses/M948_dev_drives.csv`, to 2026-12-14). Reported at the freeze: the development set of each estimator, and the M948 development statistics on the common drives (descriptive).
- **Primary scoring set:** eligible drives that start after the committer time of the merge commit of this milestone on `main`. Secondary set (reported apart, no verdict): drives after 2026-12-14 that start before it.
- Estimand, matched support (including the bracket-width limit), interval, floor (30 supported drives on 20 days), margin (0.446 % per month times the months between the weighted mean dates) and the four-way outcome are those of M948 section 4, applied to ln R0. One scoring, data to 2027-05-11, or at the last ingestion of the project if earlier. **No interim value of D is computed for this estimator.**
- Status: **secondary**, not alpha-controlled. It replaces neither the M622 test nor M948. It shares drives with both, so agreement is not independent evidence.
- Sensitivities (frozen, reported, none can replace the primary): S1 map without the month term; S2 fast and slow cadence drives separately (split at median step 1.1 s), or "not supported"; S3 two RC terms (10 s and 80 s); S4 static model; S5 calendar-week clusters. If S1, either supported group of S2, or S3 gives a different outcome class, the primary outcome is printed with "depends on the model form" in the same sentence; if fast and slow disagree, that is said in the same paragraph.
- Estimator freeze date: the merge commit of this milestone. After it, a change to model, bounds or eligibility is a new version and this one is still scored.
- At the freeze a forecast of the 90 % half-width of D against the margin is printed, with no decision weight.

## 2. Part B: alpha plan
- **One confirmatory test in the project:** the M622 month-12 equivalence test of the resistance proxy: S1 ordinary least squares with linear temperature, cluster-robust (CR1) TOST plus the day-clustered bootstrap arm, locked delta 0.5439 mOhm per month, alpha 0.05, data to 2027-05-11. The M968 switch to a quadratic temperature form for the trend statement does not alter it.
- The test may end "equivalence not attainable" (the audit projected a standard error of about 0.34 against about 0.33 needed; optimistic and made after seeing the data). Nothing replaces it if so.
- **Amendment dated 2027-01-01 to M622 R7** (`analyses/M622_spec.md` is sha-pinned and not edited): the cell-spread equivalence test, which R7 gave its own alpha, is demoted to secondary.
- The alpha option (month 9 descriptive, 0.05 at month 12) was chosen by the agent under the owner's delegation of 2026-11-12, not by the owner. The owner can overrule this and the amendment above before the winter ingestion.
- Secondary, each with its registered rule and interval, labelled "not alpha-controlled", never pooled with the confirmatory test or used to rescue it: M948, this estimator, M949, the winter predictions (M717 P1 to P7 and the M831 winter v2 set), the cell-spread test, the frozen thermal P1 and parked time constants, the M495 held-out hazard look. The number of secondary outcomes is stated with them, since there is no multiplicity control among them. "Formal" in M717 means the M622 test. P1 and P2 keep their gating role for cold outputs.
- Every refresh of a trend or interval before 2027-05-11 is an **interim reading** with no verdict. The 2027-02-11 look is descriptive.
- No new confirmatory test is added after this merge.
- **M495 held-out look:** run once after this merge, as approved by the owner on 2027-01-01 (chat answer "Run it once"), secondary, in its own milestone with its own Director decision (M495 Rev 3). Cutoff and master MD5 are fixed first; the 300-event and 15-effective-day conditions are checked; the in-support reading is reported beside the primary one; whether the M984 refit used held-out drives is disclosed.

## 3. Part C: claims registry
`docs/claims_registry.md`, one row per claim: claim (direction and scope, no figures), status (confirmatory, secondary, interim, descriptive, not identifiable), primary estimator (payload key or frozen artifact), sha256 prefix of frozen files, alternatives also reported, looks with dates, dependence on other claims or shared drives, what may not be claimed. Rows: buffer behaviour; resistance trend; capacity; cell imbalance; thermal response; BMS power limits; regeneration recovery; fuel per distance; engine start/stop behaviour; start/stop hazard held-out look; winter predictions; parked-hours exposure. A CI test fails if a named payload key or file is absent, if a frozen hash does not match, or if the number of "confirmatory" rows is not exactly one.

## 4. Acceptance
- `tools/m1020_ecm.py` (modes `freeze` and `score`) with `tests/synthetic/test_m1020_ecm.py`: a synthetic panel with known R0, R1, tau, temperature dependence and a planted change in the scoring period; the primary recovers the change, and a panel without a change gives neither "higher" nor "lower".
- `analyses/M1020_freeze.json` (terms, coefficients, support limits, file list with raw sha256, script and module hashes) and the per-drive development table. No scoring-set quantity is computed in this milestone.
- Blind audit of the freeze **and** of the score mode (on synthetic input) before the merge, from claim and raw data only: per-drive R0 within 0.5 % on at least 99 % of drives; eligible set reconciled; map coefficients within 0.05 bootstrap standard errors.
- Director decision on the audit. Isolation: no payload, dashboard or master change.

## 5. What would falsify or void it
Known-answer test fails; blind reproduction outside the tolerance; the logger's current or voltage definition or polling profile changes (primary "not attainable" for later drives); any drive after 2026-12-14 fitted with this model before the freeze.

## 6. Limits
One vehicle; season, software and logger changes are not separated; R0 from interpolated current is biased by cadence with unknown sign; cold cells lack development support, so scoring leans to milder drives; the model form was chosen after an exploratory look; slow polarisation is not identifiable; the margin is borrowed from another estimator.
