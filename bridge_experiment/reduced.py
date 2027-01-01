"""Run structural validation loads only. No human response model is assumed."""

import argparse
import csv
import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from .bridge import Mode
from .metrics import summarize


@dataclass(frozen=True)
class Run:
    load: Literal["free", "harmonic", "synthetic_velocity"] = "free"
    duration_s: float = 20.0
    dt_s: float = 1 / 240
    q0_m: float = 0.01
    v0_m_s: float = 0.0
    force_n: float = 100.0
    forcing_hz: float = 0.8
    gain_ns_m: float = 1600.0

    def __post_init__(self):
        if (
            self.load not in ("free", "harmonic", "synthetic_velocity")
            or min(self.dt_s, self.duration_s, self.forcing_hz) <= 0
            or not all(math.isfinite(x) for k, x in asdict(self).items() if k != "load")
        ):
            raise ValueError("Invalid validation load")
        steps = self.duration_s / self.dt_s
        if not 1 <= steps <= 2e6 or not math.isclose(steps, round(steps), abs_tol=1e-9):
            raise ValueError("Use 1..2 million whole steps")


def simulate(mode: Mode, r: Run):
    dt = r.dt_s
    q, v = r.q0_m, r.v0_m_s
    gain = r.gain_ns_m if r.load == "synthetic_velocity" else 0.0

    def external(t):
        return (
            r.force_n * math.sin(2 * math.pi * r.forcing_hz * t)
            if r.load == "harmonic"
            else 0.0
        )

    e0 = mode.energy(q, v)
    work = loss = 0.0
    for i in range(round(r.duration_s / dt) + 1):
        t = i * dt
        force = external(t) + gain * v
        energy = mode.energy(q, v)
        yield {
            "time_s": t,
            "q_m": q,
            "v_m_s": v,
            "a_m_s2": (force - mode.c * v - mode.k * q) / mode.mass_kg,
            "Q_n": force,
            "energy_j": energy,
            "work_j": work,
            "loss_j": loss,
            "residual_j": energy - e0 - work + loss,
        }
        if i == round(r.duration_s / dt):
            break
        f = external(t + dt / 2)
        q1, v1 = mode.step(q, v, f, dt, gain)
        vm = (v + v1) / 2
        work += (f + gain * vm) * (q1 - q)
        loss += mode.c * vm**2 * dt
        q, v = q1, v1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, default=Path("configs/reduced.json"))
    p.add_argument(
        "--out",
        type=Path,
        default=Path("results/reduced") / time.strftime("%Y%m%d-%H%M%S"),
    )
    args = p.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    mode = Mode(**cfg["mode"])
    args.out.mkdir(parents=True, exist_ok=False)
    for item in cfg["runs"]:
        r = Run(**item)
        rows = list(simulate(mode, r))
        dest = args.out / r.load
        with dest.with_suffix(".csv").open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        data = {
            "mode": asdict(mode),
            "run": asdict(r),
            "metrics": summarize(rows, mode),
        }
        if r.load == "harmonic":
            data["metrics"]["apparent_damping_ratio"] = None
        dest.with_suffix(".json").write_text(json.dumps(data, indent=2))
        print(dest, data["metrics"])


if __name__ == "__main__":
    main()
