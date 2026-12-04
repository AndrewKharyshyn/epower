#!/usr/bin/env python3
"""M831: records the sha256 of every v1 winter file (they must stay byte-identical) and the spec hash in analyses/M831_winter_v2_freeze.json.
`--check` re-hashes and fails on any difference. Usage: python tools/winter_v2_freeze.py [--check]"""
import glob, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "analyses", "M831_winter_v2_freeze.json")
PATTERNS = ["analyses/M717_winter_predictions.json", "analyses/M717_frozen_sources/*", "analyses/M732_extractor_registry.json", "analyses/M732_spec.md",
            "tools/winter_freeze.py", "tools/winter_extractors*.py", "tools/winter_score.py"]


def sha(p):
    return hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()


def v1_files():
    out = []
    for pat in PATTERNS:
        out += [os.path.relpath(p, ROOT).replace(os.sep, "/") for p in glob.glob(os.path.join(ROOT, pat))]
    return sorted(set(out))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--check" in argv:
        rec = json.load(open(OUT, encoding="utf-8"))
        bad = [p for p, h in rec["v1Files"].items() if not os.path.exists(os.path.join(ROOT, p)) or sha(p) != h]
        print(json.dumps({"check": "winterV1Unchanged", "changed": bad}))
        return 1 if bad else 0
    rec = {"milestone": "M831", "note": "v1 winter files that must stay byte-identical; v2 is a new version with new file names", "spec": "analyses/M831_spec.md",
           "specSha256": sha("analyses/M831_spec.md"), "v1Files": {p: sha(p) for p in v1_files()}}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"files": len(rec["v1Files"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
