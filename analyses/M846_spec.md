# M846 spec (spec A), Rev 1 (2026-12-06): inferred reverse movement and its exclusion from regeneration analysis

Status: DRAFT, pre-registered before any result. Not started; order after M845. Supersedes the open parts of `analyses/M695_spec.md` (the M695 `reverseInference` payload is on an older corpus and was falsified by its own check V5).

## 1. Owner statement (chat 2026-11-16 and 2026-12-06, verified:false)
Some negative motor torque is REVERSE movement, not regeneration. Indicators: (1) always low speed, mostly below 15 km/h (usually <= 10); (2) mostly at the start or end of a drive, rarely mid-drive; (3) a gear change D<->R happens at speed zero. There is no gear/range PID (141 columns scanned) and `[VCM] Vehicle Speed` is unsigned, so reverse can only be INFERRED. Instruction (2026-12-06): TRUE reverse movement must be EXCLUDED from regeneration analysis.

## 1a. Owner decision 2026-12-07 (chat)
The shift-position (gear/range) PID is absent from the logger and will NOT be provided: it is not to be expected, not to be searched for again, and no validation step may depend on it. Reverse stays inferred. (Supersedes the earlier "check Car Scanner for a shift-position PID" item in `docs/open_items.md`.) The annotated-drive route (owner-timed reverse counts and times on about 10 future drives) is the only ground truth.

## 2. Estimand
For each drive, a mask of inferred reverse-consistent episodes (a standstill-bounded low-speed segment whose torque sign and speed profile fit reverse). Regen, torque and KE-recovery summaries are then reported with and without the masked seconds; the masked version is the primary once the mask passes its checks.

## 3. Method
- Candidate episode: starts from speed 0-1 km/h, speed stays <= 15 km/h, bounded by standstill at both ends, duration cap pre-registered, negative commanded torque while speed rises from rest (a forward launch has positive torque).
- Indicator tests, each reported: low speed (share of episode seconds <= 15 and <= 10 km/h); position (share within the first and last N s of the drive, N pre-registered; mid-drive episodes reported separately); zero-speed boundary (speed at episode start and end).
- Validation on the CURRENT corpus (796+ drives) and on held-out drives annotated by the owner (the owner offered about 10 future drives with reverse counts and times). Pre-registered gate: detection agreement with annotations; if not met, the milestone reports "not identifiable" and masks nothing silently.
- Sensitivities: speed cap 10 / 15 / 20 km/h; edge window; with and without the standstill-onset requirement.

## 4. Where exclusion applies
`terrainTorqueDist` (retired from the dashboard in M843), `target_torque_min`, `torqueBySpeed`, `power_peak_temp`, `c1_joint_temp_crate`, and a verification (V6) that current/KE-based regen estimators (`regenDisplayV2`) are unaffected; if they are affected, they get the masked variant as a labelled sensitivity before any primary change.

## 5. Accept / reject, falsification
Accept the mask only if the annotated-drive agreement gate holds and the masked seconds are consistent with all three owner indicators. Falsified if candidate episodes are spread through the drive and not concentrated at its ends, or if speed at the episode boundaries is not near zero. Escalate any displayed regen cell that changes support status or leaves its day interval.

## 6. Process and wording
Director review of this spec, implementation (Sonnet), blind audit, Director decision. Wording: "inferred reverse-consistent episode", never "reverse detected/measured". Resampling unit: calendar day; day-clustered percentile bootstrap (seed 42, 4000).
