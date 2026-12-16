# M911 spec addendum: refresh of the carried `socCeilingView` on the 878-drive master (rules unchanged)

Written BEFORE the re-run. Status: refresh of a registered result; no estimand, eligibility, threshold, band grid, hold, seed, bootstrap or decision rule changes. `analyses/M847_spec.md` Rev 3 (+ 8.9, FROZEN) stays in force verbatim, as do the M880 spec for the bracket and the M845 engine rule (rpm > 400).

## 1. Basis
Master `drive_master.csv` MD5 `68d1189870cf86c8155ce248af29a465` (878 drives, M908). The carried block is at MD5 `ce842f32d43aa213a46a3d45bb0b0248` (796 drives, 791 tallied). Carried values are snapshotted before the run (`audit/tmp/socCeiling_carried_796.json`, git-ignored) for the comparison in section 4.

## 2. Procedure
`tools/m847_soc_ceiling.py --extract`, `--build` (also with `XT_M847_EDGE_SHIFT=-1` and `+1` for the edge sensitivity, as at M847), then `--splice` (writes only `/socCeilingView` and its stamp; deep-diff asserted). `run_pipeline()` and `compute_drive_summary_v6.py` are not used. The splice keeps the `decimationBracket` leaf unchanged.

## 3. Not in scope
- The M880 decimation bracket (`tools/soc_ceiling_decimation.py`) is NOT recomputed here: it is a one-shot sensitivity analysis keyed to its own 796-drive basis stamp and stays carried with that explicit basis label. Recomputing it is a separate analysis milestone and happens only if the Director rules it in. The escalation cell of M880 (slow stratum, kW era, warm, SoC 66-69, power-at-maximum share) therefore belongs to the bracket and is compared with the refreshed point cell only for information.
- No chart, wording or payload-shape change. No article figure.

## 4. Comparison and escalation (pre-registered)
Each displayed cell (band x class x era x metric) of the refreshed block is compared with the carried value. Escalate to the Director if any of: (a) a displayed cell changes support status (supported / exploratory / not shown); (b) a point estimate leaves the day-clustered interval it had in the carried block; (c) a contrast (raw or standardised, either motored definition) changes sign or its interval crosses zero in a way it did not before; (d) the known-answer control `reproducesReleased` is false or `lowSpeedDissipation` totals no longer reproduce; (e) the taper falsifier (M847 8.7) changes outcome. Nothing is tuned. A cell that moves within its previous interval is reported, not escalated. New drives are expected to add warm and shoulder support in the kW era; H1 (warm, 72-100, kW era, 8.2) is re-checked for estimability and stays "not estimable at support" if it still is.

## 5. Audit
Blind audit (analytical-auditor, claim plus data path only) of H1, H2, H3 and the contrast at the refreshed basis; Director decision after the audit with the comparison table. Not an article figure.

## 6. Rev 2 (Director review of this spec: revise; applied before any run)
6.1 STOP rule (pure-refresh proof): per-drive tallies (rec, era, class, canonical flag) of the 791 carried-tallied drives must be identical on the 878 master, and every hp-era leaf of `cellsByEra` / `contrastByEra` must be unchanged (no new drives in the hp era). Any difference is a STOP (inputs or method drifted), not an escalation.
6.2 Trigger (c) replaced: the zero-exclusion status of an interval flips in either direction (excludes to includes, or includes to excludes), for the raw and the standardised contrast, both motored definitions, pooled and by era; plus the primary and sidecar contrasts newly disagree in sign (M847 7.4 / 8.7).
6.3 Trigger (d) replaced: the M847 control criterion on its stored bases (`control` reports both classified-second bases). `lowSpeedDissipation` is on the 878 basis (stamp corpusHash 68d11898...), so the refreshed control compares on the new basis (carried control: 2304 = 2304 at the 796 basis); `reproducesReleased` must be true.
6.4 H2 comes from `regenAssembled`, copied unchanged from `highSocRegen` (stamp: computed, corpusHash 68d11898..., 878 basis). It is refreshed through that block, not recomputed by this tool; reported as such.
6.5 Trigger (b): leaf set = `cells`, `cellsByEra`, `contrast`, `contrastByEra`, `rawContrast`; unrounded values where available, at payload rounding a tie at an interval bound counts as inside. A newly supported cell has no prior interval and falls under (a).
6.6 Coverage triggers: any previously tallied drive skipped, or a hard-skip reason changing. The new motoring-channel coverage and `referenceMassCovered` are reported (727 of 796 at M847).
6.7 Edge-shift +-1 results are reported, not triggers. Many cells imply some (b) triggers by chance: they are read by the Director with the comparison table, an escalation is not a failure.
6.8 The M880 bracket stays carried at its 796 basis (payload-only, display barred by the M880 ruling, no JSX binding); release_check prints it STALE. The CHANGELOG states that it was computed against the 796 native points and must not be read against the refreshed cells; the 66-69 escalation cell comparison is cross-basis and is not worded as a sensitivity.
6.9 The sha256 of this spec is frozen in `analyses/M911_spec.sha256` before the run.
