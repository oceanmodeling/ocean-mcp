#!/usr/bin/env python3
"""Build the run environment: Python 3.13.12 with the five released server wheels.

Installs config/requirements.lock.txt with --require-hashes (every package, the five
wheels included, is checked against its SHA-256), then checks the five wheel digests
again against DESIGN.md and writes the environment's package list.

Usage: python3 make_env.py ENV_DIR [OUT_JSON]
"""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
WHEELS = {
    "stofs-mcp": (
        "0.3.0",
        "d47c1cb8be3410b0f891d20d8a73062130590699ad66d1b6073f97b4a714f605",
    ),
    "coops-mcp": (
        "0.1.1",
        "f9630bc8bf7e024aff0ade1ec2e9a696487e3fdccc1e2b9860a6c5e64846f210",
    ),
    "nhc-mcp": (
        "0.1.1",
        "34bd7bb5b2b1dc6995d20572acff5afc47b198d69570b93bfd5e037035811c25",
    ),
    "ww3-mcp": (
        "0.1.3",
        "8825e2ce75b1f102f1561c68ac03de12de93e98cbc90090d68a2d3a60b1c942d",
    ),
    "ndbc-mcp": (
        "0.1.2",
        "0ad49f38aa4822bdfa03be5fe3be381d28b6998c417ac475f5f2184af35c6817",
    ),
}


def main() -> int:
    env = Path(sys.argv[1]).resolve()
    lock = HERE / "config/requirements.lock.txt"
    text = lock.read_text()
    for name, (ver, sha) in WHEELS.items():
        block = text.split(f"{name}=={ver}", 1)
        if len(block) != 2 or f"sha256:{sha}" not in block[1].split("==", 1)[0]:
            print(f"lock does not pin {name}=={ver} with sha256 {sha}", file=sys.stderr)
            return 2
    if not (env / "bin/python").exists():
        subprocess.run(
            ["uv", "venv", "--python", "3.13.12", "-q", str(env)], check=True
        )
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "-q",
            "--require-hashes",
            "--python",
            str(env / "bin/python"),
            "-r",
            str(lock),
        ],
        check=True,
    )
    code = "import importlib.metadata as m, json, sys; print(json.dumps({'python': sys.version.split()[0], 'packages': sorted(f'{d.metadata[\"Name\"]}=={d.version}' for d in m.distributions())}))"
    info = json.loads(
        subprocess.run(
            [str(env / "bin/python"), "-I", "-c", code],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    info["wheels"] = {k: {"version": v, "sha256": s} for k, (v, s) in WHEELS.items()}
    for name, (ver, _) in WHEELS.items():
        assert f"{name}=={ver}" in info["packages"], name
    out = json.dumps(info, indent=1) + "\n"
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(out)
    print(
        f"environment ready: python {info['python']}, {len(info['packages'])} packages"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
