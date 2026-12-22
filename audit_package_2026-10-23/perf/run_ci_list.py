"""PF stream: replay the CI job (.github/workflows/ci.yml) step by step in an isolated copy and time each command.
Usage: python run_ci_list.py WORKDIR OUT_JSON [--only-unit] [--release]
Each command: exit code, wall seconds, child CPU seconds (Windows: GetProcessTimes via psutil-free ctypes not available
for children, so CPU is taken from os.times() children deltas where the platform reports it), last 15 output lines.
No retries. Env: XT_RAW_DIR=WORKDIR/raw (as in CI), PYTHONUTF8=1 (Windows; recorded)."""
import json, os, re, shlex, subprocess, sys, time
from pathlib import Path


def ci_commands(work):
    y = (work / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    cmds = [("compileall", "python -m compileall -q *.py tools"),
            ("verify_import", "python tools/verify_import.py --quick --expect-master-md5 5556a0c6c8bcde0f6c64b8b9655208ed")]
    block = y.split("name: Unit tests", 1)[1].split("- name: Release gate", 1)[0]
    for line in block.splitlines():
        s = line.strip()
        if s.startswith("for t in "):
            names = s.split("for t in ", 1)[1].split(";", 1)[0].split()
            for n in names:
                cmds.append((n, f"python {n}.py"))
        elif s.startswith("python ") or s.startswith("node "):
            cmds.append((s.split()[1], s))
    return cmds


def run(cmd, work, env):
    t0 = time.perf_counter(); c0 = os.times()
    if cmd.startswith("python -m compileall"):
        import glob
        args = [sys.executable, "-m", "compileall", "-q"] + sorted(glob.glob(str(work / "*.py"))) + [str(work / "tools")]
    else:
        parts = shlex.split(cmd)
        args = ([sys.executable] + parts[1:]) if parts[0] == "python" else parts
    try:
        r = subprocess.run(args, cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        rc, out = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired as e:
        rc, out = "timeout", str(e)
    c1 = os.times()
    return {"cmd": cmd, "rc": rc, "wall_s": round(time.perf_counter() - t0, 2),
            "child_cpu_s": round((c1.children_user - c0.children_user) + (c1.children_system - c0.children_system), 2),
            "tail": out.strip().splitlines()[-15:]}


def main():
    work = Path(sys.argv[1]).resolve(); out = Path(sys.argv[2])
    env = dict(os.environ, XT_RAW_DIR=str(work / "raw"), PYTHONUTF8="1")
    cmds = [] if "--release-only" in sys.argv else ci_commands(work)
    if "--release" in sys.argv or "--release-only" in sys.argv:
        cmds.append(("release_check", "python release_check.py"))
    res = {"work": str(work), "python": sys.version, "env": {"XT_RAW_DIR": env["XT_RAW_DIR"], "PYTHONUTF8": "1"},
           "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S"), "steps": []}
    T0 = time.perf_counter()
    for name, c in cmds:
        r = run(c, work, env); r["name"] = name; res["steps"].append(r)
        print(name, r["rc"], r["wall_s"], flush=True)
        out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    res["total_wall_s"] = round(time.perf_counter() - T0, 1)
    res["n"] = len(res["steps"]); res["nPass"] = sum(1 for s in res["steps"] if s["rc"] == 0)
    res["failed"] = [s["name"] for s in res["steps"] if s["rc"] != 0]
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("TOTAL", res["total_wall_s"], res["nPass"], "/", res["n"], res["failed"])


if __name__ == "__main__":
    main()
