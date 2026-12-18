"""M904 known-answer tests (analyses/M904_spec.md Rev 2): the DST-aware pair join of the heat-soak gap sensitivity.
A synthetic pair across the 25 Oct 2026 clock change (Europe/Kyiv, fall back 04:00 EEST -> 03:00 EET) has a naive gap 1 h SHORT of the UTC gap: under the UTC join it matches the cloud gap row, under the naive test it is a gap_mismatch.
Also: an endpoint in the repeated hour STOPs, a pair that does not cross a change is unaffected, row order and the naive gapH survive the helper, and the source of join_classes / build_pairs equals its pre-M904 sha256
(their text is hashed into the heatsoak_delta stamp and reused by other tools). No raw files needed."""
import hashlib, inspect, json, os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import heatsoak_gap_sensitivity as H

PRE_M904 = {"build_pairs": "f3cd1223b57f4d538be76c3993fc898d960399413249f1120b5f454053a89097", "join_classes": "b2f81372db3d3648509f58c5e8a2d59170d3f279e33b913d863f56fa0814e171"}
for fn, want in PRE_M904.items():
    assert hashlib.sha256(inspect.getsource(getattr(H, fn)).encode()).hexdigest() == want, fn + " source changed (M904 must not edit it)"

# drives: a ends 17 Oct 23:10 (EEST), b starts 1 Nov 14:30 (EET): naive gap 351.333 h, true elapsed 352.333 h; c / e on the same summer day (no change crossed)
T = pd.Timestamp
d = pd.DataFrame({"file": ["a", "b", "c", "e"],
                  "ts_full": [T("2026-10-17 22:00"), T("2026-11-01 14:30"), T("2026-06-01 08:00"), T("2026-06-01 11:00")],
                  "te_full": [T("2026-10-17 23:10"), T("2026-11-01 15:30"), T("2026-06-01 09:00"), T("2026-06-01 12:00")]})
pf = pd.DataFrame({"prev": ["a", "c"], "next": ["b", "e"], "gapH": [(T("2026-11-01 14:30") - T("2026-10-17 23:10")).total_seconds() / 3600, 2.0]})
assert abs(pf["gapH"].iloc[0] - 351.3333333) < 1e-6
gu = H.utc_gap_hours(pf, d)
assert abs(gu[0] - 352.3333333) < 1e-6 and abs(gu[1] - 2.0) < 1e-9          # 25 Oct fall-back adds one real hour; the summer pair is unchanged
gaps = pd.DataFrame({"prev": ["a", "c"], "next": ["b", "e"], "gap_h": [352.333, 2.0], "class": ["driving_observed", "stationary_consistent"], "moved_km": [505.7, 0.0], "last_move_to_next_h": [22.0, 0.0]})

mn, rn = H.join_classes(pf, gaps)                                              # naive test: the DST pair mismatches
assert list(mn["reason"]) == ["gap_mismatch", ""] and list(mn["set"]) == ["X", "S"] and rn["gap_mismatch"] == 1
mu, ru = H.join_classes_utc(pf, d, gaps)                                       # UTC test: it matches and becomes class D
assert list(mu["reason"]) == ["", ""] and list(mu["set"]) == ["D", "S"] and ru["gap_mismatch"] == 0 and ru["matched"] == 2
assert list(mu["prev"]) == ["a", "c"] and list(mu["next"]) == ["b", "e"]
assert np.allclose(mu["gapH"].to_numpy(float), pf["gapH"].to_numpy(float)), "the naive gapH (published pairing, bin variable) must be restored"
assert ru["joinGap"] == "utc" and ru["ambiguousEndpoints"] == 0
assert ru["utcGapDiffPairs"] == [{"prev": "a", "next": "b", "gapNaiveH": 351.333, "gapUtcH": 352.333}]       # R5: exactly the one pair differs by more than the tolerance
assert pf["gapH"].iloc[0] == 351.3333333333333 or abs(pf["gapH"].iloc[0] - 351.3333333333333) < 1e-9          # the input table is not mutated

# an endpoint in the repeated hour (03:30 on 25 Oct 2026 occurs twice) STOPs; so does a non-existent hour (03:30 on 29 Mar 2026)
for stamp in ("2026-10-25 03:30", "2026-03-29 03:30"):
    d2 = d.copy()
    d2.loc[d2["file"] == "a", "te_full"] = T(stamp)
    try:
        H.utc_gap_hours(pf, d2)
        raise SystemExit("an ambiguous / non-existent local time must stop: " + stamp)
    except H.Stop as e:
        assert "ambiguous or non-existent" in str(e)
try:
    H.utc_gap_hours(pf, pd.concat([d, d.iloc[:1]]))
    raise SystemExit("a duplicated drive file must stop")
except H.Stop:
    pass

# CLI flag exists with the right default
import argparse
src = inspect.getsource(H.main)
assert '"--join-gap"' in src and 'default="utc"' in src and 'choices=("utc", "naive")' in src

# committed payload (Director condition, M904): the carried decimation-bracket leaves are byte-unchanged and the M887 leaf carries its basis label; the re-spliced blocks changed only in the 24 h+ cells
A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
hh = lambda o: hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
# M912: the three heat-soak decimation leaves were recomputed on the 878-drive master (M904 had pinned their byte hashes as unchanged); they now carry the live master MD5 in their own basis
_live = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
# M919: these leaves are carried sensitivities on the M912 basis (recomputed only by their own *_decimation.py, never at ingestion), so after a later ingestion or a re-issue they keep the M912 master MD5; they must agree with each other and be either the live master or the M912 registered master (the M919 SoC re-issue changes no heat-soak input)
_M912_MASTER = "68d1189870cf86c8155ce248af29a465"
_bm = {A[k]["decimationBracket"]["basis"]["masterMd5"] for k in ("heatSoakGapSensitivity", "heatSoakDelta", "heatSoakCarryover")}
assert len(_bm) == 1 and _bm <= {_live, _M912_MASTER}, "M912: the three bracket leaves must carry one master MD5, the live one or the M912 registered one"
assert "recomputed at M912" in A["heatSoakGapSensitivity"]["notes"]["decimationBracket"]
assert __import__("re").fullmatch(r"M\d+", A["heatSoakGapSensitivity"]["staleness"]["refreshedAt"]) and "UTC (DST-aware" in A["heatSoakGapSensitivity"]["notes"]["join"]
print("OK test_m904_dst_join: UTC gap known answers, DST pair joins only under utc, ambiguous hour STOPs, naive gapH restored, join_classes / build_pairs source unchanged")
