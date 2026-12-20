"""M929b (analyses/M929bc_spec.md Rev 2, item b1): known-answer test of the idempotence regex of patch_m284_data.py (_stamped).
The script runs on import (it patches the payload), so the regex is read from its source and exercised here without running it.
A note that cites milestone M284 or later is 'stamped' and must never be re-stamped; a letter-suffixed label (M930c) and a four-digit id must match,
an earlier milestone (M283, M28) must not."""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
src = open(os.path.join(ROOT, "patch_m284_data.py"), encoding="utf-8").read()
m = re.search(r'def _stamped\(n\):.*?\n\s+return re\.search\(r"((?:[^"\\]|\\.)*)", n or ""\) is not None', src, re.S)
assert m, "could not find the _stamped regex in patch_m284_data.py"
RX = re.compile(m.group(1))


def stamped(note):
    return RX.search(note or "") is not None


MATCH = ["M284 (2026-09-19): x", "M284", "M289", "M290 note", "M299", "M300", "M930", "M930c", "M930c (2026-12-17): re-pinned", "M999a",
         "M1000", "M1000a", "M2840", "text M929b text", "the M921 wave"]
NOMATCH = ["", None, "M283", "M28", "M2", "M100", "M283a", "no milestone here", "AM930", "xM930", "the corpus", "MM"]
for s in MATCH:
    assert stamped(s), ("should match", s)
for s in NOMATCH:
    assert not stamped(s), ("should not match", s)
# the regex is the only idempotence test of the script: a GTR note citing only M930c is skipped, so the script leaves it byte-for-byte
note = "M930c: re-pinned (content unchanged; equivalent per M930c_equivalence). corpusHash unchanged."
assert stamped(note)
# a plain old-style note is still re-stamped (the script appends its own M284 text)
assert not stamped("harness/scope labelling only; no recomputation.")
print("test_m929b_stamped_regex: OK (%d match, %d non-match cases)" % (len(MATCH), len(NOMATCH)))
