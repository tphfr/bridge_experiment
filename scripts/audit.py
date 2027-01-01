"""Cross-check raw timing, contact and energy records for the initial campaign."""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median


def require(ok, context):
    if not ok:
        raise ValueError(str(context))


def main():
    root = Path("results")
    lines = [
        "# Campaign evidence",
        "",
        "Values are medians across trials. Brackets show the measured range. CPU percentages and NVIDIA utilization are system-wide. GPU readings are end-of-trial snapshots.",
        "",
        "|Run|Bodies|Count|Device|Mode|Trials|Steps/s [range]|RTF|Mean ms|p95 ms|GPU %|VRAM MiB|",
        "|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for run, total in [
        ("baseline", 54),
        ("factors", 40),
        ("writeback", 20),
        ("capacity", 12),
        ("readback", 8),
        ("gpu-output", 10),
    ]:
        folder = root / "bench" / run
        raw = [
            json.loads(line) for line in (folder / "raw.jsonl").read_text().splitlines()
        ]
        groups = defaultdict(list)
        with (folder / "summary.csv").open(newline="") as f:
            table = list(csv.DictReader(f))
        require(len(raw) == len(table) == total, run)
        for item, row in zip(raw, table, strict=True):
            require("error" not in item, item.get("error"))
            key = tuple(item[k] for k in ("kind", "count", "backend", "variant"))
            require(
                (item["ordinal"] >= 0 or item.get("gpu_solver_bytes", 0) > 0)
                == (item["backend"] == "gpu"),
                key,
            )
            require(
                len(item["timings_s"]) == item["steps"]
                and len(item["cpu_percent"]) > 0,
                key,
            )
            require(
                math.isclose(item["steps"] / item["wall_s"], float(row["steps_s"])), key
            )
            require(math.isclose(item["steps_s"] / item["hz"], item["rtf"]), key)
            if item["count"] and item["kind"] == "g1":
                require(item["dofs"] == 43, key)
                if item["variant"] != "air":
                    require(0.75 < item["z_end"] < 0.82, key)
                if "usd_z" in item:
                    require(abs(item["usd_z"] - item["z_end"]) < 1e-4, key)
            groups[key].append(item)
        for key, rows in groups.items():
            n = 3 if run in ("baseline", "capacity") else 2
            require(sorted(r["trial"] for r in rows) == list(range(n)), key)
            speeds = [r["steps_s"] for r in rows]
            metrics = [
                f"{median(r[k] for r in rows):.3f}"
                for k in ("rtf", "mean_ms", "p95_ms", "gpu_percent", "vram_mib")
            ]
            lines.append(
                "|"
                + "|".join(
                    map(
                        str,
                        [
                            run,
                            *key,
                            n,
                            f"{median(speeds):.2f} [{min(speeds):.2f}, {max(speeds):.2f}]",
                            *metrics,
                        ],
                    )
                )
                + "|"
            )
    lines.extend(
        [
            "",
            "## Passive G1 contact checks",
            "",
            "|Case|Hz|Peak lateral reaction N|Mean support N|Deck work J|Lag residual J|Max lateral impulse error N s|",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for group in ("refinement", "settled", "fine"):
        for mode in ("stationary", "prescribed", "coupled"):
            for hz in (960, 1920) if group == "fine" else (120, 240, 480):
                path = root / "platform" / group / f"{mode}-{hz}"
                summary = json.loads(path.with_suffix(".json").read_text())
                with path.with_suffix(".csv").open(newline="") as f:
                    rows = list(csv.DictReader(f))
                require(len(rows) == 2 * hz, path)
                require(
                    summary["max_velocity_error_m_s"] < 1e-4
                    and summary["max_position_error_m"] < 1e-5,
                    path,
                )
                require(
                    max(summary[f"max_momentum_error_{ax}_ns"] for ax in "yz") < 0.001,
                    path,
                )
                require(
                    abs(
                        summary["mean_support_n"] / float(rows[0]["mass_kg"]) / 9.81 - 1
                    )
                    < 0.01,
                    path,
                )
                for r in rows:
                    y = sum(
                        float(r[f"{foot}_{source}_y_n"])
                        for foot in ("left", "right")
                        for source in ("normal", "friction")
                    )
                    require(abs(y + float(r["deck_reaction_y_n"])) < 1e-4, path)
                lag = summary["lag_residual_j"]
                lines.append(
                    f"|{group} {mode}|{hz}|{summary['peak_reaction_n']:.3f}|{summary['mean_support_n']:.3f}|{summary['work_j']:.7f}|{round(lag, 7) if lag is not None else 'n/a'}|{summary['max_momentum_error_y_ns']:.3g}|"
                )
    (root / "evidence.md").write_text("\n".join(lines) + "\n")
    print(
        "144 timing trials and 24 passive platform traces checked. See results/evidence.md"
    )


if __name__ == "__main__":
    main()
