"""M826 (analyses/M826_spec.md Rev 2): leaf-level leaked-token rules, Python side (the JavaScript side is leak_tokens.js; one shared definition, leak_tokens.json "leaf").
leaf_flag(own, node_texts) -> 'L1' | 'L1node' | 'L2' | None; check_candidates(doc, available_dumps) applies the rules to tabtext/_leaf_candidates.json (written by dump_tabs.js)."""
import json, os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
_SPEC = json.load(open(os.path.join(ROOT, "leak_tokens.json"), encoding="utf-8"))["leaf"]
_WORD = re.compile(_SPEC["wordPrefix"] + "(?:" + "|".join(re.escape(w) for w in _SPEC["shortWords"]) + ")" + _SPEC["wordSuffix"])
_TOKENS = list(_SPEC["l1Tokens"]) + list(_SPEC.get("l1PythonTokens") or [])


def norm(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def leaf_flag(own, node_texts=()):
    o = norm(own)
    if o in _TOKENS:
        return "L1"
    if any(norm(n) in _TOKENS for n in (node_texts or ())):
        return "L1node"
    if o and len(o) <= _SPEC["shortMax"] and _WORD.search(o):
        return "L2"
    return None


def check_candidates(doc, available_dumps):
    """Returns (ok, issues). A missing or empty document, a states count that differs from the list of scanned states, a scanned state without a dump file in `available_dumps`, no scanned element,
    or no scanned state fails; every flagged candidate is an issue. (Stale dumps of tabs that no longer exist are ignored: the gate asks that every SCANNED state has its dump.)"""
    if not isinstance(doc, dict):
        return False, ["_leaf_candidates.json missing or not an object"]
    issues = []
    states = doc.get("states") or []
    if not states or doc.get("statesScanned") != len(states):
        issues.append("statesScanned %r does not equal the %d listed states" % (doc.get("statesScanned"), len(states)))
    miss = [x for x in states if x not in set(available_dumps)]
    if miss:
        issues.append("scanned states without a dump file: %s" % miss[:3])
    if not doc.get("elementsScanned"):
        issues.append("elementsScanned is zero or missing")
    for c in doc.get("candidates", []):
        why = leaf_flag(c.get("text"), c.get("nodeTexts"))
        if why:
            issues.append("%s: leaf in %s/%s: %r" % (why, c.get("tab"), c.get("mode"), str(c.get("text"))[:80]))
    return (not issues), issues
