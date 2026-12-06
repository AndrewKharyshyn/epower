# M845 spec, Rev 2 (2026-12-06; Rev 1 reviewed by the research-director, 11 required changes applied): one engine On/Off threshold, rpm > 400, everywhere

Status: pre-registered BEFORE any result exists. Implementation starts only after PR 521 (M843, display batch 1) is merged, because both touch `xtrail_summary.jsx` and the payload text of the Engine-cycling view. Branch `claude/m845-rpm400-unify` (from `origin/main`).

## 1. Owner decision (verbatim, chat 2026-12-06)

Question put to the owner: unify the engine-on RPM threshold on 400 (the project rule of M539); should the regen engine-off proxy (<= 300, owner decision (g) of 2026-10-14) also move to 400?
Answer: "Yes, all RPMs for engine On/Off definition across dashboard should be 400."

This is a change of method, not a label change. It REVERSES the clause of decision (g) "the 300 rpm engine-off proxy is kept", and it supersedes the Director's earlier ruling Q3 of M539 ("the RPM onset detector keeps its own name and its > 300 threshold"). Both reversals are recorded in `docs/owner_decisions.md` and `CLAUDE.md` when this milestone is merged.

## 2. Estimand and scope

Estimand: every quantity whose definition contains an "engine on" or "engine off" test on the logged `eng_rpm` channel is evaluated with ONE rule, `tools/engine_on_rule.py` (`THRESHOLD_RPM = 400`, strict `>`, missing second neither on nor off). No other definition changes.

In scope (the 300 family; file:line from the 2026-12-06 review, to be re-verified with `tools/engine_on_sites.py` before coding):
- RPM onset detector (engine-start rate, starts per 100 km, per-class and per-cohort): `compute_summary_arrays.py:4403`, `tools/engine_start_rate.py:96` (`detector.rpmThreshold`), cohort variants of `engineStartsByType`.
- Start hazard: `tools/start_hazard.py:161` (off = not rpm > 300).
- OPT-band histogram basis: `rpm_opt_pass.py:25`, `tools/rpm_opt_band.py:4` (>= 300 basis).
- Stored engine-on blocks and the cross-check events: `tools/engine_on_blocks.py:7` (`ENGINE_ON_STORED_RPM = 300`), `tools/crosscheck_events.py:110`.
- Regeneration engine-off proxy: `compute_summary_arrays.py:4333, 13519, 13818`, `tools/regen_v2.py` (engine-off = rpm known and <= 300 at both interval ends and no native rpm sample > 300 inside), `tools/m440_regen_sens.py:72`; hence `regenDisplayV2` and every legacy regen payload key built on the proxy.
- The M539 site registry (`analyses/M539_site_registry.json`) and its tripwire.

Site classification (change 8): BEFORE coding, `tools/engine_on_sites.py` is run over `cohort_arrays.py`, the seasonal scripts, `xtrail_summary.jsx`, `summary_config.json` text and the ramp/buffer detectors, and every rpm literal is classified (engine On/Off test / other construct) with a stated reason, stored in `analyses/M845_site_classification.json`. Whether `crosscheck_events` feeds the dormant `crossVehicle` block (M805) is stated there; if it does, that block is not recomputed and the carry is recorded (change 9). O1 holds only if this classification shows that none of the out-of-scope detectors is a plain on/off test.

Out of scope (different constructs, NOT an engine On/Off test; listed so the owner can overrule, open question O1): the M119-v2 hysteresis (`RPM_OFF = 100`, `RPM_ON = 800`, `m119v2_model.py:154-155`), the engine-start trigger (> 800 after <= 100), the ramp and buffer-impulse detectors (`compute_summary_arrays.py:5980, 6353, 9492, 10845`), the fuel-state floor (1400 rpm), the motored definition (2000 rpm, boost, load), the cold-neutral context (500 rpm), the 130+ km/h census.

## 3. Method

1. One source of truth. Every in-scope site imports `THRESHOLD_RPM`/`engine_on()` from `tools/engine_on_rule.py`; no numeric literal 300 or 400 remains at an engine On/Off site. The M539 tripwire is extended to fail on any new literal.
2. Onset detector: engine-on runs are maximal runs of rpm > 400 on the 1 Hz grid, run length >= 2 s, carry-forward limit unchanged (the only change is the threshold). Per-100-km pooled ratio of sums, day-clustered percentile bootstrap (seed 42, 4000 draws), unchanged.
3. Regen proxy: engine-off interval = rpm known and <= 400 at both ends and no native rpm sample > 400 inside. Everything else in `regen_v2` (apparent KE recovery, cadence strata, SOC bands, support floors n >= 200 and >= 10 drives on >= 5 days, B6, b_nat) is unchanged.
4. Legacy values are kept as labelled sensitivities, never deleted: `onsetSensitivity300` (counts at the former threshold, same drives), `regenSensitivity300` (change 3): covers EVERY displayed cell (both cadence strata, both bases, every SOC selection, cold, the decimated variants d2p0 d2p1 d3p0 d3p1 d3p2, and b_nat); deltas use a PAIRED day-clustered bootstrap with shared draws (seed 42, 4000), never two separate intervals. B6 and b_nat are re-run at 400 and reported next to the 300 results; B6 stays shown as FAILED whatever it shows (change 4). Legacy regen keys that appear in compare mode are recomputed at 400 or labelled "former 300 rpm proxy" (change 11).
5. Recompute set (routine, no `run_pipeline()` and no `compute_drive_summary_v6.py` CLI): `engine_start_rate`, `start_hazard`, `rpm_opt`, `engine_on_blocks`, `crosscheck_events`, `m440_regen_sens`, `regen_v2` (about 320-350 s), arrays-only splice of `engineStartsByType`, `engineStartRate`, regen keys, with deep-diff and leaf-level splice. `drive_master.csv` MD5 `ce842f32...` must be identical before and after. M119-v2 is not recomputed (standing waiver); its carry is disclosed.

## 4. Primary and sensitivity analyses

Primary: all displayed quantities at 400. Sensitivity: the same quantities at the former thresholds (side by side in the payload, not drawn in the headline), plus the band [300, 400] reported separately by `engine_on_rule.low_rpm_band()` as already defined by M539.

Pre-registered expectations (from `engineStartRate.onsetSensitivity400`, 791 drives): onsets 8572 -> 9042 (+5.5 %), urban 3770 -> 3873, highway 1423 -> 1537; drives with an onset unchanged (742). A dip into 300-400 rpm splits a run at 400 and so ADDS onsets.

## 5. Accept / reject thresholds and escalation

- Reconciliation (hard, script-checked): ON-duration and By-speed views are unchanged except where they consumed a 300 block (`engineOnDuration`, `engineOnBySpeed` and their `*Rule` siblings must agree to the unit; the stored 300 blocks are retired, not mixed).
- Starts: onset counts at 400 equal the registered `onsetSensitivity400` counts exactly (known-answer target); any other difference is a defect. The target is pinned to the corpus it was computed on (791 drives, master MD5 of that computation, change 5); if the corpus has grown since, the target is recomputed at BOTH thresholds before coding.
- Regen: for every displayed cell of `regenDisplayV2`, record the change in estimate, n, days and support status. Escalate to the Director if a displayed cell changes support status, if S* changes in a displayed view, or if a point leaves its previous day interval (M446 Rev 1.1 O7). The B6 cadence-invariance result stays reported whatever it shows.
- Spin-down risk (Director change 1): the 300-400 rpm band can contain cranking and spin-down seconds. Admitting those intervals as engine-off enters BOTH the numerator (battery-side charge energy) and the denominator (KE loss) of apparent KE recovery, so the direction of the bias is UNKNOWN a priori. The milestone reports, for the newly admitted intervals, generator evidence and pack-current evidence (mean pack current and, where logged, torque/generator channels). The 300-400 band cannot be classed fuelled or unfuelled from rpm alone; the text says so.
- Stop rule (change 2): the milestone stops and the owner decides if any displayed regen point leaves its previous day interval or changes its wording-ladder rung.
- Flicker near 400 (change 7), report only, no hysteresis added: number of new onsets whose preceding off-gap is <= 2 s, and the rpm density in 380-420.
- No new article figure; the article rule is unchanged.

## 6. What would falsify the claim of equivalence

The claim "one threshold changes counts and levels but not conclusions" is falsified if (a) a regen cell flips support status or leaves its day interval, (b) the starts-rate class ordering (urban > mixed > highway) changes when judged with day-clustered intervals, not point ordering (change 6); any starts KPI that leaves its previous CI is flagged for Director review, (c) any Overview or Conclusions statement bound to these keys changes verdict wording, or (d) the engine-on share and the onset count disagree about which seconds are engine-on (cross-check by `engine_on_blocks`).

## 7. Tests, gates and wording

- Known-answer synthetic test under `tests/synthetic/` (rpm series with dips inside 300-400, a spin-down tail, NaN gaps): onset count, run length and regen-interval eligibility at 400 versus the former 300.
- Registry/tripwire test: no engine On/Off site carries a literal threshold.
- Re-pin: `test_m545`, `test_m546`, `test_engine_on_rule`, the M810/M811 text pins, the engine-start view tests; semantic gate A2.
- Language-gate rules for the old wording carry a context exemption so the labelled 300 sensitivity keys and the M539 band text still pass (change 10). Required phrasing: "engine-off proxy (rpm <= 400)", never "engine off measured"; no "more accurate" or "corrected" threshold. Wording: every wording change adds the OLD wording as a rule in `language_gate.py` with `M845` (for example "RPM > 300", "(> 300 rpm, run >= 2 s)", "300 rpm engine-off proxy"); payload keys are not renamed. The starts footnote added in M843 ("this detector keeps RPM > 300") is replaced by one sentence stating the unified rule.
- Standard chain: py_compile, JSON round-trip, `node build_html.js`, `node validate_jsdom.js`, isolation diff (only intended keys changed), `release_check.py`, `tools/ci_local.py`, `tests/synthetic/test_encoding_guard.py`.

## 8. Process

Spec review by `research-director`; implementation (Sonnet); blind reproduction by `analytical-auditor` given the claim and the raw data path only (onset counts at 400 per class, and three displayed regen cells); Director decision on the result JSON, audit JSON and `data_health.json`; deviations recorded. PR opened by the agent, merged only with every CI check green, merge commit, tag `M845`, branch restarted from `origin/main`.

## 9. Director rulings on the open questions (Rev 1 review)

O1: default upheld (out of scope), conditional on the section 2 site classification. O2: replace the 300 blocks; legacy counts live only in labelled sensitivity keys and the reconciliation check still runs against them. O3: payload only; one footnote may name the unified rule and point to the sensitivity. needs_andrii_signoff: false (the owner decision of section 1 stands).

## 10. Open questions as asked

- O1: confirm the out-of-scope list in section 2 (M119-v2 hysteresis 100/800, trigger 800, motored 2000, fuel-state 1400). Default: out of scope, different constructs.
- O2: the retired 300 stored blocks (`engine_on_blocks`) are replaced, not kept as a second block. Default: replaced; the legacy counts live only in the labelled sensitivity keys.
- O3: should the 300-400 band be shown anywhere on the dashboard (it is reported separately in the payload by M539)? Default: payload only.
