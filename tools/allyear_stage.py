#!/usr/bin/env python3
"""M852 ingestion stage `allyear_model`: rerun the three All-year model builders and splice the payload block, in order,
stopping on the first failure (frozen rolling rule, spec analyses/M852_spec.md section 17.1; rules are never retuned).
Order: allyear_mix --build, allyear_exposure --build, allyear_stage0 --build, allyear_sensitivity --build (M853), allyear_payload --splice.
Exit 0 on success; non-zero stops the ingestion run."""
import os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STEPS = [("allyear_mix.py", "--build"), ("allyear_exposure.py", "--build"), ("allyear_stage0.py", "--build"), ("allyear_sensitivity.py", "--build"), ("allyear_payload.py", "--splice")]


def main():
    env = dict(os.environ, PYTHONUTF8="1")
    for script, flag in STEPS:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", script), flag], cwd=ROOT, env=env)
        if r.returncode != 0:
            print(f"STOP: {script} {flag} failed (exit {r.returncode})", file=sys.stderr)
            return r.returncode
    print("OK allyear_model: mix, exposure, stage 0 and payload refreshed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
