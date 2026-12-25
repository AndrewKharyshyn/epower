# M959: chart display corrections (self-audit 2026-12-22, section 10)

Display only; no payload value changes.
1. 14-day fuel windows: a window under 100 km keeps its distance bar and gets no consumption point (display floor; the audit case rests on 2.5 km). The floor is a display rule, not an estimate.
2. Warm-up curve: a class under the 10-drive floor is drawn as points (no line, band, tail or crossing distance), and the text says so.
3. Engine starts: a cadence caveat (detected counts depend on RPM sampling).
4. "coldest observed anchor" relabelled as the lowest class median at distance 0.
Already satisfied, no change: C-rate risk-map counts (M956); n on the draw spectrum; SoC-by-speed axis 35-90 % covers the 42-88 % whiskers; regeneration bins below the support rule show no value.
Moved: Records support floor, regeneration net of simultaneous draw, steady-current cell-spread maxima to M969 (new quantities: spec and audit). Opening the Overview tab with the example buffer window moves to M965 (layout, owner agreement).
Director review: revise; all six changes applied (second 14-day chart and its text use the 100 km floor, table marks hidden windows, warm-up notes).
