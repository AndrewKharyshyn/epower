# M910 spec: charts for the BMS composite selection, the SoC-ceiling section and the linked-SoC-episode section (display only)

Status: pre-registered display addendum. Owner request (Andrii, 2026-12-16, items 3 and 4 of the dashboard follow-ups). Addendum to `analyses/M856_spec.md` Rev 3 section 8 (composite), `analyses/M847_spec.md` (socCeilingView) and `analyses/M850_spec.md` (socEpisodes). No new estimate, no payload key added or changed, no number typed: every plotted value is read from an existing payload cell.

## 1. Composite selection (S.bmsPowerMapComposite)
- With "All logs (composite, kW)" selected, per direction (input, output) the same four chart forms as the per-period view are drawn from `S.bmsPowerMapComposite.<dir>.ladderSoc55to66`: median, share at the logged maximum, below-maximum median, below-maximum 5th percentile. One dot per pack-temperature bin, a single neutral colour (no period split), kW only, no horsepower wording.
- A held bin (`held` on the cell, or `heldCells` with `shown:false` for `bms/<dir>/ladder|<bin>`) is not drawn and reads "not displayed pending review". A bin "not shown" reads "not observed at this support". A null statistic reads "not estimable".
- Unchanged: the composite is never the default; the label (mixture of two logging periods, not a correction), the F2/F4/F7 notes and the quantisation note stay in the table block; no difference between periods or between the composite and a period is drawn.

## 2. SoC ceiling (S.socCeilingView; carried block, basis as labelled in the section)
- Charts: share of BMS input-power time at the logged maximum per SoC band and thermal class for each logger era present (hp, kW; not pooled), and the motored seconds per engine-second (primary and the boost-verified variant, both shown, neither chosen). Source cells: `cellsByEra[e][class][band].ppAtMaxShare`, `cells[class][band].motPrimaryPerEngineS / motSidecarPerEngineS`, estimate and day-clustered 95 % interval as stored.
- Classes are drawn side by side (colour and marker per class). No class-minus-class contrast is drawn; the existing contrast table is unchanged. Wording: descriptive, confounded; a gap between dots is not a temperature effect. Bands "not shown" are not drawn; exploratory cells are faded.

## 3. Linked SoC episodes (S.socEpisodes, config outOfDay_L2.0)
- Charts: (a) share of pairs passing the continuity rule, adjacent versus random successors, by gap stratum (`nullTable[g].observedShare/observedCi95`, `nullShare/nullCi95`); (b) per episode length, episode swing, mean per-drive swing and largest single-drive swing, and E, for the informative strata and for all strata (`episodesInformativeStrataOnly`, `episodesAllStrata`; mean and ci95). Exploratory rows faded.
- The pre-registered falsifier note and the "not an article figure" note stay; no headline is drawn.

## 4. Tests and gates
- `test_m910_bms_soc_charts.js` (known-answer: plotted values equal the payload cells, held bins undrawn, one row per bin / band / length). Language gate (`semantic_gate.py` A2) and jsdom validation stay green. Page-text pins are re-pinned only after the old pins are reproduced from the old build and the text difference is shown to be the new chart text.
- Article restriction unchanged: none of these charts is an article figure (Opus audit and Andrii's sign-off required).
