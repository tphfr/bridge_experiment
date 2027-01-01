import json
import math
from pathlib import Path

import numpy as np
import pytest

from bridge_experiment.analysis import critical_occupancy, sensitivity
from bridge_experiment.bridge import Mode
from bridge_experiment.coupling import exchange, reaction
from bridge_experiment.metrics import phase_order, summarize
from bridge_experiment.pedestrians import Deck, gait_state, initialize
from bridge_experiment.reduced import Run, simulate
from bridge_experiment.sweep import FACTORS, design
from scripts.run_isaac import clean


def test_free_decay_and_frequency():
    m = Mode()
    rows = list(simulate(m, Run()))
    metric = summarize(rows, m)
    assert metric["apparent_damping_ratio"] == pytest.approx(0.01, abs=1e-6)
    q = np.array([row["q_m"] for row in rows])
    crossings = np.where((q[:-1] > 0) & (q[1:] <= 0))[0]
    assert 240 / np.mean(np.diff(crossings)) == pytest.approx(
        math.sqrt(1 - 0.01**2), rel=4e-4
    )


def test_harmonic_amplitude():
    m = Mode(damping_ratio=0.08)
    r = Run(load="harmonic", q0_m=0)
    rows = list(simulate(m, r))
    omega = math.tau * r.forcing_hz
    exact = r.force_n / math.hypot(m.k - m.mass_kg * omega**2, m.c * omega)
    assert max(x["q_m"] for x in rows[-600:]) == pytest.approx(exact, rel=0.001)


@pytest.mark.parametrize("load", ["free", "synthetic_velocity", "harmonic"])
def test_energy_and_growth(load):
    m = Mode()
    rows = list(simulate(m, Run(load=load)))
    s = summarize(rows, m)
    assert s["max_energy_error_j"] < 1e-9
    if load == "synthetic_velocity":
        assert s["growth_per_s"] == pytest.approx(
            (1600 - m.c) / (2 * m.mass_kg), rel=0.001
        )


def test_second_order_convergence():
    errors = []
    for hz in [60, 120, 240]:
        m = Mode(damping_ratio=0)
        run = Run(dt_s=1 / hz, duration_s=1.25)
        errors.append(abs(list(simulate(m, run))[-1]["q_m"]))
    assert np.asarray(errors[:-1]) / errors[1:] == pytest.approx([4, 4], rel=0.01)


def test_force_and_modal_power():
    assert Mode().step(0, 0, 1, 0.01)[1] > 0
    assert reaction([2, -1]) == -1
    assert exchange([2, -1], 0.1, [1, 0.5]) == pytest.approx((-0.15, 0.15))
    with pytest.raises(ValueError):
        reaction([1, 2], [1])
    with pytest.raises(ValueError):
        Mode(mass_kg=0)
    with pytest.raises(ValueError):
        Run(dt_s=-1)


def test_gait_inputs():
    deck = Deck(40, 4)
    assert deck.density(40) == 0.25
    people = initialize(deck, 49, 42, 4, 0.05)
    assert people == initialize(deck, 49, 42, 4, 0.05)
    assert len({(p["x_m"], p["y_m"]) for p in people}) == 49
    with pytest.raises(ValueError):
        initialize(deck, 100, 2, 1, 1)
    with pytest.raises(ValueError):
        gait_state([{"root_pose": []}], 0)
    assert phase_order([0, math.pi]) < 1e-10
    assert phase_order([1, 1]) == pytest.approx(1)


def test_sobol_order_and_estimator():
    cfg = json.loads(Path("configs/design.json").read_text(encoding="utf-8-sig"))
    cfg["deck"] = Deck(**cfg["deck"])
    rows = list(design(**cfg))
    assert len(rows) == 4 * 11 * 3
    assert rows == list(design(**cfg))
    for j, k in enumerate(FACTORS, 1):
        for other in FACTORS:
            assert rows[j * 3][other] == rows[30 if k == other else 0][other]
    cfg["n"] = 256
    rows = list(design(**cfg))
    for r in rows:
        r["test"] = r["frequency_hz"] + r["seed"] * 0.001
    indices = sensitivity(rows, "test")
    assert indices["frequency_hz"]["total"] == pytest.approx(1, abs=0.02)
    assert indices["frequency_hz"]["first"] == pytest.approx(1, abs=0.02)
    assert indices["mass_kg"]["total"] == 0
    with pytest.raises(ValueError):
        sensitivity(rows[:-1], "test")


def test_threshold():
    rows = [
        {"seed": i, "occupancy": j, "unstable": int(i == 1 and j == 4)}
        for j in [2, 4, 6]
        for i in [1, 2]
    ]
    out = critical_occupancy(rows)
    assert out[1] == {"last_lower_stable": 2, "first_unstable": 4, "reversal": True}
    assert out[2]["first_unstable"] is None


def test_boundary():
    import os

    env = clean(
        {
            "PATH": os.pathsep.join(
                ["/project/.pixi/envs/default", "/system tools", "/custom env/bin"]
            ),
            "CONDA_PREFIX": "/custom env",
            "PYTHONPATH": "bad",
            "PIXI_PROJECT_ROOT": "bad",
            "SYSTEMROOT": "keep",
        },
        Path("C:/mock sim"),
    )
    assert env["PATH"] == "/system tools"
    assert env["SYSTEMROOT"] == "keep"
    assert "PYTHONPATH" not in env and "CONDA_PREFIX" not in env


def test_observed_rates():
    from bridge_experiment.metrics import event_metrics

    assert event_metrics(7200, 1, 3) == {
        "falls_per_person_hour": 0.5,
        "collisions_per_person_hour": 1.5,
    }
    with pytest.raises(ValueError):
        event_metrics(0, 0, 0)
