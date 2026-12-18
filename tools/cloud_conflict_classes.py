#!/usr/bin/env python3
"""M930a item 6 (spec analyses/M930_spec.md Rev 2): classify the MyNISSAN cloud store's same-timestamp rows. Read only.

The importer (tools/mynissan_import.py) removes EXACT repeated rows only and logs same-timestamp, same-field disagreements in conflicts.csv; nothing downstream
deduplicates on the timestamp alone. This tool classifies, with a declared numeric rule, what the store holds:
  exact repeat       : rows absorbed by the exact-row dedup (rows read over all source exports minus rows in the store)
  complementary      : several rows at one timestamp whose non-blank fields never disagree (blank-fill)
  conflict classes   : float_representation  |a-b| <= 1e-9 * max(1, |a|)
                       stored_precision      the coarser value equals the finer value rounded to the coarser value's decimals (half-unit tolerance)
                       substantive           anything else (reported with the native-unit difference; Geolocation also in metres)
Writes analyses/M930a_cloud_duplicate_classes.json (counts and the substantive rows; no row is changed, the store is read-only here).
"""
import argparse, csv, gzip, hashlib, json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "analyses", "M930a_cloud_duplicate_classes.json")
META = {"Timestamp", "Source", "source", "Stream"}
REL_TOL = 1e-9
M_PER_DEG = 111195.0


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def _decimals(s):
    return len(s.split(".")[1]) if "." in s else 0


def classify_pair(a, b):
    """a, b: two distinct non-blank strings of one field at one timestamp -> class name."""
    try:
        x, y = float(a), float(b)
    except ValueError:
        return "substantive"
    if abs(x - y) <= REL_TOL * max(1.0, abs(x), abs(y)):
        return "float_representation"
    da, db = _decimals(a), _decimals(b)
    coarse, fine, d = (a, b, da) if da < db else (b, a, db)
    if abs(float(coarse) - float(fine)) <= 0.5 * 10.0 ** (-d) + 1e-12 and round(float(fine), d) == float(coarse):
        return "stored_precision"
    return "substantive"


def classify_values(vals):
    """vals: sorted distinct non-blank strings (>1). The class of the set is the worst class over all pairs."""
    order = {"float_representation": 0, "stored_precision": 1, "substantive": 2}
    worst = "float_representation"
    for i in range(len(vals)):
        for j in range(i + 1, len(vals)):
            c = classify_pair(vals[i], vals[j])
            if order[c] > order[worst]:
                worst = c
    return worst


def read_stream(store, name):
    f = os.path.join(store, "streams", name + ".csv.gz")
    with gzip.open(f, "rt", encoding="utf-8", newline="") as fh:
        r = csv.reader(fh)
        hdr = next(r)
        return hdr, list(r)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=os.environ.get("XT_CLOUD_STORE") or os.path.join(ROOT, "cloud_store"))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    store = a.store
    man = json.load(open(os.path.join(store, "manifest.json"), encoding="utf-8"))
    read_total, per_stream, subst = {}, {}, []
    for sha, src in man["sources"].items():
        for s, n in src["rows_read"].items():
            read_total[s] = read_total.get(s, 0) + n
    cls_total = {"float_representation": 0, "stored_precision": 0, "substantive": 0}
    for s in sorted(man["streams"]):
        hdr, rows = read_stream(store, s)
        ti = hdr.index("Timestamp")
        by_ts = {}
        for r in rows:
            by_ts.setdefault(r[ti], []).append(r)
        multi = {t: g for t, g in by_ts.items() if len(g) > 1}
        n_compl = n_conf_ts = 0
        cls = {"float_representation": 0, "stored_precision": 0, "substantive": 0}
        for t, g in sorted(multi.items()):
            conflict_fields = []
            for ci, c in enumerate(hdr):
                if c in META:
                    continue
                vals = sorted({x[ci] for x in g if x[ci] != ""})
                if len(vals) > 1:
                    conflict_fields.append((c, vals))
            if not conflict_fields:
                n_compl += 1
                continue
            n_conf_ts += 1
            for c, vals in conflict_fields:
                k = classify_values(vals)
                cls[k] += 1
                if k == "substantive":
                    diff = max(float(v) for v in vals) - min(float(v) for v in vals)
                    ent = {"stream": s, "timestamp_utc": t, "field": c, "values": vals, "diff_native_units": diff}
                    if s == "Geolocation" and c in ("LocationLatitude", "LocationLongitude"):
                        lat = next((float(x[hdr.index("LocationLatitude")]) for x in g if x[hdr.index("LocationLatitude")] != ""), 50.0)
                        ent["diff_m"] = diff * M_PER_DEG * (math.cos(math.radians(lat)) if c == "LocationLongitude" else 1.0)
                    subst.append(ent)
        for k in cls:
            cls_total[k] += cls[k]
        per_stream[s] = {"rows_in_store": len(rows), "rows_read_all_exports": read_total.get(s), "rows_absorbed_exact_repeat": (read_total.get(s) or 0) - len(rows),
                         "timestamps_with_several_rows": len(multi), "complementary_timestamps": n_compl, "conflict_timestamps": n_conf_ts, "conflict_fields_by_class": cls}
    res = {"milestone": "M930a item 6", "spec": "analyses/M930_spec.md Rev 2", "role": "auxiliary; read-only classification, no row changed",
           "rule": {"float_representation": "|a-b| <= 1e-9 * max(1,|a|)", "stored_precision": "the coarser value equals the finer value rounded to the coarser value's decimals",
                    "substantive": "anything else", "dedup": "exact-row only (tools/mynissan_import.py); no deduplication on the timestamp alone downstream"},
           "provenance": {"store_digest": man.get("store_digest"), "manifest_sha256": sha256_file(os.path.join(store, "manifest.json")),
                          "conflicts_csv_sha256": sha256_file(os.path.join(store, "conflicts.csv")), "n_source_exports": len(man["sources"]),
                          "script_sha256": sha256_file(os.path.abspath(__file__))},
           "importerConflictCount": man.get("conflicts"), "conflictFieldsByClass": cls_total, "perStream": per_stream, "substantiveRows": subst}
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    print("cloud_conflict_classes: importer conflicts %s, classified %s, substantive rows %d" % (man.get("conflicts"), cls_total, len(subst)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
