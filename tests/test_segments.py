import numpy as np

from bridge_experiment.segments import Segments, walkers


def test_uniform_motion_matches_one_support():
    bridge = Segments(0.002)
    q, v = bridge.step(np.full(5, 0.01), np.full(5, 0.02), np.full(5, 35.0))
    x, u = bridge.support.step(0.01, 0.02, 35.0, 0.002)
    np.testing.assert_allclose(q, x)
    np.testing.assert_allclose(v, u)


def test_local_load_moves_neighbors_and_balances_work():
    bridge = Segments(0.002)
    q = v = np.zeros(5)
    force = np.array([0, 100, 0, 0, 0])
    for _ in range(100):
        x, u = bridge.step(q, v, force)
        vm = (v + u) / 2
        delta = 0.5 * (
            bridge.support.mass_kg * (u @ u - v @ v)
            + x @ bridge.k @ x
            - q @ bridge.k @ q
        )
        np.testing.assert_allclose(delta, (force - bridge.c @ vm) @ (x - q), atol=1e-12)
        q, v = x, u
    assert q[1] > q[2] > q[3] > 0


def test_seeded_walkers():
    people = walkers(42)
    assert people == walkers(42) and people != walkers(43)
    for field in ("mass_scale", "period_s", "stride_scale", "speed_m_s"):
        assert len({p[field] for p in people}) == 5


def test_fifty_walker_layout():
    people = walkers(42, 50)
    assert people == walkers(42, 50)
    assert len(people) == 50
    xy = np.array([(p["x_m"], p["y_m"]) for p in people])
    assert np.all(np.abs(xy) < [10, 3.75])
    assert xy[:, 0].max() + 4 < 10
    distances = np.linalg.norm(xy[:, None] - xy, axis=2)
    assert distances[np.triu_indices(50, 1)].min() >= 1.3
    assert len({p["mass_scale"] for p in people}) == 50
    assert walkers(42) == walkers(42, 5)
    assert [p["x_m"] for p in walkers(42)] == [-4, -1, 1, -1, -4]


def test_ten_section_span():
    bridge = Segments(0.002, count=10)
    q = v = np.zeros(10)
    load = np.zeros(10)
    load[-1] = 100
    for _ in range(100):
        q, v = bridge.step(q, v, load)
    assert np.all(np.diff(q) > 0) and q[0] > 0
    people = walkers(42, 50, sections=10)
    starts = np.array([p["x_m"] for p in people])
    np.testing.assert_allclose(
        [p["y_m"] for p in people[:5]], [-4.8, -2.4, 0, 2.4, 4.8]
    )
    assert len(np.unique(starts)) == 10
    assert starts.min() > -20 and starts.max() + 7 < 20
