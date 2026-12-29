#!/usr/bin/env python3
"""M930c (spec analyses/M930c_spec.md Rev 1, audit item 7): the provenance label `distance_source` for master rows that lack it.
derive(row): "odo_endpoint" when odo_start and odo_end are present, odo_end >= odo_start and |distance_km - (odo_end - odo_start)| <= 1e-6 on the parsed floats (0.005 only as a reported sensitivity); otherwise None (unresolved: flagged, never invented).
Backfill: python tools/distance_source.py [--apply]   (no flag = dry run: gates and report only). Only `distance_source` of rows where it is empty can change; every other cell stays byte-identical;
the write goes through the csv module with CRLF (a no-op round trip reproduces the master byte for byte). Gates before any write: row count and header unchanged, all other cells identical, ML16 0/16, only empty cells filled.
Writes analyses/M930c_distance_source.json (counts, the unresolved list, master MD5 before and after). Never edits the master by hand; a backup goes to runs/."""
import argparse, csv, hashlib, io, json, os, shutil, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MASTER = os.path.join(ROOT, "drive_master.csv")
OUT = os.path.join(ROOT, "analyses", "M930c_distance_source.json")
TOL = 1e-6          # primary (Director R2): the parsed floats must agree to 1e-6; 0.005 is reported as a sensitivity only
TOL_SENS = 0.005
COL = "distance_source"
ML16 = ['drive_cluster_k3', 'iso_outlier', 'iso_score', 'lof_score', 'f_iso', 'f_lof', 'f_mad', 'f_domain', 'ens_outlier',
        'f_domain_2p', 'f_iso_i', 'f_lof_i', 'f_mad_i', 'ens_invalid', 'ens_extreme', 'ens_outlier_v2']   # as in tools/ingest_core.py


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def derive(row, tol=None):
    """row: mapping with odo_start, odo_end, distance_km (strings or numbers). Returns "odo_endpoint" or None."""
    tol = TOL if tol is None else tol
    a, b, d = _num(row.get("odo_start")), _num(row.get("odo_end")), _num(row.get("distance_km"))
    if a is None or b is None or d is None or b < a:
        return None
    return "odo_endpoint" if abs(d - (b - a)) <= tol else None


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def read_rows(path):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")
    return list(csv.reader(io.StringIO(text, newline=""))), raw


def eol_of(raw):
    """M983: the line ending the file already uses (the pipeline writes LF since the eol shim; older masters are CRLF), so a rewrite never changes it."""
    return "\r\n" if b"\r\n" in raw else "\n"


def render(rows, eol="\r\n"):
    o = io.StringIO(newline="")
    csv.writer(o, lineterminator=eol).writerows(rows)
    return o.getvalue().encode("utf-8")


def plan(rows):
    """Returns (new_rows, filled, unresolved, checked): fills only empty cells; reports unresolved rows."""
    h = rows[0]
    ix = {c: h.index(c) for c in ("file", "odo_start", "odo_end", "distance_km", COL)}
    new = [list(r) for r in rows]
    filled, unresolved = [], []
    for i, r in enumerate(rows[1:], start=1):
        if r[ix[COL]].strip() != "":
            continue
        v = derive({"odo_start": r[ix["odo_start"]], "odo_end": r[ix["odo_end"]], "distance_km": r[ix["distance_km"]]})
        if v is None:
            unresolved.append({"file": r[ix["file"]], "odo_start": r[ix["odo_start"]], "odo_end": r[ix["odo_end"]], "distance_km": r[ix["distance_km"]], "reason": "endpoints missing, reversed or not equal to distance_km"})
        else:
            new[i][ix[COL]] = v
            filled.append(r[ix["file"]])
    return new, filled, unresolved


def drop_hash(rows, col=COL):
    """md5 of the master text with one column removed: equal before and after the backfill proves that nothing else changed (equivalence certificate, Director R1)."""
    j = rows[0].index(col)
    return hashlib.md5(render([r[:j] + r[j + 1:] for r in rows])).hexdigest()


def diagnostics(rows, filled):
    """Report only: the largest |distance_km - (odo_end - odo_start)| over the filled rows, how many rows the 0.005 sensitivity tolerance would fill, and a continuity look (odo_start below the previous drive's odo_end, odo_start == 0, distance 0). No label depends on it."""
    h = rows[0]
    ix = {c: h.index(c) for c in ("file", "odo_start", "odo_end", "distance_km", COL)}
    fs = set(filled)
    maxres, sens = 0.0, 0
    prev_end, back, zero_start, zero_dist = None, 0, 0, 0
    for r in rows[1:]:
        a, b, d = _num(r[ix["odo_start"]]), _num(r[ix["odo_end"]]), _num(r[ix["distance_km"]])
        if a is not None and b is not None and d is not None:
            if r[ix["file"]] in fs:
                maxres = max(maxres, abs(d - (b - a)))
            if r[ix[COL]].strip() == "" and derive({"odo_start": a, "odo_end": b, "distance_km": d}, TOL_SENS) is not None:
                sens += 1
        if a is not None:
            back += int(prev_end is not None and a < prev_end - 1e-9)
            zero_start += int(a == 0)
        zero_dist += int(d == 0) if d is not None else 0
        if b is not None:
            prev_end = b
    return maxres, sens, {"odoStartBelowPreviousEnd": back, "odoStartZero": zero_start, "distanceZero": zero_dist, "note": "report only; no label depends on it"}


def gates(old, new):
    g = {"rowCountUnchanged": len(old) == len(new), "headerUnchanged": old[0] == new[0]}
    h = old[0]
    c = h.index(COL)
    other = ml = 0
    changed_nonempty = 0
    ml_ix = [h.index(x) for x in ML16 if x in h]
    for a, b in zip(old[1:], new[1:]):
        for j, (x, y) in enumerate(zip(a, b)):
            if x != y:
                if j != c:
                    other += 1
                    ml += int(j in ml_ix)
                elif x.strip() != "":
                    changed_nonempty += 1
    g.update({"cellsChangedOutsideDistanceSource": other, "ml16Diffs": "%d/16" % ml, "labelledCellsOverwritten": changed_nonempty})
    g["pass"] = g["rowCountUnchanged"] and g["headerUnchanged"] and other == 0 and ml == 0 and changed_nonempty == 0
    return g


def check_known_answer(rows):
    """The rule reproduces every published label (odo_endpoint) and does not label the trip_meter row."""
    h = rows[0]
    ix = {c: h.index(c) for c in ("odo_start", "odo_end", "distance_km", COL)}
    pub = [r for r in rows[1:] if r[ix[COL]] == "odo_endpoint"]
    tm = [r for r in rows[1:] if r[ix[COL]] == "trip_meter"]
    d = lambda r: derive({"odo_start": r[ix["odo_start"]], "odo_end": r[ix["odo_end"]], "distance_km": r[ix["distance_km"]]})
    miss = sum(1 for r in pub if d(r) != "odo_endpoint")
    return {"publishedOdoEndpointRows": len(pub), "ruleDisagrees": miss, "tripMeterRows": len(tm), "tripMeterLabelledByRule": sum(1 for r in tm if d(r) is not None)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--master", default=MASTER)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    rows, raw = read_rows(a.master)
    if render(rows, eol_of(raw)) != raw:
        print("distance_source: STOP, csv round trip is not byte-identical; nothing written")
        return 3
    new, filled, unresolved = plan(rows)
    maxres, sens, cont = diagnostics(rows, filled)
    g = gates(rows, new)
    ka = check_known_answer(rows)
    res = {"milestone": "M930c", "spec": "analyses/M930c_spec.md Rev 1", "masterMd5Before": md5(a.master), "rule": "odo_endpoint when odo_start, odo_end present, odo_end >= odo_start and |distance_km - (odo_end - odo_start)| <= %g on the parsed floats" % TOL, "maxResidualKm": maxres, "filledAtSensitivityTol0p005": sens, "continuity": cont,
           "rows": len(rows) - 1, "filled": len(filled), "unresolved": unresolved, "knownAnswer": ka, "gates": g, "applied": False,
           "toolSha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()}
    ok = g["pass"] and ka["ruleDisagrees"] == 0 and ka["tripMeterLabelledByRule"] == 0
    if a.apply and ok and filled:
        bdir = os.path.join(ROOT, "runs")
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(a.master, os.path.join(bdir, "drive_master_before_M930c.csv"))
        tmp = a.master + ".m930c.tmp"
        with open(tmp, "wb") as fh:
            fh.write(render(new, eol_of(raw)))
        os.replace(tmp, a.master)
        res["applied"] = True
    res["masterMd5After"] = md5(a.master)
    if res["applied"]:
        after, _ = read_rows(a.master)
        cert = {"milestone": "M930c", "oldMd5": res["masterMd5Before"], "newMd5": res["masterMd5After"], "droppedColumn": COL, "dropHashOld": drop_hash(rows), "dropHashNew": drop_hash(after),
                "equivalent": drop_hash(rows) == drop_hash(after), "meaning": "the two masters differ only in the column distance_source (a provenance label); pinned tools may accept either MD5 for results that do not read that column; nothing is re-pinned silently"}
        with open(os.path.join(os.path.dirname(a.out), "M930c_equivalence.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(cert, fh, indent=1)
        res["equivalence"] = cert
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: res[k] for k in ("rows", "filled", "applied", "masterMd5Before", "masterMd5After")}), "unresolved", len(unresolved), "gates", g["pass"], "known-answer", ka)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
