# M867 spec (Rev 1): refresh of the M379b emulated sampling sensitivity of the energy keys, on the current fast regime, stratified by PID set

Status: draft for Director review. Nothing is run. Origin: N-11 (M863 inventory; `analyses/M864_spec_draft.md` section 3: "REFRESH (not new) the M379b energy keys on the current fast regime"). The stored study (`analyses/M379_cadence_sensitivity.json`, leaf `loggerCadence.sensitivity`) rests on 130 fast-regime drives on 26 days (master MD5 7c3bc9883f223e8a488b84ad053e13b5). The fast regime is now 358 drives on 67 days (`cadence_regime.csv`, threshold 1.10 s, M578), and it pools two PID sets: 181 drives before 2026-11-03 (mean I-PID period 0.82 s) and 177 from 2026-11-03 (0.95 s).

## 1. Estimand and non-claims
The same estimand as M379 Rev 2-4: the emulated sampling sensitivity of each `analyze_bytes` energy key when a fast-regime drive is thinned per PID column to the slow-regime interval distribution ("slow") and to twice it ("slower"). It is a described sensitivity under an emulation, never a cadence effect, never a correction. Nothing is written to the master or applied to any displayed figure. The generator / traction path (`recon_engine`), the fuel rate and counter keys, and the engine-state keys are not covered (as M379 Rev 3).

## 2. What changes versus M379b (the only changes)
1. Study set: all fast-regime drives with an energy block, canonical-clean (`ens_outlier_v2` false), distance_km > 0, raw file present, at the pinned master MD5 (expected about 358 minus those without an energy block).
2. Stratification by PID set: stratum A = fast drives dated before 2026-11-03, stratum B = fast drives dated on or after 2026-11-03 (date of the PID-set change, owner-known; the calendar cut is a proxy, checked against the I-PID period distribution of each stratum and reported). Results are reported for the pooled fast set and for A and B separately; strata are never merged into a single contrast and no A-versus-B difference is tested or drawn.
3. The slow control (100 slow drives, seed 42, slower thinning) is re-drawn from the current slow regime with the same rule; the nearest-sample robustness variant (30 fast drives, seed 42, 5 seeds) is re-run.
4. Unchanged and frozen from M379 Rev 2-3: emulator (`tools/cadence_emulate.py`), 20 seeds, margins (ratio [0.99, 1.01]; absolute 0.003 kWh, 0.003 kWh/100 km, 0.5 pp), day-clustered percentile bootstrap (seed 42, 4000 draws), classification ladder and wording of Rev 4, the quarter-half-width rule against `EnergyIntensity.all`. No margin or rule is tuned after the run.

## 3. Outputs
`analyses/M867_cadence_sensitivity.json` (script-written; n drives, n days per stratum, per-key estimates, CI, seed spread, class, provenance with master MD5, script sha256, this spec's sha256). `tools/cadence_sensitivity.py` gets a `--stratum {all,A,B}` option and the new default study selection; its output path is a parameter so the M379 file is kept as the historic record.

## 4. Acceptance and flags
Report per key and per stratum: class under the frozen margins, comparison with the M379 class. A key whose class differs from M379, or differs between A and B, or whose pooled CI leaves the M379 CI, is a FLAG and escalates to the Director; classes are never forced to agree. Slow-interval match (mean interval below 5 s within 5 % of the slow pooled mean, M379 Rev 3) is recomputed and reported for each stratum. Falsification: if the quarter rule fails for the headline `net_draw_per100km_corr` in the pooled set, the existing sensitivity line beside the GTC / FCE / rainflow-EFC headline cannot stay worded as it is.

## 5. Display (decided after the result, separate milestone if needed)
The leaf `loggerCadence.sensitivity` may be extended additively with the refreshed block (keys `refresh`, `strata`); the old block stays labelled with its basis (130 drives, 26 days). No new text before a rendered-text check and a language-gate rule for any changed wording.

## 6. Cost
M379b ran in 12 s for 130 drives; expect under 2 minutes for the study set. No cap issue.

## 7. Questions for the Director
Q1 Is the calendar cut 2026-11-03 an acceptable definition of the PID-set strata, or must the strata come from the logged PID period / column set per drive? Q2 Is a flagged class change replaced in the display, or shown beside the old one? Q3 Blind-audit scope: reproduce the pooled headline key and one stratum only, or all keys?

# Rev 2 (Director: revise; all required changes applied; to be FROZEN with a dated sha256 before any estimate)

Facts found by the Director (read-only, from `cadence_regime.csv`): the calendar cut 2026-11-03 misassigns drives (07:40 and 07:53 that day still log at 0.80 s, the old PID set; the new set starts at 15:07 with 0.92-0.98 s), and for the new PID set the fast/slow boundary is no longer an empty gap (fast 1.055 to 1.092 s; "slow" 1.145 s on 11-07 and 1.199 s on 11-21).

Changes (they supersede Rev 1 where they differ):
1. Strata (Q1): per drive, from the logged column-set signature in the raw file header, with the I-PID period and the calendar as cross-checks. Discordant drives are listed; any unexplained discordance STOPS the run. A calendar day split across strata is listed. Stratum B is also reported with drives whose I-PID period lies in [1.0, 1.2) s excluded. The M578 threshold 1.10 s versus the 1.05 s and STOP band [1.0, 1.1) of M379 Rev 2 is stated as a deviation.
2. Slow target: the 40-drive slow interval pool is pinned. Primary = the M379 key list of pool drives (`analyses/M379_audit_inputs/m379_pool_drives.txt`); sensitivity = a current pool drawn from old-PID-set slow drives only. Mean and median of each pool are reported. New-PID-set "slow" drives are excluded from the pool and from the slow control, or stratified and reported separately.
3. Per-drive emulation seeds are pinned by file key, not by set index. The run uses a new runs cache, never `audit/m379_runs.jsonl`.
4. No-new-data control: the 130 M379 drives at the current code reproduce the M379 estimates within the seed SD; this separates code or setup drift from the effect of new data.
5. The nearest-sample variant is run per stratum (30 random drives each, seed 42, 5 seeds).
6. The pooled fast set governs the line beside the GTC / FCE / rainflow-EFC headline; a failure in stratum B is a flag, not a replacement. The quarter rule is applied to `net_draw_per100km_corr` against `EnergyIntensity.all`.
7. Display (Q2): the refreshed block is shown beside the old one, which stays labelled with its basis (130 drives, 26 days). A replacement needs a passed blind audit and a Director ruling.
8. Blind audit (Q3, required because stratification is a method change): strata assignment from raw, keep-all identity, interval match per stratum, `net_draw_per100km_corr` pooled and B, gross_throughput ratio A and B, classification of all keys from the JSON CIs, M379-set reproduction.
9. Language: "emulated sampling sensitivity", never a cadence or PID-set effect, "measured" or "corrected"; "insensitive within the pre-registered margin", not "no effect"; an A versus B class difference is worded as differing emulation dose (B native about 0.95 s versus A 0.82 s, same target) and differing conditions (season, drive mix), never a PID-set effect. Multiplicity (about 20 keys x 3 sets x 2 doses): flags are escalations, not findings. The pinned master MD5 is stated by value in the output.

## Rev 2 addendum: the strata rule, from a read-only header scan (no estimate computed)
Header scan of `raw/` (128 drives from 2026-10-01 up to 2026-11-03 15:07, 177 from 2026-11-03 15:07): the column `[VCM] Motor Power Consumption (%)` is present in 100 % of the later drives and 0 % of the earlier ones; `[BMS] HV Battery Intake Air Temperature (℃)` is present in 100 % of the earlier and 0 % of the later; `G01 Cell Voltage  (V)` is present in 100 % of the earlier and 2 % (3 drives on 2026-11-03, 15:07 to 19:55) of the later. PINNED RULE: stratum B (new PID set) = the raw header contains `[VCM] Motor Power Consumption (%)`; stratum A = it does not. Cross-checks reported: calendar (first B drive 2026-11-03 15:07:48), I-PID period, presence of the two columns above. Any drive where the rule and a cross-check disagree is listed; an unexplained one stops the run. The 3 transition drives (B by the rule, G01 present) are listed and kept in B.
