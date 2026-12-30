"""M998 audit (issue 20): STATE.md names the same milestone, master and payload key count as the files it describes. Run `python tools/state.py` before committing a milestone."""
import hashlib, json, os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def problems(state, changelog, master_md5, keys):
    out = []
    head = re.search(r"^## (M\d+[a-z]?)\b", changelog, re.M)
    got = re.search(r"CHANGELOG head: ## (M\d+[a-z]?)\b", state)
    if not head or not got or head.group(1) != got.group(1):
        out.append("milestone %s, CHANGELOG head %s" % (got and got.group(1), head and head.group(1)))
    if master_md5 not in state:
        out.append("master MD5 %s not named" % master_md5[:8])
    if not re.search(r"summary_arrays\.json: %d top-level keys" % keys, state):
        out.append("payload key count is not %d" % keys)
    return out


def main():
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    bad = problems(text("STATE.md"), text("CHANGELOG.md"), md5, len(json.loads(text("summary_arrays.json"))))
    assert not bad, "STATE.md is stale (run python tools/state.py): " + "; ".join(bad)
    assert problems("CHANGELOG head: ## M1 (x)", "## M2 (y)\n", "ab" * 16, 3)      # a stale state is reported
    print("test_state_current: OK")


if __name__ == "__main__":
    main()
