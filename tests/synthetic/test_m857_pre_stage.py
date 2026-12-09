"""M857-pre: the M850 block socEpisodes is a COMPUTED ingestion stage (Director ruling Q1, analyses/M857_spec.md Rev 3), not a carried block."""
import json, os, sys
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import restamp_ingest as RI

d = json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))
ids = [s["id"] for s in d["stages"]]
assert ids.count("m850_refresh") == 1, "stage m850_refresh must be registered exactly once"
i = ids.index("m850_refresh")
st = d["stages"][i]
assert st["cmd"][-1] == "tools/m850_refresh.py" and os.path.isfile(os.path.join(REPO, st["cmd"][-1]))
assert "arrays:socEpisodes" in st.get("writes", [])
assert i < ids.index("stamp_basis") < ids.index("restamp_ingest"), "must run before the stamping stages"
assert ids.index("ingest_core") < i
src = open(os.path.join(REPO, "tools", "m850_refresh.py"), encoding="utf-8").read()
for mode in ("--extract", "--build", "--splice"):
    assert mode in src
assert src.index("--extract") < src.index("--build") < src.index("--splice")
kind, note = RI.STAMP_POLICY["socEpisodes"]
assert kind == "regen", f"socEpisodes must be computed (regen), got {kind}"
assert "m850_refresh" in note
print("OK test_m857_pre_stage")
