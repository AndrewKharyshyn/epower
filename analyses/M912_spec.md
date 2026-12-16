# M912 spec addendum: recompute of the three heat-soak decimation resolution brackets on the 878-drive master (method unchanged)

Written BEFORE the runs. Status: new analysis under a Director ruling (`analyses/M912_director_ruling.json`, decision revise = accept with the conditions below). Specs `analyses/M881_spec.md`, `analyses/M882_spec.md`, `analyses/M887_spec.md` (and `M887_erratum.md`) stay in force verbatim: variants F fast {2,3}, slow {2}, phases, flag and escalation thresholds, partial brackets, payload only, never a correction, never a cadence effect, never a gate.

## 1. Basis and pins
Master `68d1189870cf86c8155ce248af29a465` (878 drives). Registered gap result `analyses/M909_rerun/M751_heatsoak_gap_sensitivity.json` (sha256 0c4303fedd508a0cea6856702f75d8795ec2a805fa7bcd651e89a75c9de37591); gap table `analyses/M909_cloud_gaps_878.csv` (sha256 83c73ce1a58f1ce297553f9a41a3887bb081579c1cf3e3e625c306b6a1bd8367). Pin changes: `tools/heatsoak_gap_decimation.py` constants REGISTERED and GAPS (from the M837 796-drive files); `tools/heatsoak_delta.py` already reads the M909 gap table; no other code edit. The M881 trajectory table `analyses/M881_traj_variants.csv`, the three result files and the three leaves are replaced in place (history keeps the 796 versions).

## 2. Order (deviation from the ruling text, same conditions)
The ruling named gap -> delta -> carryover. The tools make delta first: `heatsoak_delta_decimation.py --run` writes `analyses/M881_traj_variants.csv`, which `heatsoak_gap_decimation.py` and `heatsoak_carryover_decimation.py` read under their consistency gates. Order used: delta, then carryover and gap. Condition kept: the native (unthinned) job of the gap tool must reproduce the registered M909 result byte-exact, else STOP.

## 3. Handling of the 6-12 h set C cell
The bracket for the 6-12 h set C and C1 cells is reported against the 5 pp rule and against 0; if it crosses either where the 796 bracket did not, the payload gets the flag `verdict word resolution-sensitive` and the shown word `small` is unchanged.

## 4. Gates and stop rules
Splice all three leaves together, drive_master.csv MD5 checked before and after; old and new result hashes in the CHANGELOG; scoped blind audit (one cell per tool, 6-12 h set C/C1 for the gap tool, pin provenance); STOP at the first escalation trigger: a bracket crossing a verdict threshold or 0 where the 796 bracket did not, a registered point not reproduced, or a tool needing a code change beyond the pin paths. Not displayed, not an article figure.
