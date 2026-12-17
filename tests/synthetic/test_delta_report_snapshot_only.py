"""M913: tools/delta_report.py `--snapshot-only` (re-baseline of a stale 'previous snapshot' without rewriting delta_report.json) and the report-only `baselineStaleness` block.
Synthetic temp repo; nothing is read from or written to the repository payload."""
import io, json, os, sys, tempfile, contextlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import delta_report as D

# pure function
assert D.baseline_staleness([], {"meta.totalDrives": {"value": 878}}) == {"previousSnapshotUtc": None, "previousSnapshotDrives": None, "currentDrives": 878, "drivesSinceSnapshot": None, "stale": None}
h = [{"utc": "u1", "kpis": {"meta.totalDrives": {"value": 717, "ci": None}}}]
assert D.baseline_staleness(h, {"meta.totalDrives": {"value": 878}}) == {"previousSnapshotUtc": "u1", "previousSnapshotDrives": 717, "currentDrives": 878, "drivesSinceSnapshot": 161, "stale": True}
assert D.baseline_staleness(h, {"meta.totalDrives": {"value": 717}})["stale"] is False
assert D.baseline_staleness(h, {})["drivesSinceSnapshot"] is None                 # no KPI: unknown, not a number

SPECS = {"kpis": [{"name": "meta.totalDrives", "path": ["meta", "totalDrives"]}, {"name": "A", "path": ["a", "v"], "ci": [["a", "lo"], ["a", "hi"]]}]}


def setup(td):
    os.makedirs(os.path.join(td, "tools")); os.makedirs(os.path.join(td, "snapshots"))
    json.dump(SPECS, open(os.path.join(td, "tools", "kpi_paths.json"), "w", encoding="utf-8"))
    json.dump({"meta": {"totalDrives": 878}, "a": {"v": 10.0, "lo": 9.0, "hi": 11.0}}, open(os.path.join(td, "summary_arrays.json"), "w", encoding="utf-8"))
    with open(os.path.join(td, "snapshots", "kpis.jsonl"), "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps({"utc": "2026-11-22T19:42:10+00:00", "kpis": {"meta.totalDrives": {"value": 717, "ci": None}, "A": {"value": 10.0, "ci": [9.0, 11.0]}}}) + "\n")
    with open(os.path.join(td, "delta_report.json"), "w", encoding="utf-8") as f:
        f.write('{"sentinel": "recorded ingestion report"}')


def run(td, args):
    D.ROOT = td
    old = sys.argv; sys.argv = ["delta_report.py"] + args
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            D.main()
        return None
    except SystemExit as e:
        return str(e)
    finally:
        sys.argv = old


with tempfile.TemporaryDirectory() as td:
    setup(td)
    rep0 = open(os.path.join(td, "delta_report.json"), "rb").read()
    assert run(td, ["--snapshot-only", "--rebaseline", "A", "--milestone", "M1"]) is not None, "not combinable with the per-KPI re-baseline"
    assert run(td, ["--snapshot-only"]) is None
    assert open(os.path.join(td, "delta_report.json"), "rb").read() == rep0, "snapshot-only must not rewrite delta_report.json"
    lines = open(os.path.join(td, "snapshots", "kpis.jsonl"), encoding="utf-8").read().splitlines()
    assert len(lines) == 2 and json.loads(lines[1])["kpis"]["meta.totalDrives"]["value"] == 878 and "rebaseline" not in json.loads(lines[1])
    assert run(td, []) is None                                                        # the next ordinary run compares against the new snapshot
    rep = json.load(open(os.path.join(td, "delta_report.json"), encoding="utf-8"))
    assert rep["baselineStaleness"] == {"previousSnapshotUtc": json.loads(lines[1])["utc"], "previousSnapshotDrives": 878, "currentDrives": 878, "drivesSinceSnapshot": 0, "stale": False}
    assert rep["flags"] == [] and rep["kpis"]["meta.totalDrives"]["prev"] == 878
print("test_delta_report_snapshot_only: OK")
