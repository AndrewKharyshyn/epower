#!/usr/bin/env python3
"""M991 (rerun-cost step 1a): late stage that applies analyses/leaf_guard_rules.json to the leaves ingest_core carried forward.

ingest_core carries every leaf of the previous payload that the builder did not produce, without reading the rules, so editing a rule no longer restarts the chain at ingest_core. Here the carried
nodes that no later stage touched are removed and carried again with the rules applied: a leaf a rule expects to vanish stays gone, every other one returns. Nothing outside the listed nodes changes.
Previous payload: git HEAD. Carried nodes: tools/ingest_core_report.json (none listed: nothing to do)."""
import copy, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ingest_core import carry_lost_leaves

RULES = os.path.join("analyses", "leaf_guard_rules.json")
REPORT = os.path.join("tools", "ingest_core_report.json")
_ABSENT = object()


def _get(o, path):
    for k in path:
        if not isinstance(o, dict) or k not in o:
            return _ABSENT
        o = o[k]
    return o


def prune(arrays, prev, rules, nodes):
    """-> (new arrays, sorted removed node paths). `nodes` are '/'-joined dict paths as ingest_core reports them (a key that itself holds '/' is not resolved and is left as carried)."""
    stripped, gone = copy.deepcopy(arrays), []
    for n in nodes:
        p = tuple(n.split("/"))
        cur, old = _get(stripped, p), _get(prev, p)
        if cur is _ABSENT or old is _ABSENT or cur != old:      # a later stage owns it now
            continue
        del _get(stripped, p[:-1])[p[-1]]
        gone.append(p)
    again = copy.deepcopy(stripped)
    carry_lost_leaves(again, prev, rules)
    for p in gone:
        v = _get(again, p)
        if v is not _ABSENT:
            _get(stripped, p[:-1])[p[-1]] = v
    return stripped, sorted("/".join(p) for p in gone if _get(stripped, p) != _get(prev, p))


def main():
    os.chdir(ROOT)
    report = json.load(open(REPORT, encoding="utf-8")) if os.path.exists(REPORT) else {}
    nodes = report.get("carried_leaf_nodes_stale_until_stage_runs") or []
    if not nodes:
        print("prune_carried: ingest_core carried no leaves")
        return 0
    raw = open("summary_arrays.json", "rb").read().decode("utf-8")
    arrays = json.loads(raw)
    prev = json.loads(subprocess.check_output(["git", "show", "HEAD:summary_arrays.json"]))
    new, removed = prune(arrays, prev, json.load(open(RULES, encoding="utf-8")), nodes)
    if new != arrays:
        with open("summary_arrays.json", "w", encoding="utf-8", newline="") as f:
            f.write(json.dumps(new, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    print("prune_carried: %d carried nodes, %d changed by the rules: %s" % (len(nodes), len(removed), removed[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
