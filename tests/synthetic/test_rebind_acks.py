"""M930c (Director C6): tools/rebind_acks.py refuses without a matching equivalence certificate and STOPs on perturbed content. Constructed masters in a temporary directory; the real repo files are never written."""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
cwd0 = os.getcwd()
import rebind_acks as R          # chdir to the repo root on import
import distance_source as DS
os.chdir(cwd0)

H = ["file", "odo_start", "odo_end", "distance_km", "distance_source", "x"]
old = [H, ["a", "1", "2", "1", "", "p"], ["b", "2", "4", "2", "", "q"]]
new = [H, ["a", "1", "2", "1", "odo_endpoint", "p"], ["b", "2", "4", "2", "odo_endpoint", "q"]]
bad = [H, ["a", "1", "2", "1", "odo_endpoint", "CHANGED"], ["b", "2", "4", "2", "odo_endpoint", "q"]]


def run_cert(old_rows, new_rows, cert_edit=None, pred=None):
    d = tempfile.mkdtemp()
    os.chdir(d)
    os.makedirs("runs"), os.makedirs("analyses")
    open(R.BACKUP, "wb").write(DS.render(old_rows))
    open("drive_master.csv", "wb").write(DS.render(new_rows))
    cert = {"oldMd5": R.md5(R.BACKUP), "newMd5": R.md5("drive_master.csv"), "dropHashOld": DS.drop_hash(old_rows), "dropHashNew": DS.drop_hash(new_rows), "equivalent": DS.drop_hash(old_rows) == DS.drop_hash(new_rows)}
    if cert_edit:
        cert.update(cert_edit)
    json.dump(cert, open(R.CERT, "w", encoding="utf-8"))
    try:
        return R.certificate(pred if pred is not None else cert["oldMd5"])
    except SystemExit as e:
        return "STOP"
    finally:
        os.chdir(cwd0)


ok = run_cert(old, new)
assert ok != "STOP" and ok[0] != ok[1]                                   # equivalent masters, predecessor bound to the old one: accepted
assert run_cert(old, bad) == "STOP"                                      # a cell outside distance_source changed: stop
assert run_cert(old, new, cert_edit={"newMd5": "0" * 32}) == "STOP"      # certificate does not match the recomputation
assert run_cert(old, new, pred="f" * 32) == "STOP"                       # predecessor not bound to the old master
assert run_cert(old, new, cert_edit={"equivalent": False}) == "STOP"
d = tempfile.mkdtemp(); os.chdir(d)
try:
    R.certificate("x")
    raise AssertionError("no backup must stop")
except SystemExit:
    pass
finally:
    os.chdir(cwd0)
print("OK test_rebind_acks")
