"""Recover local G1 layers using metadata only, without downloading the asset."""

import concurrent.futures as cf
import hashlib
import json
import os
import shutil
import urllib.request as u
from pathlib import Path

url = "https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.2/Isaac/Robots/Unitree/G1/"
d = Path(os.environ["LOCALAPPDATA"]) / "ov/cache/client/https"
out = Path(".kit/G1")


def copy(name):
    try:
        with u.urlopen(u.Request(url + name, method="HEAD"), timeout=20) as r:
            tag = r.headers["ETag"].strip('"')
            size = r.headers.get("Content-Length")
        for f in d.glob("*" + Path(name).suffix):
            if size and f.stat().st_size != int(size):
                continue
            data = f.read_bytes()
            digest = hashlib.md5(data).hexdigest()
            if "-" in tag:
                chunks = [
                    hashlib.md5(data[i : i + 8388608]).digest()
                    for i in range(0, len(data), 8388608)
                ]
                digest = (
                    hashlib.md5(b"".join(chunks)).hexdigest() + "-" + str(len(chunks))
                )
            if digest == tag:
                dest = out / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists() and dest.read_bytes() != data:
                    raise FileExistsError(
                        f"Local layer differs, refusing to overwrite {dest}"
                    )
                if not dest.exists():
                    shutil.copyfile(f, dest)
                print(name, tag, f.name[:6], flush=True)
                return {
                    "layer": name,
                    "etag": tag,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
        raise ValueError((name, size, tag, "not cached"))
    except Exception as e:
        raise RuntimeError(name) from e


names = (
    ["g1.usd"]
    + [
        "configuration/g1_29dof_with_hand_rev_1_0_" + x + ".usd"
        for x in ["base", "physics", "sensor", "physics_simplified"]
    ]
    + [
        "configuration/g1_" + s + "_hand_three_finger_hand_physics_" + s + ".usd"
        for s in ("left", "right")
    ]
    + [
        "configuration/three_finger_hand/three_fingers_" + s + "_hand.usd"
        for s in ("left", "right")
    ]
)
hands = [
    "configuration/three_finger_hand/" + n + ".usd"
    for s in ("left", "right")
    for n in (
        "three_finger_hand_base_" + s,
        "three_finger_hand_physics_" + s,
        "three_fingers_" + s + "_hand_robot",
    )
]
names += hands
if __name__ == "__main__":
    with cf.ThreadPoolExecutor(5) as pool:
        records = list(pool.map(copy, names))
    (out / "manifest.json").write_text(
        json.dumps({"source": url, "layers": records}, indent=2)
    )
