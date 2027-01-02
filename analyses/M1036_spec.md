# M1036: the resistance trend's monitoring window at 80 % power (audit 2026-12-31, D8; frozen before code)

Director ruling 2027-01-02 (recompute and rename). Problem: the keys `mde*` hold the confidence-interval half-width, and `detectionHorizon` used it as the detectable slope, which gives only about 50 % power.

- half-width hw = (upper - lower) / 2 of the stored 95 % interval of the slope (unchanged).
- detectable slope at 80 % power, two-sided 5 %: E80 = hw x (1.95996 + 0.84162) / 1.95996.
- required window per scenario: reqWindowMo80 = window x (E80 / target)^(2/3); reaches80Now = target >= E80. Scaling assumption unchanged (SE ~ T^-1.5).
- keys: mdeMohmPerMo -> ciHalfWidthMohmPerMo; mdeRisePctPerYr -> ciHalfWidthPctPerYr; reqWindowMo -> reqWindowMo80; resolvedNow -> reaches80Now; new slope80MohmPerMo. Both copies (powerFade, fadeModes.power.trend).
- unchanged: slope, interval, half-width values, trendContext logic (on the half-width).
- known before writing (Director hand check, a target not an input): windows 32.7 / 25.0 / 19.0 / 13.5 months become about 41.5 / 31.7 / 24.1 / 17.1; all four stay "not yet".
- display: "How long must monitoring continue before a given fade rate would be flagged with 80 % probability?"; column "window for 80 % power"; status "reached" / "not yet"; note: "Window at which a two-sided 5 % test would flag this slope with 80 % probability, assuming the interval narrows as T^-1.5 (constant logging cadence, homogeneous residual variance, linear fade). Planning figure, not a forecast."
- gate: recomputing the old ladder from hw and the master window reproduces the stored reqWindowMo exactly.
Correction before the audit: the Synthesis sentence already stated that the old window gave about even odds; the chart, table and keys did not. That sentence now states the 80 % window.
