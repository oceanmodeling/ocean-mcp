"""Shared definitions: archive locations and checks, server command lines, scripted MCP sessions."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
VERIF = PKG.parent
REPO = VERIF.parent
LAUNCHER = PKG / "scripts/aitl_launcher.py"
WP1_LAUNCHER = VERIF / "safeguards_comparison/replay/ocean_replay_launcher.py"

SERVERS = {
    "stofs": "stofs_mcp",
    "coops": "coops_mcp",
    "nhc": "nhc_mcp",
    "ww3": "ww3_mcp",
    "ndbc": "ndbc_mcp",
}

_WT = Path("/mnt/d/ocean-mcp/.claude/worktrees")
# name -> (default local root holding index.json and bodies/, committed index in this repository)
ARCHIVES = {
    "wp1_base": (
        _WT
        / "safeguards-comparison/verification_safeguards_comparison/data/archive/base",
        VERIF / "safeguards_comparison/data/archive/base/index.json",
    ),
    "wp1_S1": (
        _WT
        / "safeguards-comparison/verification_safeguards_comparison/data/archive/synthetic/S1",
        VERIF / "safeguards_comparison/data/archive/synthetic/S1/index.json",
    ),
    "wp5_models": (
        _WT / "sampled-evaluation/verification_sampled_evaluation/data/archive/models",
        VERIF / "sampled_evaluation/data/archive/models/index.json",
    ),
    "wp5_coops": (
        _WT / "sampled-evaluation/verification_sampled_evaluation/data/archive/coops",
        VERIF / "sampled_evaluation/data/archive/coops/index.json",
    ),
    "wp5_meta": (
        _WT / "sampled-evaluation/verification_sampled_evaluation/data/archive/meta",
        VERIF / "sampled_evaluation/data/archive/meta/index.json",
    ),
    "supp2026": (
        PKG / "data/archive/supp2026",
        PKG / "data/archive/supp2026/index.json",
    ),
    "ian2022": (PKG / "data/archive/ian2022", PKG / "data/archive/ian2022/index.json"),
}


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def archive_root(name: str) -> Path:
    return Path(os.environ.get(f"AITL_ARCHIVE_{name.upper()}", ARCHIVES[name][0]))


def check_archives(names) -> dict:
    """Each local index must be byte-identical to the committed index (DESIGN.md 5.1)."""
    out = {}
    for n in names:
        root, committed = archive_root(n), ARCHIVES[n][1]
        local_sha, committed_sha = (
            sha256_file(root / "index.json"),
            sha256_file(committed),
        )
        if local_sha != committed_sha:
            raise SystemExit(
                f"archive {n}: local index {local_sha} != committed {committed_sha}"
            )
        out[n] = {"root": str(root), "index_sha256": local_sha}
    return out


def server_command(
    python: str, module: str, stack: list[str], log: Path, live_dir: Path | None
) -> tuple[str, list[str]]:
    args = ["-I", str(LAUNCHER)]
    for n in stack:
        args += ["--archive", str(archive_root(n))]
    if live_dir is not None:
        args += ["--live-archive", str(live_dir)]
    args += ["--log", str(log), "-m", module]
    if live_dir is None:  # strict replay: no network namespace at all
        return "unshare", ["-rn", python, *args]
    return python, args


def server_env(home: Path) -> dict:
    return {"PATH": "/usr/bin:/bin", "HOME": str(home), "TZ": "UTC", "LANG": "C.UTF-8"}


async def _session(command, args, env, calls, errlog_path, pause=0.0):
    from mcp import ClientSession, StdioServerParameters  # noqa: PLC0415
    from mcp.client.stdio import stdio_client  # noqa: PLC0415

    params = StdioServerParameters(command=command, args=args, env=env)
    results = []
    with open(errlog_path, "w") as errlog:
        async with stdio_client(params, errlog=errlog) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                for i, (tool, arguments) in enumerate(calls):
                    if i and pause:
                        await asyncio.sleep(pause)
                    t0 = utcnow()
                    res = await session.call_tool(tool, arguments)
                    text = "".join(
                        c.text for c in res.content if getattr(c, "type", "") == "text"
                    )
                    results.append(
                        {
                            "tool": tool,
                            "arguments": arguments,
                            "sent_at": t0,
                            "is_error": bool(res.isError),
                            "text": text,
                            "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                        }
                    )
    return results


def run_calls(command, args, env, calls, errlog_path, pause=0.0):
    return asyncio.run(_session(command, args, env, calls, errlog_path, pause))


def read_log(path: Path) -> list[dict]:
    return (
        [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    )
