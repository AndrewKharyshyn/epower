#!/usr/bin/env python3
"""M994: every block stamped carriedForward must be listed with a reason in tools/carried_blocks.json. Ingestion stage and release check: exit 1 on an unlisted carried block.
Writes analyses/carried_blocks_report.json (the carried list of this run, with each block's basis); --check writes nothing."""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KINDS = ("frozen", "snapshot", "cloudPinned", "stage", "ownerDecision")


def evaluate(arrays, register):
    """-> (rows of carried blocks, unlisted carried blocks, listed blocks that are no longer carried)."""
    stamps = arrays.get("_artifactStamps") or {}
    carried = sorted(k for k, v in stamps.items() if isinstance(v, dict) and (v.get("computationStatus") == "carriedForward" or v.get("carriedForward")))
    listed = {k: v for k, v in register.items() if not k.startswith("_")}
    rows = [{"block": k, "kind": listed.get(k, {}).get("kind"), "reason": listed.get(k, {}).get("reason"), "basisNDrives": stamps[k].get("basisNDrives")} for k in carried]
    bad = [k for k in carried if listed.get(k, {}).get("kind") not in KINDS or not listed.get(k, {}).get("reason")]
    return rows, bad, sorted(set(listed) - set(carried))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    with open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8") as f:
        arrays = json.load(f)
    with open(os.path.join(ROOT, "tools", "carried_blocks.json"), encoding="utf-8") as f:
        register = json.load(f)
    rows, bad, gone = evaluate(arrays, register)
    print("carried_register: %d carried blocks of %d" % (len(rows), len(arrays.get("_artifactStamps") or {})))
    for r in rows:
        print("  %-28s %-12s %s" % (r["block"], r["kind"], r["reason"]))
    if gone:
        print("carried_register: listed but no longer carried: " + ", ".join(gone))
    if "--check" not in argv:
        with open(os.path.join(ROOT, "analyses", "carried_blocks_report.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"carried": rows, "nStamped": len(arrays.get("_artifactStamps") or {})}, f, indent=1)
            f.write("\n")
    if bad:
        print("carried_register: FAIL: carried without a written reason in tools/carried_blocks.json: " + ", ".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
