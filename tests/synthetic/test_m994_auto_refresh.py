"""M994: the cloud coverage check, the registration fallback, the change escalation of cloud_refresh and the carried-block register. Toy inputs, known answers."""
import contextlib, datetime as dt, io, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))

import carried_register as CRG
import cloud_import as CI
import cloud_refresh as CF
import cloud_registration as CR
import study_refresh as SR


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    tmp = tempfile.mkdtemp(prefix="xt_m994_")
    keep = dict(os.environ)
    try:
        raw, store = os.path.join(tmp, "raw"), os.path.join(tmp, "store")
        write(os.path.join(raw, "2026-12-27 10-00-00.csv"), "x")
        write(os.path.join(raw, "2026-12-28 10-00-00.csv"), "x")
        assert CI.newest_drive_day(raw_dir=raw) == dt.date(2026, 12, 28)
        os.environ.update(XT_RAW_DIR=raw, XT_CLOUD_STORE=store)
        for k in ("XT_CLOUD_EXPORTS", "XT_ALLOW_NO_CLOUD"):
            os.environ.pop(k, None)

        def rc(tmax):
            write(os.path.join(store, "manifest.json"), json.dumps({"sources": {"a": {"tmax": tmax}}}))
            with contextlib.redirect_stdout(io.StringIO()):
                return CI.main()
        assert rc("2026-12-27 08:00:00") == 0, "one day before the newest drive is covered (export made the same evening)"
        assert rc("2026-12-20 08:00:00") == 3, "a store that ends a week early stops the ingestion"
        os.environ["XT_ALLOW_NO_CLOUD"] = "1"
        assert rc("2026-12-20 08:00:00") == 0, "explicit waiver"
        assert CR.get("masterMd5", "const", root=tmp) == "const"
        write(os.path.join(tmp, CR.REL), '{"masterMd5": "live"}')
        assert CR.get("masterMd5", "const", root=tmp) == "live" and CR.get("drives", 5, root=tmp) == 5
        old = {"months": [{"month": "2026-10", "partial": False, "cloudOutsideKm": 100.0}, {"month": "2026-12", "partial": True, "cloudOutsideKm": 5.0}]}
        new = {"months": [{"month": "2026-10", "partial": False, "cloudOutsideKm": 100.2}, {"month": "2026-12", "partial": True, "cloudOutsideKm": 900.0}]}
        assert CF.month_changes(old, new) == []
        new["months"][0]["cloudOutsideKm"] = 103.0
        assert CF.month_changes(old, new) == ["2026-10 100.0 -> 103.0 km"]
        res = lambda v: {"E2_retained_fraction_shift": {"primaryArrivalDay": [{"gapLoH": 6, "B": {"verdict": v}, "C": {"verdict": "small"}}]}}
        assert CF.verdict_changes(res("small"), res("small")) == [] and CF.verdict_changes(res("small"), res("material")) == ["primaryArrivalDay 6 B: small -> material"]
        arrays = {"_artifactStamps": {"a": {"computationStatus": "carriedForward", "basisNDrives": 7}, "b": {"computationStatus": "computed"}, "c": {"carriedForward": True}}}
        rows, bad, gone = CRG.evaluate(arrays, {"_about": "x", "a": {"kind": "frozen", "reason": "r"}, "b": {"kind": "frozen", "reason": "r"}})
        assert [r["block"] for r in rows] == ["a", "c"] and bad == ["c"] and gone == ["b"]
        with open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8") as f:
            ids = [s["id"] for s in json.load(f)["stages"]]
        assert ids.index("cloud_import") < ids.index("ingest_core") < ids.index("cloud_refresh") < ids.index("cloud_payload") < ids.index("carried_register")
        a = {"verdict": {"VCM": {"text": "falsified"}, "owner": "not testable"}}
        assert SR.changed_verdicts(a, a) == [] and SR.changed_verdicts(a, {"verdict": {"VCM": {"text": "supported"}, "owner": "not testable"}}) == ["VCM: falsified -> supported"]
        print("test_m994_auto_refresh: OK")
    finally:
        os.environ.clear()
        os.environ.update(keep)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
