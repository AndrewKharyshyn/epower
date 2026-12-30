"""M825 (analyses/M823_spec.md Rev 2, Phase 1): known-answer tests of tools/m825_bms_regen_state.py.
(a) interval state ON / BELOW / NONE and the age rule; (b) reading the channel: (kW) preferred over (hp), (hp) x 0.73549875, time basis in seconds from the first sample, the (Short) variant unused, no channel;
(c) the plateau census; (d) per-interval states over stacked tables; (e) the payload block reproduces the Phase 0 record while the master is unchanged and holds no on-minus-below difference;
(f) the extractor hash is stable; (g) the page renders the block without any difference (M998)."""
import json, os, re, sys, tempfile
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT); os.chdir(ROOT)
import m825_bms_regen_state as M  # noqa: E402

fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

st = np.array([0.0, 20.0, 40.0, 100.0]); sv = np.array([63.75, 63.75, 40.0, 63.75])
thr = 63.5
ok("(a) all held samples at the plateau: ON", M.classify(1.0, 5.0, st, sv, thr, 30.0) == 0)
ok("(a) a sample inside the interval below the threshold: BELOW", M.classify(35.0, 45.0, st, sv, thr, 30.0) == 1)
ok("(a) the held sample at the start is below the threshold: BELOW", M.classify(41.0, 50.0, st, sv, thr, 30.0) == 1)
ok("(a) a held sample exactly 30 s old is used (ON)", M.classify(50.0 - 10.0, 41.0, np.array([10.0]), np.array([63.75]), thr, 30.0) == 0 and M.classify(40.0, 41.0, np.array([10.0]), np.array([63.75]), thr, 30.0) == 0)
ok("(a) a held sample older than the age rule and none inside: NONE", M.classify(40.01, 41.0, np.array([10.0]), np.array([63.75]), thr, 30.0) == 2)
ok("(a) an older sample is replaced by one inside the interval (ON)", M.classify(80.0, 105.0, st, sv, thr, 30.0) == 0)
ok("(a) a value one step below the plateau (63.5) is ON, 63.25 is BELOW", M.classify(1.0, 2.0, np.array([0.0]), np.array([63.5]), thr, 30.0) == 0 and M.classify(1.0, 2.0, np.array([0.0]), np.array([63.25]), thr, 30.0) == 1)

tmp = tempfile.mkdtemp(prefix="xt_m825_")
def w(name, text):
    p = os.path.join(tmp, name); open(p, "w", encoding="utf-8", newline="").write(text); return p
hdr_hp = 'time,"[BMS] Input possible power (hp)","[BMS] HV Battery Current (A)"\n'
hdr_kw = 'time,"[BMS] Input possible power (kW)","[BMS] Input possible power (hp)"\n'
rows = "10:00:00.000,86.6759,1\n10:00:10.000,80,2\n10:00:20.000,,3\n10:00:30.000,86.6759,4\n"
era, t, v = M.read_channel(w("a.csv", hdr_hp + rows))
ok("(b) hp era: converted by 0.73549875, NaN rows dropped, seconds from the first sample", era == "hp" and np.allclose(t, [0, 10, 30]) and abs(v[0] - 63.75) < 1e-3 and abs(v[1] - 80 * 0.73549875) < 1e-9, (era, t, v))
era2, t2, v2 = M.read_channel(w("b.csv", hdr_kw + "10:00:00.000,63.75,86\n10:00:10.000,50.25,80\n"))
ok("(b) kW preferred over hp when both are present, no conversion", era2 == "kW" and np.allclose(v2, [63.75, 50.25]), (era2, v2))
era3, t3, v3 = M.read_channel(w("c.csv", 'time,"[BMS] Input possible power (Short) (hp)"\n10:00:00.000,20\n'))
ok("(b) the (Short) variant alone gives 'short' and no samples", era3 == "short" and t3 is None)
era4, _, _ = M.read_channel(w("d.csv", 'time,"[BMS] HV Battery Current (A)"\n10:00:00.000,1\n'))
ok("(b) no channel gives None", era4 is None)

chan = {"f1": ("kW", np.array([0.0, 10, 20]), np.array([63.75, 63.75, 63.75])), "f2": ("kW", np.array([0.0, 10]), np.array([63.75, 60.0])), "f3": ("hp", np.array([0.0, 10]), np.array([63.75, 63.5]))}
c = M.census(chan)
ok("(c) census: modal plateau 63.75 and the step of the corpus; matchesFrozen only when both equal the frozen values", c["kW"]["modalPlateauKw"] == 63.75 and c["kW"]["nDrives"] == 2 and c["hp"]["nDrives"] == 1 and c["hp"]["matchesFrozen"] is True, c)
c2 = M.census({"g": ("kW", np.array([0.0, 10]), np.array([60.0, 60.5]))})
ok("(c) a different plateau is flagged (matchesFrozen False)", c2["kW"]["matchesFrozen"] is False)

T = {"drive": np.array([0, 0, 1, 1, 2]), "iv_t0": np.array([1.0, 35.0, 35.0, 5.0, 1.0]), "iv_dt": np.array([2.0, 5.0, 5.0, 2.0, 2.0]), "iv_trimmed": np.array([False, False, False, True, False])}
files = ["f1", "f2", "f3"]
ch = {"f1": ("kW", np.array([0.0, 10, 20, 100]), np.array([63.75, 63.75, 63.75, 63.75])), "f2": ("kW", np.array([0.0, 40]), np.array([63.75, 40.0]))}
S = M.interval_states(T, files, ch, M.THRESHOLD_KW, 30.0)
ok("(d) states over stacked tables: ON, ON for f1; BELOW for the f2 interval (35, 40] holding the 40 kW sample; the trimmed interval and the drive without a channel stay -1", list(S) == [0, 0, 1, -1, -1], list(S))

pa = json.load(open(os.path.join("analyses", "M823_phase0.json"), encoding="utf-8"))
A = json.load(open("summary_arrays.json", encoding="utf-8"))
B = A.get("bmsRegenState")
ok("(e) the payload block exists with the frozen definitions", B is not None and B["definitions"]["thresholdKw"] == {"kW": 63.5, "hp": 63.5} and B["definitions"]["ageRuleS"] == 30.0)
import hashlib
md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
if B and md5 == pa["masterMd5"]:
    same = all(B["eraStratum"][k]["coverage"]["nIntervalsKept"] == v["nIntervalsKept"] and all(B["eraStratum"][k]["coverage"]["states"][s]["nIntervals"] == v["states"][s]["nIntervals"] for s in ("ON", "BELOW", "NONE")) for k, v in pa["eraStratum"].items())
    ok("(e) while the master is the Phase 0 master the block reproduces the Phase 0 counts exactly", same)
else:
    print("  note: master differs from the Phase 0 master; the Phase 0 reproduction check is skipped")
txt = json.dumps(B or {})
ok("(e) no on-minus-below difference, contrast or delta key in the block", not re.search(r'"[A-Za-z]*(diff|minus|delta|contrast)[A-Za-z]*"\s*:', txt, re.I))
ok("(e) the two supported-cell rule is evaluated from counts: decision text present", bool(B and B["decision"]))
h1, h2 = M._extractor_hash(), M._extractor_hash()
ok("(f) the extractor hash is stable across calls", h1 == h2 and len(h1) == 16)
jsx = open("xtrail_summary.jsx", encoding="utf-8").read()
ok("(g) the page reads S.bmsRegenState (M998) and shows only bins with both states supported", "S.bmsRegenState" in jsx and "pb[b].bothSupported" in jsx)
print("test_m825_bms_regen_state: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
