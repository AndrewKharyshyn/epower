"""M970 (analyses/M970_spec.md): recompute dailyFingerprints, check the former with-duplicates estimator against the stored values first (control), then write only stabilityCheck, verdict, note and the methodology string."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("stabilityCheck", "verdict", "note", "dailyFingerprintsMethodology", "clusters", "featureLoadings")


def main():
    sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    import compute_summary_arrays as C
    path = os.path.join(ROOT, "summary_arrays.json")
    text = open(path, encoding="utf-8").read()
    A = json.loads(text)
    old = A["dailyFingerprints"]
    import pandas as pd
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", encoding="utf-8")
    dm["date"] = dm["date"].astype(str)
    cfg = json.load(open("summary_config.json", encoding="utf-8"))
    loader = drc.make_frame_loader()      # cached slim frames (keys are the master file names); every drive must be served, and the control below checks the inputs against the stored block
    missing = [f for f in dm["file"] if loader(f) is None]
    assert not missing, ("drives without a cached frame (run the ingestion cache stage)", len(missing), missing[:5])
    new = json.loads(json.dumps(C._daily_fingerprints(dm, ambient_by_drive=cfg.get("ambientByDrive"), frame_loader=loader), default=float))
    o, n = old["stabilityCheck"], new["stabilityCheck"]
    ref = (o.get("medianAriWithDuplicates", o["medianAri"]), o.get("ariCi95WithDuplicates", o["ariCi95"]), o["nBootstraps"], old["nDaysComplete"])
    got = (n["medianAriWithDuplicates"], n["ariCi95WithDuplicates"], n["nBootstraps"], new["nDaysComplete"])
    assert ref == got, ("control failed: the former estimator does not reproduce the stored values", ref, got)
    other = [k for k in set(old) | set(new) if k not in KEYS and old.get(k) != new.get(k)]
    assert not other, ("moved outside the splice scope", other)
    for k in KEYS:
        if k in new:
            old[k] = new[k]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
    print(json.dumps(n))
    print(new["verdict"])


if __name__ == "__main__":
    main()
