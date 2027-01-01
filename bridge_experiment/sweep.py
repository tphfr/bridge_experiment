"""Generate a small, uncalibrated design only. This does not simulate crowds."""

import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from .pedestrians import Deck, initialize

FACTORS = (
    "frequency_hz",
    "damping_ratio",
    "mass_kg",
    "occupancy",
    "walker_mass_sd_kg",
    "speed_m_s",
    "stride_sd_hz",
    "phase_gain",
    "balance_gain",
)


def design(bounds: dict, n: int, scramble_seed: int, seeds: list[int], deck: Deck):
    if (
        set(bounds) != set(FACTORS)
        or n < 2
        or n & (n - 1)
        or len(set(seeds)) != len(seeds)
        or len(seeds) < 2
    ):
        raise ValueError(
            "Use the nine named factors, a power-of-two N and distinct repeated seeds"
        )
    d = len(FACTORS)
    lo, hi = np.array([bounds[k] for k in FACTORS], float).T
    if (
        not np.isfinite([lo, hi]).all()
        or (lo < 0).any()
        or (hi <= lo).any()
        or min(lo[0], lo[2], lo[5]) <= 0
        or not (lo[3].is_integer() and hi[3].is_integer())
    ):
        raise ValueError("Invalid factor bounds")
    hi[3] += 1
    points = qmc.Sobol(d * 2, scramble=True, seed=scramble_seed).random_base2(
        n.bit_length() - 1
    )
    for block, pair in enumerate(points):
        a, b = np.split(pair, 2)
        for j in range(d + 2):
            x = (b if j == d + 1 else a).copy()
            if 1 <= j <= d:
                x[j - 1] = b[j - 1]
            values = dict(zip(FACTORS, (lo + x * (hi - lo)).tolist()))
            count = values["occupancy"] = int(values["occupancy"])
            for seed in seeds:
                yield dict(
                    block=block,
                    row=j,
                    seed=seed,
                    **values,
                    nominal_density_m2=deck.density(count),
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, default=Path("configs/design.json"))
    p.add_argument(
        "--out",
        type=Path,
        default=Path("results/design") / time.strftime("%Y%m%d-%H%M%S"),
    )
    args = p.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    deck = Deck(**cfg["deck"])
    rows = list(design(**{**cfg, "deck": deck}))
    args.out.mkdir(exist_ok=False, parents=True)
    (args.out / "config.json").write_text(json.dumps(cfg, indent=2))
    with (
        (args.out / "design.csv").open("w", newline="") as f,
        (args.out / "starts.jsonl").open("w") as starts,
    ):
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        for r in rows:
            people = initialize(
                deck,
                r["occupancy"],
                r["seed"],
                r["walker_mass_sd_kg"],
                r["stride_sd_hz"],
            )
            print(
                json.dumps(
                    {
                        "block": r["block"],
                        "row": r["row"],
                        "seed": r["seed"],
                        "people": people,
                    }
                ),
                file=starts,
            )
            w.writerow(r)
    print(f"{len(rows)} design rows, zero simulated walkers. {args.out}")


if __name__ == "__main__":
    main()
