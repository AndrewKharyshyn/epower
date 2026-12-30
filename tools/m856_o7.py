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


ACK = "analyses/M914_o7_ack.json"


def load_acks(path=ACK, master_md5=None):
    """M914 narrow acknowledgement of a signature change on a previously shown cell (Director ruling analyses/M914_director_ruling.json).
    An ack is {key, signature}; it is honoured only when the file's masterMd5 equals the current drive_master.csv MD5 (so it expires at the next ingestion)
    and only for the 'F4 / F7 changed on a shown cell' escalation, never for an automatic hold, a re-qualification after an automatic hold, or a cell not in the ruling.
    Returns ({key: signature}, sha256 or None)."""
    if not os.path.exists(path):
        return {}, None
    raw = open(path, "rb").read()
    r = json.loads(raw.decode("utf-8"))
    if master_md5 is None:
        master_md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    if r.get("masterMd5") != master_md5:
        return {}, hashlib.sha256(raw).hexdigest()
    return {a["key"]: a["signature"] for a in r.get("acks", []) if a.get("decision") == "show"}, hashlib.sha256(raw).hexdigest()


def _was_escalated(prev):
    """explicit 'escalated' field (M914); entries written before M914 carry only the reason string, read once as a bridge"""
    if not prev or prev.get("shown"):
        return False
    if "escalated" in prev:
        return bool(prev["escalated"])
    d = str(prev.get("decision", ""))
    return d.startswith("F4 / F7 changed") or d.startswith("qualifies again")


def holds(prev):
    """M983 (Director ruling analyses/M983_director_ruling.json): an automatic hold or an escalation outlives the F2 flag."""
    return bool(prev and not prev.get("shown") and (prev.get("autoHold") or _was_escalated(prev)))


def persist(prev):
    """decision for a held cell that no longer carries F2: it stays held with its recorded hold state, never released without a ruling."""
    return {"shown": False, "reason": "no longer needs the combined cadences; the earlier hold is kept until ruled (M983)", "autoHold": bool(prev.get("autoHold")), "escalated": _was_escalated(prev)}


def decide(key, eligible, show_set, prev, signature, acks=None):
    """returns {'shown': bool, 'reason': str, 'autoHold': bool, 'escalated': bool}.
    M914 (Director ruling analyses/M914_director_ruling.json): an escalated cell (F4 / F7 signature changed on a shown cell, or re-qualified after an automatic hold)
    stays held on every rerun and ingestion until an ack for its key and exact signature is valid (load_acks); an automatic hold is never acked."""
    if key not in show_set:
        return {"shown": False, "reason": "not in the Director ruling", "autoHold": False, "escalated": False}
    if not eligible:
        return {"shown": False, "reason": "automatic hold: a criterion (i)-(iv) or the support floor fails", "autoHold": True, "escalated": False}
    why = None
    if prev and prev.get("autoHold"):
        why = "qualifies again after an automatic hold: escalates, held until ruled"
    elif prev and prev.get("shown") and prev.get("signature") != signature:
        why = "F4 / F7 changed on a shown cell: escalates, held until ruled"
    elif _was_escalated(prev):
        why = "escalated at an earlier refresh: stays held until ruled (M914)"
    if why:
        if acks and acks.get(key) == signature:
            return {"shown": True, "reason": "shown under the M914 Director ack: the escalation was ruled (cell identity, signature and corpus MD5 match)", "autoHold": False, "escalated": False}
        return {"shown": False, "reason": why, "autoHold": False, "escalated": True}
    return {"shown": True, "reason": "shown under the Director ruling", "autoHold": False, "escalated": False}
