"""M1036 known-answer test: half-width, 80 % power slope and monitoring window."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
import compute_summary_arrays as C


def main():
    r = C._powerfade_precision(0.0, 2.0, 120.0, 10.0)          # half-width 1
    e80 = (1.95996 + 0.84162) / 1.95996
    assert r["ciHalfWidthMohmPerMo"] == 1.0 and r["slope80MohmPerMo"] == round(e80, 3) and r["ciHalfWidthPctPerYr"] == 10.0
    row = r["detectionHorizon"][3]                              # +50 % over 10 years of 120 mOhm = 0.5 mOhm per month
    assert row["slopeMohmPerMo"] == 0.5 and row["reqWindowMo80"] == round(10.0 * (e80 / 0.5) ** (2.0 / 3.0), 1) and row["reaches80Now"] is False
    assert C._powerfade_precision(0.0, 0.2, 120.0, 10.0)["detectionHorizon"][3]["reaches80Now"] is True
    print("PASS test_m1036_precision")


if __name__ == "__main__":
    main()
