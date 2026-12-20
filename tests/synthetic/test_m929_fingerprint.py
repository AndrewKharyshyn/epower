"""M929 (D2, analyses/M929_spec.md Rev 2): the skip-unchanged fingerprint covers the cloud store CONTENT (manifest.json and conflicts.csv), and the rendering / identity stages are never skipped."""
import os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import run_fingerprint as RF

assert RF.FP_VERSION >= 3
for s in ("build_html", "dump_tabs", "semantic_gate", "jsdom", "release_identity", "release_check", "state", "static_preflight", "preflight"):
    assert s in RF.ALWAYS_RUN, s

old = os.environ.pop("XT_CLOUD_STORE", None)
try:
    assert RF.cloud_store_identity() is None                                   # no store configured
    d = tempfile.mkdtemp(prefix="m929_store_")
    os.environ["XT_CLOUD_STORE"] = d
    assert RF.cloud_store_identity() is not None                               # a directory without files still has a stable identity
    open(os.path.join(d, "manifest.json"), "w", encoding="utf-8", newline="").write('{"store_digest": "a"}')
    open(os.path.join(d, "conflicts.csv"), "w", encoding="utf-8", newline="").write("stream,timestamp_utc\n")
    i1 = RF.cloud_store_identity()
    assert i1 == RF.cloud_store_identity()                                     # deterministic
    open(os.path.join(d, "manifest.json"), "w", encoding="utf-8", newline="").write('{"store_digest": "b"}')
    i2 = RF.cloud_store_identity()
    assert i2 != i1                                                            # a changed manifest changes the identity
    open(os.path.join(d, "conflicts.csv"), "w", encoding="utf-8", newline="").write("stream,timestamp_utc\nOdometer,2026-01-01\n")
    assert RF.cloud_store_identity() != i2                                     # so does conflicts.csv
    os.environ["XT_CLOUD_STORE"] = os.path.join(d, "missing")
    assert RF.cloud_store_identity() is None
finally:
    os.environ.pop("XT_CLOUD_STORE", None)
    if old is not None:
        os.environ["XT_CLOUD_STORE"] = old
print("OK test_m929_fingerprint")
