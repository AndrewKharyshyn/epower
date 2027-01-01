"""M1010 (audit fault injection): a rejected, failed or trial cloud refresh leaves summary_arrays.json byte-identical and the registration as before."""
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cloud_refresh as CF  # noqa: E402


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def read(p):
    with open(p, "rb") as fh:
        return fh.read()


class Reg:
    REL = "analyses/cloud_registered.json"

    def __init__(self, root):
        self.path = os.path.join(root, self.REL)

    def load(self):
        with open(self.path, encoding="utf-8") as fh:
            return json.load(fh)

    def get(self, key, default):
        return self.load().get(key, default)


def scenario(args, fail_at=None):
    """Run cloud_refresh.main on a toy tree with the producers replaced. -> (rc or the exception, commands run, payload unchanged, registration unchanged)."""
    tmp = tempfile.mkdtemp()
    keep, keep_env = (CF.ROOT, CF.CR, CF.run, CF.store_state), dict(os.environ)
    try:
        write(os.path.join(tmp, "drive_master.csv"), "file\na\n")
        payload = os.path.join(tmp, "summary_arrays.json")
        write(payload, json.dumps({"cloudMonthlyCoverage": {"months": [{"month": "2026-10", "cloudOutsideKm": 100.0, "partial": False}]}}))
        reg = Reg(tmp)
        write(reg.path, json.dumps({"masterMd5": "old"}))
        write(os.path.join(tmp, "old_hs.json"), "{}")
        write(reg.path, json.dumps({"masterMd5": "old", "heatsoakSource": "old_hs.json"}, indent=1, sort_keys=True) + "\n")
        write(os.path.join(tmp, "cloud_store", "manifest.json"), "{}")
        before = read(payload), read(reg.path)
        ran = []

        def fake(cmd, env):
            name = os.path.basename(cmd[1])
            ran.append((name, cmd[2:]))
            if name == fail_at:
                raise CF.Stop("injected")
            out = cmd[cmd.index("--out-dir") + 1] if "--out-dir" in cmd else None
            if name == "mynissan_coverage.py":
                write(os.path.join(out, "M729_cloud_gaps.csv"), "x\n")
            if name == "mynissan_unlogged.py":
                write(os.path.join(out, "M739_unlogged_exposure.json"), "{}")
            if name == "cloud_monthly_coverage.py":
                write(cmd[cmd.index("--out") + 1], json.dumps({"months": [{"month": "2026-10", "cloudOutsideKm": 103.0, "partial": False}]}))
            if name == "heatsoak_gap_sensitivity.py":
                write(os.path.join(out, "M751_heatsoak_gap_sensitivity.json"), "{}")

        CF.ROOT, CF.CR, CF.run, CF.store_state = tmp, reg, fake, lambda store: ("d" * 16, "2026-12-27")
        os.environ.pop("XT_CLOUD_STORE", None), os.environ.pop("XT_ACK_CLOUD_REFRESH", None), os.environ.pop("XT_DEM_DIR", None), os.environ.pop("XT_RUN_STARTED_AT", None)
        os.environ["XT_ALLOW_NO_DEM"] = "1"
        rc = CF.main(args(tmp))
        return rc, ran, read(payload) == before[0], read(reg.path) == before[1]
    finally:
        CF.ROOT, CF.CR, CF.run, CF.store_state = keep
        os.environ.clear()
        os.environ.update(keep_env)
        shutil.rmtree(tmp, ignore_errors=True)


WRITERS = ("parked_time_budget.py", "grade_shares_payload.py", "-c")

# rejected: a closed month moved by 3 km and no acknowledgement
rc, ran, same_payload, same_reg = scenario(lambda t: [])
assert rc == 3 and same_payload and same_reg, (rc, same_payload, same_reg)
assert not [n for n, _ in ran if n in WRITERS], ran
# failed tool in the middle
rc, ran, same_payload, same_reg = scenario(lambda t: [], fail_at="cloud_monthly_coverage.py")
assert rc == 3 and same_payload and same_reg, (rc, same_payload, same_reg)
# trial: every payload-writing producer gets its own --out or does not run
rc, ran, same_payload, same_reg = scenario(lambda t: ["--out-root", os.path.join(t, "trial")])
assert rc == 0 and same_payload and same_reg, (rc, same_payload, same_reg)
assert [a for n, a in ran if n == "parked_time_budget.py" and "--out" in a] and not [n for n, _ in ran if n in ("grade_shares_payload.py", "-c")], ran
print("PASS test_m1010_refresh_fault")
