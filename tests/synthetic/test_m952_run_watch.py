"""M952: the stall alarm of run_ingest: median of earlier ok records, limit 3x median and never below 10 minutes; data_health runs before its readers."""
import json, os, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import run_ingest as R


def main():
    with tempfile.TemporaryDirectory() as d:
        for n, (sec, status) in enumerate([(100, "ok"), (300, "ok"), (500, "ok"), (9999, "gate_failed")]):
            os.makedirs(os.path.join(d, str(n)))
            with open(os.path.join(d, str(n), "status.json"), "w", encoding="utf-8") as f:
                json.dump({"stages": [{"id": "a", "status": status, "seconds": sec}]}, f)
        os.makedirs(os.path.join(d, "no_status"))
        m = R.stage_medians(d)
    assert m == {"a": 300}, m
    assert R.stall_limit(m, "a") == 900.0 and R.stall_limit({"a": 10}, "a") == 600.0 and R.stall_limit(m, "new") is None
    assert R.stall_timer("new", None) is None and R.stage_medians(os.path.join(ROOT, "no_such_dir")) == {}
    ids = [s["id"] for s in json.load(open(os.path.join(ROOT, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]]
    assert ids.index("compute_seasonal") < ids.index("data_health") < ids.index("post_steps") and ids.index("carry_decimation_leaves") < ids.index("dependency_audit")
    print("OK test_m952_run_watch")


if __name__ == "__main__":
    main()
