#!/usr/bin/env python3
"""M856 Director F2 ruling (analyses/M856_director_F2.json) applied as data, with the O7 escalation behaviour: a cell is SHOWN only if (a) its key is in the ruling's show list, (b) it still meets the spec criteria (i)-(iv) / the support floor,
(c) it was not automatically held at the previous refresh (a cell that qualifies again after an automatic hold escalates and stays held until ruled), (d) its F4 / F7 signature equals the one recorded when it was shown.
Anything not in the ruling stays held. Pure functions; unit-tested in tests/synthetic/test_m856_regen_compiled.py."""
import hashlib, json, os

RULING = "analyses/M856_director_F2.json"
F2_LABEL = "supported only after combining the two cadences; neither cadence alone meets the support floor"
HELD_LABEL = "not displayed pending review"


def load_ruling(path=RULING):
    if not os.path.exists(path):
        return None, set(), None
    raw = open(path, "rb").read()
    r = json.loads(raw.decode("utf-8"))
    return r, set(r.get("show", [])), hashlib.sha256(raw).hexdigest()


def prev_entries(A, key):
    return {h["key"]: h for h in (A.get(key, {}) or {}).get("heldCells", [])}


def decide(key, eligible, show_set, prev, signature):
    """returns {'shown': bool, 'reason': str, 'autoHold': bool}"""
    if key not in show_set:
        return {"shown": False, "reason": "not in the Director ruling", "autoHold": False}
    if not eligible:
        return {"shown": False, "reason": "automatic hold: a criterion (i)-(iv) or the support floor fails", "autoHold": True}
    if prev and prev.get("autoHold"):
        return {"shown": False, "reason": "qualifies again after an automatic hold: escalates, held until ruled", "autoHold": False}
    if prev and prev.get("shown") and prev.get("signature") != signature:
        return {"shown": False, "reason": "F4 / F7 changed on a shown cell: escalates, held until ruled", "autoHold": False}
    return {"shown": True, "reason": "shown under the Director ruling", "autoHold": False}
