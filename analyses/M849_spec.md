# M849 spec (spec D), Rev 1 (2026-12-06): payload changes deferred from the M843 display batch

Status: DRAFT, pre-registered before any result. Four independent items; each is its own commit and may be rejected separately.

## D1. Sub-zero bins in the HV aux/climate load view (`auxLoadAmbient`)
Current bins stop at "<5": 42 drives on 7 days start below 0 C (9 drives on 3 days at <= -5 C) and are pooled with 0-5 C. New bins "<-5", "-5 to 0", "0 to 5" with the existing support floors; the single OLS slope (0.0141 kW/C) is replaced by the binned profile with the minimum and both arms shown (the profile is V-shaped: minimum about 0.86 kW at 10-15 C); the linear slope is kept as a labelled sensitivity. Day-clustered bootstrap, n drives and days per bin.

## D2. Thin and suppressed regeneration cells (`regenDisplayV2`)
Cells with status "thin" and a suppressed interval (for example fast polled, 90-100 km/h, SoC 72-100 %: n 23, 5 drives, 4 days, apparent KE recovery 99.1 %) are greyed or hidden by default; the payload is unchanged. Added note: the ratio contains neither aerodynamic drag, rolling resistance nor the potential-energy change, so levels near 100 % are not an efficiency. Rule `M446-stratified-display` already forbids contrasts; this adds only a display state.

## D3. Cold-versus-warm motoring split (`lowSpeedDissipation`)
Motored share of classified engine seconds by thermal class (ad hoc read: cold 2.68 %, shoulder 1.17 %, warm 0.88 %; NOT a payload figure, confounded with the SoC ceiling) becomes a payload block with day-clustered intervals, jointly stratified by SoC band so the cold-versus-warm difference is shown at matched SoC. Two motored definitions (rpm > 2000 and the boost-verified rpm > 1400 sidecar) are reconciled and named.

## D4. Starts-chart pooled versus median wording
Add the per-drive-rate distribution fact that explains the pooled (97.5) versus median (88.6) urban gap (210 urban drives < 2 km, p90 173.9) as a short note; no new estimate.

## Common
Process as in `new-analysis`: Director review, blind audit for D1 and D3 (new estimates), Director decision; D2 and D4 are display-only and need a Director wording review. Gate rules for any changed wording carry the old wording with M849. Recompute only the changed keys (arrays-only splice, no `run_pipeline()`).
