"""M1023 known-answer tests (spec analyses/M1023_spec.md): bands, shares, shifts, gaps, reverse, scale invariance, buffer swing, reading rule."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np

import buffer_timescale as B


def main():
    rg = np.random.default_rng(1)
    n = 3600
    t = np.arange(n)
    slow = 10 * np.sin(2 * np.pi * t / 1200)
    fast = rg.normal(0, 5, n // 5).repeat(5)
    demand = slow + fast

    # battery carries the fast part only: share near 1 short, near 0 long
    s = B.shares(B.band_sums(demand, fast))
    assert s["5-15 s"]["share"] > 0.95 and abs(s["600-1800 s"]["share"]) < 0.15, s
    assert all(v["share"] == 0 for v in B.shares(B.band_sums(demand, np.zeros(n))).values())
    c, ratio = B.contrast(B.band_sums(demand, fast))
    assert c > 0.8 and ratio < 0.2
    c10, ratio10 = B.contrast(B.band_sums(10 * demand, fast))                     # unknown scale: same sign, same ratio
    assert c10 > 0 and abs(ratio10 - ratio) < 1e-9

    # bands nest: their sum rebuilds the series about its 1800 s block mean, and they are orthogonal
    bands = [B.block_mean(demand, a) - B.block_mean(demand, b) for a, b in zip(B.SCALES[:-1], B.SCALES[1:])]
    assert np.allclose(sum(bands), B.block_mean(demand, 5) - B.block_mean(demand, 1800))
    assert all(abs(bands[i] @ bands[j]) < 1e-6 for i in range(len(bands)) for j in range(i))

    # a planted 2 s battery delay distorts the shortest band; shifting by 2 s restores it, shifting the other way (4 s in all) lowers it
    late = np.concatenate([fast[:2], fast[:-2]])
    got = {sh: B.shares(B.segment_sums(demand, late, sh)[0])["5-15 s"]["share"] for sh in (-2, 0, 2)}
    assert abs(got[2] - 1) < 0.05 and got[-2] < got[2] - 0.1 and abs(got[0] - 1) > 0.1, got

    # gaps split segments; unequal polling changes the hold cap
    ok = np.ones(100, bool)
    ok[40:43] = False
    assert B.segments(ok) == [(0, 40), (43, 100)]
    g = B.to_grid(np.array([0.0, 1.0, 2.0, 10.0]), np.array([1.0, 2.0, 3.0, 4.0]), np.arange(12.0))
    assert g[5] == 3.0 and np.isnan(g[6]) and g[10] == 4.0
    assert B.hold_cap(np.arange(0, 100, 5.0)) == 10.0

    # reverse flips the sign; braking is multiplied by efficiency, driving divided
    d = B.demand(np.array([100.0, -100.0, 100.0]), np.array([36.0, 36.0, 36.0]), np.array([False, False, True]))
    assert np.allclose(d, [1.0 / 0.9, -0.9, -0.9])

    # sinusoid swing with the moving-mean attenuation
    p, tau, amp, period = 20.0 * np.sin(2 * np.pi * np.arange(4200) / 200.0), 100, 20.0, 200.0
    gain = np.sin(np.pi * tau / period) / (tau * np.sin(np.pi / period))
    assert abs(B.buffer_swing_wh(p, tau) - (1 - gain) * amp * period / np.pi / 3.6) < 3.0

    # reading rule
    blk = lambda lo, hi, lv=1.0: {"supported": True, "ci95": {"contrast": [lo, hi]}, "_levels": {b: lv for b in B.BANDS}}
    assert B.reading(blk(0.1, 0.2), {"shift+1": blk(0.1, 0.2)})["verdict"] == "consistent with buffering"
    assert B.reading(blk(0.1, 0.2), {"actualTorque": blk(-0.1, 0.2)})["verdict"] == "not established"
    assert B.reading(blk(-0.2, -0.1), {})["verdict"] == "opposite"
    assert B.reading(blk(0.1, 0.2), {"shift+1": blk(0.1, 0.2, 1.3)})["verdict"] == "not established"
    assert B.reading({"supported": False}, {})["verdict"] == "not established"
    print("PASS test_m1023_buffer_timescale")


if __name__ == "__main__":
    main()
