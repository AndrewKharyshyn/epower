"""M907 known-answer tests: owner-signed acknowledgement of R1 flags of the M308 plausibility gate (tools/plausibility_gate.py apply_ack / load_ack)."""
import os, sys, json, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.argv = ["x"]
import plausibility_gate as pg

HDR = "time,[BMS] Max Cell Voltage (V),[BMS] Min Cell Voltage (V)\n"
fine = [3.601, 3.602, 3.604, 3.607, 3.611, 3.616, 3.622]


def mk(vmax, vmin):
    n = max(len(vmax), len(vmin))
    rows = "".join(f"10:00:{i:02d},{vmax[i] if i < len(vmax) else ''},{vmin[i] if i < len(vmin) else ''}\n" for i in range(n))
    return (HDR + rows).encode()


def ack_for(res, **over):
    fl = res["flags"][0]
    a = {"file": res["file"], "sha256": res["sha256"], "rule": fl["rule"], "nOutOfRange": fl.get("nOutOfRange"), "outOfRangeValues": fl.get("outOfRangeValues")}
    a.update(over)
    return a


r = pg.check_bytes(mk([52.997] + fine, [52.998] + fine), "a.csv")
assert [f["rule"] for f in r["flags"]] == ["R1_cell_voltage_range"] and r["flags"][0]["outOfRangeValues"] == [52.997, 52.998], r
# matched ack passes, the flag stays visible in `acked`
q, ak = pg.apply_ack([r], [ack_for(r)])
assert q == [] and len(ak) == 1 and ak[0]["flag"]["nOutOfRange"] == 2 and ak[0]["sha256"] == r["sha256"], (q, ak)
# no ack, wrong hash, wrong count, wrong value, wrong rule: quarantined
for acks in ([], [ack_for(r, sha256="0" * 64)], [ack_for(r, nOutOfRange=1)], [ack_for(r, outOfRangeValues=[52.997, 52.999])],
             [ack_for(r, rule="R2_quantisation")]):
    q, ak = pg.apply_ack([r], acks)
    assert len(q) == 1 and ak == [], acks
# a changed file (one more out-of-range sample) no longer matches: new sha256 and count
r2 = pg.check_bytes(mk([52.997, 52.997] + fine, [52.998] + fine), "a.csv")
q, ak = pg.apply_ack([r2], [ack_for(r)])
assert len(q) == 1 and ak == []
# an R2 flag is never ackable, even with a matching-looking ack; and an acked R1 does not hide an R2 on the same file
coarse = [3.5, 3.6, 3.7, 3.8, 3.9]
r3 = pg.check_bytes(mk(coarse, coarse), "c.csv")
q, ak = pg.apply_ack([r3], [ack_for(r3)])
assert len(q) == 1 and ak == [], "R2 must never be ackable"
r4 = pg.check_bytes(mk([52.997] + coarse, coarse), "d.csv")
assert sorted(f["rule"] for f in r4["flags"]) == ["R1_cell_voltage_range", "R2_quantisation"], r4["flags"]
q, ak = pg.apply_ack([r4], [ack_for(r4)])
assert len(ak) == 1 and len(q) == 1 and [f["rule"] for f in q[0]["flags"]] == ["R2_quantisation"], (q, ak)
# duplicate acks (ambiguous) do not pass; unflagged files are ignored
q, ak = pg.apply_ack([r], [ack_for(r), ack_for(r)])
assert len(q) == 1 and ak == []
clean = pg.check_bytes(mk(fine, fine), "ok.csv")
assert pg.apply_ack([clean], []) == ([], [])
# load_ack: no path -> no acks; a file without ruling or sign-off is refused
assert pg.load_ack(None) == [] and pg.load_ack("") == []
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "ack.json")
    json.dump({"acks": [ack_for(r)]}, open(p, "w", encoding="utf-8"))
    try:
        pg.load_ack(p); raise SystemExit("FAIL: ack without ruling accepted")
    except ValueError:
        pass
    json.dump({"ruling": "x.json", "signoff": "s", "acks": [ack_for(r)]}, open(p, "w", encoding="utf-8"))
    assert len(pg.load_ack(p)) == 1
# the committed ack file matches the two real files byte for byte (sha256 pinned) while the files exist
ackp = os.path.join(ROOT, "analyses", "M907_plausibility_ack.json")
if os.path.isfile(ackp):
    acks = pg.load_ack(ackp)
    for a in acks:
        fp = os.path.join(ROOT, "raw", a["file"])
        if os.path.isfile(fp):
            res = pg.check_path(fp)
            q, ak = pg.apply_ack([res], acks)
            assert q == [] and len(ak) == 1, (a["file"], q)
print("OK plausibility ack: matched passes, hash/count/value/rule mismatch and R2 stay quarantined, ack needs ruling + sign-off")
