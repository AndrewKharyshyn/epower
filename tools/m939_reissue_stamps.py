#!/usr/bin/env python3
"""M939: re-issue the corpus hash of every artifact stamp that still carries the previous master MD5, after the 10-row master resplice (tools/m939_resplice_drives.py).
Precedent: tools/m312_propagate.py step 3 (one master column changed). The block CONTENT is not touched and the computation status is not changed: a carried block stays carried,
a computed block stays computed; the stamp only records that the master changed in the listed columns of the listed drives and that no consumer of those columns exists outside the Records
(script-checked: grep over every .py, .js and .jsx for the column names finds compute_summary_arrays._records, records_disclosure and classify_all_columns only).
Usage: python tools/m939_reissue_stamps.py --old-md5 eb7eeecf78689b4a041193e5feb4f7f6 [--check]"""
import argparse, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
NOTE = ("M939: master hash re-issued; only eng_load_abs_mean / eng_load_abs_max / eng_load_abs_p95 of 10 drives changed (sample-level quarantine of 13 samples above 300 %; "
        "analyses/M939_resplice_check.json); no consumer of those columns outside the Records; block content and computation status unchanged.")


def reissue(obj, old, new, counter, path=""):
    """Walk a payload; re-issue the stamps found under any `_artifactStamps` dict."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "_artifactStamps" and isinstance(v, dict):
                for key, s in v.items():
                    if isinstance(s, dict) and s.get("corpusHash") in (old, old[:12]):
                        s["corpusHash"] = new if s["corpusHash"] == old else new[:12]
                        s["reissuedFrom"] = old
                        s["reissueNote"] = NOTE
                        counter.append(f"{path}/{key}")
            else:
                reissue(v, old, new, counter, f"{path}/{k}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old-md5", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("files", nargs="*", default=["summary_arrays.json"])
    a = ap.parse_args()
    new = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    assert new != a.old_md5, "master unchanged"
    tot = []
    for f in a.files:
        with open(f, encoding="utf-8", newline="") as fh:
            raw = fh.read()
        obj = json.loads(raw)
        n = []
        reissue(obj, a.old_md5, new, n)
        tot += [f"{f}:{x}" for x in n]
        if not a.check and n:
            with open(f, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(obj, ensure_ascii=False, indent=1))
    print(json.dumps({"newMd5": new, "reissued": len(tot), "mode": "check" if a.check else "write", "sample": tot[:5]}))


if __name__ == "__main__":
    main()
