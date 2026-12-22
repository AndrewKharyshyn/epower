#!/usr/bin/env python3
"""M939 (spec analyses/M939_spec.md Rev 3): re-derive the master rows of the drives whose OBD absolute-engine-load channel carries samples above the
approved 300 % policy bound (analyses/M939_inventory.json engineLoadDrives, 10 drives), with the shared sample-level table (sample_bounds.py), through the
same primitives as tools/ingest_core.step1_master (analyze_bytes -> postprocess_master -> ML16 restore -> m19b_huber_adjust). Precedent: tools/m919_resplice_drive.py.
Gates (STOP on any failure, nothing written):
  G1 every row outside the listed drives is text-identical to the current drive_master.csv (0 pre-existing-row diffs, ML16 0/16 included);
  G2 each listed row differs only in the columns ^eng_load_abs_ (mean / max / p95); any other changed column escalates;
  G3 the row count and the column list are unchanged.
Modes: --check (writes analyses/M939_resplice_check.json, no master write) | --write (check + atomic master write; MD5 before/after recorded).
Never writes raw files. Usage: python tools/m939_resplice_drives.py --check|--write"""
import hashlib, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import ingest_core as IC
import compute_drive_summary_v6 as v6

OUT = os.path.join(ROOT, "analyses", "M939_resplice_check.json")
ALLOWED = re.compile(r"^eng_load_abs_")


def _norm(s):
    return re.sub(r"\D", "", s)[:14]


def main():
    write = "--write" in sys.argv
    inv = json.load(open(os.path.join(ROOT, "analyses", "M939_inventory.json"), encoding="utf-8"))
    keys = sorted(e["file"] for e in inv["engineLoadDrives"])
    cur_path = os.path.join(ROOT, "drive_master.csv")
    dm_cur = pd.read_csv(cur_path, low_memory=False)
    assert set(keys) <= set(dm_cur["file"]), set(keys) - set(dm_cur["file"])
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    raw_idx = {_norm(f): f for f in os.listdir(raw_dir) if f.endswith(".csv")}
    dm_old = dm_cur[~dm_cur["file"].isin(keys)].reset_index(drop=True)
    new_rows = []
    for k in keys:
        p = os.path.join(raw_dir, raw_idx[_norm(k)])
        with open(p, "rb") as fh:
            r = v6.analyze_bytes(fh.read(), k)
        d, tm = v6._date_from_name(p)
        r.setdefault("date", d); r.setdefault("time_start", r.get("time_start") or tm)
        new_rows.append(r)
    merged = pd.concat([dm_old, pd.DataFrame(new_rows)], ignore_index=True, sort=False)
    merged = merged.sort_values(["date", "time_start"], kind="stable").reset_index(drop=True)
    out = v6.postprocess_master(merged, verbose=False)
    dm_new = out[0] if isinstance(out, tuple) else out
    old = dm_old.set_index("file")
    is_old = dm_new["file"].isin(old.index)
    for c in IC.ML16:
        if c in dm_new.columns and c in old.columns:
            dm_new.loc[is_old, c] = old[c].reindex(dm_new.loc[is_old, "file"]).values
    dm_new, _ = v6.m19b_huber_adjust(dm_new)
    # the listed rows are re-derived, so a refit would re-score them: the ML16 columns are a frozen historic fit (CLAUDE.md, ML16 freeze/restore), and the M930c distance columns come from a different path;
    # both are restored for the listed rows too, so only the engine-load columns can differ (gate G2).
    cur_idx = dm_cur.set_index("file")
    restore = [c for c in list(IC.ML16) + ["distance_source", "distance_reset_repaired"] if c in dm_new.columns and c in cur_idx.columns]
    is_listed = dm_new["file"].isin(keys)
    for c in restore:
        dm_new.loc[is_listed, c] = cur_idx[c].reindex(dm_new.loc[is_listed, "file"]).values
    tmp = os.path.join(ROOT, "runs", "_m939_tmp_master.csv")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    dm_new.to_csv(tmp, index=False)
    chk = pd.read_csv(tmp, low_memory=False, dtype=str, keep_default_na=False)
    ref = pd.read_csv(cur_path, low_memory=False, dtype=str, keep_default_na=False)
    with open(cur_path, "rb") as fh:
        md5_before = hashlib.md5(fh.read()).hexdigest()
    res = {"milestone": "M939", "mode": "--write" if write else "--check", "files": keys, "rowsCurrent": len(ref), "rowsNew": len(chk), "md5Before": md5_before,
           "boundsTableSha256": __import__("sample_bounds").table_sha256()}
    cols_ok = list(ref.columns) == list(chk.columns)
    a = ref.set_index("file"); b = chk.set_index("file").loc[a.index]
    others = [f for f in a.index if f not in keys]
    other_diffs = {c: int((a.loc[others, c] != b.loc[others, c]).sum()) for c in a.columns if (a.loc[others, c] != b.loc[others, c]).any()}
    per = {}
    for k in keys:
        cols = [c for c in a.columns if a.loc[k, c] != b.loc[k, c]]
        per[k] = {"changedColumns": cols, "beforeAfter": {c: [a.loc[k, c], b.loc[k, c]] for c in cols}, "disallowed": [c for c in cols if not ALLOWED.match(c)]}
    res.update(columnsIdentical=cols_ok, otherRowDiffs=other_diffs, perDrive=per)
    ok = cols_ok and not other_diffs and not any(v["disallowed"] for v in per.values()) and len(chk) == len(ref) and all(v["changedColumns"] for v in per.values())
    res["ok"] = bool(ok)
    if write and ok:
        IC._atomic(cur_path, lambda t: dm_new.to_csv(t, index=False))
        with open(cur_path, "rb") as fh:
            res["md5After"] = hashlib.md5(fh.read()).hexdigest()
    os.remove(tmp)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps({k: res[k] for k in res if k != "perDrive"}, default=str), flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
