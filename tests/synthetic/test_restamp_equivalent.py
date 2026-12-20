"""M930c (Director C4): the 'equivalent' restamp kind of tools/restamp_ingest.py and tools/master_equivalence.py. Constructed payloads and masters in a temporary directory; git HEAD and the consumer scan are patched, the repository is never written."""
import copy, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import restamp_ingest as R
import master_equivalence as ME
import distance_source as DS

OLD, NEW = "a" * 32, "b" * 32
EQ = {"ok": True, "old": OLD, "new": NEW, "certSha256": "c" * 64}
HEAD = {"meta": {"totalDrives": 10}, "blkA": {"x": 1}, "blkB": {"x": 2}, "drivingMix": {"x": 3}, "changed": {"x": 4}, "wrongHash": {"x": 5}}
ARR = copy.deepcopy(HEAD)
ARR["changed"] = {"x": 99}
ARR["_artifactStamps"] = {k: {"corpusHash": OLD, "computedAt": "t0", "computationStatus": "computed"} for k in ("blkA", "blkB", "drivingMix", "changed")}
ARR["_artifactStamps"]["wrongHash"] = {"corpusHash": "d" * 32}
R._head_arrays = lambda: HEAD
R.consumer_keys = lambda: {"drivingMix"}


def stops(arrays, eq=EQ):
    try:
        R.plan(arrays["_artifactStamps"], NEW, 10, arrays, eq)
        return None
    except ValueError as e:
        return str(e)


# only the unchanged, non-consumer blocks at the old MD5 are re-pointed; the rest STOPs
msg = stops(ARR)
assert msg and "changed" in msg and "drivingMix" in msg and "wrongHash" in msg and "blkA" not in msg, msg
ok = copy.deepcopy(ARR)
for k in ("changed", "drivingMix", "wrongHash"):
    ok["_artifactStamps"].pop(k)
todo = R.plan(ok["_artifactStamps"], NEW, 10, ok, EQ)
assert sorted((t[0], t[1]) for t in todo) == [("blkA", "equivalent"), ("blkB", "equivalent")], todo
assert stops(ok, None) is not None                                      # no valid certificate: STOP as today
bad_drives = copy.deepcopy(ok)
bad_drives["meta"]["totalDrives"] = 11
assert stops(bad_drives) is not None                                    # drive count differs from HEAD
cert_wrong = dict(EQ, old="e" * 32)
assert stops(ok, cert_wrong) is not None                                # stamps are not at the certificate's old MD5

# apply: undeclared stamp -> corpusHash + legacy reissue fields, NO stampLineage (M518 gate); declared-like stamp -> corpusHash only; computedAt/status kept; idempotent
d = tempfile.mkdtemp()
R.ROOT = d
ok["_artifactStamps"]["blkB"]["declaredIdentity"] = {"corpusHash": OLD}
ok["_artifactStamps"]["blkB"]["stampLineage"] = [{"identity": {"corpusHash": "z" * 32}, "reason": "earlier"}]
json.dump(ok, open(os.path.join(d, "summary_arrays.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
R.apply_equivalent(["blkA", "blkB"], EQ, "M930c", "2026-12-20T00:00:00+00:00")
after = json.load(open(os.path.join(d, "summary_arrays.json"), encoding="utf-8"))
a, b = after["_artifactStamps"]["blkA"], after["_artifactStamps"]["blkB"]
assert a["corpusHash"] == NEW and a["computedAt"] == "t0" and a["computationStatus"] == "computed"
assert a["reissuedFrom"] == OLD and "c" * 64 in a["reissueNote"] and "stampLineage" not in a and "declaredIdentity" not in a     # undeclared stamp: never a declared-dependency field
assert b["corpusHash"] == NEW and "reissuedFrom" not in b and b["stampLineage"] == [{"identity": {"corpusHash": "z" * 32}, "reason": "earlier"}]   # declared stamp: lineage untouched here
assert after["blkA"] == HEAD["blkA"] and after["blkB"] == HEAD["blkB"]
assert R.plan(after["_artifactStamps"], NEW, 10, after, EQ) == []       # idempotent: nothing stale afterwards
# master_equivalence.valid recomputes the drop-column hash from the backup and the live master
H = ["file", "odo_start", "odo_end", "distance_km", "distance_source", "x"]
old = [H, ["a", "1", "2", "1", "", "p"]]
new = [H, ["a", "1", "2", "1", "odo_endpoint", "p"]]
bad = [H, ["a", "1", "2", "1", "odo_endpoint", "CHANGED"]]


def build(old_rows, new_rows, cert_edit=None):
    t = tempfile.mkdtemp()
    b, m, c = os.path.join(t, "old.csv"), os.path.join(t, "drive_master.csv"), os.path.join(t, "cert.json")
    open(b, "wb").write(DS.render(old_rows)), open(m, "wb").write(DS.render(new_rows))
    cert = {"oldMd5": ME.md5(b), "newMd5": ME.md5(m), "dropHashOld": DS.drop_hash(old_rows), "dropHashNew": DS.drop_hash(new_rows), "equivalent": DS.drop_hash(old_rows) == DS.drop_hash(new_rows)}
    cert.update(cert_edit or {})
    json.dump(cert, open(c, "w", encoding="utf-8"))
    return ME.valid(ME.md5(m), master=m, cert_path=c, backups=[b])


assert build(old, new)["ok"] is True
assert build(old, bad)["ok"] is False                                   # a cell outside the column differs
assert build(old, new, {"newMd5": "0" * 32})["ok"] is False
assert build(old, new, {"equivalent": False})["ok"] is False
# M930c: a letter-suffixed milestone label is recognised (the post-step idempotence regex of patch_m284_data.py does not match it)
assert R.letter_suffixed("M930c") and not R.letter_suffixed("M919") and not R.letter_suffixed(None)
print("OK test_restamp_equivalent")
