"""Summarize benchmark trials or analyze a separate occupancy staircase."""

import argparse
import csv
import json
import statistics as stats
from collections import defaultdict
from pathlib import Path

import numpy as np


def critical_occupancy(records):
    """First observed transition for each seed. Preserve censoring and reversals."""
    groups = defaultdict(dict)
    for row in records:
        seed, n, flag = int(row["seed"]), int(row["occupancy"]), int(row["unstable"])
        if flag not in (0, 1) or n < 0 or n in groups[seed]:
            raise ValueError("Expected one binary outcome per seed and occupancy")
        groups[seed][n] = flag
    result = {}
    for seed, values in groups.items():
        ordered = sorted(values)
        first = next((n for n in ordered if values[n]), None)
        lower = max((n for n in ordered if first is None or n < first), default=None)
        result[seed] = {
            "last_lower_stable": lower,
            "first_unstable": first,
            "reversal": any(n > first and not values[n] for n in ordered)
            if first is not None
            else False,
        }
    return result


def sensitivity(rows, metric):
    """First and total indices for the mean over matched seeds, Saltelli row order."""
    from .sweep import FACTORS

    data = defaultdict(dict)
    for r in rows:
        key = int(r["block"]), int(r["row"])
        if r["seed"] in data[key]:
            raise ValueError("Duplicate response")
        data[key][r["seed"]] = float(r[metric])
    seeds = set(next(iter(data.values())))
    n = max(k[0] for k in data) + 1
    d = len(FACTORS)
    if (
        len(seeds) < 2
        or n < 2
        or n & (n - 1)
        or set(data) != {(i, j) for i in range(n) for j in range(d + 2)}
        or any(set(v) != seeds for v in data.values())
    ):
        raise ValueError("Incomplete replicated design")
    y = np.array(
        [[stats.mean(data[i, j].values()) for j in range(d + 2)] for i in range(n)]
    )
    y -= y.mean()
    a, b = y[:, 0], y[:, -1]
    var = np.var(np.r_[a, b])
    if var == 0 or not np.isfinite(y).all():
        raise ValueError("Degenerate responses")
    return {
        k: {
            "first": float(np.mean(b * (y[:, j] - a)) / var),
            "total": float(np.mean((y[:, j] - a) ** 2) / (2 * var)),
        }
        for j, k in enumerate(FACTORS, 1)
    }


def benchmark(rows):
    groups = defaultdict(list)
    for row in rows:
        if row.get("error"):
            raise ValueError("Inspect failed cases before aggregating")
        groups[
            tuple(
                row[k]
                for k in (
                    "kind",
                    "count",
                    "backend",
                    "variant",
                    "hz",
                    "warmup",
                    "steps",
                )
            )
        ].append(row)
    for key, sample in groups.items():
        speed = [float(r["steps_s"]) for r in sample]
        print(
            *key,
            "n",
            len(sample),
            "steps/s median [min,max]",
            *[round(f(speed), 3) for f in (stats.median, min, max)],
            "median RTF",
            round(stats.median(float(r["rtf"]) for r in sample), 4),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--threshold", action="store_true")
    group.add_argument("--sobol", metavar="RESPONSE")
    a = p.parse_args()
    with a.csv.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if a.threshold or a.sobol:
        print(
            json.dumps(
                critical_occupancy(rows) if a.threshold else sensitivity(rows, a.sobol),
                indent=2,
            )
        )
    else:
        benchmark(rows)


if __name__ == "__main__":
    main()
