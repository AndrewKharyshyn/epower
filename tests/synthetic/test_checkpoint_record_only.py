"""M913 (resume robustness): an edit of a top-level analyses/*.json record that no stage code names must not change the checkpoint base key; an edit of a file
that a stage names (or declares as output / STAGE_INPUTS) still must; XT_CHECKPOINT_TRACK_ALL_DATA=1 restores the old behaviour. Known-answer test on a toy root."""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import ingest_checkpoint as ICP


def write(root, rel, s):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def base(root, stages):
    os.environ.pop("XT_CHECKPOINT_TRACK_ALL_DATA", None)
    return ICP.Checkpoints(root, stages).begin()


def main():
    with tempfile.TemporaryDirectory() as root:
        write(root, "tools/a.py", "x = open('analyses/M1_input.json').read()\n")
        write(root, "tools/b.py", "y = 'analyses/M1_declared_out.json'\n")
        write(root, "tools/ingest_stages.json", json.dumps({"stages": []}))
        write(root, "analyses/M1_input.json", '{"v": 1}')                # named by a stage: an input
        write(root, "analyses/M1_declared_out.json", '{"v": 1}')         # a declared output
        write(root, "analyses/M1_record.json", '{"v": 1}')               # named by nobody: a record
        write(root, "analyses/sub/M1_nested.json", '{"v": 1}')           # nested: never a record (only top-level files qualify)
        write(root, "data/plain.json", '{"v": 1}')                       # outside analyses/: always data
        stages = [{"id": "a", "cmd": ["python3", "tools/a.py"], "outputs": ["analyses/M1_declared_out.json"]}, {"id": "b", "cmd": ["python3", "tools/b.py"], "outputs": []}]
        k0 = base(root, stages)
        write(root, "analyses/M1_record.json", '{"v": 2}')
        assert base(root, stages) == k0, "a record edit must not change the base key"
        for rel in ("analyses/M1_input.json", "analyses/M1_declared_out.json", "analyses/sub/M1_nested.json", "data/plain.json"):
            write(root, rel, '{"v": 99}')
            k1 = base(root, stages)
            assert k1 != k0, "edit of %s must change the base key" % rel
            write(root, rel, '{"v": 1}')
            assert base(root, stages) == k0
        # a stage that starts naming the record turns it into an input (stem or file name occurrence is enough)
        write(root, "tools/b.py", "y = 'analyses/M1_declared_out.json'\nz = 'M1_record'\n")
        k_named = base(root, stages)
        write(root, "analyses/M1_record.json", '{"v": 3}')
        assert base(root, stages) != k_named, "a record named by stage code is an input"
        # escape hatch: old behaviour
        write(root, "tools/b.py", "y = 'analyses/M1_declared_out.json'\n")
        os.environ["XT_CHECKPOINT_TRACK_ALL_DATA"] = "1"
        try:
            ka = ICP.Checkpoints(root, stages).begin()
            write(root, "analyses/M1_record.json", '{"v": 4}')
            assert ICP.Checkpoints(root, stages).begin() != ka, "XT_CHECKPOINT_TRACK_ALL_DATA=1 tracks every data file"
        finally:
            os.environ.pop("XT_CHECKPOINT_TRACK_ALL_DATA", None)
    print("test_checkpoint_record_only: OK")


if __name__ == "__main__":
    main()
