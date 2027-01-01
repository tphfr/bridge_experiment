"""Single lateral mode with unit mode shape at the measuring point."""

from dataclasses import dataclass
from math import isfinite, pi


@dataclass(frozen=True)
class Mode:
    mass_kg: float = 10000.0
    frequency_hz: float = 1.0
    damping_ratio: float = 0.01

    def __post_init__(self):
        if (
            not all(
                map(isfinite, (self.mass_kg, self.frequency_hz, self.damping_ratio))
            )
            or min(self.frequency_hz, self.mass_kg) <= 0
            or self.damping_ratio < 0
        ):
            raise ValueError(
                "Expected positive modal mass and frequency, nonnegative damping"
            )

    @property
    def omega(self):
        return 2 * pi * self.frequency_hz

    @property
    def c(self):
        return 2 * self.damping_ratio * self.mass_kg * self.omega

    @property
    def k(self):
        return self.mass_kg * self.omega**2

    def energy(self, q: float, v: float) -> float:
        return (self.mass_kg * v * v + self.k * q * q) / 2

    def step(
        self, q: float, v: float, force_n: float, dt: float, gain: float = 0.0
    ) -> tuple[float, float]:
        """Implicit midpoint with Q = force_n + gain*v_mid. Gain is a synthetic load."""
        if dt <= 0 or not all(map(isfinite, (q, v, force_n, dt, gain))):
            raise ValueError("Invalid time step or state")
        denom = 2 * self.mass_kg / dt + self.c - gain + dt * self.k / 2
        if denom <= 0:
            raise ValueError("Reduce dt for the requested validation gain")
        vm = (2 * self.mass_kg * v / dt + force_n - self.k * q) / denom
        return q + dt * vm, 2 * vm - v
