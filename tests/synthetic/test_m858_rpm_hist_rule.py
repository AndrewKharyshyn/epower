"""M858 (analyses/M858_spec.md Rev 3, owner 2026-12-08): the engine RPM occupancy histogram on the one engine On/Off rule. Known answers on a hand-built 1 Hz series (spec section 9): rpm == 400 exactly is engine-off proxy
(bin 0, closed at the rule threshold), 400.5 is the transient bin, out-of-range seconds are in no bin on either convention, NaN is neither binned nor out of range. A second check pins the primary bin-0 assignment to
tools/engine_on_rule.engine_on() (a monkeypatched threshold changes the result) and not to RPM_HIST_EDGES[1]."""
import os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_summary_arrays as C

v = np.array([299, 300, 350, 400, 400.5, 1399, 1400, 2000, 6000, 6000.5, -5, np.nan])
f, fb, fa = C.rpm_hist_bins(v, C.RPM_HIST_FORMER300)
r, rb, ra = C.rpm_hist_bins(v, C.RPM_HIST_RULE400)
assert f.astype(int).tolist() == [1, 5, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], f
assert r.astype(int).tolist() == [4, 2, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], r
assert (fb, fa) == (rb, ra) == (1, 1)                                            # below 0: 1, above 6000: 1; the NaN is neither
assert int(f.sum()) == int(r.sum()) == 9
band = int(((v >= 300) & (v <= 400)).sum())
assert band == 3 and r[0] - f[0] == band == f[1] - r[1]
assert (f[2:] == r[2:]).all()
import engine_on_rule as ER
on = ER.engine_on(v)
assert int(on.sum()) == 6 == int(r[1:].sum()) + ra                                # engine-on seconds = bins 1..12 + N_above
n_valid = int((~np.isnan(v)).sum())
assert n_valid == 11 and int(r[0]) == 4 == n_valid - int(on.sum()) - rb           # bin 0 = valid - engine-on - N_below
# labels: two changed, eleven byte-identical; both parse with the label regex used by the dashboard
assert C.RPM_HIST_LABELS_RULE[:2] == ["0-400 (engine-off proxy)", "400-1400 (transient)"] and C.RPM_HIST_LABELS_RULE[2:] == C.RPM_HIST_LABELS[2:] and len(C.RPM_HIST_LABELS_RULE) == 13
# RPM_HIST_EDGES byte-identical to the former basis (sidecar keys depend on it)
assert C.RPM_HIST_EDGES == [0, 300, 1400, 1475, 1525, 1564, 1614, 1975, 2025, 2100, 2400, 2800, 3200, 6000]

# the bin-0 assignment of the primary calls engine_on() of the rule module the builder imported: moving that threshold moves bin 0, and the edge list is not read for it
mod = C._ER
saved_thr = mod.THRESHOLD_RPM
saved_edges = list(C.RPM_HIST_EDGES)
try:
    mod.THRESHOLD_RPM = 350.0
    r2, _, _ = C.rpm_hist_bins(v, C.RPM_HIST_RULE400)
    assert r2.astype(int).tolist()[:2] == [3, 3], r2                               # off: 299, 300, 350 (strict >); transient: 400, 400.5, 1399
    mod.THRESHOLD_RPM = saved_thr
    C.RPM_HIST_EDGES[1] = 350                                                      # editing the former edge does not move the rule400 bin 0 ...
    r3, _, _ = C.rpm_hist_bins(v, C.RPM_HIST_RULE400)
    assert r3.astype(int).tolist() == r.astype(int).tolist(), r3
finally:
    mod.THRESHOLD_RPM = saved_thr
    C.RPM_HIST_EDGES[:] = saved_edges
assert C.RPM_HIST_EDGES[1] == 300
# language rule M858 (spec section 8): the OLD wording is flagged, the new one-rule wording trips neither M858 nor M541 nor M522
import language_gate as G
rules = {r.rid: r for r in G.RULES}
R8 = rules["M858-rpm-distribution-one-rule"]
for t in ("Basis of these bars: stored occupancy bins, rpm ≥ 300 (bin 0 = below 300 rpm), in every cohort and in Compare.", "Two bases are used.", "The stored-bin basis starts at 300 rpm (116.5 h).",
          "The cohort and compare views use the stored-bin basis.", "It is reported separately and is not counted as engine-off time.", "RPM time distribution (%, stored bins, rpm ≥ 300 basis above bin 0)",
          "the stored occupancy histogram keeps its bin edges (bin 0 = below 300 rpm); only the engine-on blocks moved to rpm > 400", "on the earlier rpm ≥ 300 basis the share is 60.1%",
          "low-occupancy 300-1400 rpm band", "0-300 (below the band)", "a dedicated <300 rpm bucket"):
    assert R8.hits(t), t
for t in ("Engine on = logged rpm > 400 on the 1 Hz grid, the one project rule; bin 0 is the engine-off proxy (rpm <= 400). The low-rpm rotation band (logged rpm 300-400) lies inside the engine-off proxy by rule; rpm alone cannot say whether those seconds are fuelled.",
          "Engine-off proxy (rpm <= 400, bin 0) 58% of all gridded time", "low-occupancy 400-1400 rpm band (3.6 % of engine-on time (rpm > 400, 1 Hz grid), descriptive, no interval)", "0-400 (engine-off proxy)", "400-1400 (transient)"):
    for rid in ("M858-rpm-distribution-one-rule", "M541-engine-on-label", "M522-band-occupancy"):
        assert not rules[rid].hits(t), (rid, t)
print("test_m858_rpm_hist_rule: ok")
