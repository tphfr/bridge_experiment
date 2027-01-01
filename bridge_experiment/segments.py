"""Coupled lateral degrees of freedom with elastic and viscous connections."""

import numpy as np

from bridge_experiment.bridge import Mode


def walkers(seed, count=5, *, sections=5):
    if count == 5:
        starts = (-4.0, -1.0, 1.0, -1.0, -4.0)
    elif count == 50:
        # Keep at least 7.3 m of runway for the ten-second walk.
        start, pitch = (-18.8, 3.5) if sections == 10 else (-9.0, 1.6)
        starts = [start + pitch * row for row in range(10) for _ in range(5)]
    else:
        raise ValueError("Expected 5 or 50 walkers")
    rng = np.random.default_rng(seed)
    return [
        {
            "x_m": x,
            "y_m": (2.4 if sections == 10 else 1.35) * (i % 5 - 2),
            "mass_scale": rng.uniform(0.95, 1.05),
            "stride_scale": rng.uniform(0.96, 1.04),
            "period_s": rng.uniform(0.76, 0.84),
            "speed_m_s": rng.uniform(0.46, 0.54),
        }
        for i, x in enumerate(starts)
    ]


class Segments:
    """Implicit midpoint solve. Each segment has a support and two or fewer neighbors."""

    def __init__(self, dt, support=None, coupling=1.0, count=5):
        if not np.isfinite([dt, coupling]).all() or dt <= 0 or coupling < 0:
            raise ValueError("Expected positive dt and nonnegative coupling")
        support = support or Mode(2000, 1, 0.01)
        self.dt = dt
        self.support = support
        self.coupling = coupling
        self.count = count
        difference = np.diff(np.eye(count), axis=0)
        topology = np.eye(count) + coupling * (difference.T @ difference)
        self.k = support.k * topology
        self.c = support.c * topology
        self.a = 2 * support.mass_kg / dt
        self.solve = np.linalg.inv(self.a * np.eye(count) + self.c + dt * self.k / 2)

    def step(self, q, v, force):
        mid = self.solve @ (self.a * v + force - self.k @ q)
        return q + self.dt * mid, 2 * mid - v
