import numpy as np
from scipy.signal import find_peaks


def growth(t, q):
    """Fit log absolute extrema. A positive slope alone cannot diagnose instability."""
    idx = find_peaks(np.abs(q))[0]
    idx = idx[np.abs(q[idx]) > 1e-14]
    if len(idx) < 4:
        return None
    return float(np.polyfit(t[idx], np.log(np.abs(q[idx])), 1)[0])


def phase_order(phases):
    """Circular order parameter for measured stride phases, in radians."""
    x = np.asarray(phases, float)
    if not x.size or not np.isfinite(x).all():
        raise ValueError("Need finite gait phases")
    return float(abs(np.mean(np.exp(1j * x))))


def summarize(rows, mode):
    def col(k):
        return np.array([float(r[k]) for r in rows])

    t, q, a = map(col, ["time_s", "q_m", "a_m_s2"])
    rate = growth(t, q)
    result = {
        "growth_per_s": rate,
        "apparent_damping_ratio": None if rate is None else -rate / mode.omega,
    }
    for x, name in [(a, "a_m_s2"), (q, "q_m")]:
        result["peak_" + name] = float(np.max(abs(x)))
        result["rms_" + name] = float(np.sqrt(np.mean(x * x)))
    result.update(
        work_j=col("work_j")[-1],
        loss_j=col("loss_j")[-1],
        max_energy_error_j=float(max(abs(col("residual_j")))),
    )
    return result


def event_metrics(person_seconds: float, falls: int, collisions: int):
    """Rates for independently adjudicated events. Count each pair collision once."""
    if not np.isfinite(person_seconds) or person_seconds <= 0:
        raise ValueError("Positive observed exposure is required")
    if any(int(n) != n or n < 0 for n in (falls, collisions)):
        raise ValueError("Event counts must be nonnegative integers")
    return {
        "falls_per_person_hour": 3600 * falls / person_seconds,
        "collisions_per_person_hour": 3600 * collisions / person_seconds,
    }
