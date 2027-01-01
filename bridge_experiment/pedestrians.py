"""Design inputs. A random phase is a requested offset in a validated gait library."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Deck:
    length_m: float
    width_m: float

    def __post_init__(self):
        if (
            not np.isfinite([self.length_m, self.width_m]).all()
            or min(self.length_m, self.width_m) <= 0
        ):
            raise ValueError("Invalid deck")

    def density(self, count: int) -> float:
        if count < 0 or int(count) != count:
            raise ValueError("Invalid occupancy")
        return count / (self.length_m * self.width_m)


def initialize(
    deck: Deck, count: int, seed: int, mass_sd_kg: float, stride_sd_hz: float
):
    """Sample nonoverlapping candidate starts, without writing any articulation poses."""
    deck.density(count)
    rng = np.random.default_rng(seed)
    cells = [
        (x, y)
        for x in np.arange(1, deck.length_m - 0.99, 2)
        for y in np.arange(0.6, deck.width_m - 0.59, 1.2)
    ]
    if count > len(cells):
        raise ValueError("Occupancy exceeds conservative starting grid")
    starts = rng.choice(len(cells), count, replace=False)
    people = []
    for i in starts:
        mass = rng.normal(70, mass_sd_kg)
        stride = rng.normal(1, stride_sd_hz)
        if min(stride, mass) <= 0:
            raise ValueError("Nonphysical sample, revise distributions")
        people.append(
            {
                "x_m": float(cells[i][0]),
                "y_m": float(cells[i][1]),
                "mass_kg": mass,
                "stride_hz": stride,
                "gait_cycle_fraction": rng.random(),
            }
        )
    return people


def gait_state(cycle, phase):
    """Select a complete recorded state including velocities and policy memory."""
    if not cycle or not 0 <= phase < 1:
        raise ValueError("A measured gait cycle and a phase in [0,1) are required")
    state = cycle[int(phase * len(cycle))]
    for key in (
        "root_pose",
        "root_velocity",
        "joint_positions",
        "joint_velocities",
        "policy_state",
    ):
        if key not in state:
            raise ValueError(f"Missing {key}")
    from copy import deepcopy

    return deepcopy(state)
