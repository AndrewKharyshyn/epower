#!/usr/bin/env python3
"""M1033 (analyses/M1033_spec.md): display blocks for two audited results.

python tools/m1033_cards.py --splice        # copy the displayed fields of analyses/M1023_result.json and M1028_result.json into summary_arrays.json
python tools/m1033_cards.py --run --splice  # ingestion stage: rerun both frozen tools first

Splices ONLY /bufferTimescale, /temperatureHours and their stamps. Annual point values, annual intervals and differences are deliberately not copied."""
import argparse, copy, datetime, hashlib, json, os, subprocess, sys

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
ARR = os.path.join(ROOT, "summary_arrays.json")
AUDITED_MASTER_MD5 = "9d43013775f03224b12ac0d00da2d116"     # master on which both blind audits reproduced the results
TOOLS = ("tools/buffer_timescale.py", "tools/m1028_temp_hours.py")


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return json.load(fh)


def audit_flag(md5):
    return md5 == AUDITED_MASTER_MD5


def buffer_block(r, window, master_drives):
    import buffer_timescale as B
    p, rd = r["primary"], r["reading"]
    limited = set(rd.get("alignmentLimitedBands") or [])
    bands = [{"band": b, "rel": p["bands"][b]["relativeShare"], "ci95": None if b == B.SHORT else p["ci95"]["relativeShare"][b],
              "alignmentLimited": b in limited, "reference": b == B.SHORT} for b in B.BANDS]
    low = [k for k, v in rd["states"].items() if v == "unsupported"]
    others = [v for k, v in rd["states"].items() if v != "unsupported"]
    swing = r["batterySwingFasterThanTau"]
    return {"verdict": rd["verdict"], "lowSupport": low, "supportOnly": bool(low) and all(v == "above" for v in others), "bands": bands,
            "nDrives": p["nDrives"], "nDays": p["nDays"], "nSegments": p["nSegments"], "eligibleDrives": r["counts"]["drives"],
            "segmentMinutes": B.SEG_BUFFER // 60, "trimMinutes": B.TRIM_BUFFER // 60,
            "swing": [{"tauS": int(t), **swing["byTau"][t]} for t in sorted(swing["byTau"], key=int)], "swingDrives": swing["nDrives"], "swingDays": swing["nDays"],
            "window": window, "masterDrives": master_drives, "audited": audit_flag(r["provenance"]["masterMd5"])}


def temperature_block(r):
    rows = ("lt10", "10to25", "25to35", "ge35", "unknown")
    wh, hold = r["windowHours"], r["holdSensitivity"]["10 s"]["windowHours"]["unknown"]
    return {"rows": [{"band": b, "timeH": wh["time"][b], "matchedH": wh["matched"][b], "annualRangeH": r["annualHours"][b]["time"]["bracket"]} for b in rows],
            "nDrives": r["nDrives"], "nDays": r["nDays"], "window": r["window"], "drivesWithReadings": r["nDrivesWithReadings"],
            "twoBandDrivesShare": r["spanningTwoBands"]["atLeast60s"]["drivesShare"], "unsupportedMonths": r["nMonthsUnsupported"],
            "holdS": r["holdS"], "shortHoldUnknownH": hold, "audited": audit_flag(r["provenance"]["masterMd5"])}


def blocks():
    d = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["date"])
    window = [str(d["date"].min()), str(d["date"].max())]
    return {"bufferTimescale": buffer_block(load("analyses/M1023_result.json"), window, int(len(d))),
            "temperatureHours": temperature_block(load("analyses/M1028_result.json"))}


def splice():
    with open(ARR, encoding="utf-8") as fh:
        A = json.load(fh)
    old = copy.deepcopy(A)
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as fh:
        md5 = hashlib.md5(fh.read()).hexdigest()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for key, block in blocks().items():
        A[key] = block
        st = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
        st.update(corpusHash=md5, generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed",
                  computationStatusNote="M1033: copied by tools/m1033_cards.py from the result of the frozen tool (analyses/M1023_result.json, M1028_result.json)")
        A["_artifactStamps"][key] = st
    changed = [k for k in A if k != "_artifactStamps" and json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert set(changed) <= {"bufferTimescale", "temperatureHours"}, changed
    with open(ARR, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(A, fh, ensure_ascii=False, indent=1)
    print("OK m1033_cards: spliced", changed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--splice", action="store_true")
    a = ap.parse_args()
    if a.run:
        for tool in TOOLS:
            r = subprocess.run([sys.executable, os.path.join(ROOT, tool)], cwd=ROOT)
            if r.returncode:
                print("STOP: %s failed (exit %d)" % (tool, r.returncode), file=sys.stderr)
                return r.returncode
    if a.splice:
        splice()
    return 0


if __name__ == "__main__":
    sys.exit(main())
