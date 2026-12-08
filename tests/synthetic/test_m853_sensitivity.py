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
    assert table(base, (7.0, 18.0)) == {"cold": [1, 2, 3, 11, 12], "shoulder": [4, 5, 9, 10], "warm": [6, 7, 8]}                   # May and September become shoulder
    assert table([x - 1.1 for x in base]) == {"cold": [1, 2, 3, 11, 12], "shoulder": [4, 5, 9, 10], "warm": [6, 7, 8]}               # V5: the same assignment as V2 on these means
    assert table([x + 1.1 for x in base])["warm"] == [5, 6, 7, 8, 9] and 4 in table([x + 1.1 for x in base])["shoulder"]


def test_v1_withdrawn_and_no_1991_2020_basis():
    assert "V1" not in [n for n, _ in SV.VARIANTS]
    assert not hasattr(SV, "NORMAL")
    assert not os.path.exists(os.path.join(ROOT, "analyses", "M853_kyiv_normal_1991_2020.json"))


def test_move_rule():
    v0 = {"mix": {"exactPct": {"city": 50.0, "mixed": 10.0, "highway": 40.0}}, "annual": {"km": {"point": 1000.0}, "fce": {"point": 100.0}}, "stressIndex": {"mid": 1.3}}
    v = {"mix": {"exactPct": {"city": 56.0, "mixed": 9.0, "highway": 35.0}}, "annual": {"km": {"point": 1099.0}, "fce": {"point": 111.0}}, "stressIndex": {"mid": 1.3}}
    m = SV.moves(v0, v)
    assert [x["class"] for x in m["mixClassesMoved"]] == ["city"] and m["methodDisagreement"] is True      # city +6 pp moves, highway -5.0 pp does not (strict)
    assert [x["quantity"] for x in m["annualMoved"]] == ["fce"]                       # +9.9 % does not move, +11 % does
    same = SV.moves(v0, v0)
    assert same["mixClassesMoved"] == [] and same["annualMoved"] == [] and same["methodDisagreement"] is False


def test_threshold_defaults_unchanged():
    assert AM.season_of(5.0) == "cold" and AM.season_of(15.0) == "warm" and AM.season_of(10.0) == "shoulder"
    assert AM.season_of(5.0, 7.0, 18.0) == "cold" and AM.season_of(16.0, 7.0, 18.0) == "shoulder"


def test_stress_move_threshold_and_escalation():
    base = {"mix": {"exactPct": {"city": 50.0, "mixed": 10.0, "highway": 40.0}}, "annual": {"km": {"point": 1000.0}}, "stressIndex": {"mid": 1.30}}
    near = {"mix": base["mix"], "annual": {"km": {"point": 1000.0}}, "stressIndex": {"mid": 1.34}}
    far = {"mix": base["mix"], "annual": {"km": {"point": 1000.0}}, "stressIndex": {"mid": 1.36}}
    assert SV.moves(base, near)["stressMoved"] is False and SV.moves(base, far)["stressMoved"] is True
    m = SV.moves(base, far)
    assert m["anyMove"] is True and m["escalate"] is True and SV.moves(base, near)["escalate"] is False


def test_headline_bracket_invariant_to_season_assignment():
    import pandas as pd
    def synth(month, km):
        rows = []
        for d in range(1, 13):
            for j, (t, k) in enumerate(km.items()):
                rows.append({"file": f"{month}{d}{j}.csv", "date": f"2026-{month:02d}-{d:02d}", "drive_type": t, "distance_km": k / 12.0, "ens_outlier_v2": False})
        return pd.DataFrame(rows)
    sc = pd.concat([synth(6, {"urban": 700, "highway": 300}), synth(7, {"urban": 200, "highway": 800}), synth(11, {"urban": 900, "highway": 100})])
    base = AM.kyiv_monthly_means()
    a = AM.build(sc, a1_means=base)
    b = AM.build(sc, a1_means=[x + 3.0 for x in base])                    # a different season assignment, same supported months
    c = AM.build(sc, a1_means=base, thresholds=(7.0, 18.0))
    assert a["allYear"]["bracketPct"] == b["allYear"]["bracketPct"] == c["allYear"]["bracketPct"]
    assert a["a1"]["seasonOfMonth"] != b["a1"]["seasonOfMonth"] or a["a1"]["seasonOfMonth"] != c["a1"]["seasonOfMonth"]


def test_variants_registered_and_old_table_found():
    assert [n for n, _ in SV.VARIANTS] == ["V0", "V2", "V3", "V4", "V5", "V6", "V7", "V8"]
    old = SV.old_user_table()
    assert len(old) == 12 and abs(old[0] - (-3.2)) < 1e-9 and abs(old[8] - 15.1) < 1e-9


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m853_sensitivity ({n} tests)")
