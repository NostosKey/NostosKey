"""Guest-only execution with fixed virtual disks."""

import base64
import json
import os
import runpy
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/app")
from lab.profiles import load
from lab.recovery import PARTS, write_once


def main():
    if (
        Path("/proc/1/comm").read_text().strip() != "init"
        or os.environ.get("nk_phase") not in ("source", "target")
        or Path("/sys/class/dmi/id/product_name").read_text().strip() != "NostosKeyLab"
        or os.getcwd() != "/app"
        or set(os.listdir("/sys/class/net")) != {"lo"}
    ):
        sys.exit("NK_BAD_GUEST")
    print("NK_BOOT", Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    lab = runpy.run_path("nostoskey")
    docker = lab["docker"]
    for _ in range(50):
        if not docker("info", check=False).returncode:
            break
        time.sleep(0.2)
    else:
        print("NK_DAEMON_FAILED")
        return
    with open("/dev/vda", "rb") as images:
        subprocess.run(
            ["docker", "load"], stdin=images, check=True, stdout=subprocess.DEVNULL
        )
    print("NK_LOADED")
    for name in ("VW", "BAO", "PYTHON"):
        ref = lab[name].split("@")[1]
        docker("image", "inspect", ref)
        lab["exercise_phase"].__globals__[name] = ref
    recovering = os.environ["nk_phase"] == "target"
    paths = [
        (Path("/archive"), PARTS),
        (Path("/keys"), (*PARTS, "receipt")),
        (Path("/owner"), ("password",)),
    ]
    for (directory, names), device in zip(paths, ("/dev/vdb", "/dev/vdc", "/dev/vdd")):
        if recovering:
            with open(device, "rb") as disk:
                size = int.from_bytes(disk.read(8), "big")
                if not 0 < size < 64 * 1024 * 1024 - 8:
                    sys.exit("NK_MEDIA_SIZE")
                data = json.loads(disk.read(size))
                if set(data) != set(names):
                    sys.exit("NK_MEDIA_NAMES")
                for name in names:
                    write_once(
                        directory / name, base64.b64decode(data[name], validate=True)
                    )
    lab["phase"](
        True,
        "staging",
        recovering,
        "/archive",
        "/keys",
        "/owner",
        os.environ["nk_run"],
        None if recovering else load(Path("examples/project.json")),
    )
    if not recovering:
        for (directory, names), device in zip(
            paths, ("/dev/vdb", "/dev/vdc", "/dev/vdd")
        ):
            raw = json.dumps(
                {
                    n: base64.b64encode((directory / n).read_bytes()).decode()
                    for n in names
                }
            ).encode()
            with open(device, "r+b") as disk:
                disk.write(len(raw).to_bytes(8, "big") + raw)
                disk.flush()
                os.fsync(disk.fileno())
    print("NK_DONE", os.environ["nk_phase"])


if __name__ == "__main__":
    main()
