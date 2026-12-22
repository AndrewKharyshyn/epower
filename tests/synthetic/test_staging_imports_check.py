"""M939: tools/staging_imports_check.py finds a repo-local module that the release gate's post-step chain imports but release_check.py does not stage (the M939 failure: sample_bounds.py)."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import staging_imports_check as SIC

assert SIC.check() == {}, SIC.check()                       # the repository as committed stages everything its post-step imports
orig = SIC.declared


def without(name):
    d = orig()
    d.pop(name)
    return d


SIC.declared = lambda: without("sample_bounds.py")
miss = SIC.check()
assert "sample_bounds.py" in miss and "records_disclosure.py" in miss["sample_bounds.py"], miss
SIC.declared = orig
print("test_staging_imports_check: OK")
