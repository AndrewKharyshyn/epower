"""docs/claims_registry.md: every payload key and file it names exists, frozen hashes match, one claim is confirmatory."""
import hashlib
import json
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def lf_sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


def main():
    with open(os.path.join(ROOT, "docs", "claims_registry.md"), encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    with open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8") as fh:
        keys = set(json.load(fh))
    rows = [[c.strip() for c in line.strip("|").split("|")] for line in lines if line.startswith("| ")]
    rows = rows[1:]                                   # the header
    assert len(rows) >= 12 and all(len(r) == 8 for r in rows), "the registry table is malformed"
    assert sum(r[1] == "confirmatory" for r in rows) == 1, "exactly one claim may be confirmatory"
    assert all(r[1] in ("confirmatory", "secondary", "descriptive", "interim", "not identifiable") for r in rows)
    for row in rows:
        for cell in row:
            for key in re.findall(r"`S\.([A-Za-z0-9_]+)`", cell):
                assert key in keys, f"payload key {key} is not in summary_arrays.json"
            for path, digest in re.findall(r"`((?:analyses|docs|tools)/[^`]+)`(?: sha256:(\w+))?", cell):
                full = os.path.join(ROOT, path)
                assert os.path.exists(full), f"{path} is missing"
                if digest:
                    assert lf_sha(full).startswith(digest) and len(digest) == 12, f"{path}: frozen hash differs"
    print("PASS test_m1020_claims_registry")


if __name__ == "__main__":
    main()
