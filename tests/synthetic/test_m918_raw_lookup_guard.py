"""M918 known-answer test: project_paths.raw_lookup_report / assert_raw_lookup count unresolved, ambiguous and non-canonical keys and the stop fires
(a deliberately unresolvable key, a duplicate digit match, a file outside raw_manifest.json); the master keys all resolve when raw/ is present; and no
tool outside the allow-list calls the bare resolve_raw (which misses compact keys: 367 of 878 master keys)."""
import os, re, sys, tempfile
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO)
import project_paths as PP

with tempfile.TemporaryDirectory() as d:
    for n in ("2031-08-13 14-46-01.csv", "2031-08-14 10-00-00.csv", "20310814_100000.csv"):
        open(os.path.join(d, n), "w", encoding="utf-8").write("time\n")
    r = PP.raw_lookup_report(["20310813_144601.csv"], d)
    assert r["nExamined"] == 1 and r["nRawUnresolved"] == 0 and r["nAmbiguous"] == 0, r
    assert PP.raw_lookup_report(["20990101_000000.csv"], d)["nRawUnresolved"] == 1
    assert PP.raw_lookup_report(["20310814_100000.csv"], d)["nAmbiguous"] == 1          # two on-disk files share the stamp
    assert PP.raw_lookup_report(["20310813_144601.csv"], d)["nNonCanonical"] == 1       # not a canonical raw_manifest.json entry
    for keys in (["20990101_000000.csv"], ["20310814_100000.csv"], ["20310813_144601.csv"]):
        try:
            PP.assert_raw_lookup(keys, d)
        except SystemExit as e:
            assert "M918" in str(e)
        else:
            raise AssertionError("the stop did not fire for %s" % keys)

raw = os.environ.get("XT_RAW_DIR") or os.path.join(REPO, "raw")
master = os.path.join(REPO, "drive_master.csv")
if os.path.isdir(raw) and os.path.exists(master):
    import csv
    with open(master, encoding="utf-8", newline="") as fh:
        keys = [row["file"] for row in csv.DictReader(fh)]
    rep = PP.assert_raw_lookup(keys, raw)
    assert rep["nExamined"] == len(keys) and rep["nRawUnresolved"] == 0, rep

ALLOW = {"project_paths.py", "m917_hp_tally_reconcile.py", "m918_resolver_audit.py", "m883_frame_check_all.py", "audit_extract.py", "start_hazard_feasibility.py"}
bad = []
for base in (os.path.join(REPO, "tools"), REPO):
    for n in os.listdir(base):
        if n.endswith(".py") and n not in ALLOW and os.path.isfile(os.path.join(base, n)):
            src = open(os.path.join(base, n), encoding="utf-8").read()
            if re.search(r"(?<![\w.])(PP\.|project_paths\.)?resolve_raw\(", src) and "def resolve_raw(" not in src:
                bad.append(os.path.join(os.path.basename(base), n))
assert not bad, "bare resolve_raw (misses compact keys; use resolve_raw_any + assert_raw_lookup, M918): %s" % bad
print("ok")