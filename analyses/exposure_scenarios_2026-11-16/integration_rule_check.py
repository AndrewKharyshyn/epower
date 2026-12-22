"""Gross Ah throughput of the window under two interpolation rules on the same 1 Hz grid (hold vs linear, sign-aware)."""
import numpy as np
from common import *
g = load_grid(); lin = 0.0; zoh = 0.0
for k, d in g.groupby('key'):
    I = d['I'].values.astype(float); ok = np.isfinite(I[:-1]) & np.isfinite(I[1:]); a = I[:-1][ok]; b = I[1:][ok]
    same = (a * b) >= 0
    lin += np.where(same, (abs(a) + abs(b)) / 2, (a * a + b * b) / (2 * (abs(a) + abs(b) + 1e-12))).sum() / 3600; zoh += np.nansum(abs(I)) / 3600
jdump({'ah_hold': r(zoh, 1), 'ah_linear_signAware': r(lin, 1), 'ah_project_exposureVector': 5148.08, 'hold_over_project': r(zoh / 5148.08, 4), 'linear_over_project': r(lin / 5148.08, 4)}, 'integration_rule.json')
print(zoh, lin)
