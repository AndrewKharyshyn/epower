"""M1010 (audit 2026-12-31, E5): every ingestion stage declares what it reads or writes, or is in the shrinking baseline."""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


stages = load("tools/ingest_stages.json")["stages"]
base = load("tools/stage_declarations_baseline.json")["stages"]
und = {s["id"] for s in stages if not s.get("reads") and not s.get("writes")}
new = sorted(und - set(base))
assert not new, "new stage without reads/writes declarations: %s" % new
stale = sorted(set(base) - und)
assert not stale, "remove from tools/stage_declarations_baseline.json (declared or deleted): %s" % stale
print("PASS test_stage_declarations (%d undeclared of %d)" % (len(und), len(stages)))
