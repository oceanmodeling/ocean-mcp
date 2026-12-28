"""Issue #173, nhc-mcp part: does a query for one Pacific basin return storms of the other?

Written before any change to the package, to find out whether the issue is real: it had been read from
the code and never tested. The storms are real. They come from the archived Pacific best-track file.

Run from the repository root, against the published 0.1.1 wheel:
  uv run --no-project --with pytest --with pytest-asyncio \\
     --with-requirements verification/nhc_safeguards/environment/nhc011.freeze.txt \\
     pytest -q -p no:cacheprovider verification/nhc_safeguards/issue_173/test_issue_173.py
"""

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from nhc_mcp.client import NHCClient
from nhc_mcp.tools.history import nhc_get_best_track, nhc_search_storms
from nhc_mcp.models import Basin

ARCHIVE = Path(__file__).resolve().parents[1] / "data/archive/best_track"


@pytest.fixture
def ctx():
    """A tool context whose client reads the archived files and nothing else."""
    index = json.loads((ARCHIVE / "index.json").read_text())
    bodies = {e["url"]: ARCHIVE / e["response"]["body_file"] for e in index["entries"]}

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=bodies[str(request.url)].read_bytes())

    client = NHCClient()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    return SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"nhc_client": client}))


async def search(ctx, basin: Basin) -> set[str]:
    text = await nhc_search_storms(ctx, basin=basin, year=2015, limit=100, response_format="json")
    return {storm["id"][:2] for storm in json.loads(text)["storms"]}


@pytest.mark.asyncio
async def test_central_pacific_search_returns_only_central_pacific_storms(ctx):
    """A search with basin='cp' for 2015 (Halola, Kilo and seven others) must not list EP storms."""
    assert await search(ctx, Basin.CP) == {"CP"}


@pytest.mark.asyncio
async def test_east_pacific_search_returns_only_east_pacific_storms(ctx):
    """The other direction: basin='ep' for 2015 must not list CP storms."""
    assert await search(ctx, Basin.EP) == {"EP"}


@pytest.mark.asyncio
async def test_best_track_of_a_central_pacific_storm(ctx):
    """CP022000 is Wene: the track starts on 16 August 2000 and has six points."""
    track = json.loads(await nhc_get_best_track(ctx, storm_id="CP022000", response_format="json"))
    assert track["count"] == 6 and track["track_points"][0]["datetime"].startswith("20000816")


@pytest.mark.asyncio
async def test_best_track_does_not_take_the_storm_of_the_other_basin(ctx):
    """Iniki is EP181992. CP181992 does not exist and must not return Iniki."""
    text = await nhc_get_best_track(ctx, storm_id="CP181992", response_format="json")
    assert "No best track data found" in text and "track_points" not in text
