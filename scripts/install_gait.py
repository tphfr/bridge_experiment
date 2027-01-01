"""Install the verified Unitree RL Gym G1 checkpoint and its BSD license."""

import hashlib
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/"
FILES = {
    "LICENSE": "aef6394ba1597725a68308167324e675f562e6606027404deb1b9da254c2b9c1",
    "deploy/pre_train/g1/motion.pt": "cf668f75b90d1abf73d2b87612a6e76bccc61ff7e083b63582d3f6aaa3c1759d",
}

if __name__ == "__main__":
    Path(".kit").mkdir(exist_ok=True)
    for source, digest in FILES.items():
        path = Path(".kit", "unitree-" + Path(source).name)
        if not path.exists():
            with urllib.request.urlopen(BASE + source, timeout=30) as response:
                data = response.read()
        else:
            data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(
                f"Unexpected content for {path}, check the upstream version"
            )
        if not path.exists():
            path.write_bytes(data)
        print("Verified", path)
