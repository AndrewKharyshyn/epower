"""M952 (self-audit 2026-12-22, ingestion safety): every test file is run by the CI list, or is excluded here with a reason.
ci_local.py reads the same list, so a test file that is not named there is run by nothing."""
import glob, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
EXCLUDED = {
    "test_cohort_p0.py": "legacy known-answer check bound to the pre-import path /mnt/project",
    "test_schema_contract.py": "legacy check bound to the pre-import path /mnt/project; needs a staged raw directory",
}


def unlisted(files, ci_text, excluded):
    """test files neither named in a run line of ci.yml nor excluded."""
    run = {tok for line in ci_text.splitlines() for tok in line.split() if tok.endswith(".py")}
    return sorted(f for f in files if f not in run and f not in excluded)


def main():
    files = [f.replace(os.sep, "/") for pat in ("test_*.py", "tests/**/test_*.py")
             for f in glob.glob(pat, root_dir=ROOT, recursive=True)]
    ci = open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8").read()
    assert unlisted(["a/test_x.py", "a/test_y.py"], "  python a/test_x.py\n", {}) == ["a/test_y.py"]
    missing = unlisted(files, ci, EXCLUDED)
    gone = sorted(k for k in EXCLUDED if k not in files)
    if missing or gone:
        print("FAIL test_ci_lists_every_test: unlisted %s; stale exclusions %s" % (missing, gone))
        sys.exit(1)
    print("OK test_ci_lists_every_test (%d test files, %d excluded)" % (len(files), len(EXCLUDED)))


if __name__ == "__main__":
    main()
