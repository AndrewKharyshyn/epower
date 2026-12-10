#!/usr/bin/env python3
"""M876 ingestion stage (spec analyses/M876_spec.md Rev 2, R4): restores the labelled `socHysteresis.former500` sensitivity (the block at the former rpm > 500 gate, a frozen archive) after an arrays rebuild, which drops additively spliced leaves.
Verifies analyses/M876_former500.json against its recorded sha256, then writes ONLY /socHysteresis/former500 (additive; deep-diff asserted). Idempotent. The archive is a frozen historic record with its own corpus basis (masterMd5 inside it).
Usage: python tools/m876_former500.py [--check]"""
import copy, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
ARCHIVE = "analyses/M876_former500.json"
P = "summary_arrays.json"


def main(argv):
    got = hashlib.sha256(open(ARCHIVE, "rb").read()).hexdigest()
    rec = open(ARCHIVE.replace(".json", ".sha256"), encoding="utf-8").read().strip()
    if got != rec:
        raise SystemExit("STOP: the former500 archive does not match its recorded sha256")
    arch = json.load(open(ARCHIVE, encoding="utf-8"))
    raw = open(P, encoding="utf-8", newline="").read()
    A = json.loads(raw)
    if "socHysteresis" not in A:
        raise SystemExit("STOP: no socHysteresis block to attach former500 to")
    old = copy.deepcopy(A)
    A["socHysteresis"]["former500"] = dict(arch["former500"], _note="labelled sensitivity at the former rpm > 500 gate; frozen by M876 (analyses/M876_former500.json); restored by the ingestion stage tools/m876_former500.py")
    changed = A["socHysteresis"].get("former500") != old["socHysteresis"].get("former500")
    chk = copy.deepcopy(A); chk["socHysteresis"].pop("former500", None)
    o2 = copy.deepcopy(old); o2["socHysteresis"].pop("former500", None)
    assert chk == o2, "unexpected change outside /socHysteresis/former500"
    print(json.dumps({"changed": bool(changed), "archiveSha256": got[:16]}))
    if changed and "--check" not in argv:
        open(P, "w", encoding="utf-8", newline="").write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
