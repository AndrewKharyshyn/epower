"""M853 known-answer tests (synthetic inputs only): the registered season tables, the move rule and the stored official normal."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import allyear_mix as AM
import allyear_sensitivity as SV


def table(means, thr=None):
    s = AM.month_seasons(means, *(thr or (AM.COLD_MAX, AM.WARM_MIN)))
    return {k: [m for m in range(1, 13) if s[m] == k] for k in AM.SEASONS}


def test_registered_season_tables():
    base = AM.kyiv_monthly_means()
    assert table(base) == {"cold": [1, 2, 3, 11, 12], "shoulder": [4, 10], "warm": [5, 6, 7, 8, 9]}
    normal = json.load(open(SV.NORMAL, encoding="utf-8"))["monthlyNormalC"]
    assert len(normal) == 12 and table(normal) == {"cold": [1, 2, 3, 11, 12], "shoulder": [4, 9, 10], "warm": [5, 6, 7, 8]}      # September 14.9 C falls to shoulder
    assert table(base, (7.0, 18.0)) == {"cold": [1, 2, 3, 11, 12], "shoulder": [4, 5, 9, 10], "warm": [6, 7, 8]}                   # May and September become shoulder


def test_normal_file_matches_the_stored_series_within_rounding():
    import pandas as pd
    d = pd.read_csv(AM.KYIV, encoding="utf-8", na_values=["MISSING"])
    sub = d[(d["year"] >= 1991) & (d["year"] <= 2020)]
    cols = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
    n = json.load(open(SV.NORMAL, encoding="utf-8"))["monthlyNormalC"]
    assert max(abs(float(sub[c].mean()) - n[i]) for i, c in enumerate(cols)) < 0.07


def test_move_rule():
    v0 = {"mix": {"exactPct": {"city": 50.0, "mixed": 10.0, "highway": 40.0}}, "annual": {"km": {"point": 1000.0}, "fce": {"point": 100.0}}}
    v = {"mix": {"exactPct": {"city": 56.0, "mixed": 9.0, "highway": 35.0}}, "annual": {"km": {"point": 1099.0}, "fce": {"point": 111.0}}}
    m = SV.moves(v0, v)
    assert [x["class"] for x in m["mixClassesMoved"]] == ["city"] and m["methodDisagreement"] is True      # city +6 pp moves, highway -5.0 pp does not (strict)
    assert [x["quantity"] for x in m["annualMoved"]] == ["fce"]                       # +9.9 % does not move, +11 % does
    same = SV.moves(v0, v0)
    assert same["mixClassesMoved"] == [] and same["annualMoved"] == [] and same["methodDisagreement"] is False


def test_threshold_defaults_unchanged():
    assert AM.season_of(5.0) == "cold" and AM.season_of(15.0) == "warm" and AM.season_of(10.0) == "shoulder"
    assert AM.season_of(5.0, 7.0, 18.0) == "cold" and AM.season_of(16.0, 7.0, 18.0) == "shoulder"


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m853_sensitivity ({n} tests)")
