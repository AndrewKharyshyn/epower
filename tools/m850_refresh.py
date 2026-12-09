#!/usr/bin/env python3
"""M857-pre ingestion stage: refresh the additive payload block `socEpisodes` (M850, spec analyses/M850_spec.md Rev 3) on the live master.
Runs the tool's own modes in order, unchanged: --extract (per-drive boundary tallies from the cached raw frames), --build (analyses/M850_soc_episodes.json),
--splice (writes ONLY /socEpisodes and its stamp into summary_arrays.json, deep-diff asserted). Method, spec and constants are unchanged; only the corpus grows.
Usage: PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw python tools/m850_refresh.py"""
import os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
for mode in ("--extract", "--build", "--splice"):
    r = subprocess.run([sys.executable, "tools/m850_soc_episodes.py", mode])
    if r.returncode:
        raise SystemExit(r.returncode)
