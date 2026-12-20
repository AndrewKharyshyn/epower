#!/usr/bin/env python3
"""M929 (spec analyses/M929_spec.md Rev 2, D1): the identity of a raw directory by CONTENT.
Resume and no-change decisions used (name, size, mtime_ns) of every raw file; a replacement by different bytes of the same size with the old timestamp restored left the key unchanged and a
resume then restored outputs computed from the old bytes. The identity is (name, size, sha256 of the content) of the regular files of the directory (sub-directories are not part of it).
A per-process memo (path -> size, mtime_ns, sha, cached-at) avoids re-hashing inside ONE process; it is never persisted and is reused only when size and mtime are unchanged and the file was already
older than 3 s when it was hashed (a file that is still being written is always re-hashed). Hashing all 889 raw files (1.8 GB) takes about 2.4 s warm.
Kept in its own module so that importing it does not put run_fingerprint (whose ALWAYS_RUN list is edited from time to time) into the closure of ingest_core."""
import hashlib, os, time

_MEMO = {}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _sha_memo(path, st):
    m = _MEMO.get(path)
    if m and m[0] == st.st_size and m[1] == st.st_mtime_ns and (m[3] - st.st_mtime_ns / 1e9) > 3:
        return m[2]
    sha = sha256_file(path)
    _MEMO[path] = (st.st_size, st.st_mtime_ns, sha, time.time())
    return sha


def raw_listing_identity(d):
    """Sorted [name, size, sha256] of the regular files of directory d ([] when d is missing); the sha256 is of the content."""
    if not d or not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if not os.path.isfile(p):
            continue
        st = os.stat(p)
        out.append([f, st.st_size, _sha_memo(p, st)])
    return out
