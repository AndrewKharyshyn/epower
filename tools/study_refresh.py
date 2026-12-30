#!/usr/bin/env python3
"""M995 (owner 2026-12-29: every chart updates by default): ingestion stage that recomputes the two formerly carried blocks whose text holds no one-off audit result,
under their unchanged rules: socCeilingView (tools/m847_soc_ceiling.py) and reverseInference (tools/reverse_mask.py).
Stops (exit 3) when a reverse-movement verdict changes, until an audit or Director file is named in XT_ACK_STUDY_REFRESH."""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def verdicts(block):
    v = (block or {}).get("verdict") or {}
    return {k: (x.get("text") if isinstance(x, dict) else x) for k, x in v.items()}


def changed_verdicts(old, new):
    a, b = verdicts(old), verdicts(new)
    return ["%s: %s -> %s" % (k, a[k], b.get(k)) for k in sorted(a) if a[k] != b.get(k)]


def block(key):
    with open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8") as f:
        return json.load(f).get(key)


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", script)] + list(args), cwd=ROOT)
    if r.returncode != 0:
        print("study_refresh: STOP: %s %s exited %s" % (script, " ".join(args), r.returncode))
        sys.exit(3)


def main():
    old = block("reverseInference")
    run("reverse_mask.py")
    changed = changed_verdicts(old, block("reverseInference"))
    ack = os.environ.get("XT_ACK_STUDY_REFRESH")
    if changed and not (ack and os.path.isfile(os.path.join(ROOT, ack))):
        for c in changed:
            print("study_refresh: CHANGED " + c)
        print("study_refresh: STOP: a reverse-movement verdict changed: blind audit and Director, then XT_ACK_STUDY_REFRESH=<their file>")
        return 3
    for mode in ("--extract", "--build", "--splice"):
        run("m847_soc_ceiling.py", mode)
    print("study_refresh: reverseInference and socCeilingView recomputed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
