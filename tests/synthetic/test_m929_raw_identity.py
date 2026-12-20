"""M929 (D1, analyses/M929_spec.md Rev 2): the raw directory identity is by content. A replacement by different bytes of the SAME size with the old timestamp restored must change it
(the old (name, size, mtime_ns) key could not see it); unchanged files keep it; sub-directories are not part of it; the streamed digest equals hashlib."""
import hashlib, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import raw_identity as RI

d = tempfile.mkdtemp(prefix="m929_raw_")
old_ns = (1_700_000_000) * 10**9
for name, data in (("a.csv", b"abcd"), ("b.csv", b"wxyz")):
    p = os.path.join(d, name)
    open(p, "wb").write(data)
    os.utime(p, ns=(old_ns, old_ns))
id1 = RI.raw_listing_identity(d)
assert [r[0] for r in id1] == ["a.csv", "b.csv"] and id1[0][2] == hashlib.sha256(b"abcd").hexdigest()
key_old_scheme = [(r[0], r[1], os.stat(os.path.join(d, r[0])).st_mtime_ns) for r in id1]

# same size, different bytes, timestamp restored: the old key is blind to it, the content identity is not (a fresh process = an empty memo)
p = os.path.join(d, "a.csv")
open(p, "wb").write(b"abXd")
os.utime(p, ns=(old_ns, old_ns))
RI._MEMO.clear()
key_after = [(r[0], r[1], os.stat(os.path.join(d, r[0])).st_mtime_ns) for r in RI.raw_listing_identity(d)]
assert [(n, s, m) for n, s, m in key_after] == key_old_scheme                     # the (name, size, mtime_ns) key did not change
id2 = RI.raw_listing_identity(d)
assert id2 != id1 and id2[0][2] == hashlib.sha256(b"abXd").hexdigest() and id2[1] == id1[1]
# unchanged files keep the identity; a sub-directory and a missing directory are handled
RI._MEMO.clear()
assert RI.raw_listing_identity(d) == id2
os.makedirs(os.path.join(d, "sub"))
assert RI.raw_listing_identity(d) == id2
assert RI.raw_listing_identity(os.path.join(d, "nope")) == [] and RI.raw_listing_identity(None) == []
# a file still being written (mtime within 3 s) is never served from the memo
q = os.path.join(d, "c.csv")
open(q, "wb").write(b"1111")
first = RI.raw_listing_identity(d)
open(q, "wb").write(b"2222")
second = RI.raw_listing_identity(d)
assert [r for r in first if r[0] == "c.csv"] != [r for r in second if r[0] == "c.csv"]
print("OK test_m929_raw_identity")
