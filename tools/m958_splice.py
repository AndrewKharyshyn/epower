"""M958 (analyses/M958_spec.md): add the dashOdometerCoverage block (and its stamp) to summary_arrays.json. Nothing else is touched."""
import datetime
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import compute_summary_arrays as C  # noqa: E402


def main():
    path = os.path.join(ROOT, "summary_arrays.json")
    text = open(path, encoding="utf-8").read()
    A = json.loads(text)
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    with open(os.path.join(ROOT, "summary_config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    A["dashOdometerCoverage"] = C._dash_odometer_coverage(dm, cfg)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    base = A["_artifactStamps"]["betweenDriveLogging"]
    stamp = {k: base[k] for k in ("corpusHash", "corpusHashSource", "configHash", "fullConfigHash", "fullConfigHashSource", "pipelineVersion", "upstreamHashes")}
    stamp.update({"generatedAt": now, "computedAt": now, "includedInReleaseAt": now, "computationStatus": "computed",
                  "inputBasis": {"nDrives": int(len(dm)), "masterMd5": base["corpusHash"], "source": "M958: drive_master.csv dates and distances against analyses/M713/odometer_readings.json"}})
    A["_artifactStamps"]["dashOdometerCoverage"] = stamp
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import stamp_basis
    A["_artifactStamps"]["dashOdometerCoverage"] = stamp_basis.derive(A)["dashOdometerCoverage"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
    b = A["dashOdometerCoverage"]
    print(b["total"], b["nIntervals"], b["shareRange"], b["derivedReadings"])


if __name__ == "__main__":
    main()
