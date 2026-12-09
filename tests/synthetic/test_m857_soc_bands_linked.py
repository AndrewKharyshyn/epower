"""M857 known-answer tests (analyses/M857_spec.md Rev 3): constructed drives with known SoC / rpm traces, classes and gaps.
Covers (a) linked urban -> highway pair with known D_XB and D_XB_adj, (b) an XB spanning an EV-only intermediate drive of a third class (two drift terms), (c) an engine-on boundary
(new, censored head event), (d) a broken-drop pair, (e) a linked pair with gap > 24 h, (f) a mechanical receiving drive, (g) known tertile edges, (h) a dominant-class tie, (i) a 2 s vs 1 s segment
at the detector edge, (j) a pair crossing midnight (dayChain block); determinism (seed 42), Bonferroni level, gate A failing on a perturbed socBands, and S.socBands unchanged after the splice."""
import copy, json, os, sys
import numpy as np
import pandas as pd
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, "tools"))
import soc_bands_linked as S
import m850_soc_episodes as M

assert (S.GAP_CAP_H, S.MECH_PP, S.MECH_PP_SENS, S.MATERIAL_PP, S.NB, S.SEED) == (24.0, 0.5, 1.0, 1.0, 4000, 42)
assert (S.FLOOR_EV, S.FLOOR_U, S.EXPL_U) == ((200, 10, 5), (10, 5), (5, 3))
assert abs(S.ALPHA_FAM_E1 - 0.0125) < 1e-12 and S.PERM_P == 0.0125 and (S.NULL_DAYS, S.NULL_MIN) == (30, 20)
# Bonferroni level: 4 classes -> 98.75 % interval = 0.625 / 99.375 percentiles
x = np.arange(1001.0)
assert S.pct(x, 1 - S.ALPHA_FAM_E1) == [float(np.percentile(x, 0.625)), float(np.percentile(x, 99.375))]

# (i) detector edge: a 1 s run is not an event, a 2 s run is; NaN rpm breaks a segment; head / tail censoring
rpm = np.array([0, 0, 500, 0, 0, 500, 500, 0, np.nan, 500, 500, 500])
soc = np.arange(12, dtype=float) + 50
ev = S.detect_events(rpm, soc, 400)
assert [(e[0], e[1]) for e in ev] == [(5, 6), (9, 11)], ev
assert ev[0][2:] == (55.0, 56.0, False, False) and ev[1][2:] == (59.0, 61.0, False, True)
assert S.detect_events(np.array([500.0, 500.0, 0.0]), np.array([70.0, 69, 68]), 400)[0][4:] == (True, False)
assert S.detect_events(np.array([400.0, 400.0]), np.array([1.0, 2.0]), 400) == []                 # strict rule: rpm == 400 is engine off
assert S.detect_events(np.array([]), np.array([]), 400) == []


def mk(rows):
    """rows: dict per drive. Unlisted fields default to a clean included drive."""
    recs = []
    odo = 1000.0
    for r in rows:
        t0 = pd.Timestamp(r["t0"]); t1 = t0 + pd.Timedelta(minutes=r.get("dur", 30))
        recs.append({"file": r["f"], "drive_type": r["cls"], "distance_km": r.get("dist", 10.0), "loggedS": r.get("dur", 30) * 60.0, "ts_full": t0, "te_full": t1,
                     "soc_start": r["s0"], "soc_end": r["s1"], "soc_min": min(r["s0"], r["s1"]) - 1, "soc_max": max(r["s0"], r["s1"]) + 1,
                     "odo_start": odo, "odo_end": odo + r.get("dist", 10.0), "day": t0.strftime("%Y-%m-%d"), "tclass": "warm", "canon": True, "incl": r.get("incl", True),
                     "eonHead": r.get("eh", False), "eonTail": r.get("et", False), "hzStart": r["s0"], "hzEnd": r["s1"]})
        odo += r.get("dist", 10.0)
    return pd.DataFrame(recs)


# chronological drives; the gap before every drive is known
J, SL = 0.96, 0.105
rows = [
    dict(f="d0", cls="urban", t0="2026-01-01 08:00", s0=70.0, s1=60.0),                                   # 0 -> ends 08:30
    dict(f="d1", cls="highway", t0="2026-01-01 08:40", s0=59.0, s1=55.0),                                 # 1 linked to 0 (gap 1/6 h, step -1.0)         (a)
    dict(f="d2", cls="mixed", t0="2026-01-01 09:30", s0=54.0, s1=53.0),                                   # 2 EV-only, linked (gap 20 min after d1 end 09:10)  (b)
    dict(f="d3", cls="urban", t0="2026-01-01 10:20", s0=52.0, s1=48.0),                                   # 3 linked to 2, receives the XB from d1
    dict(f="d4", cls="urban", t0="2026-01-01 11:30", s0=47.0, s1=45.0, eh=True),                          # 4 engine on at the head -> engineOnBoundary, censHead event (c)
    dict(f="d5", cls="urban", t0="2026-01-01 13:00", s0=30.0, s1=28.0),                                   # 5 step -15 -> brokenDrop                       (d)
    dict(f="d6", cls="mixed_highway", t0="2026-01-02 08:00", s0=80.0, s1=75.0),                           # 6 (day 2)
    dict(f="d7", cls="mixed_highway", t0="2026-01-03 14:00", s0=71.0, s1=70.0),                           # 7 gap 30.5 h, linked, over 24 h              (e)
    dict(f="d8", cls="highway", t0="2026-01-03 15:00", s0=69.5, s1=60.0),                                 # 8 linked, first trigger at the start SoC       (f) mechanical
    dict(f="d9", cls="urban", t0="2026-01-03 23:50", s0=59.0, s1=57.0, dur=30),                           # 9 starts 23:50
    dict(f="d10", cls="urban", t0="2026-01-04 00:40", s0=56.0, s1=54.0),                                  # 10 crosses midnight (day 01-04), linked        (j)
]
d = mk(rows)
d["gapPre"] = [np.nan] + [(d["ts_full"].iat[i] - d["te_full"].iat[i - 1]) / pd.Timedelta(hours=1) for i in range(1, len(d))]
P = M.pairs(d)
E = P[P["outcome"] == "eligible"].copy()
assert P["outcome"].tolist()[3] == "engineOnBoundary", P["outcome"].tolist()
exp0 = -(J + SL * E["gap_h"].to_numpy(float))
cfgs = {("outOfDay", 2.0): S.link_config(d, P, E, "outOfDay", 2.0, exp0), ("outOfDay", 1.0): S.link_config(d, P, E, "outOfDay", 1.0, exp0), ("outOfDay", 3.0): S.link_config(d, P, E, "outOfDay", 3.0, exp0)}
cfg = cfgs[("outOfDay", 2.0)]
assert cfg["reason"][4] == "brokenDrop", cfg["reason"]
assert cfg["linked"][[0, 1, 2, 6, 7, 8, 9]].all() and not cfg["linked"][[3, 4, 5]].any(), cfg["linked"]
# (e) over 24 h: dropped from the primary, continuing in all gaps
st, rs, gap = S.drive_status(d, P, cfg, 24.0)
assert list(st[[1, 2, 3]]) == ["continuing"] * 3 and st[4] == "new" and rs[4] == "engineOnBoundary" and rs[5] == "brokenDrop" and st[7] == "over24" and st[6] == "new" and rs[0] == "firstDrive"
assert st[8] == "continuing" and st[9] == "continuing" and st[10] == "continuing"
st_all, _, _ = S.drive_status(d, P, cfg, None)
assert st_all[7] == "continuing"
lk24 = S.primary_links(P, cfg, 24.0); assert not lk24[6] and S.primary_links(P, cfg, None)[6]
eps = M.episodes(d, P, lk24)
assert [0, 1, 2, 3] in eps and [7, 8, 9, 10] in eps and [6] in eps, eps

# events: (row, k, trig, stop, cHead, cTail)
EV = pd.DataFrame([(0, 1, 66.0, 62.0, False, False),
                   (1, 1, 56.0, 58.0, False, False), (1, 2, 54.0, 55.0, False, False),                      # WD in d1: stop 58 -> trigger 54 = 4.0
                   (3, 1, 50.0, 52.0, False, False),
                   (4, 1, 47.0, 46.0, True, False),                                                       # engine on at the first logged second (c)
                   (5, 1, 29.0, 30.0, False, False),
                   (8, 1, 69.5, 68.0, False, False),                                                      # (f) trigger == start SoC -> mechanical
                   (9, 1, 58.0, 59.0, False, False)], columns=["row", "k", "trig", "stop", "cHead", "cTail"])
WD, XB, ncens = S.build_half_cycles(d, P, EV, eps, cfg, False)
# (a) d0 -> d1: stop 62, trigger 56: D_XB = 6.0; gap 1/6 h; expected parked fall = 0.96 + 0.105/6
g01 = float(P["gap_h"][0]); assert abs(g01 - 10 / 60) < 1e-9
x0 = XB[(XB["carry"] == 0) & (XB["recv"] == 1)].iloc[0]
assert x0["cc"] == "urban" and x0["cr"] == "highway" and abs(x0["Draw"] - 6.0) < 1e-12
assert abs(x0["Dadj"] - (6.0 - (J + SL * g01))) < 1e-12 and x0["nInter"] == 0
# (b) d1 -> d3 spans the EV-only d2 (class mixed): two drift terms
x1 = XB[(XB["carry"] == 1) & (XB["recv"] == 3)].iloc[0]
g12, g23 = float(P["gap_h"][1]), float(P["gap_h"][2])
assert x1["nInter"] == 1 and x1["interClasses"] == ["mixed"] and abs(x1["interDistKm"] - 10.0) < 1e-12
assert abs(x1["Draw"] - (55.0 - 50.0)) < 1e-12 and abs(x1["Dadj"] - (5.0 - (J + SL * g12) - (J + SL * g23))) < 1e-12
assert x1["cc"] == "highway" and x1["cr"] == "urban"
# decomposition closes: D_raw = fall in the carrying drive + observed parked fall + fall in the receiving drive
for x in XB.itertuples(index=False):
    assert abs(x.Draw - (x.fallCarry + x.obsParkedFall + x.fallRecv)) < 1e-9 and abs(x.Dadj - (x.fallCarry + x.fallRecv + x.resParked)) < 1e-9
# within-drive half-cycle
assert len(WD) == 1 and abs(WD["D"].iat[0] - 4.0) < 1e-12 and WD["cls"].iat[0] == "highway"
# (c) the engine-on-boundary drive is `new` and its head event is censored: excluded from E1 / E1b in the primary, kept in the sensitivity
T = S.drive_table(d, EV, st, rs, gap, np.zeros(len(d), int), False, 0.5)
assert 4 not in set(T["row"]) and 4 in set(S.drive_table(d, EV, st, rs, gap, np.zeros(len(d), int), True, 0.5)["row"])
Xev = S.event_table(d, EV, st, False)
assert 4 not in set(Xev["row"]) and 4 in set(S.event_table(d, EV, st, True)["row"])
# (f) mechanical: first trigger >= start SoC - 0.5 (d8: 69.5 vs 69.5); d1 (56 vs 59) is not
mech = dict(zip(T["row"], T["mech"]))
assert mech[8] is np.True_ or mech[8] == True            # noqa: E712
assert not mech[1] and not mech[3] and not mech[5]
assert T[T["row"] == 8]["status"].iat[0] == "continuing" and T[T["row"] == 5]["reason"].iat[0] == "brokenDrop" and T[T["row"] == 5]["status"].iat[0] == "new"
# (g) tertile edges: shared, from the non-mechanical population; a value equal to an edge goes to the lower tertile
Tt = pd.DataFrame({"start": [1.0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 99], "mech": [False] * 10 + [True], "status": ["continuing", "new"] * 5 + ["new"]})
ed = S.tertile_edges(Tt)
assert ed == [4.0, 7.0] and abs(ed[0] - np.quantile(np.arange(1.0, 11), 1 / 3)) < 1e-12, ed
assert list(S.assign_tert(Tt, ed)) == [0, 0, 0, 0, 1, 1, 1, 2, 2, 2, -1]            # a value equal to an edge goes to the lower tertile; mechanical = -1
# (h) dominant class: distance, then logged time, then CLASS_ORDER
dd = mk([dict(f="a", cls="urban", t0="2026-02-01 08:00", s0=60, s1=59, dist=5.0, dur=10), dict(f="b", cls="highway", t0="2026-02-01 09:00", s0=60, s1=59, dist=5.0, dur=20)])
assert S.dominant_class(dd, [0, 1]) == "highway"                      # tie in distance -> larger logged time
dd.loc[:, "loggedS"] = 600.0
assert S.dominant_class(dd, [0, 1]) == "urban"                        # tie in both -> CLASS_ORDER (urban first)
dd.loc[1, "distance_km"] = 6.0
assert S.dominant_class(dd, [0, 1]) == "highway"
# (j) a pair crossing midnight is one dayChain block
XBj = XB.copy()
cm = S.day_chain_map(d, P, lk24, XBj)
assert cm["2026-01-03"] == cm["2026-01-04"] and cm["2026-01-01"] != cm["2026-01-02"], cm
assert bool(P["dep"][9] != P["arr"][9])
# E3: cells sum to the eligible count (all gaps) and to the gap-capped count (primary); other-class label for unknown classes
e3 = S.e3_table(d, P, cfgs)
assert e3["allSumOfCells"] == e3["allTotal"] == len(E) and e3["primarySumOfCells"] == e3["primaryTotal"] == int((E["gap_h"] <= 24.0).sum())
assert e3["all"]["urban->highway"]["nPairs"] == 1 and e3["all"]["highway->urban"]["nPairs"] == 1 and e3["primary"].get("mixed_highway->mixed_highway") is None
assert e3["all"]["mixed_highway->mixed_highway"]["nPairs"] == 1
# weighted median agrees with the plain median on unit weights and replicates
v = np.array([3.0, 1.0, 2.0, 10.0])
assert S.wmed(v, np.ones((1, 4), int))[0] == np.median(v) and S.wmed(v, np.array([[2, 0, 1, 1]]))[0] == np.median([3, 3, 2, 10])
# determinism: seed 42, 4000 draws
U1, U2 = S.Univ([["a", "b", "c", "d"]], nb=50), S.Univ([["a", "b", "c", "d"]], nb=50)
assert (U1.W == U2.W).all() and (U1.W.sum(1) == 4).all()
Tp = pd.DataFrame({"cls": ["urban"] * 12, "status": ["continuing", "new"] * 6, "trig": np.arange(12.0), "day": list("aabbccddeeff"), "tclass": ["warm"] * 12})
assert S.perm_null(Tp, nperm=200) == S.perm_null(Tp, nperm=200)
assert S.perm_null(Tp, nperm=50)["urban"]["observed"] == -1.0
# E1 point estimate on a hand-computable table
rowsT = []
for i, (cs, tr, stt) in enumerate([("urban", 60.0, "continuing"), ("urban", 62.0, "continuing"), ("urban", 64.0, "continuing"), ("urban", 61.0, "new"), ("urban", 63.0, "new"), ("urban", 65.0, "new")] * 2):
    rowsT.append((i, cs, stt, "brokenDrop" if stt == "new" else "linked", tr, tr + 5, "d%d" % (i % 6), "warm", 1.0, 0, False, False))
T2 = pd.DataFrame(rowsT, columns=["row", "cls", "status", "reason", "trig", "start", "day", "tclass", "gap", "gstr", "cHead", "mech"])
r1, _ = S.e1_class(T2, "urban", [60.5, 63.5], nb=200)
assert abs(r1["delta1"]["est"] - (62.0 - 63.0)) < 1e-12 and r1["cells"]["continuing"]["nDrives"] == 6 and r1["cells"]["continuing"]["support"] == "exploratory"
assert r1["delta1"]["ci95"] == S.e1_class(T2, "urban", [60.5, 63.5], nb=200)[0]["delta1"]["ci95"]
# gate A: reproduces a stored socBands, fails on a perturbed copy
rows_ev = {"f1": {"events": [(0, 3, 60.0, 61.0, False, False), (5, 8, 62.0, 63.0, False, False), (10, 12, 64.0, 65.0, False, False)]}, "f2": {"events": []}}
rb = S.bands_from_events(rows_ev, {"f1": "urban", "f2": "highway"})
sb = [{"cls": "urban", "phase": "trigger", **rb["urban|trigger"]}, {"cls": "urban", "phase": "stop", **rb["urban|stop"]}]
assert S.gate_a(rb, sb)["pass"] and set(rb) == {"urban|trigger", "urban|stop"} and rb["urban|trigger"]["n"] == 3 and rb["urban|trigger"]["med"] == 62.0
sb2 = copy.deepcopy(sb); sb2[0]["n"] += 1
assert not S.gate_a(rb, sb2)["pass"]
# splice: only the new key and its stamps change; S.socBands is untouched
A = {"socBands": sb, "other": [1, 2], "socEpisodes": {"x": 1}, "_artifactStamps": {"socEpisodes": {"corpusHash": "m", "generatedAt": "t"}}}
A2, changed = S.splice_into(A, {"milestone": "M857", "masterMd5": "abc", "x": 2}, now="2026-01-01T00:00:00+00:00")
assert sorted(changed) == ["_artifactStamps", "socBandsLinked"] and A2["socBands"] == sb and A2["other"] == [1, 2] and A2["_artifactStamps"]["socBandsLinked"]["corpusHash"] == "abc"
assert "socBandsLinked" not in A
# reading mapping pin (Director condition): a cell failing the random-carrier null reads `not distinguishable from random pairing`; falsified iff neither (i) nor (ii)
_rng = np.random.default_rng(1)
def _cell(diff_c, null_c):
    return {"support": "shown", "diffToWD": {"est": diff_c, "boot": _rng.normal(diff_c, 0.5, 4000)}, "realMinusNull": {"est": null_c, "boot": _rng.normal(null_c, 0.5, 4000)}}
_cells = {"urban->urban": _cell(9.5, -0.5), "urban->mixed": _cell(9.5, 8.0), "mixed->urban": _cell(0.2, 0.0)}
_fam = S.e2_family(_cells)
assert _cells["urban->urban"]["reading"] == "not distinguishable from random pairing"
assert _cells["urban->mixed"]["reading"] == "XB deeper" and _cells["mixed->urban"]["reading"] == "not resolved"
assert _fam["m"] == 3 and _fam["nPassFamilyAdjusted"] == 2 and _fam["nPassBothLegs"] == 1 and "nPassFamilyAdjustedLabel" in _fam
_cells2 = {"urban->urban": _cell(9.5, -0.5)}
_f2 = S.e2_family(_cells2); assert _f2["nPassFamilyAdjusted"] == 1 and _f2["nPassBothLegs"] == 0
assert S.verdict_from(False, False, [], [], True) == "falsified" and S.verdict_from(True, False, [], [], True) == "supported" and S.verdict_from(False, True, [], [], True) == "supported"
assert S.verdict_from(False, False, ["urban"], [], True) == "comparator-dependent" and S.verdict_from(False, False, [], [], False) == "not testable"
# ingestion stage: registered once, after m850_refresh and before the stamping stages; the block is regenerated (not carried) at restamp
import restamp_ingest as RI
_st = json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]
_ids = [x["id"] for x in _st]
assert _ids.count("soc_bands_linked") == 1 and _ids.index("m850_refresh") < _ids.index("soc_bands_linked") < _ids.index("stamp_basis") < _ids.index("restamp_ingest")
assert _st[_ids.index("soc_bands_linked")]["cmd"][-2:] == ["tools/soc_bands_linked.py", "--all"] and "arrays:socBandsLinked" in _st[_ids.index("soc_bands_linked")]["writes"]
assert RI.STAMP_POLICY["socBandsLinked"][0] == "regen"
# source encoding rule: every open() in the tool passes encoding (pickle files are binary)
src = open(S.__file__, encoding="utf-8").read()
import re
for m in re.finditer(r"open\(([^)]*)\)", src):
    a = m.group(1)
    assert "encoding=" in a or '"rb"' in a or '"wb"' in a or "'rb'" in a, a
print("test_m857_soc_bands_linked: OK")
