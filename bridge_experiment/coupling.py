"""Positive y is lateral. Forces are measured ON the walker by the deck."""

from math import fsum


def reaction(forces_y_n, shape=None):
    forces = list(forces_y_n)
    phi = [1.0] * len(forces) if shape is None else shape
    return -fsum(f * p for f, p in zip(forces, phi, strict=True))


def exchange(forces_y_n, delta_q, shape=None):
    """Modal work and opposite work at the same moving interface, excluding slip heat."""
    work = reaction(forces_y_n, shape) * delta_q
    return work, -work
