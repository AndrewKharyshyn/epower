"""M1004 A8 (spec analyses/M1004_spec.md): may the generator reconstruction be formed for a drive? Coverage = engine-on time (rpm > 400, from the RPM channel alone,
sample spacing capped at recon_engine.DT_CAP) that has a fuel-rate sample within the covered window. Below MIN_COVERAGE the generation is not reconstructable:
missing, never zero. Nothing is filled or imputed; the whole drive is left out of generator figures."""
import importlib.util
import os
from functools import lru_cache

import numpy as np
import pandas as pd

import recon_engine as RE

_sp = importlib.util.spec_from_file_location("engine_on_rule", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "engine_on_rule.py"))
_ON = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(_ON)

MIN_COVERAGE = 0.9
ENGINE_ON_RPM = _ON.THRESHOLD_RPM      # the one engine-on threshold (tools/engine_on_rule.py, strict >)


def coverage_from_series(t_rpm, rpm, t_flow, window_s=RE.DT_CAP, dt_cap=RE.DT_CAP):
    """t_*: seconds (sorted). Returns (engine-on seconds, covered seconds, coverage or None when the engine never ran)."""
    t_rpm, rpm, t_flow = np.asarray(t_rpm, float), np.asarray(rpm, float), np.asarray(t_flow, float)
    if len(t_rpm) < 2:
        return 0.0, 0.0, None
    dt = np.clip(np.diff(t_rpm, prepend=t_rpm[0]), 0.0, dt_cap)
    on = rpm > ENGINE_ON_RPM
    total = float(dt[on].sum())
    if total <= 0:
        return 0.0, 0.0, None
    if len(t_flow):
        i = np.searchsorted(t_flow, t_rpm)
        before = np.where(i > 0, t_rpm - t_flow[np.clip(i - 1, 0, None)], np.inf)
        after = np.where(i < len(t_flow), t_flow[np.clip(i, None, len(t_flow) - 1)] - t_rpm, np.inf)
        near = np.minimum(before, after) <= window_s
    else:
        near = np.zeros(len(t_rpm), bool)
    covered = float(dt[on & near].sum())
    return total, covered, covered / total


def drive_coverage(path, window_s=RE.DT_CAP):
    df = pd.read_csv(path, low_memory=False, usecols=lambda c: c in RE._USECOLS)
    t = RE._parse_time(df["time"])
    if RE.CH["flow"] not in df.columns and RE.FLOW_ALIAS in df.columns:
        df[RE.CH["flow"]] = df[RE.FLOW_ALIAS]
    rpm, flow = RE._ser(df, t, RE.CH["rpm"]), RE._ser(df, t, RE.CH["flow"])
    if rpm is None:
        return 0.0, 0.0, None
    t0 = rpm["t"].iloc[0]
    sec = lambda s: (s["t"] - t0).dt.total_seconds().to_numpy()
    return coverage_from_series(sec(rpm), rpm["v"].to_numpy(), sec(flow) if flow is not None else [], window_s=window_s)


@lru_cache(maxsize=None)
def eligible(path, threshold=MIN_COVERAGE):
    c = drive_coverage(path)[2]
    return c is None or c >= threshold
