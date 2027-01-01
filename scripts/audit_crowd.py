"""Check load signs, force routing and delayed segment motion from a crowd trace."""

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bridge_experiment.bridge import Mode
from bridge_experiment.segments import Segments


def audit(folder):
    info = json.loads((folder / "crowd.json").read_text())
    dt = 1 / info["hz"]
    n = info.get("segments", 5)
    if n not in (5, 10):
        raise ValueError("Invalid section count")
    bridge = Segments(dt, Mode(**info["support"]), info["neighbor_ratio"], n)
    q = np.zeros(n)
    v = np.full(n, info["kick_m_s"])
    load = np.zeros(n)
    count = len(info["walkers"])
    if count not in (5, 50) or info.get("robots", count) != count:
        raise ValueError("Invalid robot count")
    seen = np.zeros((2 * count, n), bool)
    relative_speeds = []
    i = 0
    keys = [f"g{j}_{side}" for j in range(count) for side in ("left", "right")]
    peak = 0.0
    previous = {}
    impulse = np.zeros(count)
    with (folder / "crowd.csv").open(newline="") as f:
        for i, row in enumerate(csv.DictReader(f), 1):
            q, v = bridge.step(q, v, load)
            if not np.isfinite([float(x) for x in row.values()]).all():
                raise ValueError(f"Nonfinite trace at step {i}")
            if float(row["momentum_error_y_ns"]) > 0.001:
                raise ValueError(f"Impulse mismatch at step {i}")
            forces = np.array(
                [[float(row[f"{foot}_deck{s}_y_n"]) for s in range(n)] for foot in keys]
            )
            load = -forces.sum(axis=0)
            for s in range(n):
                if abs(load[s] - float(row[f"deck{s}_load_y_n"])) > 1e-7:
                    raise ValueError(f"Load mismatch at step {i}")
                y = float(row[f"deck{s}_y_m"])
                peak = max(peak, abs(y - q[s]))
                for k, foot in enumerate(keys):
                    if float(row[f"{foot}_deck{s}_z_n"]) < 100:
                        continue
                    seen[k, s] = True
                    if abs(float(row[f"{foot}_x_m"]) - 4 * (s - (n - 1) / 2)) > 2.35:
                        raise ValueError(
                            f"Unexpected support at {i}, {foot}, section {s}"
                        )
                    relative = float(row[f"{foot}_y_m"]) - y
                    last = previous.get((k, s))
                    if last and last[0] == i - 1:
                        relative_speeds.append(abs(relative - last[1]) / dt)
                    previous[k, s] = (i, relative)
            if "segments" in info:
                impulse += dt * forces.reshape(count, 2, n).sum(axis=(1, 2))
                delta = np.array(
                    [float(row[f"g{j}_delta_p_y_ns"]) for j in range(count)]
                )
                errors = delta - impulse
                saved = np.array([float(row[f"g{j}_error_y_ns"]) for j in range(count)])
                residual = np.max(np.abs(errors))
                if (
                    residual > 0.001
                    or np.max(np.abs(errors - saved)) > 1e-9
                    or abs(residual - float(row["momentum_error_y_ns"])) > 1e-9
                ):
                    raise ValueError(f"Impulse mismatch at step {i}")
    if (
        not relative_speeds
        or i != round(info["seconds"] / dt)
        or peak > 1e-5
        or not seen.any(axis=1).all()
    ):
        raise ValueError("Incomplete trace, missing support or unexpected deck motion")
    print(
        "Rows",
        i,
        "peak position error (m)",
        peak,
        "feet with support per section",
        seen.sum(axis=0),
        "sections with support per foot",
        seen.sum(axis=1),
    )
    print(
        "Median absolute lateral ankle speed relative to loaded section (m/s)",
        np.median(relative_speeds),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    audit(parser.parse_args().folder)
