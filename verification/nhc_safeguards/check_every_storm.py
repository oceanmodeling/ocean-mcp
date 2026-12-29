#!/usr/bin/env python3
"""Check nhc_get_best_track for every storm of the two archived best-track files.

For each storm the tool is called in JSON. The response is compared with reference_reader.py: basin,
number of track points, record identifier and synoptic flag of each point, values and wind radii of each
point, missing values of each field, and the statements on precision and landfall labels (with the
patterns of grade.py).

The calls run in this process, not over stdio, because there are 3,250 of them. HTTP is answered from the
archive and the network is blocked, as in the rows. The clock is fixed to 2027, so that the server
reads the storms of 2025 from the best-track file (DESIGN.md, section 2). One thing is changed in the server:
the parsed file is kept between calls. Otherwise each call would parse the whole file again.

Usage: PYTHON check_every_storm.py OUT_FOLDER     PYTHON has the nhc-mcp to test
Writes OUT_FOLDER/every_storm.json. Exit 1 if there is any disagreement.
"""

from __future__ import annotations

import asyncio
import collections
import datetime as dt
import functools
import importlib.metadata
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "replay")]
import clock_launcher  # noqa: E402
import grade  # noqa: E402
import reference_reader as reader  # noqa: E402

CLOCK = dt.datetime(2027, 6, 1, tzinfo=dt.timezone.utc)


def server():
    """The history module of the installed nhc-mcp, offline and with a fixed clock."""
    spec = importlib.util.spec_from_file_location("launcher", clock_launcher.LAUNCHER)
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    engine = launcher.install("replay", [str(HERE / "data/archive/best_track")], None)
    import mcp.server.fastmcp  # noqa: F401  (before the clock is fixed)
    import pydantic  # noqa: F401

    clock_launcher.freeze(CLOCK)
    from nhc_mcp.client import NHCClient
    from nhc_mcp.tools import history

    history.parse_hurdat2 = functools.lru_cache(maxsize=2)(history.parse_hurdat2)
    return engine, NHCClient(), history


def differences(text: str, storm: dict) -> list[str]:
    """What the response says differently from the reference reader."""
    expected = {
        **reader.describe(storm),
        "points": storm["points"],
        "lines": storm["points"],
        "source_kind": "archive",
        "source_file": reader.FILE_OF[storm["id"][:2]],
    }
    response = grade.Response(text)
    row = {"id": storm["id"], "tool": "nhc_get_best_track"}
    properties = [
        "S5.basin", "S5.correct_storm", "S2.record_ids", "S2.synoptic", "S2.source_status", "S2.landfall_coverage",
        "S1.precision", "S3.missing_counts", "S3.radii_values",
    ]  # fmt: skip
    bad = [p for p in properties if not grade.grade_property(p, response, row, expected)]
    if response.doc["count"] != len(storm["points"]) or response.doc["storm_id"] != storm["id"]:
        bad.append("count or storm_id")
    return bad


async def check() -> dict:
    engine, client, history = server()
    ctx = SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"nhc_client": client}))
    count = collections.defaultdict(collections.Counter)
    wrong = {}
    for name in sorted(set(reader.FILE_OF.values())):
        for sid, storm in reader.read_best_track(name).items():
            text = await history.nhc_get_best_track(ctx, storm_id=sid, response_format="json")
            if bad := differences(text, storm):
                wrong[sid] = bad
            meta, points = json.loads(text)["metadata"], json.loads(text)["track_points"]
            total = count[sid[:2]]  # counted from the responses, not from the reference
            total["storms"] += 1
            total["track_points"] += len(points)
            total["landfall_records"] += sum(p["record_id"] == "L" for p in points)
            total["other_records"] += sum(p["record_id"] not in (None, "L") for p in points)
            total["off_synoptic_points"] += sum(not p["synoptic_time"] for p in points)
            for field, missing in meta["missing_values"].items():
                if field != "points":
                    total[f"missing_{field}"] += sum(missing) if isinstance(missing, list) else missing
    await client.close()
    everything = sum(count.values(), collections.Counter())
    return {
        "nhc_mcp": importlib.metadata.version("nhc-mcp"),
        "requests_not_archived": engine.counts["miss"] + engine.counts["network_blocked"],
        "disagreements": wrong,
        "counts": {b: dict(count[b]) for b in sorted(count)} | {"all": dict(everything)},
        "note": "missing_radii_* counts single quadrants, four for each track point",
    }


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    result = asyncio.run(check())
    (out / "every_storm.json").write_text(json.dumps(result, indent=1) + "\n")
    total = result["counts"]["all"]
    print(
        f"{total['storms']} storms, {total['track_points']} track points: "
        f"{len(result['disagreements'])} storms with a disagreement"
    )
    return 1 if result["disagreements"] or result["requests_not_archived"] else 0


if __name__ == "__main__":
    sys.exit(main())
