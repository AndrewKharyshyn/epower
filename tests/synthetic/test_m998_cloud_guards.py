"""M998 audit (issues 03, 04, 08; owner decision 4 of 2026-12-31): export contents are part of the run identities, the cloud refresh no-op needs the same store and intact results,
an acknowledgement is bound to its change, and a class-mean mass row is replaced once belt data exist. Toy inputs, known answers."""
import datetime as dt, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import cloud_import as CI
import cloud_refresh as CF
import drive_mass as D
import run_fingerprint as RF


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    tmp = tempfile.mkdtemp(prefix="xt_cloud_guards_")
    keep = dict(os.environ)
    try:
        for k in ("XT_CLOUD_STORE", "XT_CLOUD_EXPORTS"):
            os.environ.pop(k, None)
        exports = os.path.join(tmp, "exports")
        os.makedirs(exports)
        os.environ["XT_CLOUD_EXPORTS"] = exports
        empty = RF.cloud_export_identity()
        write(os.path.join(exports, "a.zip"), "one")
        added = RF.cloud_export_identity()
        write(os.path.join(exports, "a.zip"), "two")          # same name, same size
        changed = RF.cloud_export_identity()
        os.remove(os.path.join(exports, "a.zip"))
        assert len({empty, added, changed}) == 3 and RF.cloud_export_identity() == empty
        store = os.path.join(tmp, "cloud_store")              # default store of the root
        write(os.path.join(store, "manifest.json"), '{"store_digest": "d1", "sources": {"a": {"tmax": "2026-12-27 11:34:39"}}}')
        assert RF.cloud_store_identity() is None and RF.cloud_store_identity(tmp) is not None
        assert RF.cloud_inputs_identity(tmp) == empty
        os.environ.pop("XT_CLOUD_EXPORTS")
        assert RF.cloud_inputs_identity(tmp) == RF.cloud_store_identity(tmp)

        assert CF.store_state(store) == ("d1", "2026-12-27")
        write(os.path.join(tmp, "m", "M776_cloud_monthly.json"), '{"exportSpanKyiv": ["2026-05-10T12:00:00+03:00", "2026-12-27T11:34:39+02:00"]}')
        hand = {"monthlyDir": "m"}
        assert CF.stale_reason(hand, "aa", "aa", "d1", "2026-12-27", tmp) is not None          # M1010: a registration without a store digest is not a no-op
        assert CF.stale_reason(dict(hand, storeDigest="d1"), "aa", "aa", "d1", "2026-12-27", tmp) is None
        assert CF.stale_reason(hand, "aa", "aa", "d2", "2026-12-31", tmp) is not None          # newer export, unchanged master
        assert CF.stale_reason(hand, "bb", "aa", "d1", "2026-12-27", tmp) is not None
        reg = dict(hand, storeDigest="d1", monthlyPins={"M776_cloud_monthly.json": CF.sha256(os.path.join(tmp, "m", "M776_cloud_monthly.json"))})
        assert CF.stale_reason(reg, "aa", "aa", "d1", "2026-12-27", tmp) is None
        assert CF.stale_reason(reg, "aa", "aa", "d2", "2026-12-27", tmp) is not None
        write(os.path.join(tmp, "m", "M776_cloud_monthly.json"), "{}")
        assert CF.stale_reason(reg, "aa", "aa", "d1", "2026-12-27", tmp) is not None           # a registered result changed

        mo = lambda k, km, partial=False: {"month": k, "cloudOutsideKm": km, "partial": partial}
        old_b = {"months": [mo("2026-09", 10.0), mo("2026-10", 413.0), mo("2026-12", 5.0, True)]}
        assert CF.month_changes(old_b, old_b) == []
        assert len(CF.month_changes(old_b, {"months": [mo("2026-10", 413.0), mo("2026-12", 7.0, True)]})) == 1          # a deleted month
        assert CF.month_changes(old_b, {"months": [mo("2026-09", 10.0), mo("2026-10", 10.0, True), mo("2026-12", 5.0, True)]}) == ["2026-10 413.0 km (closed) -> 10.0 km (partial)"]
        res = lambda v: {"E2_retained_fraction_shift": {"k": [{"gapLoH": 4, "B": {"verdict": v}}]}}
        assert CF.verdict_changes(res("x"), {"E2_retained_fraction_shift": {}}) == ["k 4 B: x -> absent"]

        changed_lines = ["2026-10 100.0 -> 103.0 km"]
        write(os.path.join(tmp, "ack.md"), "master aa digest d2\n2026-10 100.0 -> 103.0 km\n")
        assert CF.change_ack_ok("ack.md", "aa", "d2", changed_lines, tmp)
        assert not CF.change_ack_ok("ack.md", "aa", "d3", changed_lines, tmp)
        assert not CF.change_ack_ok("ack.md", "aa", "d2", ["2026-11 1 -> 2 km"], tmp)

        means = {g: [0.0, 0.0, 0.0] for g in ("highway", "mixed_highway", "mixed", "urban", "unknown")}
        types = {"a": "urban", "b": "urban"}
        old, _ = D.extend(None, ["a", "b"], types, {"b": {"P": 0, "L": 0, "C": 0, "R": 0}}, means)
        all_on = {"P": 1, "L": 1, "C": 1, "R": 1}
        tab, done = D.upgrade(old, types, {"a": all_on, "b": all_on}, means)
        assert [r["file"] for r in done] == ["a"] and tab.iloc[0]["source"] == "belt" and tab.iloc[1].equals(old.iloc[1])

        raw = os.path.join(tmp, "raw")
        write(os.path.join(raw, "2026-12-27 10-00-00.csv"), "x")
        write(os.path.join(raw, "2026-12-28 10-00-00.csv"), "x")
        assert CI.uncovered_drives(dt.date(2026, 12, 27), raw_dir=raw) == ["2026-12-28 10-00-00.csv"]
        print("test_m998_cloud_guards: OK")
    finally:
        os.environ.clear()
        os.environ.update(keep)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
