# M996: the four one-off studies refresh at ingestion and are all displayed

Written BEFORE the re-runs' results were read. Owner instruction (Andrii, chat 2026-12-30): "I'd like them all to be visible and automatically refreshed", after being told that refreshed figures are not blind-audited each time.

## 1. Items
`engineStartHazard` (M701), `oemCrossCheckC1`, `oemCrossCheckC2` (M705), `stepResistance` (M702). No estimand, eligibility, threshold, grid, seed, support floor or decision rule changes. Each is rebuilt by its own registered tools from the live master and raw files; the result files under `analyses/M70x_*` are replaced in place (former versions stay in git history).

## 2. Audit status and wording
The registered blind audits (`analyses/M701_audit.json`, `M702_audit.json`, `M705_audit.json`) were made on the former basis. Every refreshed block carries a sentence saying so and that automatic refreshes are not blind-audited. A fresh blind audit of this first refresh is run before display, with a Director ruling.

## 3. Withheld content stays withheld
C1b (share below 1,500 rpm), the C1 speed-zone cells and the unaudited sensitivity variants stay withheld whatever a new run shows. Their return needs the revision the M705 ruling names.

## 4. Status words are checked, not assumed
The stage stops (exit 3), until an audit or Director file is named in `XT_ACK_STUDY_REFRESH`, when any of these no longer holds:
- hazard: the pedal hazard-ratio interval includes 1 or the fitted curve is not monotone (status "not established");
- step resistance: the simulation gate fails (null false-positive above 0.075 in both strata; slow coverage below 0.90) and every descriptive trend interval includes zero;
- a reverse-movement verdict (M995) is unchanged.

## 4a. Director conditions (analyses/M996_director_ruling.json)
A direction that differs in sign between SoC tertiles is not stated (M854 spec 6 and 7(b)). Nothing is saved when the stage stops; the acknowledgement file must hold the current master MD5; a shown estimate leaving its previous interval also stops. The M702 post-step sample rule is the one coded in `tools/step_events.py` (POST_STAB), pinned here. The M702 specification said "payload only, no display": the display is the owner's decision of 2026-12-30, a declared deviation.

## 5. Display
One section per study, tables bound to the payload keys (no typed number): the hazard beside the engine-starts view, the two rpm windows on the same tab, step resistance on the Health tab. Wording: descriptive; "not established"; "gate failed, no trend inference"; estimated or app-logged, never "measured". None is an article figure.
