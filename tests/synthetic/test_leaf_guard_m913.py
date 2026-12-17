"""M913: known-answer tests of the three general stamp rules of tools/leaf_guard.py (stamp_computed_at_set with keysFromDependencies, stamp_input_path_renamed,
stamp_carried_to_computed with evidenceMode count_or_md5), on a toy root (live master, stamp dependencies) with the real rule entries of analyses/leaf_guard_rules.json."""
import copy, hashlib, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import leaf_guard as LG

RULES = [r for r in json.load(open(os.path.join(REPO, "analyses", "leaf_guard_rules.json"), encoding="utf-8")) if r["id"].startswith("m913-")]
assert len(RULES) == 5, [r["id"] for r in RULES]
LATER, EARLIER = "2026-12-16T10:00:00+00:00", "2026-12-01T10:00:00+00:00"


def setup(root):
    os.makedirs(os.path.join(root, "tools"))
    with open(os.path.join(root, "drive_master.csv"), "wb") as f:
        f.write(b"file,x\na,1\nb,2\nc,3\n")
    md5 = hashlib.md5(open(os.path.join(root, "drive_master.csv"), "rb").read()).hexdigest()
    dep = {"blocks": {"B": {"producerStages": ["s"], "inputFiles": ["analyses/new/f.json"]}, "C": {"producerStages": [], "inputFiles": []}}}
    with open(os.path.join(root, "tools", "stamp_dependencies.json"), "w", encoding="utf-8") as f:
        json.dump(dep, f)
    return md5


def unexpected(prev, cur):
    return LG.guard(prev, cur, RULES)["unexpected"]


def main():
    with tempfile.TemporaryDirectory() as root:
        md5 = setup(root)
        LG.ROOT = root
        os.environ["XT_RUN_STARTED_AT"] = LATER

        # 1. computedAtNote: any block with a declared producer; null -> run start only
        prev = {"_artifactStamps": {"B": {"computedAt": None, "computedAtNote": "n"}, "C": {"computedAt": None, "computedAtNote": "n"}}}
        cur = {"_artifactStamps": {"B": {"computedAt": LATER}, "C": {"computedAt": LATER}}}
        assert unexpected(prev, cur) == ["_artifactStamps/C/computedAtNote"], "only the block with a declared producer is licensed"
        cur["_artifactStamps"]["B"]["computedAt"] = "2026-12-16T11:11:11+00:00"
        assert "_artifactStamps/B/computedAtNote" in unexpected(prev, cur), "a computedAt that is not a recorded run start is refused"
        prev["_artifactStamps"]["B"]["computedAt"] = EARLIER
        cur["_artifactStamps"]["B"]["computedAt"] = LATER
        assert "_artifactStamps/B/computedAtNote" in unexpected(prev, cur), "previous computedAt must be null"

        # 2. renamed declared input path
        stamp = lambda ident: {"corpusHash": md5, "computationStatus": "computed", "declaredIdentity": {"inputFileMd5": ident}}
        prev = {"_artifactStamps": {"B": stamp({"analyses/f.json": "old"})}}
        cur = {"_artifactStamps": {"B": stamp({"analyses/new/f.json": "new"})}}
        assert unexpected(prev, cur) == [], "moved declared input: the old path key may vanish"
        cur_bad = {"_artifactStamps": {"B": stamp({"analyses/new/g.json": "new"})}}
        assert unexpected(prev, cur_bad) == ["_artifactStamps/B/declaredIdentity/inputFileMd5/analyses/f.json"], "no same-name successor: refused"
        prev_decl = {"_artifactStamps": {"B": stamp({"analyses/new/f.json": "old"})}}
        cur_gone = {"_artifactStamps": {"B": stamp({"analyses/new/h.json": "x"})}}
        assert unexpected(prev_decl, cur_gone), "an input that is still declared may not vanish"
        cur_stale = copy.deepcopy(cur); cur_stale["_artifactStamps"]["B"]["corpusHash"] = "0" * 32
        assert unexpected(prev, cur_stale), "a stamp not on the live master is refused"
        up_prev = {"_artifactStamps": {"B": {"corpusHash": md5, "computationStatus": "computed", "upstreamHashes": {"inputFileMd5": {"analyses/f.json": "o"}}}}}
        up_cur = {"_artifactStamps": {"B": {"corpusHash": md5, "computationStatus": "computed", "upstreamHashes": {"inputFileMd5": {"analyses/new/f.json": "n"}}}}}
        assert unexpected(up_prev, up_cur) == [], "upstreamHashes section too"

        # 3. carried -> computed with a registered result that keeps another master's md5
        pst = {"carriedForward": True, "basisNDrives": 2, "computedAt": EARLIER, "corpusHash": "e" * 32}
        cst = {"corpusHash": md5, "computationStatus": "computed", "computedAt": LATER}
        prev = {"_artifactStamps": {"B": pst}}
        cur = {"_artifactStamps": {"B": cst}, "B": {"corpusDrives": 3, "registeredMasterMd5": "f" * 32}}
        assert unexpected(prev, cur) == [], "drive count equals the live master and exceeds the previous basis: licensed"
        only_old = [r for r in json.load(open(os.path.join(REPO, "analyses", "leaf_guard_rules.json"), encoding="utf-8")) if r["id"].startswith("m834-stamp-carried")]
        assert LG.guard(prev, cur, only_old)["nUnexpected"] == 2, "the M834 rule (all evidence must match) still refuses it: it is not loosened"
        cur2 = copy.deepcopy(cur); cur2["B"]["corpusDrives"] = 2
        assert len(unexpected(prev, cur2)) == 2, "a count that is not the live row count is refused"
        cur3 = {"_artifactStamps": {"B": cst}, "B": {"registeredMasterMd5": "f" * 32}}
        assert len(unexpected(prev, cur3)) == 2, "a foreign md5 with no count evidence is refused"
        cur4 = {"_artifactStamps": {"B": cst}, "B": {"corpusDrives": 3, "carriedForward": True}}
        assert len(unexpected(prev, cur4)) == 2, "a block that still declares itself carried is refused"
        os.environ.pop("XT_RUN_STARTED_AT", None)
    print("test_leaf_guard_m913: OK")


if __name__ == "__main__":
    main()
