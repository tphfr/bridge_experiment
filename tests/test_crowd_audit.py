"""Exercise the last foot and section of a fifty-robot trace."""

import csv
import json
from io import StringIO
from pathlib import Path

import pytest

from scripts.audit_crowd import audit


@pytest.mark.parametrize("n", [5, 10])
def test_fifty_robot_audit(monkeypatch, n):
    info = {
        "hz": 500,
        "seconds": 0.004,
        "kick_m_s": 0,
        "support": {"mass_kg": 2000, "frequency_hz": 1, "damping_ratio": 0.01},
        "neighbor_ratio": 1,
        "walkers": [{} for _ in range(50)],
        "robots": 50,
    }
    if n == 10:
        info["segments"] = n
    folder = Path("synthetic")
    files = {"crowd.json": json.dumps(info)}
    monkeypatch.setattr(Path, "open", lambda path, *a, **kw: StringIO(files[path.name]))
    row = {"momentum_error_y_ns": 0}
    for s in range(n):
        row[f"deck{s}_y_m"] = row[f"deck{s}_load_y_n"] = 0
    for j in range(50):
        if n == 10:
            row[f"g{j}_delta_p_y_ns"] = 0
            row[f"g{j}_error_y_ns"] = 0
        for side in ("left", "right"):
            foot = f"g{j}_{side}"
            row[f"{foot}_x_m"] = 2 * (n - 1)
            row[f"{foot}_y_m"] = 0
            for s in range(n):
                row[f"{foot}_deck{s}_z_n"] = 150 if s == n - 1 else 0
                row[f"{foot}_deck{s}_y_n"] = 0

    def write_rows():
        with StringIO() as stream:
            writer = csv.DictWriter(stream, fieldnames=row)
            writer.writeheader()
            writer.writerows([row, row])
            files["crowd.csv"] = stream.getvalue()

    write_rows()
    audit(folder)
    if n == 10:
        row["g49_delta_p_y_ns"] = 0.002
        write_rows()
        with pytest.raises(ValueError, match="Impulse mismatch"):
            audit(folder)
        row["g49_delta_p_y_ns"] = 0
    row[f"g49_right_deck{n - 1}_y_n"] = 0.1
    write_rows()
    with pytest.raises(ValueError, match="Load mismatch"):
        audit(folder)
    row[f"g49_right_deck{n - 1}_y_n"] = 0
    row[f"g49_right_deck{n - 1}_z_n"] = 0
    write_rows()
    with pytest.raises(ValueError, match="missing support"):
        audit(folder)
