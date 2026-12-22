#!/usr/bin/env python3
"""changelog_io.py (M942, spec analyses/M942_spec.md Rev 2): the ONE reader of the change log.
CHANGELOG.md holds the recent entries (newest first); closed months live byte-exact in docs/history/changelog/CHANGELOG_<YYYY-MM>.md (never edited; sha256 in MANIFEST.json).
CHANGELOG.md may start with a delimited preamble that re-cites shas the frozen winter tools look for (tools/winter_score.py is sha-pinned and reads CHANGELOG.md directly);
`read_all` strips it. Every tool or test that searches the history (a spec sha, a file sha, a `## M###` heading) calls `read_all`; code that needs only the newest entry calls
`read_recent` or `head`. `root` defaults to the current directory (the old `open("CHANGELOG.md")` semantics). Missing history parts are tolerated (a temporary tree with only a
CHANGELOG.md). No other repository code opens CHANGELOG.md (tests/synthetic/test_changelog_whole_file.py)."""
import hashlib
import json
import os
import re

HIST_DIR = "docs/history/changelog"
MANIFEST = HIST_DIR + "/MANIFEST.json"
PRE_BEGIN = "<!-- changelog-preamble:begin"
PRE_END = "<!-- changelog-preamble:end -->"
ENTRY = re.compile(r"(?m)^## M\d")
PART = re.compile(r"^CHANGELOG_(\d{4}-\d{2})\.md$")


def _root(root):
    return root if root is not None else os.getcwd()


def _read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def split_preamble(text):
    """-> (preamble_block_text_including_markers_and_following_newlines or '', rest). The block is the span from the begin marker line to the end marker line plus its newline(s)."""
    i = text.find(PRE_BEGIN)
    if i != 0:
        return "", text
    j = text.find(PRE_END)
    if j < 0:
        return "", text
    k = j + len(PRE_END)
    while k < len(text) and text[k] == "\n":
        k += 1
    return text[:k], text[k:]


def recent_path(root=None):
    return os.path.join(_root(root), "CHANGELOG.md")


def history_parts(root=None):
    """History part paths, newest month first (reading order)."""
    d = os.path.join(_root(root), *HIST_DIR.split("/"))
    if not os.path.isdir(d):
        return []
    names = sorted((n for n in os.listdir(d) if PART.match(n)), reverse=True)
    return [os.path.join(d, n) for n in names]


def parts(root=None):
    return [recent_path(root)] + history_parts(root)


def read_recent(root=None):
    """The recent file without its preamble (text, bytes preserved)."""
    p = recent_path(root)
    if not os.path.exists(p):
        return ""
    text = _read_bytes(p).decode("utf-8")
    return split_preamble(text)[1]


def read_all_bytes(root=None):
    out = read_recent(root).encode("utf-8")
    for p in history_parts(root):
        out += _read_bytes(p)
    return out


def read_all(root=None):
    """The whole history: the recent entries followed by the closed months, newest first. Equal, from the entry of the split on, to the file as it was before M942."""
    return read_all_bytes(root).decode("utf-8")


def head(root=None):
    """First entry heading line of the recent file (or None)."""
    for line in read_recent(root).splitlines():
        if re.match(r"^## M\d", line):
            return line
    return None


def heading_ids(root=None):
    return re.findall(r"(?m)^## (M\d+[a-z]*)\b", read_all(root))


def has_heading(token, root=None):
    """True if a `## <token> ...` or `## <token>` entry heading exists anywhere in the history."""
    for line in read_all(root).splitlines():
        if line.startswith("## " + token + " ") or line.rstrip() == "## " + token:
            return True
    return False


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def load_manifest(root=None):
    p = os.path.join(_root(root), *MANIFEST.split("/"))
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def verify(root=None):
    """Problems (empty list = intact): every history part equals its manifest sha and length, and the last L bytes of read_all equal the original file of the split (L = its length)."""
    m = load_manifest(root)
    if m is None:
        return ["no manifest"]
    problems = []
    by = {os.path.basename(p): p for p in history_parts(root)}
    for part in m["historyParts"]:
        p = by.get(part["file"])
        if p is None:
            problems.append("missing history part " + part["file"])
            continue
        b = _read_bytes(p)
        if len(b) != part["bytes"] or sha256_bytes(b) != part["sha256"]:
            problems.append("history part changed: " + part["file"])
    extra = sorted(set(by) - {x["file"] for x in m["historyParts"]})
    if extra:
        problems.append("history part not in the manifest: " + ", ".join(extra))
    allb = read_all_bytes(root)
    L = m["original"]["bytes"]
    if len(allb) < L or sha256_bytes(allb[-L:]) != m["original"]["sha256"]:
        problems.append("the last %d bytes of the joined history are not the original file" % L)
    return problems
