"""M984 (analyses/M984_spec.md): M119-v2 refit and rolling-origin sensitivity on the first N master rows. Writes one JSON under analyses/; never writes the master or the payload.
Usage: python tools/m984_refit.py --n-first 948 --out analyses/M984_refit_948.json"""
import argparse, hashlib, json, os, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import pandas as pd
import m119v2_model as m


def _sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-first", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    master = os.path.join(ROOT, "drive_master.csv")
    with open(master, "rb") as fh:
        md5 = hashlib.md5(fh.read()).hexdigest()
    dm = pd.read_csv(master, low_memory=False).iloc[: a.n_first].copy()
    raw_dir = os.path.join(ROOT, "raw_only")      # master file names resolve in the staged view (as tools/m318_run.py)
    t0 = time.time()
    block = m.build_m119v2(dm, raw_dir=raw_dir)
    if block.get("nDrivesCovered", 0) < 0.9 * len(dm):
        sys.exit("m984_refit: only %d of %d drives read from %s" % (block.get("nDrivesCovered", 0), len(dm), raw_dir))
    print("fit done %.0f s" % (time.time() - t0), flush=True)
    rolling = m.rolling_origin_validation(dm, raw_dir=raw_dir)
    out = {"provenance": {"spec": "analyses/M984_spec.md", "masterMd5": md5, "nFirstRows": int(len(dm)), "lastFile": str(dm["file"].iloc[-1]),
                          "modelSha256": _sha(os.path.join(ROOT, "m119v2_model.py")), "scriptSha256": _sha(os.path.abspath(__file__)), "seconds": round(time.time() - t0)},
           "block": block, "rollingOrigin": rolling}
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("wrote", a.out, "%.0f s" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
