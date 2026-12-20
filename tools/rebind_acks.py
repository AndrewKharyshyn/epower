#!/usr/bin/env python3
"""M930c: re-bind a recurring acknowledgement to a master that is certified equivalent to the one the acknowledgement was issued on (Director ruling of M930c, conditional accept, extending
analyses/M919_gtr_director_ruling.json q3 and analyses/M919_lost_leaf_director_ruling.json). Never typed: the acknowledged content is read from the live stop record and compared with the predecessor.
Preconditions, all recomputed here (nothing is taken on trust): the predecessor ack is bound to the OLD master MD5; the live master MD5 is the NEW one; the two masters are identical once the column
`distance_source` is dropped (md5 recomputed from the pre-change backup and the live file); every content binding equals the predecessor's. Any difference prints a stop and exits 1; nothing is written.
Refuses without a backup of the old master (runs/drive_master_before_M930c.csv) and without analyses/M930c_equivalence.json agreeing with the recomputation.
Usage: python tools/rebind_acks.py flip | urban LOG | lostleaf
Wording of the written files: 'acknowledgement re-bound to the M930c master (content unchanged; equivalent per M930c_equivalence)'; never re-validated or confirmed."""
import hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import distance_source as DS

RULING = "analyses/M930c_ack_director_ruling.json"
CERT = "analyses/M930c_equivalence.json"
BACKUP = "runs/drive_master_before_M930c.csv"
NOTE = "acknowledgement re-bound to the M930c master (content unchanged; equivalent per M930c_equivalence); written by tools/rebind_acks.py from the live stop record"
OWNER = "none: no Andrii approval implied or required"


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def stop(problems):
    print(json.dumps({"ok": False, "stop": problems}))
    sys.exit(1)


def certificate(pred_md5):
    """Recompute the equivalence; return (old, new) MD5 or stop."""
    problems = []
    if not os.path.exists(BACKUP) or not os.path.exists(CERT):
        stop(["no backup of the old master or no equivalence certificate: refusing"])
    cert = load(CERT)
    old_rows, _ = DS.read_rows(BACKUP)
    new_rows, _ = DS.read_rows("drive_master.csv")
    d_old, d_new = DS.drop_hash(old_rows), DS.drop_hash(new_rows)
    old, new = md5(BACKUP), md5("drive_master.csv")
    if d_old != d_new:
        problems.append("masters differ outside distance_source")
    if cert.get("oldMd5") != old or cert.get("newMd5") != new or cert.get("dropHashOld") != d_old or cert.get("dropHashNew") != d_new or cert.get("equivalent") is not True:
        problems.append("certificate does not match the recomputation")
    if pred_md5 != old:
        problems.append("predecessor ack is not bound to the old master")
    if problems:
        stop(problems)
    return old, new


def write(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def flip():
    import gtr_family_refresh_splice as G
    prev = load("analyses/M919_gtr_flip_ack.json")
    old, new = certificate(prev["driveMasterMd5"])
    axes = load("analyses/M377_O_blocks.json")["sensitivity"]["axes"]
    sha = G._axes_sha(axes)
    flips = [{"axis": r["axis"], "fgen": r["fgen"]} for r in axes if r["fgen"] >= 0.5]
    key = lambda x: x["axis"]
    problems = []
    if sha != prev["sensitivityAxesSha256"]:
        problems.append("axes content differs from the predecessor ack")
    if sorted(prev["acknowledged"], key=key) != sorted(flips, key=key):
        problems.append("flipped (axis, fgen) set differs from the predecessor ack")
    if problems:
        stop(problems)
    write("analyses/M930c_gtr_flip_ack.json", {"ruling": RULING, "alsoCites": ["analyses/M919_gtr_director_ruling.json", "analyses/M908_gtr_director_ruling.json"], "supersedes": "analyses/M919_gtr_flip_ack.json",
                                              "driveMasterMd5": new, "previousDriveMasterMd5": old, "sensitivityAxesSha256": sha, "acknowledged": flips, "ownerDecision": OWNER, "note": NOTE})
    print(json.dumps({"ok": True, "file": "analyses/M930c_gtr_flip_ack.json", "driveMasterMd5": new, "flips": len(flips)}))


def urban(log):
    prev = load("analyses/M919_urban_week_block_ack.json")
    old, new = certificate(prev["masterMd5"])
    rec = None
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("{") and '"bands"' in line:
                rec = json.loads(line)
    problems = []
    if rec is None:
        problems.append("no band digest in the stage log")
    else:
        if rec["bands"] != prev["bands"]:
            problems.append("per-band verdicts/intervals differ from the predecessor ack")
        if rec["overallVerdict"] != prev["overallVerdict"]:
            problems.append("overall verdict differs from the predecessor ack")
        if rec["outsideAllowList"]:
            problems.append("payload paths outside the allow list: %s" % rec["outsideAllowList"][:5])
    if problems:
        stop(problems)
    write("analyses/M930c_urban_week_block_ack.json", {"ruling": RULING, "alsoCites": ["analyses/M919_gtr_director_ruling.json", "analyses/M908_urban_week_block_director_ruling.json"],
                                                      "supersedes": "analyses/M919_urban_week_block_ack.json", "masterMd5": new, "previousMasterMd5": old, "nDrives": prev["nDrives"],
                                                      "overallVerdict": rec["overallVerdict"], "bands": rec["bands"], "ownerDecision": OWNER, "note": NOTE})
    print(json.dumps({"ok": True, "file": "analyses/M930c_urban_week_block_ack.json", "masterMd5": new}))


def lostleaf():
    """Same assertions as the M919 ack (tools/m919_write_acks.py lostleaf): previous values from git HEAD, the live state from the master and data_health.json; any difference stops."""
    import subprocess
    import pandas as pd
    import records_disclosure as RD
    prev_ack = load("analyses/M919_lost_leaf_ack.json")
    old, new = certificate(prev_ack["masterMd5"])
    prev = json.loads(subprocess.run(["git", "show", "HEAD:summary_arrays.json"], capture_output=True, check=True).stdout.decode("utf-8"))
    rec = prev["records"][30]
    problems = []
    if rec["metric"] != "Maximum SoC":
        problems.append("records[30] is not Maximum SoC")
    pd_ = rec["disclosure"]
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    d = RD._cap_disclosure(dm, "soc_max", 100, "max", "%", "state of charge")
    top = dm.loc[dm["soc_max"].idxmax(), "file"]
    dh = load("data_health.json")["soc_spike"]
    ex = dh.get("range_excluded") or []
    if d["excludedByCap"] != 0:
        problems.append("excludedByCap != 0")
    if d["keptExtremum"] != 88.0 or pd_["keptExtremum"] != 88.0:
        problems.append("keptExtremum != 88.0")
    if d["cap"] != 100 or pd_["cap"] != 100:
        problems.append("cap != 100")
    if sorted(pd_["winnerFiles"]) != ["20260719_154351.csv"] or str(top) != "20260719_154351.csv":
        problems.append("winner changed: %s" % top)
    if len(ex) != 1 or ex[0].get("file") != "2026-12-11_20-57-47.csv" or ex[0].get("value") != 103.5 or ex[0].get("reason") != "range":
        problems.append("data_health soc_range entry does not match (file, value 103.5, reason range)")
    if pd_.get("rawExtremum") != 103.5:
        problems.append("previous rawExtremum is not 103.5")
    if sorted(prev_ack["leaves"]) != ["records/30/disclosure/excludedNote", "records/30/disclosure/rawExtremum"]:
        problems.append("the predecessor ack names other leaves")
    if prev_ack["leaves"]["records/30/disclosure/rawExtremum"]["previous"] != pd_["rawExtremum"] or prev_ack["leaves"]["records/30/disclosure/excludedNote"]["previous"] != pd_["excludedNote"]:
        problems.append("previous values differ from the predecessor ack")
    if problems:
        stop(problems)
    write("analyses/M930c_lost_leaf_ack.json", {"ruling": "analyses/M919_lost_leaf_director_ruling.json", "alsoCites": RULING, "masterMd5": new, "previousMasterMd5": old,
                                               "cause": {"source": "data_health.json soc_spike.range_excluded", "entry": ex[0], "rule": dh.get("range_rule")},
                                               "leaves": {"records/30/disclosure/rawExtremum": {"previous": pd_["rawExtremum"]}, "records/30/disclosure/excludedNote": {"previous": pd_["excludedNote"]}},
                                               "ownerDecision": OWNER, "note": NOTE})
    print(json.dumps({"ok": True, "file": "analyses/M930c_lost_leaf_ack.json", "masterMd5": new}))


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else ""
    if k == "lostleaf":
        lostleaf()
    elif k == "urban":
        urban(sys.argv[2])
    elif k == "flip":
        flip()
    else:
        print("usage: rebind_acks.py flip | urban LOG | lostleaf")
        sys.exit(2)
