"""MCP protocol tests for nhc-mcp server."""

import json
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.mark.asyncio
async def test_server_starts_and_lists_tools():
    """Verify the MCP server starts and registers all expected tools."""
    server_params = StdioServerParameters(
        command=sys.executable, args=["-m", "nhc_mcp"]
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = {t.name for t in tools.tools}

            assert len(tools.tools) >= 5, (
                f"Expected at least 5 tools, got {len(tools.tools)}"
            )

            expected = {
                "nhc_get_active_storms",
                "nhc_get_forecast_track",
                "nhc_get_storm_watches_warnings",
                "nhc_get_best_track",
                "nhc_search_storms",
            }
            missing = expected - tool_names
            assert not missing, f"Missing tools: {missing}"
            assert len(tools.tools) == len(expected), "a tool was added"


# Starts the real server, but answers its requests from the test fixtures. No network.
OFFLINE_SERVER = """
import sys
from pathlib import Path
import httpx
from nhc_mcp.server import main

fixtures = Path(sys.argv[1])

async def answer(self, request):
    url = str(request.url)
    for part, name in (
        ("CurrentStorms", "active_storms_with_data.json"),
        ("/query", "watches_warnings.json"),
        ("hurdat2-nepac", "best_track_pacific.txt"),
        ("hurdat2-1851", "best_track_atlantic.txt"),
    ):
        if part in url:
            return httpx.Response(200, content=(fixtures / name).read_bytes(), request=request)
    return httpx.Response(404, request=request)

httpx.AsyncHTTPTransport.handle_async_request = answer
main()
"""


@pytest.mark.asyncio
async def test_safeguards_over_stdio():
    """The safeguards reach a real client: basin filter, counts, landfall and age of an advisory."""
    fixtures = Path(__file__).parent / "fixtures"
    server_params = StdioServerParameters(
        command=sys.executable, args=["-c", OFFLINE_SERVER, str(fixtures)]
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            async def call(tool: str, **arguments) -> str:
                result = await session.call_tool(tool, arguments)
                assert not result.isError
                return result.content[0].text

            found = json.loads(
                await call(
                    "nhc_search_storms", basin="cp", year=2015, response_format="json"
                )
            )
            assert {s["basin"] for s in found["storms"]} == {"CP"}

            ian = json.loads(
                await call(
                    "nhc_get_best_track", storm_id="AL092022", response_format="json"
                )
            )
            assert sum(p["record_id"] == "L" for p in ian["track_points"]) == 5
            assert ian["metadata"]["missing_values"]["max_wind"] == 0
            assert ian["metadata"]["basin_name"] == "Atlantic"

            depression = await call("nhc_get_best_track", storm_id="AL091987")
            assert "| max_wind | 2 | 7 |" in depression

            # The fixture is from 2024, so with the system clock its advisory is old.
            for tool in ("nhc_get_active_storms", "nhc_get_storm_watches_warnings"):
                arguments = {} if tool.endswith("storms") else {"storm_id": "AL052024"}
                text = await call(tool, **arguments)
                assert "may have been superseded" in text and "Retrieved: " in text
