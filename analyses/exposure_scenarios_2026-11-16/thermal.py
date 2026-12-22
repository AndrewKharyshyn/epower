"""Pack-temperature state model (model-derived; parked temperature is never logged).
Park:  dT/dt = (A_eff(t) - T)/tau_p,  A_eff(t) = Abar(t) + off + amp*cos(w (h - hpk)),  Abar linear across the gap. Closed form.
Drive: per slice  T_{k+1} = T_k + alpha * fR(T_k) * i2_k * dt + (Tc - T_k) * (1 - exp(-dt/tau_d)),  Tc = c0 + c1 * A_drive.
fR(T) = exp(EaR/R (1/T - 1/Tref)) is the reconstructed pulse-resistance temperature factor (heat ~ I^2 R).
"""
import numpy as np
W = 2 * np.pi / 24.0
RG = 8.314462618


def fR(Tc, EaR_kj, Tref=25.0):
    T = np.asarray(Tc, float) + 273.15
    return np.exp(EaR_kj * 1000 / RG * (1 / T - 1 / (Tref + 273.15)))


def park_T(T0, t, clock0, Abar0, slope, amp, hpk, tau, off):
    """Pack temperature after t hours parked. clock0 = clock hour at key-off; Abar0 daily-mean ambient at key-off; slope C/h."""
    G = 1.0 / np.sqrt(1 + (W * tau) ** 2); phi = np.arctan(W * tau)
    def part(x):
        return Abar0 + slope * x + off - slope * tau + G * amp * np.cos(W * (clock0 + x - hpk) - phi)
    return part(t) + (T0 - part(0.0)) * np.exp(-t / tau)


def park_path(T0, gap, clock0, Abar0, slope, amp, hpk, tau, off, M=48):
    """Midpoint-rule sample of the parked path: returns (T at M midpoints [.., M], dt hours)."""
    fr = (np.arange(M) + 0.5) / M
    t = np.asarray(gap, float)[..., None] * fr
    e = lambda a: np.asarray(a, float)[..., None]
    return park_T(e(T0), t, e(clock0), e(Abar0), e(slope), e(amp), e(hpk), e(tau), e(off)), np.asarray(gap, float) / M


def drive_path(T0, i2, dt_h, A_drive, p, heat_mult=1.0):
    """Simulate slices. T0 [n], i2 [n,K] (A^2, NaN -> 0), dt_h [n], A_drive [n]. Returns T at slice midpoints [n,K] and T_end [n]."""
    n, K = i2.shape
    Tc = p['c0'] + p['c1'] * A_drive
    k = 1 - np.exp(-dt_h / p['tau_d'])
    T = np.array(T0, float); out = np.empty((n, K))
    for j in range(K):
        q = np.nan_to_num(i2[:, j])
        dT = p['alpha'] * heat_mult * fR(T, p['EaR']) * q * dt_h + (Tc - T) * k
        out[:, j] = T + 0.5 * dT
        T = T + dT
    return out, T
