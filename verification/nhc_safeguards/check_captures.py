#!/usr/bin/env python3
"""Check the live tools on real captures of NHC's active-storms file (captures/index.json).

The clock is the time of each capture. For every storm in every capture:

  nhc_get_active_storms           number, issue time, age, limit, status and conflict, JSON and markdown
  nhc_get_storm_watches_warnings  with an empty watch layer: "No watches or warnings currently in effect" only
                                  if NHC's file supports it, otherwise "unknown"

The expected values are computed here from the file alone, with the rules of DESIGN.md. No nhc_mcp code is
used for them. The empty watch layer is constructed; the captures are as NHC served them.

Usage: PYTHON check_captures.py OUT_FOLDER [FOLDER_OF_MORE_CAPTURES]     PYTHON has the nhc-mcp to test
Writes OUT_FOLDER/captures.json. Exit 1 if there is any disagreement.
"""

from __future__ import annotations

import asyncio
import collections
import hashlib
import importlib.metadata
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
from nhc_mcp.client import NHCClient
from nhc_mcp.tools.active import nhc_get_active_storms
from nhc_mcp.tools.forecast import nhc_get_storm_watches_warnings

HERE = Path(__file__).resolve().parent
NONE = "No watches or warnings currently in effect"
UNKNOWN = "It is unknown whether watches or warnings are in effect"


def part(storm: dict, name: str) -> tuple[int, str, datetime] | None:
    """Number, letter and issue time of one entry of the file."""
    entry = storm.get(name)
    if not entry:
        return None
    text = entry["advNum"].upper().lstrip("0")
    digits = "".join(c for c in text if c.isdigit())
    issued = datetime.strptime(entry["issuance"], "%Y-%m-%dT%H:%M:%S.%fZ")
    return int(digits), text[len(digits) :], issued.replace(tzinfo=timezone.utc)


def expected(storm: dict, now: datetime) -> dict:
    public, forecast = part(storm, "publicAdvisory"), part(storm, "forecastAdvisory")
    number, letter, issued = public or forecast
    limit = 3 if storm["windWatchesWarnings"] or storm["stormSurgeWatchWarningGIS"] else 6
    conflict = bool(public and forecast and public[0] != forecast[0])
    old = now - issued > timedelta(hours=limit) or (conflict and forecast[0] > public[0])
    named = storm["windWatchesWarnings"] or storm["stormSurgeWatchWarningGIS"]
    products = [part(storm, n) for n in ("forecastTrack", "initialWindExtent", "forecastWindRadiiGIS")]
    sure = bool(public and all(p == public for p in products) and not named and not old and not conflict)
    return {
        "number": f"{number}{letter}",
        "issued_at": issued.isoformat(),
        "age_hours": round((now - issued).total_seconds() / 3600, 2),
        "age_limit_hours": limit,
        "status": "may_be_superseded" if old else "within_limit",
        "conflict": conflict,
        "no_watches_is_known": sure,
    }


def context(body: bytes, now: datetime):
    def answer(request: httpx.Request) -> httpx.Response:
        if "CurrentStorms" in str(request.url):
            return httpx.Response(200, content=body)
        return httpx.Response(200, json={"features": []})

    client = NHCClient(clock=lambda: now)
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    return SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"nhc_client": client}))


async def check(body: bytes, now: datetime, count: collections.Counter) -> list[str]:
    storms = json.loads(body)["activeStorms"]
    ctx, wrong = context(body, now), []
    text = await nhc_get_active_storms(ctx, response_format="json")
    table = await nhc_get_active_storms(ctx, response_format="markdown")
    count["captures"] += 1
    if not storms:
        count["captures without a storm"] += 1
        ok = all(t.startswith("## Active") and "No active tropical cyclones" in t for t in (text, table))
        return [] if ok else ["empty list"]
    rows = json.loads(text)["active_storms"]
    if [r["id"] for r in rows] != [s["id"] for s in storms]:
        return ["storms missing or in another order"]
    for storm, row in zip(storms, rows):
        want, name = expected(storm, now), storm["name"]
        got = {k: row["advisory"][k] for k in want if k in row["advisory"]}
        got["conflict"] = any("disagree" in s for s in row["statements"])
        wrong += [f"{name}: {k} {got[k]!r}, not {want[k]!r}" for k in got if got[k] != want[k]]
        said = f"- {name}: Two entries" in table, f"- {name}: This advisory may have been" in table
        too_old = now - datetime.fromisoformat(want["issued_at"]) > timedelta(hours=want["age_limit_hours"])
        if said != (want["conflict"], too_old):
            wrong.append(f"{name}: statements in markdown {said}")
        for fmt in ("json", "markdown"):
            answer = await nhc_get_storm_watches_warnings(ctx, storm["id"].upper(), fmt)
            surge = "names storm surge watches or warnings for it" in answer
            if surge != bool(storm["stormSurgeWatchWarningGIS"]):
                wrong.append(f"{name}: storm surge in the answer {surge}")
            if not answer.startswith(NONE if want["no_watches_is_known"] else UNKNOWN):
                wrong.append(f"{name}: empty watch layer, {fmt}: {answer[:90]}")
        count["storm entries"] += 1
        count[want["status"]] += 1
        count["conflicts"] += want["conflict"]
        count["with storm surge watches in NHC's file"] += bool(storm["stormSurgeWatchWarningGIS"])
        count["no public advisory"] += not storm["publicAdvisory"]
        count["intermediate advisories"] += want["number"][-1].isalpha()
        count["with watches in NHC's file"] += bool(storm["windWatchesWarnings"])
        count["empty watch layer: none in effect"] += want["no_watches_is_known"]
        count["empty watch layer: unknown"] += not want["no_watches_is_known"]
        count["of these, NHC's file has a null watch entry"] += (
            not want["no_watches_is_known"] and not storm["windWatchesWarnings"]
        )
    return wrong


async def main() -> int:
    index = json.loads((HERE / "captures/index.json").read_text())["captures"]
    files = [(c["captured_at"], HERE / c["file"], c["sha256"]) for c in index]
    for path in sorted(Path(sys.argv[2]).glob("*.json")) if len(sys.argv) > 2 else []:
        stamp = datetime.strptime(path.stem[-14:], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
        files.append((stamp.isoformat(), path, None))
    count: collections.Counter = collections.Counter()
    disagreements = {}
    for captured, path, sha in files:
        body = path.read_bytes()
        if sha and hashlib.sha256(body).hexdigest() != sha:
            disagreements[captured] = ["not the file of the index"]
        elif found := await check(body, datetime.fromisoformat(captured), count):
            disagreements[captured] = found
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    version = importlib.metadata.version("nhc-mcp")
    result = {"nhc_mcp": version, "disagreements": disagreements, "counts": dict(count)}
    (out / "captures.json").write_text(json.dumps(result, indent=1) + "\n")
    print(
        f"{count['captures']} captures, {count['storm entries']} storm entries: {len(disagreements)} captures with a disagreement"
    )
    return 1 if disagreements else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
