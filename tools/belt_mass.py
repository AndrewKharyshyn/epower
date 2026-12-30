"""M990: seat-belt pattern -> passenger weight (M753 spec), shared by tools/drive_mass.py (ingestion) and tools/mass_sensitivity.py (study).
Kept apart so that the ingestion does not import the study script and the files it reads."""
import numpy as np
import mynissan_coverage as mc

WEIGHTS = {"P": (52.0, 55.075, 90.0), "L": (30.0, 35.0, 40.0), "C": (20.0, 27.5, 35.0), "R": (8.0, 17.25, 27.0)}
SEATS = {"P": "SeatBeltFirstRowPassenger", "L": "SeatBeltSecondRowLeft", "C": "SeatBeltSecondRowCenter", "R": "SeatBeltSecondRowRight"}


def payload_of(pattern, i):
    """Weight of the latched passenger and rear seats (kg) at bracket index i; pattern: {seat: 0/1}; the driver is part of the class mass."""
    return float(sum(WEIGHTS[s][i] for s, v in pattern.items() if v))


def class_group(drive_type):
    return drive_type if drive_type in ("highway", "mixed_highway", "mixed", "urban") else "unknown"


def belt_patterns(trip_rows, windows):
    """trip_rows: [(t, dict)] sorted; windows: [(file, t0, t1)]. Modal latched state (code 2) over the moving rows (displayed speed above 20 km/h) that carry all four seat readings inside the padded window, per seat; None with fewer than 3 such rows."""
    ts = np.array([t for t, _ in trip_rows], float)
    sp = np.array([mc.speed_kmh(x.get("SpeedDisplayedValueinkmh", "")) if x.get("SpeedDisplayedValueinkmh", "") != "" else np.nan for _, x in trip_rows], dtype=float)
    seat = {s: np.array([mc.fnum(x.get(col, "")) if x.get(col, "") != "" else np.nan for _, x in trip_rows], dtype=float) for s, col in SEATS.items()}
    # Rev 2.3 (spec 12): the moving rows that carry all four seat readings; at least 3 such rows (rows with a missing reading are skipped, not a reason to drop the drive)
    mv = np.isfinite(sp) & (sp > 20) & np.all([np.isfinite(seat[s_]) for s_ in SEATS], axis=0)
    out = {}
    for f, t0, t1 in windows:
        i0, i1 = int(np.searchsorted(ts, t0 - 60)), int(np.searchsorted(ts, t1 + 60))
        sel = np.arange(i0, i1)
        sel = sel[mv[sel]] if len(sel) else sel
        if len(sel) < 3:
            out[f] = None
            continue
        out[f] = {s: int(np.round(np.median((seat[s][sel] == 2).astype(float)))) for s in SEATS}
    return out
