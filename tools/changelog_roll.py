#!/usr/bin/env python3
"""changelog_roll.py (M942, spec analyses/M942_spec.md Rev 2): move CLOSED whole months of CHANGELOG.md, unchanged, into new monthly history parts docs/history/changelog/CHANGELOG_<YYYY-MM>.md.
Entries are cut by POSITION (the file is newest first); an entry heading is `## M<digits>` at the start of a line (other `## ` lines belong to the entry above). The month of an entry is the
first YYYY-MM-DD of its heading line; an entry without a date, or older than the running minimum, takes the running minimum of the entries above it, so parts are contiguous slices.
The CURRENT month is the month of the newest entry; --keep-months N keeps the N newest months (default 1; never zero entries). An existing history part is never changed: a month that
already has a part is refused. After a roll the manifest is rewritten and verified (parts unchanged, the last L bytes of the joined history equal the original file recorded at the first split).
Default is a dry run. First split: --original-ref <git ref of the pre-split CHANGELOG blob, e.g. b8b67a9d> records the original in a new manifest; --preamble-file keeps/sets the preamble.
Usage: python tools/changelog_roll.py [--keep-months N] [--write] [--original-ref REF] [--preamble-file F]"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import changelog_io as C


def parse(text):
    """-> (head_text_before_first_entry, [entry_text, ...]) with byte-exact slices."""
    pos = [m.start() for m in C.ENTRY.finditer(text)]
    if not pos:
        return text, []
    ents = [text[a:b] for a, b in zip(pos, pos[1:] + [len(text)])]
    return text[:pos[0]], ents


def entry_month(e):
    line = e.split("\n", 1)[0]
    m = re.search(r"(\d{4}-\d{2})-\d{2}", line)
    return m.group(1) if m else None


def clamped_months(ents):
    """Running minimum of the entry months in file order (newest first): contiguous, non-increasing."""
    out, cur = [], None
    for e in ents:
        m = entry_month(e)
        if m is not None and (cur is None or m < cur):
            cur = m
        out.append(cur)
    return out


def shift_months(ym, k):
    y, mo = int(ym[:4]), int(ym[5:7])
    t = y * 12 + (mo - 1) - k
    return "%04d-%02d" % (t // 12, t % 12 + 1)


def plan(recent_text, keep_months=1):
    head, ents = parse(recent_text)
    cm = clamped_months(ents)
    known = [m for m in cm if m]
    if not ents or not known:
        return {"head": head, "keep": ents, "parts": []}
    newest = known[0]
    cutoff = shift_months(newest, keep_months - 1)          # months >= cutoff stay
    keep_n = 0
    for i, m in enumerate(cm):
        if m is None or m >= cutoff:
            keep_n = i + 1
    keep_n = max(keep_n, 1)
    hist = ents[keep_n:]
    hm = cm[keep_n:]
    parts = []
    for e, m in zip(hist, hm):
        if parts and parts[-1]["month"] == m:
            parts[-1]["entries"].append(e)
        else:
            parts.append({"month": m, "entries": [e]})
    return {"head": head, "keep": ents[:keep_n], "parts": parts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-months", type=int, default=1)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--original-ref", default=None)
    ap.add_argument("--preamble-file", default=None)
    a = ap.parse_args()
    if a.keep_months < 1:
        sys.exit("keep-months must be at least 1")
    rp = C.recent_path(ROOT)
    raw = C._read_bytes(rp).decode("utf-8")
    pre, body = C.split_preamble(raw)
    if a.preamble_file:
        with open(a.preamble_file, encoding="utf-8", newline="") as f:
            pre = f.read()
    pl = plan(body, a.keep_months)
    man = C.load_manifest(ROOT)
    if man is None and not a.original_ref:
        sys.exit("no manifest: the first split needs --original-ref")
    problems = []
    for p in pl["parts"]:
        dst = os.path.join(ROOT, *C.HIST_DIR.split("/"), "CHANGELOG_%s.md" % p["month"])
        if os.path.exists(dst):
            problems.append("history part already exists (never changed): " + os.path.basename(dst))
    print(json.dumps({"keepEntries": len(pl["keep"]), "parts": [{"month": p["month"], "entries": len(p["entries"]), "bytes": sum(len(e.encode("utf-8")) for e in p["entries"])} for p in pl["parts"]],
                      "problems": problems}))
    if problems:
        sys.exit(1)
    if not a.write:
        print("dry run: nothing written")
        return
    os.makedirs(os.path.join(ROOT, *C.HIST_DIR.split("/")), exist_ok=True)
    new_parts = []
    for p in pl["parts"]:
        dst = os.path.join(ROOT, *C.HIST_DIR.split("/"), "CHANGELOG_%s.md" % p["month"])
        data = "".join(p["entries"]).encode("utf-8")
        with open(dst, "wb") as f:
            f.write(data)
        new_parts.append({"file": os.path.basename(dst), "month": p["month"], "bytes": len(data), "sha256": C.sha256_bytes(data), "entries": len(p["entries"])})
    recent = pre + pl["head"] + "".join(pl["keep"])
    with open(rp, "wb") as f:
        f.write(recent.encode("utf-8"))
    if man is None:
        blob = subprocess.run(["git", "show", a.original_ref + ":CHANGELOG.md"], cwd=ROOT, capture_output=True, check=True).stdout
        allb = C.read_all_bytes(ROOT)
        man = {"milestone": "M942", "original": {"gitRef": a.original_ref, "bytes": len(blob), "sha256": C.sha256_bytes(blob),
                                                "entryHeadings": len(re.findall(rb"(?m)^## M\d", blob)), "allHeadings": len(re.findall(rb"(?m)^## ", blob))},
               "rule": "history parts are never changed; the last `original.bytes` of the joined history (recent entries, then the parts newest first) equal the original file",
               "historyParts": []}
        if allb[-len(blob):] != blob:
            sys.exit("the joined text does not end with the original: nothing is trustworthy, restore with git checkout")
    man["historyParts"] = sorted(man["historyParts"] + new_parts, key=lambda x: x["month"], reverse=True)
    with open(os.path.join(ROOT, *C.MANIFEST.split("/")), "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, indent=1)
        f.write("\n")
    bad = C.verify(ROOT)
    print(json.dumps({"verify": bad or "intact"}))
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
