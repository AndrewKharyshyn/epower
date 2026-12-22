#!/usr/bin/env python3
"""M939: re-bind the two recurring acknowledgements (GTR reading flip, urban week block) to the M939 master.
Same pattern as tools/rebind_acks.py (M930c). The certificate is recomputed here, never taken on trust: the HEAD master (md5 of the predecessor ack) and the live master must be identical in every
column except the engine-load columns `^eng_load_abs_`, and differ only in the 10 rows listed in analyses/M939_inventory.json `engineLoadDrives`. Every content binding (axes sha, flipped set, per-band
verdicts and intervals, overall verdict) must equal the predecessor ack; any difference prints a stop and exits 1 and nothing is written.
Usage: python tools/m939_rebind_acks.py flip | urban LOG
Written wording: 'acknowledgement re-bound to the M939 master (content unchanged; master differs only in engine-load columns of 10 rows)'; never re-validated or confirmed."""
import csv, hashlib, io, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

RULING = "analyses/M939_ack_director_ruling.json"
NOTE = "acknowledgement re-bound to the M939 master (content unchanged; master differs only in engine-load columns of 10 rows); written by tools/m939_rebind_acks.py from the live stop record"
OWNER = "none: no Andrii approval implied or required"
ENG = re.compile(r"^eng_load_abs_")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def stop(problems):
    print(json.dumps({"ok": False, "stop": problems}))
    sys.exit(1)


def rows(raw):
    r = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    hdr = next(r)
    return hdr, list(r)


def certificate(pred_md5):
    old_raw = subprocess.run(["git", "show", "HEAD:drive_master.csv"], capture_output=True, check=True).stdout
    with open("drive_master.csv", "rb") as f:
        new_raw = f.read()
    old, new = hashlib.md5(old_raw).hexdigest(), hashlib.md5(new_raw).hexdigest()
    problems = []
    if pred_md5 != old:
        problems.append("predecessor ack is not bound to the HEAD master")
    drives = {str(d["file"]) for d in load("analyses/M939_inventory.json")["engineLoadDrives"]}
    cols, nrows = compare(old_raw, new_raw, drives, problems)
    if problems:
        stop(problems)
    return old, new, cols, nrows


def compare(old_raw, new_raw, drives, problems):
    """Pure comparison (tested): the two masters may differ only in eng_load_abs_* and only in exactly the 10 listed drives."""
    ho, ro = rows(old_raw)
    hn, rn = rows(new_raw)
    if ho != hn or len(ro) != len(rn):
        stop(["header or row count differs"])
    fi = ho.index("file")
    cols, changed = set(), set()
    for a, b in zip(ro, rn):
        if a[fi] != b[fi]:
            stop(["row order differs"])
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                cols.add(ho[i])
                changed.add(a[fi])
    if any(not ENG.match(c) for c in cols):
        problems.append("columns changed outside eng_load_abs_*: %s" % sorted(c for c in cols if not ENG.match(c))[:6])
    if len(changed) != 10:
        problems.append("changed rows != 10: %d" % len(changed))
    if not {os.path.basename(str(d)) for d in changed} <= drives:
        problems.append("changed rows are not the inventory's engineLoadDrives")
    return sorted(cols), len(changed)


def write(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def check_flip(prev, sha, flips):
    key = lambda x: x["axis"]
    problems = []
    if sha != prev["sensitivityAxesSha256"]:
        problems.append("axes content differs from the predecessor ack")
    if sorted(prev["acknowledged"], key=key) != sorted(flips, key=key):
        problems.append("flipped (axis, fgen) set differs from the predecessor ack")
    return problems


def check_urban(prev, rec):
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
    return problems


def flip():
    import gtr_family_refresh_splice as G
    prev = load("analyses/M930c_gtr_flip_ack.json")
    old, new, cols, nrows = certificate(prev["driveMasterMd5"])
    axes = load("analyses/M377_O_blocks.json")["sensitivity"]["axes"]
    sha = G._axes_sha(axes)
    flips = [{"axis": r["axis"], "fgen": r["fgen"]} for r in axes if r["fgen"] >= 0.5]
    key = lambda x: x["axis"]
    problems = check_flip(prev, sha, flips)
    if problems:
        stop(problems)
    write("analyses/M939_gtr_flip_ack.json", {"ruling": RULING, "supersedes": "analyses/M930c_gtr_flip_ack.json", "alsoCites": ["analyses/M919_gtr_director_ruling.json", "analyses/M908_gtr_director_ruling.json"],
                                              "driveMasterMd5": new, "previousDriveMasterMd5": old, "sensitivityAxesSha256": sha, "acknowledged": flips,
                                              "masterDifference": {"columns": cols, "rows": nrows}, "ownerDecision": OWNER, "note": NOTE})
    print(json.dumps({"ok": True, "file": "analyses/M939_gtr_flip_ack.json", "driveMasterMd5": new, "flips": len(flips)}))


def urban(log):
    prev = load("analyses/M930c_urban_week_block_ack.json")
    old, new, cols, nrows = certificate(prev["masterMd5"])
    rec = None
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("{") and '"bands"' in line:
                rec = json.loads(line)
    problems = check_urban(prev, rec)
    if problems:
        stop(problems)
    write("analyses/M939_urban_week_block_ack.json", {"ruling": RULING, "supersedes": "analyses/M930c_urban_week_block_ack.json", "alsoCites": ["analyses/M919_gtr_director_ruling.json", "analyses/M908_urban_week_block_director_ruling.json"],
                                                     "masterMd5": new, "previousMasterMd5": old, "nDrives": prev["nDrives"], "overallVerdict": rec["overallVerdict"], "bands": rec["bands"],
                                                     "masterDifference": {"columns": cols, "rows": nrows}, "ownerDecision": OWNER, "note": NOTE})
    print(json.dumps({"ok": True, "file": "analyses/M939_urban_week_block_ack.json", "masterMd5": new}))


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else ""
    if k == "urban":
        urban(sys.argv[2])
    elif k == "flip":
        flip()
    else:
        print("usage: m939_rebind_acks.py flip | urban LOG")
        sys.exit(2)
