#!/usr/bin/env python3
"""M930c (Director ruling, equivalence re-point): the master equivalence certificate and its recomputation.
valid(live_md5) recomputes everything from the pre-change backup and the live master (never trusts the certificate file alone): the md5 of the master with the column `distance_source` dropped must be equal
for both, the certificate must name exactly these two MD5s and say equivalent, and the live MD5 must be the certificate's newMd5. Returns a dict {"ok", "old", "new", "certSha256", "why"}."""
import hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import distance_source as DS

CERT = os.path.join(ROOT, "analyses", "M930c_equivalence.json")
BACKUPS = [os.path.join(ROOT, "runs", "drive_master_before_M930c.csv"),
           os.path.join(os.path.dirname(ROOT), "master_backup_M930c", "drive_master_before_M930c.csv")]   # the second copy lives outside the repo and outside runs/


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def valid(live_md5, master=None, cert_path=CERT, backups=None):
    bad = lambda why: {"ok": False, "why": why}
    if not os.path.exists(cert_path):
        return bad("no equivalence certificate")
    cert = json.load(open(cert_path, encoding="utf-8"))
    backup = next((b for b in (backups or BACKUPS) if os.path.exists(b) and md5(b) == cert.get("oldMd5")), None)
    if backup is None:
        return bad("no backup of the old master whose md5 equals the certificate's oldMd5")
    master = master or os.path.join(ROOT, "drive_master.csv")
    if md5(master) != live_md5 or cert.get("newMd5") != live_md5:
        return bad("the live master is not the certificate's newMd5")
    old_rows, _ = DS.read_rows(backup)
    new_rows, _ = DS.read_rows(master)
    d_old, d_new = DS.drop_hash(old_rows), DS.drop_hash(new_rows)
    if d_old != d_new or cert.get("dropHashOld") != d_old or cert.get("dropHashNew") != d_new or cert.get("equivalent") is not True:
        return bad("the masters differ outside distance_source or the certificate does not match the recomputation")
    if len(old_rows) != len(new_rows):
        return bad("row counts differ")
    with open(cert_path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    return {"ok": True, "old": cert["oldMd5"], "new": cert["newMd5"], "certSha256": sha, "rows": len(new_rows) - 1}
