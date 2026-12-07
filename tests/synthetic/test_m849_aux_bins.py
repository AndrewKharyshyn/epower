"""M849 D1 known-answer tests (analyses/M849_spec.md Rev 2 / 2.1): sub-zero aux-load bins, day-clustered interval, support flag, omitted-bin accounting, profile, control switch."""
import os, sys
import numpy as np, pandas as pd
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO)
import compute_summary_arrays as C

# edges and labels fixed before any result
assert C._AUX_EDGES == [-5, 0, 5, 10, 15, 20, 25, 30]
assert C._AUX_EDGES_M623 == [5, 10, 15, 20, 25, 30]
assert C._aux_bin_labels(C._AUX_EDGES_M623) == ['<5', '5-10', '10-15', '15-20', '20-25', '25-30', '>=30']

# interval: constant values give a degenerate interval; < 5 days gives None; deterministic (seed 42)
v = np.array([1.0] * 12); d = np.array(['2026-06-%02d' % (1 + i % 6) for i in range(12)])
assert C._aux_bin_ci(v, d) == [1.0, 1.0]
assert C._aux_bin_ci(v[:8], np.array(['2026-06-%02d' % (1 + i % 4) for i in range(8)])) is None
r = np.random.default_rng(3).normal(1.2, 0.3, 40); dd = np.array(['2026-07-%02d' % (1 + i % 10) for i in range(40)])
a, b = C._aux_bin_ci(r, dd), C._aux_bin_ci(r, dd)
assert a == b and a[0] < np.median(r) < a[1], (a, np.median(r))

# end to end: a sub-zero bin with 4 drives is omitted and listed, a bin of 12 drives on 6 days is supported, 8 drives on 8 days is reported but exploratory
rows, amb = [], {}
def add(n, a0, base, ndays, tag):
    for i in range(n):
        f = '%s%02d.csv' % (tag, i); rows.append({'file': f, 'standstill_draw_kw': base + 0.01 * i, 'date': '2026-06-%02d' % (1 + i % ndays)}); amb[f] = [a0]
add(4, -8.0, 1.5, 2, 'a'); add(8, -2.0, 1.4, 8, 'b'); add(12, 2.0, 1.3, 6, 'c'); add(30, 22.0, 1.0, 12, 'd')
blk = C._aux_load_ambient(pd.DataFrame(rows), ambient_by_drive=amb)
by = {x['ambientBinC']: x for x in blk['byAmbientBin']}
assert list(by) == ['-5 to 0', '0-5', '20-25'], list(by)
assert blk['omittedBelowReportingMinimum'] == [{'ambientBinC': '<-5', 'n': 4, 'nDays': 2}], blk['omittedBelowReportingMinimum']
assert by['-5 to 0']['supported'] is False and by['0-5']['supported'] is True and by['20-25']['supported'] is True
assert by['0-5']['ci95Kw'] and by['0-5']['ci95Kw'][0] <= by['0-5']['medianKw'] <= by['0-5']['ci95Kw'][1]
assert blk['slopeIsSensitivity'] is True and 'profile' in blk and 'binning' in blk
assert blk['profile'] is None            # fewer than three supported bins: no profile is claimed

# control switch reproduces the pre-M849 structure (no new leaves, old edges)
sv = (C._AUX_EDGES, C._AUX_M849_OFF)
try:
    C._AUX_EDGES, C._AUX_M849_OFF = C._AUX_EDGES_M623, True
    ctl = C._aux_load_ambient(pd.DataFrame(rows), ambient_by_drive=amb)
finally:
    C._AUX_EDGES, C._AUX_M849_OFF = sv
assert all('ci95Kw' not in x for x in ctl['byAmbientBin']) and 'profile' not in ctl and [x['ambientBinC'] for x in ctl['byAmbientBin']][0] == '<5'
print("PASS test_m849_aux_bins")
