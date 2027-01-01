"""Collect bounded, filtered diagnostics. No scene or user preferences are changed."""

import argparse
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from run_isaac import clean, config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--checker",
        action="store_true",
        help="Run the native Windows compatibility app",
    )
    args = parser.parse_args()
    import psutil

    root, asset = config()
    output = Path("results/diagnostics")
    output.mkdir(exist_ok=True, parents=True)
    ver = root / "VERSION"
    version = ver.read_text().strip() if ver.exists() else "unknown"
    cpu = platform.processor()
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    try:
        gpu = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total,memory.used,utilization.gpu",
                "--format=csv",
            ],
            text=True,
            timeout=10,
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        gpu = str(exc)
    info = {
        "os": platform.platform(),
        "cpu": cpu,
        "cores": psutil.cpu_count(False),
        "logical": psutil.cpu_count(),
        "cpu_percent": psutil.cpu_percent(interval=1, percpu=True),
        "ram_bytes": psutil.virtual_memory().total,
        "available_bytes": psutil.virtual_memory().available,
        "gpu": gpu,
        "sim_root": str(root).replace(str(Path.home()), "~"),
        "version": version,
        "launcher": (
            root / ("python.bat" if os.name == "nt" else "python.sh")
        ).is_file(),
        "g1_local": Path(asset).is_file(),
        "python": sys.version,
    }
    major = ".".join(version.split(".")[:2])
    logs = Path.home() / ".nvidia-omniverse/logs/Kit/Isaac-Sim Full" / major
    settings = (
        Path(os.getenv("LOCALAPPDATA", "."))
        / "ov/data/Kit/Isaac-Sim Full"
        / major
        / "user.config.json"
    )
    if settings.exists():
        info["gui_settings"] = re.findall(
            r'"(?:overrideGPUSettings|useActiveCudaContext|updateToUsd|enableGPUDynamics)"\s*:\s*(?:-?\d+|true|false)',
            settings.read_text(errors="replace"),
        )
    events = {}
    for f in sorted(logs.glob("kit_*.log"), reverse=True)[:10]:
        lines = f.read_text(errors="replace").splitlines()
        events[f.name] = {
            label: sum(bool(re.search(regex, line, re.IGNORECASE)) for line in lines)
            for label, regex in {
                "G1": "Unitree/G1/g1.usd",
                "cpu_only": "CPU-only mode enabled",
                "cuda_init_failure": "cuInit failed",
                "cuda_selected": "Using CUDA device ordinal",
                "physics_gpu_warnings": r"\[(Warning|Error)\].*(physx|cuda|gpu)",
                "out_of_memory": "out of (video |device )?memory",
            }.items()
        }
    info["gui_log_counts"] = events
    checker = output / "checker.txt"
    if args.checker:
        with checker.open("wb") as f:
            subprocess.run(
                [
                    str(root / "isaac-sim.compatibility_check.bat"),
                    "--no-window",
                    "--portable-root",
                    str(Path(".kit").resolve()),
                    "--/app/settings/persistent=false",
                    "--/app/quitAfter=30",
                    "--/app/file/ignoreUnsavedOnExit=true",
                ],
                env=clean(dict(os.environ), root),
                stdout=f,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=180,
            )
    if checker.exists():
        data = checker.read_bytes()
        info["checker"] = [
            line
            for line in data.decode(
                "utf-16" if data.startswith(b"\xff\xfe") else "utf-8", errors="replace"
            ).splitlines()
            if "System checking result:" in line or "|--" in line
        ]
    report = json.dumps(info, indent=2)
    (output / "doctor.json").write_text(report)
    (output / "doctor.md").write_text(
        "# Native diagnostics\n\nLog counts describe individual launches. CUDA detection alone does not establish the physics backend. Use benchmark tensor device readings.\n\n```json\n"
        + report
        + "\n```\n"
    )
    print(report)


if __name__ == "__main__":
    main()
