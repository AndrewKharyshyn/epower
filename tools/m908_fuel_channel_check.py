#!/usr/bin/env python3
"""M908 (Director condition on the GTR closure, analyses/M908_closure_director_ruling.json + Condition B ruling): which fuel-rate column does the closure read for each drive, and is the
alias column the same quantity and unit as the primary one? Deterministic, read-only on raw/; writes analyses/M908_fuel_channel_map.json only.

recon_engine.load_drive reads CH['flow'] = 'Витрати палива (L/h)' and, when that column is absent from the file, FLOW_ALIAS = 'Миттєва витрата палива (л/год) (L/h)' (M827). Per drive this tool records
the column read (the same rule, replicated here only to NAME the column; the numbers come from the raw file), the number of numeric samples, the share of zero and of missing samples, the unit suffix of
the header, and whether a drive would be dropped (fewer than 10 numeric samples = no flow series; the engine never fills a missing flow series). For every file that carries BOTH columns it re-checks
exact array equality of the two columns (the M827 claim). Claim of the Director: no fallback, no NaN fill, no zero fill of the series for the 82 new drives; the per-drive status says so or names the defect."""
import json, os, re, sys
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import recon_engine as RE

PRIMARY, ALIAS = RE.CH["flow"], RE.FLOW_ALIAS
OUT = os.path.join("analyses", "M908_fuel_channel_map.json")


def raw_names(raw_dir):
    out = {}
    for fn in os.listdir(raw_dir):
        m = re.match(r"^(\d{4})-?(\d{2})-?(\d{2})[ _](\d{2})-?(\d{2})-?(\d{2})\.csv$", fn)
        if m:
            out["%s%s%s_%s%s%s.csv" % m.groups()] = fn
    return out


def unit_of(h):
    m = re.search(r"\(([^()]*)\)\s*$", h)
    return m.group(1) if m else None


def file_row(f, path, in_closure, primary=PRIMARY, alias=ALIAS):
    """M913: the per-file part of main() (unit-tested). -> (row, equal) where equal is None unless the file carries BOTH columns, else whether the two arrays are exactly equal."""
    hdr = pd.read_csv(path, nrows=0).columns
    has_p, has_a = primary in hdr, alias in hdr
    use = [c for c in (primary, alias) if c in hdr]
    r = {"file": f, "hasPrimary": bool(has_p), "hasAlias": bool(has_a), "columnRead": ("primary" if has_p else ("alias" if has_a else None)),
         "unitPrimary": unit_of(primary) if has_p else None, "unitAlias": unit_of(alias) if has_a else None}
    same = None
    if use:
        d = pd.read_csv(path, usecols=use, low_memory=False)
        col = primary if has_p else alias
        v = pd.to_numeric(d[col], errors="coerce")
        n = int(len(v)); nn = int(v.notna().sum())
        r.update(nRows=n, nNumeric=nn, shareMissing=round(1 - nn / n, 4) if n else None, shareZeroOfNumeric=round(float((v.dropna() == 0).mean()), 4) if nn else None,
                 max=float(v.max()) if nn else None, constant=bool(nn and v.dropna().nunique() <= 1))
        r["droppedByEngine"] = bool(nn < 10)
        if has_p and has_a:
            a = pd.to_numeric(d[alias], errors="coerce")
            same = bool(np.array_equal(v.values, a.values, equal_nan=True))
    r["inClosureTable"] = bool(in_closure)
    r["status"] = ("no fuel-rate column: drive not in the closure" if not use else
                   ("fewer than 10 numeric samples: engine drops the drive (no fill)" if r.get("droppedByEngine") else "ok: column read as logged, series not filled"))
    return r, same


def main():
    raw_dir = os.environ.get("XT_RAW_DIR") or "raw"
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    names = raw_names(raw_dir)
    prev = set(pd.read_csv(os.path.join(ROOT, "analyses", "M377c_closure_perdrive.csv"), usecols=["file"])["file"])
    rows, eq = [], {"nBoth": 0, "nEqual": 0, "notEqual": []}
    for f in dm["file"]:
        key = re.sub(r"^(\d{4})-(\d{2})-(\d{2})[ _](\d{2})-(\d{2})-(\d{2})\.csv$", r"\1\2\3_\4\5\6.csv", f)
        rn = names.get(key)
        if rn is None:
            rows.append({"file": f, "status": "raw file not found"}); continue
        r, same = file_row(f, os.path.join(raw_dir, rn), f in prev)
        if same is not None:
            eq["nBoth"] += 1
            eq["nEqual"] += int(same)
            if not same:
                eq["notEqual"].append(f)
        rows.append(r)
    import io, subprocess
    head_files = set(pd.read_csv(io.BytesIO(subprocess.check_output(["git", "show", "HEAD:drive_master.csv"], cwd=ROOT)), usecols=["file"])["file"])      # the drives of the previous ingestion
    new = [r for r in rows if r.get("file") and r["file"] not in head_files]
    new_ok = sum(1 for r in new if r["status"].startswith("ok"))
    rep = {"milestone": "M908", "columns": {"primary": PRIMARY, "alias": ALIAS}, "equalityWhereBoth": eq,
           "new82": {"n": len(new), "columnRead": {k: sum(1 for r in new if r["columnRead"] == k) for k in ("primary", "alias")} | {"none": sum(1 for r in new if r["columnRead"] is None)},
                     "ok": new_ok, "constantFlow": sum(1 for r in new if r.get("constant")), "droppedByEngine": sum(1 for r in new if r.get("droppedByEngine")),
                     "unitsAlias": sorted({r["unitAlias"] for r in new if r.get("unitAlias")}), "unitsPrimary": sorted({r["unitPrimary"] for r in rows if r.get("unitPrimary")})},
           "perDrive": rows}
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rep, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: rep[k] for k in ("equalityWhereBoth", "new82")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
