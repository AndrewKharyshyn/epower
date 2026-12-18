#!/usr/bin/env python3
"""M919 (spec analyses/M919_spec.md Rev 2): re-derive the master row of the ONE drive whose SoC channel carries a physically impossible sample
(raw/2026-12-11 20-57-47.csv, 103.5 %) with the range-first quarantine (soc_spike.soc_quarantine_mask), through the same primitives as
tools/ingest_core.step1_master (analyze_bytes -> postprocess_master -> ML16 restore -> m19b_huber_adjust). Precedent: tools/m388c_resplice_drive.py.
Gates (STOP on any failure, nothing written):
  G1 every row except the affected row is text-identical to the current drive_master.csv (0 pre-existing-row diffs, ML16 0/16 included);
  G2 the affected row differs only in SoC-derived columns (^soc_|^rf_|^vsag_soc|vreg_R_pack_mohm); any other changed column escalates;
  G3 soc_start / soc_end unchanged;
  G6 the October-zero drive row (2026-10-08_10-14-58) is byte-identical (its exclusion by the M388c spike rule is untouched).
Modes: --check (writes analyses/M919_resplice_check.json, no master write) | --write (check + atomic master write; MD5 before/after recorded).
Never writes raw files. Usage: python tools/m919_resplice_drive.py --check|--write"""
import hashlib, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import ingest_core as IC
import compute_drive_summary_v6 as v6

FILE_RAW = "2026-12-11 20-57-47.csv"
KEY = IC.master_key(FILE_RAW)
OCT_KEY = "2026-10-08_10-14-58.csv"
OUT = os.path.join(ROOT, "analyses", "M919_resplice_check.json")
SOC_COL = re.compile(r"^(soc_|rf_|vsag_soc|vreg_R_pack_mohm$)")


def main():
    write = "--write" in sys.argv
    cur_path = os.path.join(ROOT, "drive_master.csv")
    dm_cur = pd.read_csv(cur_path, low_memory=False)
    assert KEY in set(dm_cur["file"]), KEY
    dm_old = dm_cur[dm_cur["file"] != KEY].reset_index(drop=True)
    p = os.path.join(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"), FILE_RAW)
    with open(p, "rb") as fh:
        r = v6.analyze_bytes(fh.read(), KEY)
    d, tm = v6._date_from_name(p)
    r.setdefault("date", d); r.setdefault("time_start", r.get("time_start") or tm)
    merged = pd.concat([dm_old, pd.DataFrame([r])], ignore_index=True, sort=False)
    merged = merged.sort_values(["date", "time_start"], kind="stable").reset_index(drop=True)
    out = v6.postprocess_master(merged, verbose=False)
    dm_new = out[0] if isinstance(out, tuple) else out
    old = dm_old.set_index("file")
    is_old = dm_new["file"].isin(old.index)
    for c in IC.ML16:
        if c in dm_new.columns and c in old.columns:
            dm_new.loc[is_old, c] = old[c].reindex(dm_new.loc[is_old, "file"]).values
    dm_new, _ = v6.m19b_huber_adjust(dm_new)
    tmp = os.path.join(ROOT, "runs", "_m919_tmp_master.csv")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    dm_new.to_csv(tmp, index=False)
    chk = pd.read_csv(tmp, low_memory=False, dtype=str, keep_default_na=False)
    ref = pd.read_csv(cur_path, low_memory=False, dtype=str, keep_default_na=False)
    with open(cur_path, "rb") as fh:
        md5_before = hashlib.md5(fh.read()).hexdigest()
    res = {"milestone": "M919", "mode": "--write" if write else "--check", "file": KEY, "rowsCurrent": len(ref), "rowsNew": len(chk), "md5Before": md5_before}
    cols_ok = list(ref.columns) == list(chk.columns)
    a = ref.set_index("file"); b = chk.set_index("file").loc[a.index]
    others = [f for f in a.index if f != KEY]
    other_diffs = {c: int((a.loc[others, c] != b.loc[others, c]).sum()) for c in a.columns if (a.loc[others, c] != b.loc[others, c]).any()}
    row_cols = [c for c in a.columns if a.loc[KEY, c] != b.loc[KEY, c]]
    oct_same = bool(OCT_KEY in a.index and (a.loc[OCT_KEY] == b.loc[OCT_KEY]).all())
    res.update(columnsIdentical=cols_ok, otherRowDiffs=other_diffs, rowChangedColumns=row_cols,
               rowBeforeAfter={c: [a.loc[KEY, c], b.loc[KEY, c]] for c in row_cols},
               nonSocChanged=[c for c in row_cols if not SOC_COL.match(c)],
               socStartEndUnchanged=bool(a.loc[KEY, "soc_start"] == b.loc[KEY, "soc_start"] and a.loc[KEY, "soc_end"] == b.loc[KEY, "soc_end"]),
               octoberZeroRowIdentical=oct_same)
    ok = cols_ok and not other_diffs and not res["nonSocChanged"] and res["socStartEndUnchanged"] and len(chk) == len(ref) and oct_same
    res["ok"] = bool(ok)
    if write and ok:
        IC._atomic(cur_path, lambda t: dm_new.to_csv(t, index=False))
        with open(cur_path, "rb") as fh:
            res["md5After"] = hashlib.md5(fh.read()).hexdigest()
    os.remove(tmp)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps({k: res[k] for k in res if k != "rowBeforeAfter"}, default=str), flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
