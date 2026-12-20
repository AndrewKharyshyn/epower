"""M929 (D3, analyses/M929_spec.md Rev 2): the import-first environment check lists every problem together; a clean environment passes. All system calls are injected (no real node, bash or disk probe)."""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import ingest_static_preflight as SP


class R:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


class Usage:
    def __init__(self, free_gb):
        self.free = int(free_gb * 1e9)


root = tempfile.mkdtemp(prefix="m929_env_")
os.makedirs(os.path.join(root, "runs"))
os.makedirs(os.path.join(root, "raw"))
open(os.path.join(root, "requirements.pinned.txt"), "w", encoding="utf-8", newline="").write("# lock\nnumpy==2\nscikit-learn==1.8.0\nstatsmodels\n")
old_raw = os.environ.pop("XT_RAW_DIR", None)


def run_ok(bad=(), jsdom_ok=True):
    def run(cmd, **kw):
        if cmd[0].endswith("node") or cmd[0] == "node":
            return R(0 if jsdom_ok else 1)
        return R(0, json.dumps(list(bad)))
    return run


try:
    which_ok = lambda n: {"node": "/usr/bin/node", "bash": "/usr/bin/bash"}.get(n)
    assert SP.check_environment(root, which=which_ok, run=run_ok(), disk_usage=lambda p: Usage(50), platform_name="linux") == []   # a clean environment passes
    # the pip name scikit-learn is probed under its import name
    seen = {}
    def run_cap(cmd, **kw):
        if cmd[0] == sys.executable:
            seen["code"] = cmd[2]
        return run_ok()(cmd, **kw)
    SP.check_environment(root, which=which_ok, run=run_cap, disk_usage=lambda p: Usage(50), platform_name="linux")
    assert "sklearn" in seen["code"] and "scikit-learn" not in seen["code"] and "statsmodels" in seen["code"]
    # everything wrong at once: one message with every problem
    probs = SP.check_environment(root, which=lambda n: None, run=run_ok(bad=("statsmodels: ModuleNotFoundError",)), disk_usage=lambda p: Usage(1), platform_name="win32")
    txt = " | ".join(probs)
    assert "statsmodels" in txt and "node is not on PATH" in txt and "bash is not on PATH" in txt and "free" in txt, probs
    # jsdom missing; bash is the WSL launcher on Windows
    probs = SP.check_environment(root, which=lambda n: {"node": "node", "bash": "C:\\Windows\\System32\\bash.exe"}.get(n), run=run_ok(jsdom_ok=False), disk_usage=lambda p: Usage(50), platform_name="win32")
    txt = " | ".join(probs)
    assert "jsdom" in txt and "WSL launcher" in txt, probs
    assert not any("WSL" in x for x in SP.check_environment(root, which=lambda n: {"node": "node", "bash": "C:\\Program Files\\Git\\usr\\bin\\bash.exe"}.get(n), run=run_ok(), disk_usage=lambda p: Usage(50), platform_name="win32"))
    # a missing raw directory and an unreadable requirements file are reported
    root2 = tempfile.mkdtemp(prefix="m929_env2_")
    probs = SP.check_environment(root2, which=which_ok, run=run_ok(), disk_usage=lambda p: Usage(50), platform_name="linux")
    assert any("requirements" in x for x in probs) and any("raw directory" in x for x in probs), probs
finally:
    if old_raw is not None:
        os.environ["XT_RAW_DIR"] = old_raw
print("OK test_m929_preflight_env")
