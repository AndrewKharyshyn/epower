# M914 spec: resolution of the seven cells held by the O7 rule after M908

Status: pre-registered before the evidence script was read as a decision input (the evidence JSON exists for diagnosis; no threshold below was chosen from it).
Owner request: Andrii, "continue with held cells (O7)". Workflow: new-analysis (spec, blind audit, Director).

## 1. Estimand and population
Seven compiled cells that `tools/m856_o7.py::decide` holds on the 878-drive master (MD5 `68d1189870cf86c8155ce248af29a465`) because a previously shown cell's F4 / F7 signature changed:
* R1: regen compiled `all/temperature/band 40-50/20-30 C` (signature F7 False -> True).
* B1-B6: BMS composite output `35|55-60`, `35|60-63`, `35|63-66`, `35|66-69`, `35|69-72`, `ladder|35` (signature F4 [] -> [maxShareIntervalsDisjoint]; F7 unchanged True).
No new estimator and no new displayed figure: the question is only whether each cell is shown (with which label) or stays held.

## 2. Diagnosis (script `tools/m914_o7_evidence.py`, writes `analyses/M914_evidence.json`)
D1 (B1-B6): F4 compares `maxShareAtFlagCi95` (share of seconds at/above the 63.70 kW logged-maximum flag) with `maxShareAtOwnMaximum` ci95 (share at the period's own maximum, `n06_composite.own_max_share`, day-clustered percentile bootstrap, seed 42, 4000 draws). The own maximum of a period is the maximum over its drives. Test: recompute the published own-maximum share and CI (must equal the payload), list the period maxima and the drive that sets the later-log output maximum, then recompute with that single drive excluded from the period-maximum computation only (counterfactual, never displayed).
D2 (R1): F7 = (max - min of the fast-cadence KE share over the displayed cells of the view) > 40 pp (`regen_compiled.f7_flag`, convention, not tuned). Test: before/after spread and which cells moved; the ruled cell's own counts and fast KE share are compared before/after.
D3: per cell, earlier-period and later-period max-share intervals (from `bmsPowerMap` eras) and the gap between the flag interval and the own-maximum interval (0 if they overlap).

## 3. Decision rule for the Director (accept / reject)
For each cell the Director chooses one of: SHOW with a label, KEEP HELD. Pre-registered considerations:
* SHOW is admissible only if the signature change is explained by something that does not change the cell's own data (R1: another cell of the view moved; B1-B6: a period-maximum artefact) and the cell still meets the M856 F2 criteria (i)-(iv) and the support floor.
* An implausible sample (a value more than 100 times the declared device range) is a data-health fact; it is not repaired, removed or imputed in this milestone (GateA2 is flag-only; no estimator change; method change would need its own milestone).
* Any ack is by cell identity plus corpus MD5 plus exact signature; it expires at the next ingestion (MD5 change), after which the unchanged O7 rule applies again. The O7 rule itself is not weakened for any cell without an ack.
* Display wording: R1 carries the F7 label already ruled in M908; B1-B6 carry the F2 label plus a one-line disclosure of the F4 reason if SHOWN.
Falsifier of the "artefact" explanation: the counterfactual (drive excluded from the period maximum) still yields intervals disjoint from the flag interval for any cell, or the recomputation does not reproduce the payload.

## 4. Method flags
Day-clustered percentile bootstrap, seed 42, 4000 draws (inherited, unchanged). Every cell reports n drives and n days (in the payload `heldCells[].support`). No new bootstrap is introduced.

## 5. Out of scope
Changing `own_max_share` or adding a plausibility cap (a method change; to be proposed separately if the Director asks), M119-v2, any article use (none; needs_andrii_signoff false), edits of raw files, `raw_manifest.json`, `drive_master.csv`.
