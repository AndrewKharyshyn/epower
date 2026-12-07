"""M845 (analyses/M845_spec.md Rev 2): ONE engine On/Off threshold, rpm > 400 (strict), everywhere (owner decision 2026-12-06, reverses decision (g) and Director Q3 of M539).
Known answers on a hand-built 1 Hz series (a spin-up inside 300-400 rpm, a dip to 350 inside a run, a NaN gap, a 1 s blip): onset starts at 400 versus the former 300, the strict boundary at exactly 400,
the flicker report, and every in-scope site reading the one constant (no numeric literal can drift apart)."""
import os, sys
import numpy as np
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import engine_on_rule as R
import compute_summary_arrays as C
import engine_start_rate as E
import regen_v2 as V

# 1. one constant everywhere
assert R.THRESHOLD_RPM == 400.0 and R.ONSET_RPM == R.THRESHOLD_RPM == R.ENGINE_OFF_PROXY_RPM
assert C.ENGINE_ON_STORED_RPM == C.ENGINE_ONSET_RPM == C.ENGINE_OFF_PROXY_RPM == R.THRESHOLD_RPM       # stored gate of the engine-on blocks, onset detector, regen proxy
assert E.ONSET_RPM == R.THRESHOLD_RPM
assert V.POLICY["engineOffRpm"] == R.THRESHOLD_RPM
import engine_on_blocks as EOB
assert EOB.ENGINE_ON_STORED_RPM == R.THRESHOLD_RPM and EOB.LEGACY_STORED_RPM == 300
acc = C._RawAccum()
assert acc.onset_rpm == acc.off_proxy_rpm == acc.eng_on_rpm == R.THRESHOLD_RPM
acc3 = C._RawAccum(eng_on_rpm=300, onset_rpm=300, off_proxy_rpm=300)         # the labelled sensitivity runs the same code at the former threshold
assert acc3.onset_rpm == acc3.off_proxy_rpm == acc3.eng_on_rpm == 300

# 2. known-answer series (1 Hz):   0:4 off | 5:8 350 | 9:10 off | 11:15 500 | 16 350 | 17:19 500 | 20:21 NaN | 22 800 (1 s) | 23:24 off
r = np.zeros(25); r[5:9] = 350; r[11:16] = 500; r[16] = 350; r[17:20] = 500; r[20:22] = np.nan; r[22] = 800
hz = pd.DataFrame({"eng_rpm": r})
s300, l300, _ = E.onsets(hz, 300)
s400, l400, _ = E.onsets(hz)                                                  # default = the unified rule
assert s300.tolist() == [5, 11] and l300.tolist() == [4, 9], (s300, l300)       # the spin-up in the band is a start at 300; the dip at 350 does not split the run
assert s400.tolist() == [11, 17] and l400.tolist() == [5, 3], (s400, l400)      # at 400 the band run vanishes and the dip splits one run into two
# strict boundary: exactly 400 is not engine-on; 400.5 is
hb = pd.DataFrame({"eng_rpm": [0, 400, 400, 400, 0, 400.5, 400.5, 0]})
assert len(E.onsets(hb)[0]) == 1 and E.onsets(hb)[0].tolist() == [5]
assert len(E.onsets(hb, 300)[0]) == 2
# NaN is neither on nor an interruption-free bridge (breaks a run), as before
hn = pd.DataFrame({"eng_rpm": [500, 500, np.nan, 500, 500]})
assert E.onsets(hn)[0].tolist() == [0, 3]

# 3. flicker report (report only): the second onset (index 17) follows an off gap of 1 s (the 350 sample)
n_short, dens = E.flicker(hz, s400)
assert n_short == 1 and dens == 0, (n_short, dens)
assert E.flicker(pd.DataFrame({"eng_rpm": [0, 390, 410, 0, 380, 420, 421, 0]}), np.array([]))[1] == 4

# 4. the site tripwire passes with the registry as edited (no unregistered literal)
import engine_on_sites as S
bad = S.unregistered()
assert not bad, bad[:3]
print("test_m845_rpm_unify OK")
