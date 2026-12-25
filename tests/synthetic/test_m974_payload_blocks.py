"""M974: the M969 block was missing from the committed payload, so its paragraph did not render and no gate noticed.
The committed payload must carry both M969 additions with the values of analyses/M969_result.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main():
    A, R = load("summary_arrays.json"), load("analyses/M969_result.json")
    assert "steadySpreadRecords" in A, "payload block steadySpreadRecords is missing"
    B, C = A["steadySpreadRecords"], R["partC_cellSpread"]
    for k, v in C.items():
        if k in B:
            assert B[k] == v, f"steadySpreadRecords.{k} differs from analyses/M969_result.json"
    assert "steadyPairs" in C and "sameDrives" in C, "result file no longer carries the compared blocks"
    metric = R["partA_netDrawFloor"]["row"]["metric"]
    assert any(r.get("metric") == metric for r in A["records"]), "floored Records row is missing"
    html = (ROOT / "xtrail_dashboard.html").read_text(encoding="utf-8")
    assert '"steadySpreadRecords"' in html, "dashboard was built without steadySpreadRecords"
    print("OK test_m974_payload_blocks")


if __name__ == "__main__":
    main()
