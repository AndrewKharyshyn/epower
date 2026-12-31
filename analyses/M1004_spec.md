# M1004 spec (M998 audit, work package 2): four corrections that change numbers

Status: Rev 2 (Director review of Rev 1: revise; all required changes applied, no further review needed before implementation). Written before any corrected payload exists. Source findings: independent audit of M998 (items A8, A10, A9, A13, docs/m998_audit_plan.md). Already seen before this spec (audit/audit_M998_feasibility/feasibility.md, so not blind to them): f_gen 0.5376 to 0.5378 without the two drives; 639 of 1,119 modelled hours below 10 C in gaps where the cloud saw movement; urban share 49.8 % to 40.0 % in the within-season column with the current December km; regeneration effect at most about 0.1 percentage points. Owner decisions of 2026-12-31 in docs/m998_audit_plan.md. No article figure; no master, raw or ML change; no held-out scoring. The four items are independent: an item that fails its audit is dropped with the reason recorded and does not block the others.

## A8. Fuel-rate support rule for the generator reconstruction
- Defect: `recon_engine.load_drive` builds its time grid from the fuel-rate samples, so engine-on time after (or during an interruption of) the fuel-rate log is absent from the reconstruction, not counted as zero. A drive whose fuel log stops early contributes near-zero generation as if it were complete. Verify on both owner-named drives and record what is found.
- Estimand unchanged (generator-traction figures and f_gen). The change is eligibility only.
- Quantity, per drive: engine-on seconds from the RPM channel alone (rpm > 400 strict, dt capped at DT_CAP of recon_engine); covered = engine-on samples with a fuel-rate sample within DT_CAP. coverage = covered / engine-on. A drive with engine-on = 0 is unaffected.
- Primary rule: coverage < 0.9 means the drive is not eligible for any generator-reconstruction figure ("generation not reconstructable"). Whole drives; no sample filled or imputed.
- Sensitivities (reported, not displayed): thresholds 0.5 and 0.99; covered window 1.5 s instead of DT_CAP; no rule (current).
- One shared eligibility function (new module) used by every reconstruction consumer; the implementation lists the consumers.
- Outputs: census of coverage (n drives, days; excluded files with coverage; coverage by logger cadence); before and after of every changed headline leaf with its existing day-clustered interval.
- Known answer: the drives of 2026-05-15 07:52 and 2026-06-03 12:20 are excluded. Any further excluded drive is listed and held for the Director before any splice.
- Stop: f_gen or a node figure moves by more than half its current interval width, or a verdict string flips (closure, "includes 0.5").

## A10. All-year sensitivity: current cloud snapshot, two-year months
- Defect: the within-season sensitivity weights months by a pinned monthly cloud snapshot (December 5 km; current registered result about 1055 km). A repeated calendar month stops the build.
- Legitimacy: recorded as a dated new section of analyses/M852_spec.md (its sha256 re-issued). M852 sections 17.1 and 20 allow a refreshed snapshot; section 16.4 pools support and mix across years but does not fix km weights, and section 25 F5 left that open, so the km rule below is new and is stated there.
- Change: month km weights come from the currently registered monthly cloud result (hash recorded in the block); the cut-off dates of the class shares and of the km weights are written into the block and shown with the column. S2 and the unlogged-km bounds read the same source and move with it.
- Repeated calendar month: class distances are summed across years; the month's km weight = pooled km / pooled in-window days x days in that month (a plain sum would double-weight it). Years disclosed.
- Allowed to move: the km-weighted columns, S2, the unlogged-km bounds, their text and provenance fields. The primary composition (equal weight per month), its support table and its interval are unchanged bit for bit (provenance fields excluded). The 5-point method-disagreement flag stays; the headline is never swapped.
- Stop: the cloud result's master MD5 differs from the current master, or a primary figure moves.
- Known answer: a toy month in two years gives summed class distances and the per-day-scaled km weight; December km equals the registered result's value.

## A9. Parked hours split by what the cloud saw
- No model change: every existing figure of `parkedTimeBudget` stays bit for bit.
- Added: modelled parked hours (total, and the displayed temperature bands with exactly their edges) split by the class of the matching gap in the registered cloud gap table (match on previous and next file): no movement seen (`stationary_consistent`); movement seen (`driving_observed`, `odometer_increase_only`); unknown (`uncertain`, `no_cloud_data`, `export_break`, `overlap_or_zero`, or no matching pair).
- Each group carries the min to max over the M686 grid (M686 section 5: hours only with their bracket) and follows its support floor (10 gaps on 5 days); n gaps and days shown.
- Reading: the total is labelled an uninterrupted-stop scenario; hours are modelled; "no movement seen" is never "confirmed parked"; "movement seen" hours are not an error estimate. No restart model.
- Invariant: the three groups sum to the total within 0.1 h. Stop if unmatched pairs inside the cloud export span exceed 1 % of parked hours.

## A13. Legacy regeneration bins: adjacent pairs only
- Defect: the legacy `regenByZone` / `regenCaptureMeasured` / `regenByTempMeasured` path forms speed differences from the previous surviving row, which can be several seconds back.
- Change: a pair is used only if the two rows are exactly 1 s apart on the resampled grid; applied to the speed, fine, temperature and mass-uncertainty outputs. The forward fill (limit 15 s) remains and is disclosed. The native `regenDisplayV2` bars are untouched.
- Outputs: pairs removed, before and after per bin with n.
- Stop: any published bin moves by more than 0.5 percentage points, or a bin drops below n = 200 (support loss).

## Common
- Blind audit (analytical-auditor) of all four: A8 census and excluded set from raw with the rule text only; A10 km-weighted column; A9 split; A13 one bin. Director decision on the results.
- Gates: semantic gate, release_check, CI. A wording rule for any replaced sentence. Wording: "generation not reconstructable", never "corrected"; "method disagreement", never "more accurate".
- Also in this package, not a method: report-only timing per analysis inside `build_summary_arrays`.
