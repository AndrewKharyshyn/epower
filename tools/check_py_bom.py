#!/usr/bin/env python3
"""M913: a Python file written with a UTF-8 byte-order mark (the default of Windows PowerShell `Set-Content -Encoding utf8` / `Out-File`) breaks `python file.py` shebang-less runs of some tools and
pollutes diffs. This check fails on a BOM in a NEW .py file (added relative to a base ref, plus untracked files that are not ignored). Existing files that already carry one are listed as legacy
(KNOWN_LEGACY) and do not fail: rewriting them is a separate, reviewed edit.
Usage: python tools/check_py_bom.py [--base origin/main] [--all]     (--all scans every tracked .py: new BOMs fail, legacy ones are reported)"""
import argparse, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BOM = b"\xef\xbb\xbf"
KNOWN_LEGACY = {"tests/synthetic/test_m901_gtr_closure_decimation.py"}      # tracked before this check existed (M901)


def _git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, check=False)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def has_bom(path):
    try:
        with open(path, "rb") as f:
            return f.read(3) == BOM
    except OSError:
        return False


def candidates(root, base, scan_all=False):
    """-> sorted repo-relative .py paths to inspect: every tracked file (scan_all) or files added since `base` plus untracked, non-ignored files."""
    out = set()
    if scan_all:
        out |= set(_git(root, "ls-files", "--", "*.py")[1].split("\n"))
    else:
        rc, txt = _git(root, "diff", "--name-only", "--diff-filter=A", base + "...HEAD", "--", "*.py")
        if rc != 0:                                              # the base ref is not available (shallow clone, offline): fall back to every file added in the current branch history
            rc, txt = _git(root, "diff", "--name-only", "--diff-filter=A", base, "--", "*.py")
        out |= set(txt.split("\n"))
        out |= set(_git(root, "diff", "--name-only", "--diff-filter=A", "HEAD", "--", "*.py")[1].split("\n"))          # staged / working-tree additions
    out |= set(_git(root, "ls-files", "--others", "--exclude-standard", "--", "*.py")[1].split("\n"))
    return sorted(p for p in out if p.endswith(".py"))


def check(root, base="origin/main", scan_all=False):
    """-> {"bad": [new files with a BOM], "legacy": [known legacy files with a BOM], "checked": n}"""
    bad, legacy, n = [], [], 0
    for rel in candidates(root, base, scan_all):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        n += 1
        if has_bom(p):
            (legacy if rel in KNOWN_LEGACY else bad).append(rel)
    return {"bad": bad, "legacy": legacy, "checked": n}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    res = check(ROOT, a.base, a.all)
    print("check_py_bom: %d file(s) checked, %d new with a BOM, %d legacy" % (res["checked"], len(res["bad"]), len(res["legacy"])))
    for p in res["bad"]:
        print("  BOM: %s  (rewrite without it: the Write tool, or [IO.File]::WriteAllText(path, text, (New-Object Text.UTF8Encoding $false)))" % p)
    return 1 if res["bad"] else 0


if __name__ == "__main__":
    sys.exit(main())
