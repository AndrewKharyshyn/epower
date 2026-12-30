"""M856 (analyses/M856_spec.md Rev 3, section 12 test 1): known-answer tests of the compiled regen column. The compiled cell of a synthetic two-cadence population equals an INDEPENDENT numpy
re-implementation exactly (point, n, drives, days, status; interval pinned to the documented RNG protocol), a two-cadence day is ONE cluster, support floors at the edges, envelope identity,
reconciliation, mix weight, the cadence-weighted sensitivity and F7 at 39.9 / 40.1 pp. Every file access passes encoding utf-8."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import regen_v2 as R
import regen_v2_agg as G
import regen_compiled as RC

KF = R.KE_FACTOR
MASS = None


def make(spec):
    """spec: list of dicts {day, cad ('fast'|'slow'), n (strict intervals), dv2, ch (charge kWh per interval)}; one drive per entry. Returns (T, dm). All drives 'urban' (one assumed mass)."""
    rows, drive = [], []
    dm_rows = []
    for i, s in enumerate(spec):
        dm_rows.append({"file": "d%03d.csv" % i, "date": s["day"], "drive_type": "urban", "ev_rpm_dt_med_s": 0.5 if s["cad"] == "fast" else 2.0})
        for k in range(s["n"]):
            rows.append((i, s["dv2"], s["ch"], s.get("soc", 60.0), s.get("tp", 25.0)))
    a = np.array(rows, float)
    n = len(a)
    T = {"drive": a[:, 0].astype(int), "iv_dv2": a[:, 1], "iv_charge": a[:, 2], "iv_chargeOff": a[:, 2] * 0.0, "iv_soc": a[:, 3], "iv_tpack": a[:, 4], "iv_trimmed": np.zeros(n, bool), "iv_plateau": np.zeros(n, bool),
         "iv_dt": np.ones(n), "iv_nprobe": np.full(n, 4)}
    return T, pd.DataFrame(dm_rows)


def indep(spec, ids):
    """independent numpy ratio of sums for a set of drive indices"""
    from compute_summary_arrays import _mass_for_drive
    m = _mass_for_drive("urban", "x")
    c = sum(spec[i]["n"] * spec[i]["ch"] for i in ids); k = sum(spec[i]["n"] * KF * m * spec[i]["dv2"] for i in ids)
    return 100.0 * c / k, c, k


def indep_ci(spec, ids, B=4000):
    """documented RNG protocol: union-day multinomial counts from default_rng(42).integers(0, D, (B, D)), days sorted ascending, percentile 2.5 / 97.5 of the finite draws"""
    from compute_summary_arrays import _mass_for_drive
    m = _mass_for_drive("urban", "x")
    days = sorted({spec[i]["day"] for i in ids}); D = len(days)
    C = np.zeros(D); Kx = np.zeros(D)
    for i in ids:
        j = days.index(spec[i]["day"]); C[j] += spec[i]["n"] * spec[i]["ch"]; Kx[j] += spec[i]["n"] * KF * m * spec[i]["dv2"]
    idx = np.random.default_rng(42).integers(0, D, (B, D))
    cnt = np.stack([np.bincount(r, minlength=D) for r in idx]).astype(float)
    num, den = cnt @ C, cnt @ Kx
    dr = np.where(den > 0, 100.0 * num / np.where(den > 0, den, 1.0), np.nan)
    f = np.isfinite(dr)
    return [round(float(np.percentile(dr[f], 2.5)), 2), round(float(np.percentile(dr[f], 97.5)), 2)]


def union_cell(spec, mask_ids):
    T, dm = make(spec)
    m = np.zeros(len(dm), bool); m[list(mask_ids)] = True
    co = G.Cohort(T, dm, m, "t")
    mats, labels = co.mats("all")
    return co, co.cell_block("all", co.sel["allSoc"], mats, labels)["all"]


days = ["2026-01-%02d" % d for d in range(1, 13)]
# population: fast on days 1-6 (6 drives), slow on days 4-9 (6 drives): days 4-6 are shared (two-cadence days)
spec = [{"day": days[i], "cad": "fast", "n": 40, "dv2": 900.0 + 40 * i, "ch": 0.0009 + 0.00005 * i} for i in range(6)] + \
       [{"day": days[3 + i], "cad": "slow", "n": 40, "dv2": 1100.0 + 25 * i, "ch": 0.0011 + 0.00002 * i} for i in range(6)]
fast, slow = list(range(6)), list(range(6, 12))
co_u, cu = union_cell(spec, fast + slow)
eff, c_, k_ = indep(spec, fast + slow)
assert abs(cu["eff"] - round(eff, 2)) < 1e-9, (cu["eff"], eff)
assert cu["n"] == 480 and cu["drives"] == 12 and cu["days"] == 9 and cu["status"] == "supported", cu
assert cu["ci95"] == indep_ci(spec, fast + slow), (cu["ci95"], indep_ci(spec, fast + slow))
assert co_u.D == 9 and len(set(co_u.days)) == 9

# one-cluster rule: counting a two-cadence day as two clusters (sum of the two group day sets) changes the interval
co_f, cf = union_cell(spec, fast); co_s, cs = union_cell(spec, slow)
assert co_f.D + co_s.D == 12 and co_u.D == 9
def two_cluster_ci():
    from compute_summary_arrays import _mass_for_drive
    m = _mass_for_drive("urban", "x")
    units = [(spec[i]["day"] + "|" + spec[i]["cad"], i) for i in fast + slow]; keys = sorted({u for u, _ in units}); D = len(keys)
    C = np.zeros(D); Kx = np.zeros(D)
    for u, i in units:
        j = keys.index(u); C[j] += spec[i]["n"] * spec[i]["ch"]; Kx[j] += spec[i]["n"] * KF * m * spec[i]["dv2"]
    idx = np.random.default_rng(42).integers(0, D, (4000, D)); cnt = np.stack([np.bincount(r, minlength=D) for r in idx]).astype(float)
    dr = 100.0 * (cnt @ C) / (cnt @ Kx)
    return [round(float(np.percentile(dr, 2.5)), 2), round(float(np.percentile(dr, 97.5)), 2)]
assert two_cluster_ci() != cu["ci95"], "a two-cluster count must change the interval"

# envelope identity and reconciliation and mix weight (exact)
assert RC.in_envelope(cu["eff"], cf["eff"], cs["eff"], tol=0.01)
fk, sk = cf["_ke"], cs["_ke"]
assert abs(cu["_ke"] - (fk + sk)) < 1e-12 and abs(cu["_ch"] - (cf["_ch"] + cs["_ch"])) < 1e-12
w = RC.ke_share(fk, sk) / 100.0
assert abs(cu["eff"] - (w * cf["eff"] + (1 - w) * cs["eff"])) < 0.02          # rounding of the displayed group values only
assert RC.in_envelope(5.0, 4.0, None) is False and RC.in_envelope(None, None, None) is True and RC.envelope_position(2.0, 1.0, 3.0) == 0.5 and RC.envelope_position(2.0, 1.0, 1.0) is None

# support floors at the edges (strict intervals 199 / 200, drives 9 / 10, days 4 / 5; CI suppressed at 4 days)
def one(n_per, drives, ndays):
    sp = [{"day": days[i % ndays], "cad": "fast" if i % 2 == 0 else "slow", "n": n_per, "dv2": 1000.0, "ch": 0.001} for i in range(drives)]
    co, c = union_cell(sp, range(drives))
    import regen_display as RD
    return c, RD.cell(c)
c, _ = one(1, 199, 10);  assert c["n"] == 199 and c["status"] == "thin"
c, _ = one(1, 200, 10);  assert c["n"] == 200 and c["status"] == "supported" and c["drives"] == 200
c, _ = one(30, 9, 9);    assert c["drives"] == 9 and c["status"] == "thin"
c, _ = one(30, 10, 9);   assert c["drives"] == 10 and c["status"] == "supported"
c, _ = one(30, 10, 4);   assert c["days"] == 4 and c["status"] == "thin"
c, r = one(30, 10, 5);   assert c["days"] == 5 and c["status"] == "supported" and r.get("ciSuppressed") is None
c, r = one(30, 12, 4);   assert r.get("ciSuppressed") == "days<5" and r["ci95"] is None

# cadence-weighted sensitivity: fixed w, null where a stratum is not estimable
assert abs(RC.cw_point(0.25, 10.0, 20.0) - 17.5) < 1e-12
# F7 at 39.9 / 40.1 pp (strictly more than 40)
assert RC.f7_flag([10.0, 49.9]) is False and RC.f7_flag([10.0, 50.1]) is True and RC.f7_flag([10.0, 50.0]) is False and RC.f7_flag([30.0]) is False
# F1 rule: outside the envelope of the two strata bars by more than max(1.0 pp, bNat sum); not evaluable with one stratum bar
assert RC.f1_bar(5.1, [(3.0, 0.2), (4.0, 0.2)]) is True and RC.f1_bar(4.9, [(3.0, 0.2), (4.0, 0.2)]) is False and RC.f1_bar(5.0, [(3.0, 1.0), (4.0, 1.0)]) is False and RC.f1_bar(5.0, [(3.0, None)]) is None
# F2 flag and criteria
assert RC.f2_flag("supported", "thin", "thin") is True and RC.f2_flag("supported", "supported", "thin") is False and RC.f2_flag("thin", "thin", "thin") is False
assert RC.f2_criteria("thin", "thin", 50.0, False, False, "warm")["eligible"] is True
assert RC.f2_criteria("thin", "empty", 50.0, False, False, "warm")["eligible"] is False and RC.f2_criteria("thin", "thin", 9.9, False, False, "warm")["eligible"] is False
assert RC.f2_criteria("thin", "thin", 50.0, True, False, "warm")["eligible"] is False and RC.f2_criteria("thin", "thin", 50.0, False, False, "cold")["eligible"] is False
# O7 / Director ruling as data (tools/m856_o7.py): shown only if ruled, still eligible, not re-qualified after an automatic hold, signature unchanged
import m856_o7 as O7
sh = {"a", "b", "c"}
assert O7.decide("a", True, sh, None, {"F7": False})["shown"] is True
assert O7.decide("z", True, sh, None, {"F7": False})["shown"] is False                      # not in the ruling: held
d = O7.decide("a", False, sh, {"shown": True, "signature": {"F7": False}}, {"F7": False})   # a criterion or the floor fails at a refresh: automatic hold
assert d["shown"] is False and d["autoHold"] is True
d = O7.decide("a", True, sh, {"shown": False, "autoHold": True}, {"F7": False})            # qualifies again after the automatic hold: stays held until ruled
assert d["shown"] is False and d["autoHold"] is False and "escalates" in d["reason"]
assert O7.decide("a", True, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True})["shown"] is False   # F7 / F4 changed on a shown cell
assert O7.decide("a", True, sh, {"shown": True, "signature": {"F7": True}}, {"F7": True})["shown"] is True
# M914 ack path: narrow (cell identity + exact signature + corpus MD5), only for the signature-change escalation
ack = {"a": {"F7": True}}
assert O7.decide("a", True, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True}, ack)["shown"] is True
assert O7.decide("a", True, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True}, {"a": {"F7": False}})["shown"] is False   # signature differs from the ruled one
assert O7.decide("b", True, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True}, ack)["shown"] is False                    # other cell: no ack
assert O7.decide("z", True, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True}, {"z": {"F7": True}})["shown"] is False   # not in the Director F2 ruling: an ack never adds a cell
assert O7.decide("a", False, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True}, ack)["autoHold"] is True                 # a failed criterion still holds
assert O7.decide("a", True, sh, {"shown": False, "autoHold": True}, {"F7": True})["shown"] is False                                 # re-qualification after an automatic hold: held without an ack
assert O7.decide("a", True, sh, {"shown": False, "autoHold": True}, {"F7": True}, ack)["shown"] is True                            # ... shown with a valid ack
# M914 strengthening: an escalated cell stays held on every rerun (explicit 'escalated' field, and the pre-M914 reason-string bridge) until acked
e1 = O7.decide("a", True, sh, {"shown": True, "signature": {"F7": False}}, {"F7": True})
assert e1["shown"] is False and e1["escalated"] is True
e2 = O7.decide("a", True, sh, {"shown": False, "autoHold": False, "escalated": True, "decision": "x"}, {"F7": True})                 # rerun with the same signature stays held
assert e2["shown"] is False and e2["escalated"] is True
e3 = O7.decide("a", True, sh, {"shown": False, "autoHold": False, "decision": "F4 / F7 changed on a shown cell: escalates, held until ruled"}, {"F7": True})   # pre-M914 payload entry
assert e3["shown"] is False and e3["escalated"] is True
assert O7.decide("a", True, sh, {"shown": False, "autoHold": False, "escalated": True}, {"F7": True}, ack)["shown"] is True        # ack on the held path
assert O7.decide("a", True, sh, {"shown": False, "autoHold": False, "escalated": True}, {"F7": True}, {"a": {"F7": False}})["shown"] is False   # wrong signature
assert O7.decide("a", True, sh, {"shown": True, "signature": {"F7": True}, "escalated": False}, {"F7": True}, {})["shown"] is True  # an acked (shown) cell stays shown after the ack expires
assert O7.decide("a", True, sh, {"shown": False, "autoHold": False, "escalated": False, "decision": "not in the Director ruling"}, {"F7": True})["shown"] is True   # not escalated: unchanged rule
import tempfile, json as _json, os as _os
_t = _os.path.join(tempfile.mkdtemp(), "ack.json")
open(_t, "w", encoding="utf-8").write(_json.dumps({"masterMd5": "abc", "acks": [{"key": "a", "signature": {"F7": True}, "decision": "show"}, {"key": "q", "signature": {}, "decision": "hold"}]}))
assert O7.load_acks(_t, "abc")[0] == {"a": {"F7": True}} and O7.load_acks(_t, "other")[0] == {} and O7.load_acks(_t + ".none", "abc") == ({}, None)   # expires with the corpus MD5
# near-limit cells: fast KE share 10.28 % passes (ii), 9.99 % fails it; 10 drives passes, 9 fails
assert RC.f2_criteria("thin", "thin", 10.28, False, False, "warm")["eligible"] is True and RC.f2_criteria("thin", "thin", 9.99, False, False, "warm")["eligible"] is False
assert O7.decide("a", RC.f2_criteria("thin", "thin", 9.99, False, False, "warm")["eligible"], sh, {"shown": True, "signature": {}}, {})["autoHold"] is True
print("test_m856_regen_compiled: OK")


# M983: an escalation or automatic hold outlives the F2 flag
import m856_o7 as _O7
_esc = {"shown": False, "escalated": True, "autoHold": False}
_auto = {"shown": False, "escalated": False, "autoHold": True}
assert _O7.holds(_esc) and _O7.holds(_auto)
assert not _O7.holds(None) and not _O7.holds({"shown": True, "autoHold": False}) and not _O7.holds({"shown": False, "autoHold": False, "escalated": False, "decision": "not in the Director ruling"})
for _p in (_esc, _auto):
    _d = _O7.persist(_p)
    assert not _d["shown"] and (_d["escalated"], _d["autoHold"]) == (_p["escalated"], _p["autoHold"]) and _O7.holds(dict(_p, **_d))
    assert not _O7.decide("k", True, {"k"}, dict(_p, **_d), {})["shown"]      # F2 returns: still held
print("PASS M983 hold outlives F2")
