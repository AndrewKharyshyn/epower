"""PF stream: tracked data artefacts (JSON/CSV) -> who references them, and staleness stamps.
Usage: python data_inventory.py REPO_ROOT OUT_JSON
reference classes: code (a .py/.js/.sh names the file), stage/CI (ci.yml / ingest_stages.json), doc-only (CLAUDE.md, docs/, *.md
other than CHANGELOG), changelog-only, none. Staleness: any 32-hex value stored under a key containing 'md5'/'Md5' that looks
like a drive_master MD5, compared with the current master MD5; integer fields named nDrives/n_drives/corpusSize at top level.
Only files at repo root and tools/ are classified for orphan status (analyses/ holds frozen evidence by design)."""
import hashlib, json, re, sys
from pathlib import Path
from collections import Counter

ROOT = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2])
EV = Path(__file__).resolve().parent.parent / "evidence"
tracked = []
for line in (EV / "baseline_tracked_sha256.txt").read_text(encoding="utf-8").splitlines():
    if line.strip():
        p = line.split(" ", 1)[1].lstrip("*"); tracked.append(p[2:] if p.startswith("./") else p)
tracked = [p for p in tracked if not p.startswith("raw/")]
cur_md5 = hashlib.md5((ROOT / "drive_master.csv").read_bytes()).hexdigest()
code_txt = {p: (ROOT / p).read_text(encoding="utf-8", errors="replace") for p in tracked if p.endswith((".py", ".js", ".sh")) and not p.startswith("node_modules/")}
cfg_txt = {p: (ROOT / p).read_text(encoding="utf-8", errors="replace") for p in (".github/workflows/ci.yml", "tools/ingest_stages.json")}
doc_txt = {p: (ROOT / p).read_text(encoding="utf-8", errors="replace") for p in tracked if p.endswith(".md") and p != "CHANGELOG.md"}
chlog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8", errors="replace")
data = [p for p in tracked if p.endswith((".json", ".csv")) and (p.count("/") == 0 or p.startswith("tools/"))]


def refs(name, self_path):
    c = sorted(p for p, t in code_txt.items() if name in t and p != self_path)
    return c


md5re = re.compile(r"^[0-9a-f]{32}$")


def stamps(obj, path="", out=None, depth=0):
    out = [] if out is None else out
    if depth > 4:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            kp = f"{path}.{k}" if path else k
            if isinstance(v, str) and md5re.match(v) and re.search(r"md5|master", k, re.I):
                out.append((kp, v))
            elif isinstance(v, (dict, list)):
                stamps(v, kp, out, depth + 1)
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:3]):
            stamps(v, f"{path}[{i}]", out, depth + 1)
    return out


rows = []
for p in data:
    name = Path(p).name
    c = refs(name, p)
    r = {"path": p, "bytes": (ROOT / p).stat().st_size, "codeRefs": c[:8], "nCodeRefs": len(c),
         "stageOrCi": [k for k, t in cfg_txt.items() if name in t], "docRefs": [k for k, t in doc_txt.items() if name in t][:5],
         "inChangelog": name in chlog}
    r["refClass"] = "code" if c else ("stage/ci" if r["stageOrCi"] else ("doc-only" if r["docRefs"] else ("changelog-only" if r["inChangelog"] else "none")))
    if p.endswith(".json") and r["bytes"] < 60_000_000:
        try:
            j = json.loads((ROOT / p).read_text(encoding="utf-8"))
            st = stamps(j)
            r["md5Stamps"] = [[k, v[:8], v == cur_md5] for k, v in st][:12]
            r["staleMd5Stamps"] = sum(1 for k, v in st if v != cur_md5)
        except Exception as e:
            r["jsonError"] = repr(e)[:120]
    rows.append(r)
res = {"currentMasterMd5": cur_md5, "nDataFiles": len(rows), "refClassCounts": Counter(r["refClass"] for r in rows),
       "unreferencedByCode": [[r["path"], r["refClass"], r["bytes"]] for r in rows if r["refClass"] != "code"],
       "filesWithStaleMasterStamp": [[r["path"], r["md5Stamps"]] for r in rows if r.get("staleMd5Stamps")], "rows": rows}
OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
print(res["refClassCounts"]); print("unreferenced", res["unreferencedByCode"]); print("stale", [x[0] for x in res["filesWithStaleMasterStamp"]])
