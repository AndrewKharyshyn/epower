#!/usr/bin/env python3
"""M990 (spec analyses/M990_spec.md Rev 1): per-drive estimated car mass -> drive_mass.csv (tracked), the only source the pipeline reads for mass.

mass = unladen car B + driver D + passengers from the cloud seat-belt pattern P + class luggage L, at low / central / high (a worst-case assumed-mass bracket, not an interval). Nothing here is measured.
A drive without a belt pattern takes the class-group mean P frozen at the first build (drive_mass_meta.json). The mean is only a fallback (owner 2026-12-31): a later run replaces a class-mean row once the
cloud store yields a belt pattern for that drive, and lists the replacement in drive_mass_meta.json. A belt row is frozen; a later run otherwise only appends new master files and STOPS if a row's file left the master. The sidecar carries no seat pattern (family occupancy).
Usage: python tools/drive_mass.py [--store DIR] [--master drive_master.csv] [--out-dir .] [--check]
--check: every master file has exactly one row and the rows are well formed (no cloud store needed)."""
import argparse, hashlib, json, os, sys
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import belt_mass as MS

UNLADEN_KG = (1710.0, 1750.0, 1790.0)    # owner: "about 1750, without load, passengers and a driver"; the bracket covers the unobserved fuel level (spec 8.2)
DRIVER_KG = (82.0, 83.5, 85.0)           # owner-estimated (M753 spec)
CSV_NAME, META_NAME = "drive_mass.csv", "drive_mass_meta.json"
COLS = ["file", "drive_type", "source", "mass_low", "mass_kg", "mass_high"]
# owner 2026-12-30: every highway and mixed-highway drive averages 60 to 70 kg of luggage, urban and mixed about 10 kg (spec 9; replaces the M753 values for this table)
LUGGAGE = {"highway": (60.0, 65.0, 70.0), "mixed_highway": (60.0, 65.0, 70.0), "urban": (5.0, 10.0, 15.0), "mixed": (5.0, 10.0, 15.0), "unknown": (0.0, 0.0, 0.0)}


class Stop(Exception):
    pass


def total(passengers, drive_type, i):
    return UNLADEN_KG[i] + DRIVER_KG[i] + passengers + LUGGAGE.get(drive_type, LUGGAGE["unknown"])[i]


def class_means(rows):
    """rows: (drive_type, pattern or None). Mean passenger weight per class group over the drives with a pattern; 'unknown' = all of them."""
    have = [(MS.class_group(t), [MS.payload_of(p, i) for i in range(3)]) for t, p in rows if p is not None]
    if not have:
        raise Stop("no drive has a belt pattern: class means cannot be frozen")
    out = {}
    for g in ("highway", "mixed_highway", "mixed", "urban", "unknown"):
        sel = [v for gg, v in have if gg == g or g == "unknown"]
        if not sel:
            sel = [v for _, v in have]
        out[g] = [round(sum(v[i] for v in sel) / len(sel), 3) for i in range(3)]
    return out


def mass_row(file, drive_type, pattern, means):
    pas = [MS.payload_of(pattern, i) for i in range(3)] if pattern is not None else means[MS.class_group(drive_type)]
    r = {"file": file, "drive_type": drive_type, "source": "belt" if pattern is not None else "class-mean"}
    for i, col in enumerate(("mass_low", "mass_kg", "mass_high")):
        r[col] = round(total(pas[i], drive_type, i), 1)
    return r


def extend(old, files, types, patterns, means):
    """Old rows frozen; one row appended per new master file, in master order."""
    have = set(old["file"]) if old is not None else set()
    gone = have - set(files)
    if gone:
        raise Stop("rows for files that are not in the master: %s" % sorted(gone)[:5])
    new = [mass_row(f, types[f], patterns.get(f), means) for f in files if f not in have]
    add = pd.DataFrame(new, columns=COLS)
    if old is None:
        return add, len(new)
    return (pd.concat([old, add], ignore_index=True) if new else old), len(new)


def upgrade(old, types, patterns, means):
    """Replace class-mean rows that now have a belt pattern. -> (table, [{file, oldKg, newKg}]); belt rows are never touched."""
    tab, done = old.copy(), []
    for i, f, src in zip(old.index, old["file"], old["source"]):
        if src != "class-mean" or patterns.get(f) is None:
            continue
        row = mass_row(f, types[f], patterns[f], means)
        done.append({"file": f, "oldKg": float(old.at[i, "mass_kg"]), "newKg": row["mass_kg"]})
        for col in COLS:
            tab.at[i, col] = row[col]
    return tab, done


def changed_evidence(old, types, patterns, means):
    """Frozen belt rows whose belt data in the store now give another mass. They are reported and never rewritten (M1010)."""
    out = []
    for f, src, kg in zip(old["file"], old["source"], old["mass_kg"]):
        if src == "belt" and patterns.get(f) is not None:
            now = mass_row(f, types[f], patterns[f], means)["mass_kg"]
            if abs(now - float(kg)) > 0.05:
                out.append({"file": f, "storedKg": float(kg), "storeNowKg": now})
    return out


def means_version(means):
    """Identity of the frozen class means (owner decision 7 of the 2026-12-31 audit: kept frozen, versioned)."""
    return "v1-" + hashlib.sha256(json.dumps(means, sort_keys=True).encode()).hexdigest()[:12]


def check(tab, files):
    bad = []
    if list(tab.columns) != COLS:
        bad.append("columns")
    if tab["file"].duplicated().any():
        bad.append("duplicate files")
    if set(tab["file"]) != set(files):
        bad.append("rows do not cover the master exactly")
    if not ((tab["mass_low"] <= tab["mass_kg"]) & (tab["mass_kg"] <= tab["mass_high"])).all() or tab[["mass_low", "mass_kg", "mass_high"]].isna().any().any():
        bad.append("mass order or missing value")
    return bad


def main(argv=None):
    import mynissan_import as mi
    import mynissan_coverage as mc
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=mi.default_store())
    ap.add_argument("--master", default=os.path.join(ROOT, "drive_master.csv"))
    ap.add_argument("--out-dir", default=ROOT)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    path, meta_path = os.path.join(a.out_dir, CSV_NAME), os.path.join(a.out_dir, META_NAME)
    dm = pd.read_csv(a.master, low_memory=False, encoding="utf-8")
    files = list(dm["file"])
    types = {f: (t if isinstance(t, str) else "unknown") for f, t in zip(dm["file"], dm["drive_type"])}
    old = pd.read_csv(path, encoding="utf-8") if os.path.exists(path) else None
    try:
        if a.check:
            bad = check(old, files) if old is not None else ["no " + CSV_NAME]
            print("drive_mass: " + ("OK, %d rows" % len(old) if not bad else "; ".join(bad)))
            return 1 if bad else 0
        have_store = os.path.exists(os.path.join(a.store, "manifest.json"))
        if old is not None and set(files) <= set(old["file"]) and not (have_store and (old["source"] == "class-mean").any()):
            extend(old, files, types, {}, {})
            print("drive_mass: no new drives (%d rows)" % len(old))
            return 0
        patterns = {}
        if have_store:
            master = mc.load_master(a.master)
            patterns = MS.belt_patterns(mi.load_stream(a.store, "Trip_Information"), [(m["file"], m["t0"], m["t1"]) for m in master])      # M1010: belt rows too, to report changed evidence
        elif old is None:
            raise Stop("the first build needs the cloud store")
        if old is None:
            means = class_means([(types[f], patterns.get(f)) for f in files])
            with open(meta_path, "w", encoding="utf-8", newline="\n") as fh:
                json.dump({"milestone": "M990", "spec": "analyses/M990_spec.md Rev 1", "unladenKg": UNLADEN_KG, "driverKg": DRIVER_KG, "classMeanPassengersKg": means, "classMeanVersion": means_version(means), "driversAtFirstBuild": len(files),
                           "note": "estimated, never measured; the class means are frozen at this first build"}, fh, indent=1)
                fh.write("\n")
        else:
            with open(meta_path, encoding="utf-8") as fh:
                meta = json.load(fh)
            means = meta["classMeanPassengersKg"]
            if meta.get("classMeanVersion", means_version(means)) != means_version(means):
                raise Stop("the frozen class means differ from their recorded version %s" % meta["classMeanVersion"])
        replaced = []
        if old is not None:
            for r in changed_evidence(old, types, patterns, means):
                print("drive_mass: WARNING: belt evidence changed for a frozen row (not rewritten): %s stored %.1f kg, store now %.1f kg" % (r["file"], r["storedKg"], r["storeNowKg"]))
            old, replaced = upgrade(old, types, patterns, means)
        tab, n = extend(old, files, types, patterns, means)
        tab.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")
        if replaced:
            meta.setdefault("replacements", []).extend(replaced)
            with open(meta_path, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(meta, fh, indent=1)
                fh.write("\n")
            for r in replaced:
                print("drive_mass: class-mean replaced by belt data: %s %.1f -> %.1f kg" % (r["file"], r["oldKg"], r["newKg"]))
        new = tab.tail(n)
        print("drive_mass: appended %d rows (%d belt, %d class-mean); mean mass %.1f kg" % (n, (new["source"] == "belt").sum(), (new["source"] == "class-mean").sum(), tab["mass_kg"].mean()))
        return 0
    except Stop as e:
        print("drive_mass STOP: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
