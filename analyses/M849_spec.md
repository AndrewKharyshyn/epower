# M849 spec (spec D), Rev 2 (2026-12-07): payload changes deferred from the M843 display batch

Status: DRAFT Rev 2, pre-registered before any result; applies the Director review of 2026-12-07 (accept-with-changes, order: M849 first). Three items remain here (D1, D2, D4); D3 moved to M847. Each item is its own commit and may be rejected separately.

## Rev 2 changes (Director review 2026-12-07)
- D1: bin edges fixed now (below). The V-shape and the 0.86 kW minimum were seen before this spec: they are disclosed, not findings. The "<-5" bin (3 days) is exploratory by its support, whatever its interval.
- D2: cells are greyed, never hidden (recommendation of the agent; owner confirmation requested, see Owner inputs).
- D3: moved into M847 (charge acceptance near the upper SoC limit), which owns the SoC-ceiling context. The primary motored definition stays rpm > 2000 with boost < -0.70 and load < 8 %; the boost-verified rpm > 1400 sidecar variant is a named sensitivity; both are reported, neither is chosen from. These are motored-state constructs, not engine On/Off tests (exempt from the M845 rule; engine On/Off elsewhere is rpm > 400, `tools/engine_on_rule.py`).
- D4: wording is "consistent with", never "explains"; every value comes from the script.
- Stage and stamp: D1 gets an ingestion stage (or a `carried` `STAMP_POLICY` entry plus a line in `tests/synthetic/test_stamp_policy_ondemand.py`, M716 rule). The thermal class is the one cohort definition of M314 (cold / shoulder / warm from the driver-recorded ambient), not a new cut.


## Rev 2.1 (2026-12-07, before any M849 result was shown): corrections found while implementing D1
- The support floor of the aux-load view is the M623 floor (a bin is reported at n >= 5 drives, compared at >= 10 drives on >= 5 days), not the regeneration floors (n >= 200 samples) quoted above; D1 uses the M623 floor.
- Bin labels are "<-5", "-5 to 0", "0-5" (right-open at the upper edge, so -5.0 falls in "-5 to 0"). The "<-5" bin holds 4 drives on 2 days (the 9 drives on 3 days of the review were counted at <= -5): it is below the reporting minimum, so it is LISTED in `omittedBelowReportingMinimum`, not dropped silently and not shown as a bar.
- No new ingestion stage: `auxLoadAmbient` is rebuilt by the arrays build at every ingestion and carries its own stamp; the splice tool `tools/m849_aux_splice.py` applies the change once, with the control (the same builder at the pre-M849 edges reproduces the stored block exactly).

## D1. Sub-zero bins in the HV aux/climate load view (`auxLoadAmbient`)
Current bins stop at "<5": 42 drives on 7 days start below 0 C (9 drives on 3 days at <= -5 C) and are pooled with 0-5 C. New bins "<-5", "-5 to 0", "0 to 5" (ambient, C; edges fixed here, before any result) with the existing support floors (n >= 200 and >= 10 drives on >= 5 days; below them the bin is exploratory and says so); the single OLS slope (0.0141 kW/C) is replaced by the binned profile with the minimum and both arms shown (the profile is V-shaped: minimum about 0.86 kW at 10-15 C); the linear slope is kept as a labelled sensitivity. Day-clustered percentile bootstrap (seed 42, 4000 draws), n drives and days per bin. Primary reading: the binned medians with intervals; no inferential claim about the V-shape. Accept D1 if every displayed bin carries its n, drives and days and the pre-existing bins reproduce their stored values on the same drives (known-answer control); reject if the new bins change the pre-existing ones.

## D2. Thin and suppressed regeneration cells (`regenDisplayV2`)
Cells with status "thin" and a suppressed interval (for example fast polled, 90-100 km/h, SoC 72-100 %: n 23, 5 drives, 4 days, apparent KE recovery 99.1 %) are greyed by default (not hidden: the cell and its n stay readable); the payload is unchanged. Added note: the ratio contains neither aerodynamic drag, rolling resistance nor the potential-energy change, so levels near 100 % are not an efficiency. Rule `M446-stratified-display` already forbids contrasts; this adds only a display state.

## D3. (moved to M847; owner answered yes 2026-12-07)
The cold-versus-warm motoring split (`lowSpeedDissipation`) is specified in M847 together with the SoC-ceiling taper, because the cold drives reach higher SoC ceilings and the contrast is only readable at matched SoC. Placement of that contrast outside the Compare charts needs the owner (M646 scope, see Owner inputs).

## D4. Starts-chart pooled versus median wording
Add the per-drive-rate distribution fact that is consistent with the pooled (97.5) versus median (88.6) urban gap (210 urban drives < 2 km, p90 173.9) as a short note; no new estimate.

## Common
Process as in `new-analysis`: Director review (done, Rev 2), blind audit for D1 (new estimates), Director decision; D2 and D4 are display-only and need a Director wording review. Not an article figure. Gate rules for any changed wording carry the old wording with M849. Recompute only the changed keys (arrays-only splice, no `run_pipeline()`).

## Owner inputs
1. D2: grey (recommended) versus hide the thin and suppressed regeneration cells in the owner-signed view.
2. D3 (now in M847): whether the cold-versus-warm motoring contrast may appear outside the Compare charts (M646 allowed cold-warm contrasts for the Compare charts only).
