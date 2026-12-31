#!/usr/bin/env python3
"""M994 (owner 2026-12-29): first cloud step of an ingestion, BEFORE the per-drive mass rows are written (a drive_mass.csv row is frozen).
Imports the MyNISSAN exports found in XT_CLOUD_EXPORTS into the store (XT_CLOUD_STORE) and stops when the store does not reach the newest drive of the batch.
XT_ALLOW_NO_CLOUD=1 is the explicit waiver (the cloud-derived blocks then stay on their former basis and are listed as carried)."""
import csv, datetime as dt, glob, gzip, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))


def newest_drive_day(root=ROOT, raw_dir=None):
    raw_dir = raw_dir or os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw")
    days = ["".join(m.groups()) for p in glob.glob(os.path.join(raw_dir, "*.csv")) for m in [re.match(r"^(\d{4})-(\d{2})-(\d{2})[ _]", os.path.basename(p))] if m]
    return dt.datetime.strptime(max(days), "%Y%m%d").date() if days else None


def newest_cloud_day(store):
    """Newest export end among the store's sources (manifest), as a date; None without a manifest."""
    p = os.path.join(store, "manifest.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        src = json.load(f).get("sources", {}).values()
    found = [re.match(r"(20\d{2})-(\d{2})-(\d{2})", str(s.get("tmax") or "")) for s in src]
    days = []
    for y, m, d in (x.groups() for x in found if x):
        try:
            days.append(dt.date(int(y), int(m), int(d)))
        except ValueError:
            pass
    return max(days) if days else None


def newest_cloud_time(store):
    """Newest export end among the store's sources as a naive local datetime; None without a manifest or time."""
    p = os.path.join(store, "manifest.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        src = json.load(f).get("sources", {}).values()
    found = [re.match(r"(20\d{2}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})", str(s.get("tmax") or "")) for s in src]
    times = [dt.datetime.fromisoformat("%s %s" % x.groups()) for x in found if x]
    return max(times) if times else None


def uncovered_drives(cloud, root=ROOT, raw_dir=None):
    """Raw drive files starting after the newest export of the store (a date: after that day; a datetime: after that time): their mass rows take the class mean until a later export covers them."""
    raw_dir = raw_dir or os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw")
    out = []
    for p in sorted(glob.glob(os.path.join(raw_dir, "*.csv"))):
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})[ _](?:(\d{2})-(\d{2})-(\d{2}))?", os.path.basename(p))
        if not m:
            continue
        day = dt.date(*map(int, m.groups()[:3]))
        if isinstance(cloud, dt.datetime):
            late = dt.datetime.combine(day, dt.time(*map(int, m.groups()[3:]))) > cloud if m.group(4) else day > cloud.date()
        else:
            late = cloud is None or day > cloud
        if late:
            out.append(os.path.basename(p))
    return out


def main():
    store = os.environ.get("XT_CLOUD_STORE") or os.path.join(ROOT, "cloud_store")
    exports = os.environ.get("XT_CLOUD_EXPORTS")
    if exports:
        if not glob.glob(os.path.join(exports, "*.zip")):
            print("cloud_import: STOP: XT_CLOUD_EXPORTS holds no .zip: %s" % exports)
            return 3
        rc = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "mynissan_import.py"), "--auto", exports, "--store", store], cwd=ROOT).returncode
        if rc != 0:
            print("cloud_import: STOP: the export import failed (exit %s)" % rc)
            return 3
    drive, cloud = newest_drive_day(), newest_cloud_day(store)
    if drive is None:
        print("cloud_import: no raw drive file name carries a date")
        return 0
    if cloud is not None and cloud >= drive - dt.timedelta(days=1):
        print("cloud_import: store reaches %s, newest drive %s" % (cloud, drive))
        late = uncovered_drives(newest_cloud_time(store) or cloud)
        if late:
            print("cloud_import: WARNING: %d drive(s) start after the store's newest export (class-mean mass until a later export): %s" % (len(late), ", ".join(late[:8])))
        return 0
    if os.environ.get("XT_ALLOW_NO_CLOUD") == "1":
        print("cloud_import: waived (XT_ALLOW_NO_CLOUD=1): store reaches %s, newest drive %s; cloud-derived blocks stay on their former basis" % (cloud, drive))
        return 0
    print("cloud_import: STOP: the cloud store reaches %s but the newest drive is %s. Put the MyNISSAN export zip in a folder and set XT_CLOUD_EXPORTS to it (XT_ALLOW_NO_CLOUD=1 to ingest without it)." % (cloud, drive))
    return 3


if __name__ == "__main__":
    sys.exit(main())
