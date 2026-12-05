"""M833 known-answer tests (analyses/M833_spec.md section 7): planted trend, negative control, planted temperature artifact, leave-last-N day removal, wording ladder."""
import os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT)
for p in (ROOT, os.path.join(ROOT, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import powerfade_window_sens as W

W.MIN_N, W.MIN_DAYS = 40, 10
W.SEEDS = [42, 43]
NB = 400


def frame(slope, cold_jump=0.0, seed=1, ndays=60):
    """3 drives per day; R = 80 + slope * months + 0.3 * (T - 20)-free noise; cold drives (T < 18, the first third of the days is warm, the last third cold) add cold_jump."""
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(ndays):
        date = (pd.Timestamp("2026-05-01") + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
        T = 25.0 - 12.0 * d / ndays + rng.normal(0, 0.3)           # warm to cold, continuous
        for _ in range(3):
            t = d / 30.44
            Tn = T + rng.normal(0, 1.0)
            r = 80.0 + slope * t + (cold_jump * max(18.0 - Tn, 0.0)) + rng.normal(0, 1.0)
            rows.append({"date": date, "_t": t, "T_pack_mean_avg": Tn, W.PC.ICOL: 40.0 + rng.normal(0, 2), W.PC.RCOL: r,
                         "_de": 1.0 + rng.normal(0, 0.02), "_dc": 0.5 + rng.normal(0, 0.01), "_nI": 100.0, "_dur": 200.0, "_fast": float(rng.integers(0, 2))})
    return pd.DataFrame(rows)


# (a) planted trend, warm and cold alike: every full-window and warm-subset cell recovers the slope sign and excludes zero
a = frame(slope=3.0)
full = W.cells(a, NB)
assert all(v["estimable"] and v["plainReading"] == "excludesZero" and 2.0 < v["slope"] < 4.0 for v in full.values()), full
warm = W.cells(a[a["T_pack_mean_avg"] >= 18.0], NB)
assert all(v["estimable"] and v["slope"] > 1.0 for v in warm.values()), warm

# (b) negative control: no trend, no temperature effect: over 10 independent frames the exclusion rate stays near the nominal 5 % (at most 15 % of cells, full window and warm subset)
ex = tot = 0
for sd in range(10, 20):
    b = frame(slope=0.0, seed=sd)
    for sub in (b, b[b["T_pack_mean_avg"] >= 18.0]):
        for v in W.cells(sub, NB).values():
            tot += 1
            ex += v["plainReading"] == "excludesZero"
assert ex / tot <= 0.15, (ex, tot)

# (c) planted artifact: no trend among warm drives, resistance rises only below 18 C and those drives are late: the T term absorbs most of it linearly, the warm subset must not read as a trend
c = frame(slope=0.0, cold_jump=1.5, seed=3)
cw = W.cells(c[c["T_pack_mean_avg"] >= 18.0], NB)
assert all(v["plainReading"] == "includesZero" for v in cw.values()), cw

# (d) leave-last-N removes exactly the N newest eligible days
days = sorted(a["date"].unique())
for n in (0, 1, 7, 20):
    sub = W.leave_last(a, n)
    assert sub["date"].nunique() == len(days) - n and sub["date"].max() == days[len(days) - 1 - n], n
assert len(W.leave_last(a, len(days))) == 0

# support floor: too few drives -> notEstimable, no interval
tiny = a[a["date"].isin(days[:5])]
assert W.cell("E0", tiny, NB) == {"estimable": False, "n": len(tiny), "nDays": 5}

# (a2) the ratio rule and the diagnostics exist on estimable cells
assert all(v["monthsSpan"] > 1 and -1 <= v["corrMonthsT"] <= 1 and v["vifMonths"] is not None for v in full.values())

# (f) every possible input of both ladders selects exactly one sentence, without forbidden words
bad = ("fade rate", "measured", "no degradation.", "proven")
seen_w, seen_l = set(), set()
for kF in range(0, 7):
    for nW in range(0, 7):
        for kW in range(0, nW + 1):
            i_, s_ = W.w_sentence(kF, kW, nW)
            seen_w.add(i_)
            assert s_ and not any(b in s_ for b in bad if b != "no degradation."), s_
            assert "not that there is no degradation" in s_ and "not a fade or degradation rate" in s_
for kF in range(0, 7):
    for nd in (0, 3):
        for ne in (0, 2):
            i_, s_ = W.l_sentence(kF, nd, 24, ne, 5)
            seen_l.add(i_)
            assert s_ and "not a fade or degradation rate" in s_
assert seen_w == {"Wn", "Wp", "WF0", "W0", "W1", "W2"}, seen_w
assert seen_l == {"LF0", "Ln", "L0", "L1"}, seen_l
assert W.w_sentence(6, 0, 6)[0] == "W0" and W.w_sentence(6, 6, 6)[0] == "W2" and W.w_sentence(6, 2, 6)[0] == "W1" and W.w_sentence(0, 3, 6)[0] == "WF0"
assert W.l_sentence(6, 0, 24, 0, 24)[0] == "L0" and W.l_sentence(6, 5, 24, 0, 19)[0] == "L1"

# (g) a notEstimable cell: excluded from the counts, no interval, handled by both ladders
ne = W.cell("E0", tiny, NB)
assert not W.excl(ne) and "ci95" not in ne
assert W.n_excl({"E0": ne, "A0": full["A0"]}) == 1
assert W.w_sentence(6, 0, 5)[0] == "Wp" and W.l_sentence(6, 0, 24, 3, 24)[0] == "Ln"
print("ok")
