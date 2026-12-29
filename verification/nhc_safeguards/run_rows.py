#!/usr/bin/env python3
"""Run the test rows against one installed nhc-mcp, offline, each row in its own MCP stdio session.

The server is the unmodified package, started by replay/clock_launcher.py: every HTTP request is
answered from the row's archive, the network is blocked, and the clock is fixed to the row's time.
Run it inside a network namespace without a network (unshare -rn).

Usage: unshare -rn PYTHON run_rows.py OUT_FOLDER [ROW ...]
  PYTHON is the interpreter of the environment that has the nhc-mcp to test. It is also the client.
Writes OUT_FOLDER/responses/ROW.txt and OUT_FOLDER/sessions.json. Exit 3 if a session was not valid.
"""

from __future__ import annotations

import asyncio
import importlib.metadata
import json
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent


async def run_row(row: dict, work: Path) -> tuple[str, dict]:
    log, errors = work / f"{row['id']}.jsonl", work / f"{row['id']}.err"
    args = [
        "-I", str(HERE / "replay/clock_launcher.py"), row["clock"], "--mode", "replay",
        "--log", str(log), "--archive", str(HERE / "data/archive" / row["archive"]), "-m", "nhc_mcp",
    ]  # fmt: skip
    env = {"PATH": "/usr/bin:/bin", "HOME": str(work), "TZ": "UTC", "LANG": "C.UTF-8"}
    server = StdioServerParameters(command=sys.executable, args=args, env=env)
    with open(errors, "w") as err:
        async with stdio_client(server, errlog=err) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(row["tool"], row["arguments"])
    events = [json.loads(line) for line in log.read_text().splitlines()]
    text = "".join(c.text for c in result.content if c.type == "text")
    return text, {
        "is_error": bool(result.isError),
        "requests": [
            {"url": e["url"], "body_sha256": e["body_sha256"]} for e in events if e["event"] == "served"
        ],
        "not_archived": [e.get("url") for e in events if e["event"] == "replay_miss"],
        "network_attempts": sum(e["event"] == "network_blocked" for e in events),
    }


def main() -> int:
    out, only = Path(sys.argv[1]), set(sys.argv[2:])
    rows = [r for r in json.loads((HERE / "rows.json").read_text()) if not only or r["id"] in only]
    (out / "responses").mkdir(parents=True, exist_ok=True)
    sessions = {}
    with tempfile.TemporaryDirectory() as work:
        for row in rows:
            text, session = asyncio.run(run_row(row, Path(work)))
            (out / f"responses/{row['id']}.txt").write_text(text)
            sessions[row["id"]] = session
    version = importlib.metadata.version("nhc-mcp")
    bad = [k for k, s in sessions.items() if s["not_archived"] or s["network_attempts"]]
    (out / "sessions.json").write_text(
        json.dumps({"nhc_mcp": version, "invalid": bad, "sessions": sessions}, indent=1) + "\n"
    )
    print(f"nhc-mcp {version}: {len(rows)} rows run, {len(bad)} sessions not valid {bad or ''}")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
