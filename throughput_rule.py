"""M951 (analyses/M951_spec.md): the two throughput integration rules and the one rule switch.

r0: power (or current) linear between samples, sign-changing intervals split at the zero crossing (the released rule, M229; the master columns are on it).
c1: trapezoid of each direction separately (owner's headline choice, 2026-12-24, after M950). Net (discharge - charge) is the same under both.
"""
import os

import numpy as np

R0, C1 = "r0", "c1"
RULES = (R0, C1)
DEFAULT_RULE = C1          # M999: stage S2 of M951 (owner chose C1)
# master columns that depend on the rule (net_draw and the peaks do not)
REPLACED_COLUMNS = ("gross_discharge_kwh", "gross_charge_kwh", "gross_throughput_kwh", "charge_eng_on_kwh", "charge_eng_off_kwh", "charge_eng_only_kwh",
                    "charge_dual_kwh", "charge_pure_regen_kwh", "charge_lowtq_engoff_kwh", "charge_fraction", "regen_share_of_charge",
                    "motor_regen_lower_pct", "motor_regen_upper_pct", "gtc", "fce")


def rule_from_env():
    r = os.environ.get("XT_THROUGHPUT_RULE", DEFAULT_RULE)
    if r not in RULES:
        raise ValueError("XT_THROUGHPUT_RULE must be one of %r, got %r" % (RULES, r))
    return r


def split(dt, x, rule):
    """(discharge, charge) per sample for a discharge-positive quantity x; dt[i] is the step ending at sample i (dt[0] = 0)."""
    p0 = np.nan_to_num(np.concatenate([[np.nan], x[:-1]]), nan=0.0)
    if rule == C1:
        return dt * (np.maximum(p0, 0) + np.maximum(x, 0)) / 2.0, dt * (np.maximum(-p0, 0) + np.maximum(-x, 0)) / 2.0
    if rule != R0:
        raise ValueError("unknown rule %r" % (rule,))
    cross = (p0 * x) < 0
    absum = np.abs(p0) + np.abs(x)
    den = np.where(absum > 0, 2.0 * absum, 1.0)
    disc_c = dt * ((p0 > 0) * p0 ** 2 + (x > 0) * x ** 2) / den
    chg_c = dt * ((p0 < 0) * p0 ** 2 + (x < 0) * x ** 2) / den
    signed = dt * (p0 + x) / 2.0
    disc = np.where(cross, disc_c, np.where(signed > 0, signed, 0.0))
    chg = np.where(cross, chg_c, np.where(signed < 0, -signed, 0.0))
    return disc, chg
