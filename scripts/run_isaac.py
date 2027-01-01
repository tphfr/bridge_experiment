"""Launch only the vendor runtime. Run from the repository root."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def config():
    path = ROOT / "configs/local.json"
    local = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    root = (
        os.getenv("ISAACSIM_ROOT")
        or local.get("ISAACSIM_ROOT")
        or ("C:/isaacsim" if os.name == "nt" else "~/isaacsim")
    )
    return Path(root).expanduser().resolve(), os.getenv("G1_USD") or local.get(
        "G1_USD", ""
    )


def clean(env, root):
    result = {
        k: v
        for k, v in env.items()
        if not k.upper().startswith(
            (
                "PIXI",
                "CONDA",
                "_CONDA",
                "PYTHON",
                "VIRTUAL_ENV",
                "RATTLER",
                "AMENT_",
                "ROS_",
                "CMAKE_PREFIX",
                "SSL_CERT",
                "REQUESTS_CA_BUNDLE",
                "PIP_",
            )
        )
    }
    for key in list(result):
        if key.upper() in (
            "PATH",
            "LD_LIBRARY_PATH",
            "DYLD_LIBRARY_PATH",
            "LIB",
            "INCLUDE",
        ):
            result[key] = os.pathsep.join(
                p
                for p in result[key].split(os.pathsep)
                if p
                and not any(
                    s in p.lower().replace("\\", "/") + "/"
                    for s in (
                        "/.pixi/",
                        "/miniconda",
                        "/anaconda",
                        "/conda/",
                        "/mambaforge/",
                    )
                )
                and not any(
                    env.get(k) and p.casefold().startswith(env[k].casefold())
                    for k in ("CONDA_PREFIX", "VIRTUAL_ENV", "PIXI_ENVIRONMENT_PREFIX")
                )
            )
    result["PYTHONNOUSERSITE"] = "1"
    result["PYTHONPYCACHEPREFIX"] = str(ROOT / ".kit/pycache")
    result["OPTIX_CACHE_PATH"] = str(ROOT / ".kit/optix")
    if os.name == "nt" and not (root / "kit/python/kit.exe").exists():
        result["PYTHONEXE"] = f'"{root / "kit/python/python.exe"}"'
    return result


def main():
    args = sys.argv[1:]
    log = None
    if args[:1] == ["--log"]:
        if len(args) < 3:
            raise SystemExit("--log requires a log filename followed by the script")
        log = Path(args[1])
        args = args[2:]
    if not args or args[0] in ("-h", "--help"):
        print("run_isaac.py [--log FILE] scripts/{benchmark,simulate}.py [arguments]")
        return 0
    root, asset = config()
    launcher = root / ("python.bat" if os.name == "nt" else "python.sh")
    if not launcher.is_file():
        raise SystemExit(
            "Set ISAACSIM_ROOT to the binary installation containing python.bat or python.sh"
        )
    env = clean(dict(os.environ), root)
    env.update(ISAACSIM_ROOT=str(root), G1_USD=asset)
    (ROOT / ".kit/optix").mkdir(parents=True, exist_ok=True)
    cmd = [str(launcher), str(Path(args[0]).resolve()), *args[1:]]
    if os.name == "nt":
        if any(any(c in arg for c in '"%&|<>^!\r\n') for arg in cmd):
            raise SystemExit("Unsafe batch argument")
        cmd.append("--no-ros-env")
    if log is not None:
        # Keep Kit diagnostics out of Windows PowerShell's native error stream,
        # but mirror them to the terminal so progress and failures stay visible.
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("wb") as stream:
            proc = subprocess.Popen(
                cmd,
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            console = getattr(sys.stdout, "buffer", None)
            for line in proc.stdout:
                stream.write(line)
                stream.flush()
                if console is not None:
                    console.write(line)
                    console.flush()
                else:
                    sys.stdout.write(line.decode(errors="replace"))
                    sys.stdout.flush()
            return proc.wait()
    return subprocess.call(cmd, cwd=ROOT, env=env)


if __name__ == "__main__":
    sys.exit(main())
