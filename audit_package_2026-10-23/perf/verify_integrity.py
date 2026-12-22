"""PF stream: compare a tree against the audit baselines (tracked files + raw/).
Usage: python verify_integrity.py ROOT OUT_JSON
Baselines: ../evidence/baseline_tracked_sha256.txt (paths relative to repo root),
           ../evidence/baseline_raw_sha256.txt (paths relative to raw/)."""
import hashlib, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EV = HERE.parent / "evidence"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(fn):
    out = {}
    for line in (EV / fn).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, p = line.split(" ", 1)
        p = p.lstrip("*")
        if p.startswith("./"):
            p = p[2:]
        out[p] = h
    return out


def compare(root, base, sub=""):
    changed, missing = [], []
    for p, h in base.items():
        fp = root / sub / p if sub else root / p
        if not fp.is_file():
            missing.append(p)
            continue
        if sha(fp) != h:
            changed.append(p)
    return changed, missing


def main():
    root = Path(sys.argv[1]); out = Path(sys.argv[2])
    t0 = time.time()
    tr = load("baseline_tracked_sha256.txt"); rw = load("baseline_raw_sha256.txt")
    c1, m1 = compare(root, tr)
    c2, m2 = compare(root, rw, "raw")
    extra_raw = sorted(set(x.name for x in (root / "raw").iterdir() if x.is_file()) - set(rw))
    res = {"root": str(root), "nTrackedBaseline": len(tr), "trackedChanged": c1, "trackedMissing": m1,
           "nRawBaseline": len(rw), "rawChanged": c2, "rawMissing": m2, "rawExtra": extra_raw,
           "ok": not (c1 or m1 or c2 or m2 or extra_raw), "seconds": round(time.time() - t0, 1),
           "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S")}
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in res.items()}))


if __name__ == "__main__":
    main()
