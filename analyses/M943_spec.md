# M943 spec Rev 1: raw readers with their own plausibility limits: registry, drift guard and a documented difference (tooling; no data, payload or dashboard change)

Origin: `docs/open_items.md` 0.0c item 4 (owner KEPT, 2026-12-22: "route the remaining raw readers of bounded channels through `sample_bounds.py`"). Owner delegated the scope decision to the agent (2026-12-22: "make your own decision"). Type: tooling and a read-only inventory; no analysis, so a spec and no Director or blind audit are needed (tooling row of the effort table).

## 1. Inventory (read only)

Static pattern inventory of the 42 readers of M939 `C2_readers` that do not import the table (a subagent, 2026-12-22; "none" means no own limit found by grep): 17 apply limits of their own and all drop the SAMPLE (none drops the drive; `tools/plausibility_gate.py` only flags and the ingest quarantines the file). Copies of the pre-M939 builder limits (|I| < 900 A, V 200-450, T -40..90) sit in seven files; others use 0..260 km/h, 0..9000 rpm, -40..80 / 70 / 130 C. The limits are registered in `tools/reader_limits.json` (68 entries; each is checked against the reader source by `tools/reader_limits.py registry_problems`).

Scan (`tools/m943_limit_diff_scan.py`, all 878 drives of master MD5 `9a77e3e105f98f5d389be104f2c580a1`, raw files read only, `analyses/M943_inventory.json`): samples and drives above every candidate upper limit and below every candidate lower limit, so the band between a reader limit and the table is a difference of two counts.

## 2. Result

On every real sample the readers and the table agree EXCEPT one case: `tools/scenario_frame.py` masks all temperatures at -40..130 C where the table says -40..90 C for the pack probes T1-T4 and the battery intake, so 10 / 13 / 15 / 18 samples of T1 / T2 / T3 / T4 and 20 of the intake (the ~107 C artefacts the builder quarantines) stay in the scenario frame. Effect (`tools/m943_scenario_effect.py` -> `analyses/M943_scenario_effect.json`): 17 drives carry such samples, 11 of them change a frame field; `T_mean` by at most 0.03 C, `T_max` by at most 0.25 C, Arrhenius hours (`afh_*`) by at most 0.17 %. Every other limit difference (current +-900 / +-1000 A against +-500 A, speed 260 against 180 km/h, the 70 / 80 / 130 C caps, cell voltage 4.3 against 5 V) has an empty band: the out-of-range samples (>1000 A, >450 V, 107 C, 547 C, 53 V) lie outside every limit.

## 3. Decision (agent, owner delegated)

Do NOT route the readers through the table now: no number changes today, and routing means editing about a dozen pipeline files (one feeds the displayed energy figures, one is a carried model block, `m119v2_model.py`, one is an ingestion gate) and restarting checkpoint chains. Instead: (a) the registry and a CI test that keeps it true (every registered limit still in the source; every band empty against the recorded inventory except the documented scenario_frame temperatures, whose counts equal the inventory); (b) a flag-only check in `tools/ingest_static_preflight.py` (`flags.readerLimitBands`) that counts, for the NEW raw files of an ingestion, the samples on which a reader limit and the table disagree (never part of `ok`); (c) the scenario_frame difference is documented in the registry (`knownDifferences`) and queued: route its temperature masks through the table at the winter ingestion, when its stage recomputes the sidecar and the exposure scenarios block anyway. Revisit routing the others only if the flag appears.

## 4. Falsification

The guard test fails if a registered limit leaves its source, if the recorded inventory shows a band that is not documented, or if the documented counts differ from the inventory. The preflight flag appears when a new raw file puts a sample into a band. A second known difference found in the future is added to `knownDifferences` with its measured effect, or fixed.

## 5. Out of scope

Editing any reader; the 24 readers without an own limit (they inherit their loader's); `plausibility_gate.py` (a different purpose: whole-file flag at 2.5-4.3 V); the M119-v2 carried block.
