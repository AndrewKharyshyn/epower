# M930 spec, Rev 2 (2026-12-18; Rev 1 reviewed by the Director: verdict revise, ruling folded in below): lineage, coverage and denominator defects of the cloud / ambient blocks

Origin: independent audit M916, roadmap `docs/roadmap_m916_audit.md` section 2 (the roadmap line "M920" is renumbered M930: M920 was used on 2026-12-18 for the checkpoint resume-order fix). Branch `claude/m930-lineage-coverage`, from `origin/main` at M919 (merge `dc46e59f`, master MD5 `91c147b1d7c31ab572375fdcc2f12bdc`).

Status: SPEC ONLY. No code, payload or dashboard change exists yet. Targets below are known-answer targets taken from the audit; they are checked by tests and never typed into payloads (CLAUDE.md, audit v3 triage rule).

## 1. Scope (eight independent items, one payload branch)

| # | Item | Files (verify at build time) | Known-answer targets (from the audit) |
|---|---|---|---|
| 1 | M739 lineage: the monthly cloud coverage reads `analyses/M739_unlogged_exposure.json` unconditionally; the M909 producer writes `analyses/M909_cloud_monthly/` | `tools/cloud_monthly_coverage.py` (~l.290), `tools/cloud_monthly_payload.py` | original 361 episodes / 1,997.73 km preserved; aligned 339 episodes, 1,835.36 vs 1,873.88 km (+2.10 %); eight monthly rows sum to the unrounded totals; the -3.9 % comparison disappears or is relabelled as a different-population comparison; M776 windows use actual first/last raw timestamps |
| 2 | Scenario text hard-coded (G-S2 +28 %, G-S2b +32 %, 3.5 % gap) | `tools/exposure_scenarios_block.py` (~l.44-45, 95) | bind to `exposureScenarios.gates.detail` / `analyses/M713/scenario_validation.json`: G-S2 +17.81 % (fails the 15 % rule), G-S2b 0 %, gap about 3.38 %; HTML and JSON agree on direction, unit, basis, pass state (new test) |
| 3 | Ambient coverage denominator | `tools/mynissan_thermal.py` (~l.59-62) | represented <= eligible asserted; the 78 `represented_180` > 1.0 cases (max 1.318) go to 0; eligible 623 -> about 615; median absolute difference unchanged (0.10 C); band switches 12 -> 11 |
| 4 | Export breaks > 24 h attached to every overlapping gap | `tools/mynissan_coverage.py` (~l.131) | 877 movement gaps reproduce exactly; none of the 362 fitted parking pairs intersects a break; 247 of 362 labelled endpoint-inferred; 82 movement-evidence intervals censored from primary cooling fits |
| 5 | Field and comment hygiene | same file | the zero-row and out-of-box counts reported separately (9 and 322); the 130 km/h comment corrected; tie tolerance before tie-break |
| 6 | Duplicate handling in cloud rows | cloud importer | classes: exact repeat / complementary / substantive conflict (37 geographic, 2 odometer); the four-pair low-current difference resolved or documented |
| 7 | `distance_source` empty in 468 master rows | derived per row by pipeline path; never a hand edit of `drive_master.csv` | unresolved cases flagged, none invented |
| 8 | Cloud snapshot stamps on the X1, X2, X4 panels | verify first whether M909 already refreshed them | source digest, capture roles, support rule and eligible count shown on each |

## 2. Method rules (all items)

- Fixes of lineage, denominators and labels. No new estimator and no new headline figure. Where a fix moves a displayed KPI the move is reported with its previous interval; a KPI leaving its previous CI triggers a blind audit and a Director decision (roadmap gate).
- Arrays are updated by the additive splice pattern against a no-new-drive control build (as in M919): compute the control with the old code on the same master, then the patched build, then splice only the leaves that differ. `run_pipeline()` is not used.
- The standing sample-quarantine rule (CLAUDE.md, M919) is respected: nothing here drops a drive.
- Language gate: wording fixes add the old wording as a rule with the milestone id; payload keys are not renamed.
- Item 8 is checked first (may already be done); an item found already done is recorded as such with its evidence, not rebuilt.

## 3. Acceptance

1. Each item's known-answer targets pass in a new test under `tests/synthetic/` (one CI-list line each).
2. Footprint of the payload against `origin/main` classified as in M919 (effect / drift / bookkeeping / other; other must be empty).
3. `release_check.py` and `tools/ci_local.py` green; text pins re-pinned only after a HEAD-vs-current tab-text diff shows data-bound differences.
4. Dashboard change rule if `xtrail_dashboard.html` changes content.
5. Blind audit only on the trigger in section 2; Director review of this spec before any build.

## 4. What would falsify the plan

- A target above is not reproduced on disk (the item is then reported as a different defect or already fixed).
- Fixing item 1 or 3 moves a displayed KPI outside its previous CI (escalate).
- Any fix requires editing raw files or the master by hand (stop).

## 5. Rev 2: Director ruling folded in (verdict "revise")

Split into three branches, one after another (each its own milestone number when started: M930a, M930b, M930c).

- **M930a, cloud lineage and denominators.** Order: item 6 first (duplicate classes change the cloud rows every later item reads), then items 5 and 4 (breaks attached as a coverage FLAG only), then items 1, 3 and 8, one commit and one footprint per item. Item 8 is checked first; if already done, record that with evidence, otherwise agree whether it belongs here or to M927. Master MD5 unchanged.
- **M930b, item 2** (scenario text bound to the gate objects), with a Director wording review. May run in parallel (no master or cloud input). Item 2 flips G-S2 from pass to fail: a decision flip, goes to the Director. Master MD5 unchanged.
- **M930c, item 7** (`distance_source`). Writes `drive_master.csv`: own branch, MD5 re-anchor, ML16 0/16, pre-existing-row diff limited to the intended rows.

Blind audit required for: item 1 (population and denominator, the -3.9 % comparison removed), item 3 (eligibility rule, 623 to about 615, bands 12 to 11), item 4 only if censoring changes a primary fit, item 7 (writes the master).

Item 4 censoring is a possible METHOD change: `tools/mynissan_thermal.py` l.728-731 restricts only the cloud subset G to `stationary_consistent`; the primary `base` has no class filter. If the 82 intervals sit in a displayed primary fit, removing them changes the estimand and moves to the thermal track (M923) under its own pre-registered spec, blind audit and Director decision. If they are already excluded, record that with evidence. In M930a the flag only is added.

Item 3 is a rule change (window intersection, each second counted once): primary 180 s, sensitivity 300 s, pre-registered here.

Conditions: (a) re-derive every target on the current tree first (the audit used master MD5 68d11898..., the current master is 91c147b1...), with tolerance stated in advance and a rule for what counts as a different defect; (b) wording: "endpoint-inferred", never "continuously observed"; "at least"; no bound on all missing distance; (c) no article use without an Opus audit and Andrii's sign-off.

Added gates: any change to a displayed denominator, support status or pass state escalates (counts and km sums have no CI); a `release_check` assertion that the M739 digest, roles and population match; falsifiers: a fitted parking pair intersects a break, or item 6 changes the M739 / M734 inputs; M926 and M927 depend on item 5 (tie tolerance), recorded in the roadmap.