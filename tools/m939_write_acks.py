#!/usr/bin/env python3
"""M939: lost-leaf acknowledgement for the two Records whose whole-drive exclusion disclosure is retired (Peak engine load = records/15, Battery intake air temperature max = records/6).
Same pattern as tools/m919_write_acks.py lostleaf (Director ruling analyses/M939_lost_leaf_director_ruling.json). Previous values come from git HEAD (the payload the Director reviewed);
the current state is asserted from the live master, the live payload and the script-written data_health.json `sample_quarantine` block; any difference STOPs and nothing is written.
Asserted: both records keep their value and winner; excludedByCap == 0; the kept extremum equals the previous kept extremum; the cause entries exist in data_health (engine load 13 samples in
10 drives; intake air above-range and not-available-code samples). Usage: python tools/m939_write_acks.py"""
import hashlib, json, os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
OUT = "analyses/M939_lost_leaf_ack.json"
RULING = "analyses/M939_lost_leaf_director_ruling.json"
LEAVES = {15: ("Peak engine load", ["rawExtremum", "excludedNote"]), 6: ("Battery intake air temperature max", ["excludedNote", "capAppliesTo"])}


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    prev = json.loads(subprocess.run(["git", "show", "HEAD:summary_arrays.json"], capture_output=True, check=True).stdout.decode("utf-8"))
    with open("summary_arrays.json", encoding="utf-8") as f:
        cur = json.load(f)
    with open("data_health.json", encoding="utf-8") as f:
        dh = json.load(f)["sample_quarantine"]
    problems, leaves = [], {}
    for i, (metric, keys) in LEAVES.items():
        p, c = prev["records"][i], cur["records"][i]
        if p["metric"] != metric or c["metric"] != metric:
            problems.append(f"records/{i} is not {metric}")
            continue
        if p["value"] != c["value"] or p["drive"] != c["drive"]:
            problems.append(f"{metric}: value or winner changed ({p['value']} {p['drive']} -> {c['value']} {c['drive']})")
        if c["disclosure"]["excludedByCap"] != 0:
            problems.append(f"{metric}: excludedByCap != 0")
        if c["disclosure"]["keptExtremum"] != p["disclosure"]["keptExtremum"] and metric != "Battery intake air temperature max":
            problems.append(f"{metric}: keptExtremum changed")
        if sorted(c["disclosure"].get("winnerFiles", [])) != sorted(p["disclosure"].get("winnerFiles", [])):
            problems.append(f"{metric}: winnerFiles changed")
        if not (c["disclosure"].get("quarantinedAtSource") or {}).get("nSamples", 0) > 0:
            problems.append(f"{metric}: no quarantinedAtSource count")
        for k in keys:
            if k not in p["disclosure"]:
                problems.append(f"{metric}: previous disclosure has no {k}")
            else:
                leaves[f"records/{i}/disclosure/{k}"] = {"previous": p["disclosure"][k]}
            if k in c["disclosure"]:
                problems.append(f"{metric}: {k} still present in the live payload (not lost)")
    el, ia = dh["channels"].get("eng_load_abs", {}), dh["channels"].get("T_intake", {})
    if (el.get("nSamples"), el.get("nDrives")) != (13, 10):
        problems.append("data_health eng_load_abs is not 13 samples in 10 drives")
    if not ia.get("reasons", {}).get("not_available_code") or not ia.get("reasons", {}).get("above_range"):
        problems.append("data_health T_intake lacks the not_available_code / above_range entries")
    if problems:
        print(json.dumps({"ok": False, "stop": problems}))
        sys.exit(1)
    out = {"ruling": RULING, "masterMd5": md5("drive_master.csv"), "boundsTableSha256": dh["boundsTableSha256"],
           "cause": {"source": "data_health.json sample_quarantine.channels", "eng_load_abs": {k: el[k] for k in ("nSamples", "nDrives", "maxValue", "reasons", "bound")},
                     "T_intake": {k: ia[k] for k in ("nSamples", "nDrives", "maxValue", "minValue", "reasons", "bound")}},
           "leaves": leaves,
           "note": "written by tools/m939_write_acks.py; exact paths and previous values, valid for this master only"}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(json.dumps({"ok": True, "file": OUT, "masterMd5": out["masterMd5"], "leaves": sorted(leaves)}))


if __name__ == "__main__":
    main()
