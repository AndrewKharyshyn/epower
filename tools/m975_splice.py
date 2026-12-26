"""M975 (analyses/M975_spec.md Rev 1): attenuation-distance interval, evidence-ledger class of the rows computed from logged signals, seasonal pack-spread column.
Controls first, else STOP with nothing written: (1) _thermal_fuel_penalty_continuous must reproduce every stored value except the interval in all four populations and in the top-level block;
(2) the ledger builder must reproduce every stored row except evidenceClass; (3) a full rebuild of the seasonal table must equal the committed one except in pack_spread_max_c.
Then: splice, the corrected seasonal table, the channelDependency rows that quote the ledger class (tools/dependency_audit.py --check), and the declared input identity of the stamps that name the seasonal table.
Writes analyses/M975_result.json. Usage: XT_RAW_DIR=<raw> python tools/m975_splice.py"""
import csv
import datetime
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np

from m971_splice import diff, digest

CHART, POPS = "ThermalFuelPenalty", ("all", "warm", "shoulder", "cold")
TABLE, COL = "seasonal_drive_master.csv", "pack_spread_max_c"
INTERVAL = ("ci95Km", "nBoots", "method")
RELABEL = ("energyUncertaintyMC", "startEventChain")
REASON = ("M975: input file changed only in column pack_spread_max_c of the drives listed in analyses/M975_result.json; no producer of this block reads that column, "
          "so the block is not recomputed and its content is unchanged")


def plain(o):
    return json.loads(json.dumps(o, default=float))


def head(rel):
    return subprocess.run(["git", "show", "HEAD:" + rel], cwd=ROOT, capture_output=True, check=True).stdout


def without_interval(block):
    b = plain(block)
    for k in INTERVAL:
        (b.get("attenuationDistance") or {}).pop(k, None)
    return b


def interval_part(A):
    """Item 1: recompute per population, require the point to reproduce, return (new blocks, report)."""
    import compute_summary_arrays as C
    import regen_seasonal_raw as R
    data, subsets, new, rep = A["seasonalCharts"]["charts"][CHART]["data"], R.load_subsets()[1], {}, {}
    for pop in POPS:
        diag = {}
        b = plain(C._thermal_fuel_penalty_continuous(subsets[pop], raw_loader=R.raw_loader, raw_dir=R.RAW_DIR, diag=diag))
        stored = {k: data[pop].get(k) for k in b}
        assert without_interval(b) == without_interval(stored), ("control failed: the point or another value does not reproduce", pop)
        new[pop] = b["attenuationDistance"]
        dd, edges = diag["attenuationRows"], C.WARMUP_GRID
        g = dd.groupby("bin")["dfuel"].agg(["mean", "count"])
        base = float(g["mean"][g["count"] >= 20].iloc[-1])
        old_a, new_a = stored["attenuationDistance"] or {}, new[pop] or {}
        rep[pop] = {"nDrives": b["withinDayMatchedSubset"]["nTotalColdStartDrives"], "nDays": len(diag["attenuationDays"]), "nSamples": len(dd),
                    "nBinsWith20Samples": int((g["count"] >= 20).sum()), "nBinsExcessAbove0.01": int(((g["mean"][g["count"] >= 20] - base) * 3600 > 0.01).sum()),
                    "attenuationKm": new_a.get("attenuationKm"), "oldCi95Km": old_a.get("ci95Km"), "newCi95Km": new_a.get("ci95Km"),
                    "pointEstimable": new_a.get("attenuationKm") is not None,
                    "validReplicatesOf2000": len(C._attenuation_boot(dd, diag["attenuationDays"], edges))}
    assert without_interval({k: A["thermalFuelPenalty"].get(k) for k in b}) == without_interval({k: data["all"].get(k) for k in b}), "top-level block differs from data.all"
    return new, rep


def table_part():
    """Item 3: full rebuild in a temporary folder; only cells of COL may differ from the table at HEAD."""
    import compute_seasonal as CS
    with tempfile.TemporaryDirectory() as td:
        CS.build(out_dir=td)
        with open(os.path.join(td, TABLE), "rb") as f:
            fresh = f.read()
        with open(os.path.join(td, "seasonal_arrays.json"), encoding="utf-8") as f, open(os.path.join(ROOT, "seasonal_arrays.json"), encoding="utf-8") as g:
            assert json.load(f) == json.load(g), "seasonal_arrays.json would change"
    rows = [list(csv.DictReader(io.StringIO(b.decode("utf-8"), newline=""))) for b in (head(TABLE), fresh)]
    assert len(rows[0]) == len(rows[1]) and list(rows[0][0]) == list(rows[1][0])
    changed = []
    for o, n in zip(*rows):
        bad = [k for k in o if o[k] != n[k]]
        assert set(bad) <= {COL}, ("control failed: another column moved", o["file"], bad)
        if bad:
            changed.append({"file": o["file"], "old": o[COL], "new": n[COL] if n[COL] != "" else None, "reason": "raw-derived maximum is a true 0" if n[COL] != "" else "no raw-derived maximum: stays missing"})
    return fresh, changed


def stamps_part(A, old_md5, new_md5):
    import stamp_common as SC
    from stamp_dependencies_apply import carry_upstream_basis
    now, done, st = datetime.datetime.now(datetime.timezone.utc).isoformat(), [], A["_artifactStamps"]
    for k, d in SC.load_deps().items():
        prior = (st.get(k) or {}).get("declaredIdentity") or {}
        if (prior.get("inputFileMd5") or {}).get(TABLE) != old_md5:
            continue
        ident = plain(prior)
        ident["inputFileMd5"][TABLE] = new_md5
        s, _ = SC.derive_stamp(st[k], ident, "M975", REASON, now)
        s["dependencies"] = st[k]["dependencies"]
        carry_upstream_basis(st[k], s)
        st[k] = s
        done.append(k)
    return done


def save(path, A, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))


def main():
    os.chdir(ROOT)
    import compute_summary_arrays as C
    master = digest("drive_master.csv", "md5")
    path = os.path.join(ROOT, "summary_arrays.json")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    A = json.loads(text)
    new, rep = interval_part(A)
    fresh_rows = plain(C._evidence_ledger(A)["rows"])
    for r, n in zip(A["evidenceLedger"]["rows"], fresh_rows):
        strip = lambda x: {k: v for k, v in x.items() if k not in ("artifactIdentity", "evidenceClass")}
        assert strip(r) == strip(n), ("control failed: ledger row moved", r["topic"])
        assert r["evidenceClass"] == n["evidenceClass"] or n["sourceKey"] in RELABEL
    fresh, rows = table_part()

    # every control passed: write
    for pop in POPS:
        A["seasonalCharts"]["charts"][CHART]["data"][pop]["attenuationDistance"] = new[pop]
    A["thermalFuelPenalty"]["attenuationDistance"] = new["all"]
    for r, n in zip(A["evidenceLedger"]["rows"], fresh_rows):
        r["evidenceClass"] = n["evidenceClass"]
    with open(os.path.join(ROOT, TABLE), "wb") as f:
        f.write(fresh)
    stamped = stamps_part(A, hashlib.md5(head(TABLE)).hexdigest(), hashlib.md5(fresh).hexdigest())
    save(path, A, text)
    subprocess.run([sys.executable, "tools/dependency_audit.py", "--check"], cwd=ROOT, check=True)      # reads the ledger just written; writes analyses/M557_check.json
    with open("analyses/M557_check.json", encoding="utf-8") as f:
        chk = json.load(f)
    dep = A["channelDependency"]
    for c, n in zip(dep["claims"], chk["claims"]):
        moved = {p.split("/")[1] for p, _, _ in diff(c, n)}
        assert moved <= {"evidenceClass", "wordingConflicts"}, ("dependency claim moved outside the scope", c["id"], moved)
        for k in moved:
            c[k] = n[k]
    dep["conflictClaims"] = chk["conflictClaims"]
    assert plain(dep["triggers"]) == plain(chk["triggers"])
    save(path, A, text)

    before = json.loads(head("summary_arrays.json").decode("utf-8"))
    changes = [{"path": a, "old": b, "new": c} for a, b, c in diff(before, A)]
    assert digest("drive_master.csv", "md5") == master
    res = {"milestone": "M975", "spec": "analyses/M975_spec.md Rev 1", "specSha256": digest("analyses/M975_spec.md"),
           "provenance": {"masterMd5": master, "raw": "raw/ = sha256-verified originals (M366)",
                          "codeSha256": {k: digest(k) for k in ("compute_summary_arrays.py", "compute_seasonal.py", "tools/m975_splice.py")}},
           "control": {"pointAndAllOtherValuesReproducedExactly": True, "ledgerRowsReproducedExceptClass": True, "seasonalTableRebuildDiffersOnlyIn": COL},
           "attenuationDistance": {"method": "day-clustered percentile bootstrap, seed 42, 2000 draws; the samples of the drawn days are pooled and the point's rules applied to each replicate",
                                   "note": "the point is not estimable (fewer than 3 bins with an excess above 0.01 L/h over the last bin) in any population, so no interval is published before or after; validReplicatesOf2000 is a diagnostic, not an interval" if not any(r["pointEstimable"] for r in rep.values()) else None,
                                   "populations": rep},
           "evidenceLedger": {"relabelled": [{"topic": r["topic"], "sourceKey": r["sourceKey"], "old": o["evidenceClass"], "new": r["evidenceClass"]}
                                             for o, r in zip(before["evidenceLedger"]["rows"], A["evidenceLedger"]["rows"]) if o["evidenceClass"] != r["evidenceClass"]],
                              "languageGate": "no rule: the old wording is the single word 'measured', which has valid uses"},
           "seasonalTable": {"file": TABLE, "column": COL, "rows": rows, "oldMd5": hashlib.md5(head(TABLE)).hexdigest(), "newMd5": hashlib.md5(fresh).hexdigest()},
           "stampsRepointed": sorted(k for k in before["_artifactStamps"] if before["_artifactStamps"][k] != A["_artifactStamps"][k]),
           "payloadChanges": changes, "cohortArraysChanged": False}
    with open("analyses/M975_result.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"attenuation": rep, "rows": rows, "stampedNow": stamped, "nChanges": len(changes)}, indent=1))
    for c in changes:
        print(c["path"], "|", str(c["old"])[:70], "->", str(c["new"])[:70])


if __name__ == "__main__":
    main()
