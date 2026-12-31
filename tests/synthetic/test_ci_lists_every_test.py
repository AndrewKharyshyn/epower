"""M952 (self-audit 2026-12-22, ingestion safety): every test file is run by the CI list, or is excluded here with a reason.
ci_local.py reads the same list, so a test file that is not named there is run by nothing."""
import glob, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
EXCLUDED = {}      # M1010 (audit E14): the two legacy /mnt/project checks were retired


def unlisted(files, ci_text, excluded):
    """test files neither named in a run line of ci.yml nor excluded."""
    run = {tok for line in ci_text.splitlines() for tok in line.split() if tok.endswith((".py", ".js"))}
    return sorted(f for f in files if f not in run and f not in excluded)


def main():
    files = [f.replace(os.sep, "/") for pat in ("test_*.py", "tests/**/test_*.py", "test_*.js", "tests/**/test_*.js")
             for f in glob.glob(pat, root_dir=ROOT, recursive=True)]
    ci = open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8").read()
    assert unlisted(["a/test_x.py", "a/test_y.py"], "  python a/test_x.py\n", {}) == ["a/test_y.py"]
    rc = open(os.path.join(ROOT, "release_check.py"), encoding="utf-8").read()
    ci += " " + " ".join(re.findall(r'"node", "(test_[\w]+\.js)"', rc))     # M1010: the release gate runs some JS tests itself
    missing = unlisted(files, ci, EXCLUDED)
    gone = sorted(k for k in EXCLUDED if k not in files)
    if missing or gone:
        print("FAIL test_ci_lists_every_test: unlisted %s; stale exclusions %s" % (missing, gone))
        sys.exit(1)
    print("OK test_ci_lists_every_test (%d test files, %d excluded)" % (len(files), len(EXCLUDED)))


if __name__ == "__main__":
    main()
