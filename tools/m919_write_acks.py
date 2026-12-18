#!/usr/bin/env python3
"""M919: re-bind a recurring M908 acknowledgement to the M919 master (content unchanged), under the Director ruling analyses/M919_gtr_director_ruling.json (q3 limits).
Script-written from the live stop record, never typed: the acknowledged set and the content bindings are read from the current analysis files and compared with the
predecessor ack; any difference STOPs (the stop comes back to the Director). Usage: python tools/m919_write_acks.py flip
kinds: flip = analyses/M908_gtr_flip_ack.json -> analyses/M919_gtr_flip_ack.json (axes sha from analyses/M377_O_blocks.json)."""
import hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
RULING = "analyses/M919_gtr_director_ruling.json"
PREV_MD5 = "68d1189870cf86c8155ce248af29a465"


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def flip():
    import gtr_family_refresh_splice as G
    prev = load("analyses/M908_gtr_flip_ack.json")
    O = load("analyses/M377_O_blocks.json")
    axes = O["sensitivity"]["axes"]
    sha = G._axes_sha(axes)
    flips = [{"axis": r["axis"], "fgen": r["fgen"]} for r in axes if r["fgen"] >= 0.5]
    key = lambda x: x["axis"]
    same_set = sorted(prev["acknowledged"], key=key) == sorted(flips, key=key)
    live = md5("drive_master.csv")
    problems = []
    if prev["driveMasterMd5"] != PREV_MD5:
        problems.append("predecessor ack is not bound to the M918 master")
    if sha != prev["sensitivityAxesSha256"]:
        problems.append("axes content differs from the predecessor ack")
    if not same_set:
        problems.append("flipped (axis, fgen) set differs from the predecessor ack")
    if problems:
        print(json.dumps({"ok": False, "stop": problems})); sys.exit(1)
    out = {"ruling": RULING, "alsoCites": "analyses/M908_gtr_director_ruling.json", "supersedes": "analyses/M908_gtr_flip_ack.json",
           "driveMasterMd5": live, "previousDriveMasterMd5": PREV_MD5, "sensitivityAxesSha256": sha, "acknowledged": flips,
           "ownerDecision": "none: no Andrii approval implied or required",
           "note": "acknowledgement re-bound to the M919 master (content unchanged); written by tools/m919_write_acks.py from the stop record"}
    with open("analyses/M919_gtr_flip_ack.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(json.dumps({"ok": True, "file": "analyses/M919_gtr_flip_ack.json", "driveMasterMd5": live, "flips": len(flips)}))


def urban(log):
    """urban_week_block (M494): the stop's per-band content is read from the stage log of the discovery pass (the digest the stage prints), compared with the M908 ack, and only then re-bound."""
    prev = load("analyses/M908_urban_week_block_ack.json")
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
            problems.append("per-band verdicts/intervals differ from the M908 ack")
        if rec["overallVerdict"] != prev["overallVerdict"]:
            problems.append("overall verdict differs from the M908 ack")
        if rec["outsideAllowList"]:
            problems.append("payload paths outside the allow list: %s" % rec["outsideAllowList"][:5])
    if prev["masterMd5"] != PREV_MD5:
        problems.append("predecessor ack is not bound to the M918 master")
    if problems:
        print(json.dumps({"ok": False, "stop": problems})); sys.exit(1)
    live = md5("drive_master.csv")
    out = {"ruling": RULING, "alsoCites": "analyses/M908_urban_week_block_director_ruling.json", "supersedes": "analyses/M908_urban_week_block_ack.json",
           "masterMd5": live, "previousMasterMd5": PREV_MD5, "nDrives": prev["nDrives"], "overallVerdict": rec["overallVerdict"], "bands": rec["bands"],
           "ownerDecision": "none: no Andrii approval implied or required; the published state 'depends on the resampling unit' (3-10 km) carries over unchanged",
           "note": "acknowledgement re-bound to the M919 master (content unchanged); written by tools/m919_write_acks.py from the stage log"}
    with open("analyses/M919_urban_week_block_ack.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(json.dumps({"ok": True, "file": "analyses/M919_urban_week_block_ack.json", "masterMd5": live}))


def lostleaf():
    """Lost-leaf ack for the Maximum SoC record disclosure (Director ruling analyses/M919_lost_leaf_director_ruling.json, conditions 1 and 2). Previous values come from git HEAD
    (the payload the Director reviewed); the current state is asserted from the live master and the script-written data_health.json soc_range entry; any difference STOPs."""
    import subprocess
    import pandas as pd
    import records_disclosure as RD
    prev = json.loads(subprocess.run(["git", "show", "HEAD:summary_arrays.json"], capture_output=True, check=True).stdout.decode("utf-8"))
    rec = prev["records"][30]
    assert rec["metric"] == "Maximum SoC", rec["metric"]
    pd_ = rec["disclosure"]
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    d = RD._cap_disclosure(dm, "soc_max", 100, "max", "%", "state of charge")
    top = dm.loc[dm["soc_max"].idxmax(), "file"]
    dh = load("data_health.json")["soc_spike"]
    ex = dh.get("range_excluded") or []
    problems = []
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
    if problems:
        print(json.dumps({"ok": False, "stop": problems})); sys.exit(1)
    live = md5("drive_master.csv")
    out = {"ruling": "analyses/M919_lost_leaf_director_ruling.json", "masterMd5": live,
           "cause": {"source": "data_health.json soc_spike.range_excluded", "entry": ex[0], "rule": dh.get("range_rule")},
           "leaves": {"records/30/disclosure/rawExtremum": {"previous": pd_["rawExtremum"]}, "records/30/disclosure/excludedNote": {"previous": pd_["excludedNote"]}},
           "note": "written by tools/m919_write_acks.py; exact paths and previous values, valid for this master only"}
    with open("analyses/M919_lost_leaf_ack.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(json.dumps({"ok": True, "file": "analyses/M919_lost_leaf_ack.json", "masterMd5": live}))


if __name__ == "__main__":
    if sys.argv[1] == "lostleaf":
        lostleaf()
    elif sys.argv[1] == "urban":
        urban(sys.argv[2])
    else:
        {"flip": flip}[sys.argv[1]]()
