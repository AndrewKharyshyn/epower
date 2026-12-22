# Blind audit notes: Ah per 100 BMS-SoC points (2026-10-11)

Data: 552 eligible drives (ens_outlier_v2 != True; 12 NaN-flag drives kept); 539 drives / 108 days / 590 gap-split
segments / 161,689 SoC-transition events usable. Sign: positive current = charging (SoC rises with integral of I in
99.8 % of 531 drives). Pre-registration: `prereg.md` (window diagnostic is a labelled post-hoc addendum).
Scripts: `extract.py`, `analyse.py` (-> `results.json`), `analyse_windows.py` (-> `results_windows_posthoc.json`).
Scratch series pickle is kept in the session temp dir, not here.

Primary estimator B regresses integrated charge at each 0.5-point SoC transition on the boundary level. It uses
segment fixed effects and a pooled drift term for constant current offset. Result: 4.89 Ah/100 pts (day-bootstrap
95 % CI 4.78-5.00). The offset is 0.04 A [-0.04, 0.11], which is negligible. The no-offset fit gives 4.91.

Second estimator A works at segment level: delta-Q is regressed on delta-SoC from medians of 5 readings, using
segments of at least 10 min (260 drives, 100 days). Result: 4.58 [4.36, 4.76]. This is the expected
errors-in-variables attenuation from the 0.5-point quantisation and flicker. Its reverse regression gives 5.28.

Forward and reverse fits bracket the slope: B forward 4.89 vs B reverse 5.43 over whole segments. In the post-hoc
diagnostic, shrinking the fixed-effect window to 2-20 min brings them together at 4.87-5.14. The geometric mean is
4.96-5.08, and 5.00 [4.96, 5.03] at 5 min. So the gap comes mainly from random-walk current-integration noise over
long segments. Short-scale and long-scale estimates still differ by about 3 %.

Charge/discharge asymmetry: separate charge and discharge slopes are 5.45 and 5.41 (same attenuated reverse form),
so no asymmetry is detectable. Up-vs-down boundary hysteresis is 0.0055 Ah, which is negligible.

Energy: the terminal-energy slope is 1.797 kWh/100 [1.749, 1.846]. With I^2R removed (pack R = 0.123 ohm estimated
from high-passed V-I) it is 1.788 [1.747, 1.829]. The median pack voltage while driving is 358.9 V, not 353 V. The
effective voltage implied by E/Q is about 366 V, because SoC and voltage co-vary.

Verdict against the pre-registered rule: **supported**. The primary CI overlaps 4.75-5.25 and the point is -2.2 % from
5.0. A is within 10 % of B (-6.4 %). The claimed 1.8 kWh/100 is reproduced to within 0.2 % (terminal). 2.1 kWh/100
needs about 5.85 Ah at 359 V or 5.95 Ah at 353 V. Every estimator excludes that except the whole-segment reverse fit,
which is attenuated and has an upper CI of 5.82, just below it.

Caveats the claim must carry:
1. The slope depends on SoC range. Segment mid-SoC < 55 gives 4.47 [4.34, 4.60]; 55-65 gives 4.84; >= 65 gives 5.10
   [5.02, 5.19]. These CIs are disjoint. This is either a nonlinear BMS SoC scale or a confound (season or
   temperature, not tested). "Per 100 points" is a linear extrapolation from the observed 44-82.5 % window.
2. The day-bootstrap CI (about +/-2 %) understates the uncertainty. Method choice spans about 4.6-5.4, so the
   claim's +/-5 % CI is closer to an honest method range than to a sampling CI. It should be labelled that way.
3. Use the wording "apparent / estimated scale of the BMS SoC". This does not establish the cell-rated capacity
   or the usable energy outside the observed SoC window. Generator-side quantities are not involved.

The web was not consulted.
