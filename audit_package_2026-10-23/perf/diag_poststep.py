"""PF stream: diagnose why test_post_step_idempotent fails locally. Copies the repo-root files of SRC into a temp dir (as the test
does), runs `bash apply_m284_post.sh` once, then classifies the change of summary_arrays.json / summary_config.json:
bytes, line endings, JSON-equality and the differing leaf paths (first 40). Usage: python diag_poststep.py SRC OUT_JSON"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1]; OUT = sys.argv[2]


def leaves(a, b, p="", out=None):
    out = [] if out is None else out
    if type(a) != type(b):
        out.append([p, repr(a)[:80], repr(b)[:80]]); return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append([p + "/" + k, "absent" if k not in a else "present", "absent" if k not in b else "present"])
            else:
                leaves(a[k], b[k], p + "/" + k, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append([p, "len %d" % len(a), "len %d" % len(b)])
        for i, (x, y) in enumerate(zip(a, b)):
            leaves(x, y, p + "[%d]" % i, out)
    elif a != b and not (isinstance(a, float) and a != a and b != b):
        out.append([p, repr(a)[:80], repr(b)[:80]])
    return out


tmp = tempfile.mkdtemp(prefix="pf_post_")
for f in os.listdir(SRC):
    p = os.path.join(SRC, f)
    if os.path.isfile(p) and not f.endswith((".html", ".log")) and f != "STATE.md":
        shutil.copy(p, tmp)
os.makedirs(os.path.join(tmp, "tools"))
for f in ("refresh_meta_sources.py", "intake_air_block.py", "exposure_frame.py"):
    shutil.copy(os.path.join(SRC, "tools", f), os.path.join(tmp, "tools"))
before = {n: open(os.path.join(tmp, n), "rb").read() for n in ("summary_arrays.json", "summary_config.json")}
t0 = time.time()
r = subprocess.run(["bash", "apply_m284_post.sh"], cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
res = {"rc": r.returncode, "seconds": round(time.time() - t0, 1), "stderrTail": r.stderr[-800:], "files": {}}
for n, b0 in before.items():
    b1 = open(os.path.join(tmp, n), "rb").read()
    d = {"bytesEqual": b0 == b1, "size": [len(b0), len(b1)], "crlf": [b0.count(b"\r\n"), b1.count(b"\r\n")],
         "md5": [hashlib.md5(b0).hexdigest()[:8], hashlib.md5(b1).hexdigest()[:8]]}
    j0, j1 = json.loads(b0.decode("utf-8")), json.loads(b1.decode("utf-8"))
    d["jsonEqual"] = j0 == j1
    if not d["jsonEqual"]:
        L = leaves(j0, j1); d["nLeafDiffs"] = len(L); d["leafDiffs"] = L[:40]
    elif not d["bytesEqual"]:
        d["reserialisedEqual"] = {"indent1": json.dumps(j0, indent=1, ensure_ascii=False).encode() == b1,
                                  "firstDiffOffset": next((i for i, (x, y) in enumerate(zip(b0, b1)) if x != y), None)}
        o = d["reserialisedEqual"]["firstDiffOffset"]
        if o is not None:
            d["context"] = [b0[max(0, o - 60):o + 60].decode("utf-8", "replace"), b1[max(0, o - 60):o + 60].decode("utf-8", "replace")]
    res["files"][n] = d
shutil.rmtree(tmp, ignore_errors=True)
open(OUT, "w", encoding="utf-8").write(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, ensure_ascii=False)[:3000])
