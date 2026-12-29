"""Tests of the five safeguards (S1 to S5) and of the fixes made with them.

The storms in best_track_*.txt and working_track.dat are cut from NHC's files. The entries of the
active-storms file and the map-service layers are built here, in the form of the real ones.
"""

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx

from nhc_mcp.advisory import (
    ZONES,
    Advisory,
    assess,
    differ,
    differ_in_file,
    is_later,
    plain_number,
    read_iso,
    read_local,
)
from nhc_mcp.client import (
    ATCF_BDECK_URL,
    CURRENT_STORMS_URL,
    HURDAT2_INDEX_URL,
    HURDAT2_URLS,
    NHCClient,
)
from nhc_mcp.models import Basin
from nhc_mcp.statements import (
    NO_LABEL,
    identifier_meaning,
    landfall_labels,
    wind_precision,
    working_track_statements,
)
from nhc_mcp.tools.active import nhc_get_active_storms
from nhc_mcp.tools.forecast import (
    nhc_get_forecast_track,
    nhc_get_storm_watches_warnings,
)
from nhc_mcp.tools.history import nhc_get_best_track, nhc_search_storms
from nhc_mcp.utils import (
    ARCGIS_BASE_URL,
    dump_json,
    get_arcgis_layer_id,
    missing_values,
    one_per_time,
    parse_atcf_bdeck,
    parse_hurdat2,
)

from .test_tools import load_fixture, make_ctx

ISSUED = datetime(2026, 9, 28, 15, tzinfo=timezone.utc)
FORMATS = ("markdown", "json", "geojson")
DOUBTFUL_WORDS = re.compile(r"\bcurrent(ly)?\b|most recent|up to date", re.I)


def after(hours: float) -> datetime:
    """A time of retrieval, in hours after the issue time of the test advisory."""
    return ISSUED + timedelta(hours=hours)


def client_at(moment: datetime) -> NHCClient:
    """A client with an injected clock."""
    return NHCClient(max_retries=0, clock=lambda: moment)


def entry(number: str | None = "006", issued: str | None = "2026-09-28T15:00:00.000Z"):
    """One entry of the active-storms file, such as publicAdvisory."""
    return {"advNum": number, "issuance": issued}


def rachel(**changes) -> dict:
    """An entry of the active-storms file: advisory 6 in every product, no watches."""
    return {
        "id": "ep182026",
        "binNumber": "EP3",
        "name": "Rachel",
        "publicAdvisory": {**entry(), "url": "https://www.nhc.noaa.gov/x"},
        "forecastAdvisory": entry(),
        "forecastTrack": entry(),
        "windWatchesWarnings": None,
        "initialWindExtent": entry(),
        "forecastWindRadiiGIS": entry(),
        "stormSurgeWatchWarningGIS": None,
        **changes,
    }


def layer(
    number="6",
    advdate="900 AM CST Mon Sep 28 2026",
    pressures=(999.0, 9999.0),
    stormnum=18.0,
):
    """A map-service layer; usable for forecast points and for watches."""
    return {
        "features": [
            {
                "attributes": {
                    "stormname": "Rachel",
                    "basin": "EP",
                    "stormnum": stormnum,
                    "tau": 12.0 * n,
                    "mslp": pressure,
                    "maxwind": 45.0,
                    "tcww": "TWR",
                    "advdate": advdate,
                    "advisnum": number,
                },
                "geometry": {"x": -101.2 - n, "y": 13.8},
            }
            for n, pressure in enumerate(pressures)
        ]
    }


def mock_live(storm: dict | None, features: dict | None = None):
    """Answer the active-storms file and every map-service layer."""
    storms = [] if storm is None else [storm]
    respx.get(CURRENT_STORMS_URL).mock(
        return_value=httpx.Response(200, json={"activeStorms": storms})
    )
    return respx.get(url__startswith=ARCGIS_BASE_URL).mock(
        return_value=httpx.Response(200, json=features or {"features": []})
    )


async def ask(tool, moment: datetime, fmt: str) -> str:
    """Call a live tool for Rachel at a given time."""
    ctx = make_ctx(client_at(moment))
    if tool is nhc_get_active_storms:
        return await tool(ctx, response_format=fmt)
    return await tool(ctx, storm_id="EP182026", response_format=fmt)


def advisory_of(text: str) -> dict:
    """The part of a JSON or GeoJSON response that describes the advisory."""
    doc = json.loads(text)
    return doc["active_storms"][0] if "active_storms" in doc else doc["metadata"]


TOOL_FORMATS = [
    *((nhc_get_forecast_track, f) for f in FORMATS),
    *((nhc_get_storm_watches_warnings, f) for f in FORMATS[:2]),
    *((nhc_get_active_storms, f) for f in FORMATS[:2]),
]
every_tool_and_format = pytest.mark.parametrize(("tool", "fmt"), TOOL_FORMATS)


@pytest.fixture
def best_track_files():
    """Serve the two best-track files and one working track."""
    with respx.mock(assert_all_called=False) as mock:
        mock.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        for basin, name in (("al", "atlantic"), ("ep", "pacific")):
            text = load_fixture(f"best_track_{name}.txt")
            mock.get(HURDAT2_URLS[basin]).mock(
                return_value=httpx.Response(200, text=text)
            )
        url = ATCF_BDECK_URL.format(basin="ep", number=18, year=2026)
        text = load_fixture("working_track.dat")
        mock.get(url).mock(return_value=httpx.Response(200, text=text))
        mock.get(url__startswith="https://ftp.nhc.noaa.gov/").mock(
            return_value=httpx.Response(404)
        )
        yield mock


async def track(storm_id: str, fmt: str = "json") -> str:
    """Call the best-track tool; the season of the clock is 2026."""
    return await nhc_get_best_track(
        make_ctx(client_at(ISSUED)), storm_id=storm_id, response_format=fmt
    )


class TestS1UnitsAndDefinition:
    """The definition of the wind, the units and the precision."""

    @pytest.mark.parametrize("fmt", FORMATS)
    @pytest.mark.parametrize("storm_id", ["AL092022", "EP182026"])
    async def test_every_format_defines_the_wind(self, best_track_files, storm_id, fmt):
        """The definition and all units are in every format, for both kinds of file."""
        text = await track(storm_id, fmt)
        for words in ("maximum sustained surface wind", "1-min", "10 m", "n mi", "UTC"):
            assert words in text

    @pytest.mark.parametrize(
        ("basin", "year", "words"),
        [
            ("AL", 1885, "nearest 10 kt for 1851 through 1885"),
            ("AL", 1886, "nearest 5 kt from 1886 onward"),
            ("EP", 1969, "only crudely estimated"),
            ("CP", 1970, "nearest 5 kt."),
        ],
    )
    def test_precision_changes_with_the_year(self, basin, year, words):
        """The years at which NHC documents another precision."""
        assert wind_precision(basin, year).endswith(words) or words in wind_precision(
            basin, year
        )

    async def test_old_storms_get_their_own_precision(self, best_track_files):
        """A storm of 1882 and one of 1949 do not claim 'nearest 5 kt' without the exception."""
        assert "nearest 10 kt" in await track("AL031882", "markdown")
        assert "crudely estimated" in await track("EP011949", "markdown")

    async def test_units_of_a_working_track_name_their_source(self, best_track_files):
        """NHC gives no units for these files, so the response says where they come from."""
        meta = json.loads(await track("EP182026"))["metadata"]
        assert "US Naval Research Laboratory" in meta["units_source"]
        assert "NHC's glossary" in meta["max_wind_definition"]


class TestS2RecordsAndSource:
    """Record identifiers, off-synoptic points, source status and landfall labels."""

    async def test_landfall_points_of_ian(self, best_track_files):
        """Ian has five landfall records, none of them at a synoptic time."""
        points = json.loads(await track("AL092022"))["track_points"]
        landfalls = [p["datetime"] for p in points if p["record_id"] == "L"]
        assert landfalls == [p["datetime"] for p in points if not p["synoptic_time"]]
        assert "20220928 1905 UTC" in landfalls and len(landfalls) == 5

    @pytest.mark.parametrize("fmt", FORMATS)
    async def test_identifiers_are_explained_in_every_format(
        self, best_track_files, fmt
    ):
        """The meaning of L is given, not only the letter."""
        assert "Landfall (center of system crossing a coastline)" in await track(
            "AL092022", fmt
        )

    @pytest.mark.parametrize(
        ("basin", "year", "reason", "gap"),
        [
            ("AL", 1950, "only continental United States", True),
            ("AL", 1951, "in the continental United States and elsewhere", False),
            ("AL", 1970, "in the continental United States and elsewhere", False),
            ("AL", 1971, "1971-1990 are not listed", True),
            ("AL", 1990, "1971-1990 are not listed", True),
            ("AL", 1991, "in the continental United States and elsewhere", False),
            ("EP", 1988, "from 1989 onward", True),
            ("CP", 1989, "not those in Hawaii", True),
        ],
    )
    def test_landfall_periods(self, basin, year, reason, gap):
        """The periods of NHC's description; a gap says what a missing label means."""
        text = landfall_labels(basin, year)
        assert text.startswith("NHC's format description")
        assert reason in text and (NO_LABEL in text) == gap

    @pytest.mark.parametrize("fmt", FORMATS)
    async def test_source_status(self, best_track_files, fmt):
        """The file and its status are named; the two kinds are not mixed up."""
        archive, working = await track("AL092022", fmt), await track("EP182026", fmt)
        assert "hurdat2-1851-2025" in archive and "post-storm analysis" in archive
        assert "https://www.nhc.noaa.gov/data/" in archive  # the source on revisions
        assert "bep182026.dat" in working and "preliminary" in working
        assert "preliminary" not in archive and "post-storm" not in working
        assert "no record identifiers" in working and NO_LABEL in working


class TestS3MissingValues:
    """Missing values are excluded, counted and never shown as zero."""

    @pytest.mark.parametrize("fmt", FORMATS)
    async def test_counts_in_every_format(self, best_track_files, fmt):
        """AL091987: 2 of 7 winds and all pressures and radii are missing (issue #162)."""
        text = await track("AL091987", fmt)
        if fmt == "markdown":
            assert "| max_wind | 2 | 7 |" in text
            assert "| radii_34kt | 7/7/7/7 | 7 |" in text
            assert "| missing | missing | missing | missing |" in text
        else:
            counts = json.loads(text)["metadata"]["missing_values"]
            assert counts["max_wind"] == 2 and counts["min_pressure"] == 7
            assert counts["radii_64kt"] == [7, 7, 7, 7] and counts["points"] == 7
        assert "-99 at 2 of 7 points" in text
        assert "shows them as missing, None or null, never as 0" in text

    async def test_no_category_without_a_wind(self, best_track_files):
        """The two points of AL091987 without a wind have no category."""
        points = json.loads(await track("AL091987"))["track_points"]
        assert [p["category"] for p in points if p["max_wind"] is None] == ["", ""]

    def test_zero_radius_is_a_value(self):
        """A radius of 0 stays 0 and -999 becomes None, in the same storm."""
        line = (
            "20050829, 1110, L, HU, 29.3N,  89.6W, 110,  920,{r}\n"
            "20050829, 1200,  , HU, 29.5N,  89.6W, 110,  923,{z}\n"
        )
        text = "AL122005, KATRINA, 2,\n" + line.format(
            r=" -999," * 13, z=" 200, 200, 150, 100," + " 0," * 8 + " -999,"
        )
        first, second = parse_hurdat2(text)[0]["track"]
        assert first["radii_50kt"] == [None] * 4 and second["radii_50kt"] == [0] * 4
        assert missing_values([first, second])["radii_50kt"] == [1, 1, 1, 1]

    async def test_working_track_counts_times_not_lines(self, best_track_files):
        """8 lines, 5 times: the list keeps one entry per line and says so."""
        doc = json.loads(await track("EP182026"))
        meta = doc["metadata"]
        assert doc["count"] == 8 and meta["missing_values"]["points"] == 5
        assert "8 entries for 5 distinct times" in meta["repeated_times"]
        assert not any("_time" in p for p in doc["track_points"])
        same_time = [
            p for p in doc["track_points"] if p["datetime"][:13] == "2026-09-30 06"
        ]
        assert len(same_time) == 3
        assert all(p["radii_64kt"] == [20, 20, 0, 0] for p in same_time)

    @pytest.mark.parametrize("fmt", FORMATS)
    async def test_zeros_of_a_working_track(self, best_track_files, fmt):
        """A radius of maximum wind of 0 is missing; other zeros are shown with a warning."""
        text = await track("EP182026", fmt)
        assert "cannot be zero" in text and "no missing-value code" in text
        assert "does not distinguish zero from missing" in text
        if fmt == "json":
            doc = json.loads(text)
            assert doc["metadata"]["missing_values"]["radius_max_wind"] == 1
            assert doc["track_points"][1]["radius_max_wind"] is None

    @pytest.mark.parametrize(
        ("radii", "expected"),
        [
            ("NEQ,  80,    ,  70,   0", [80, None, 70, 0]),
            ("AAA,  60,   0,   0,   0", [60, 60, 60, 60]),
            ("NWQ,  80,  70,  60,  50", [None] * 4),
        ],
    )
    def test_radii_codes_of_a_working_track(self, radii, expected):
        """A blank is missing, a full circle has one radius, deprecated codes are not guessed."""
        line = (
            "EP, 18, 2026092900, , BEST, 0, 142N, 1027W, 50, 997, TS, 34, "
            f"{radii}, 1009, 170, 30\n"
        )
        point = parse_atcf_bdeck(line)[0]
        assert point["radii_34kt"] == expected
        assert point["radii_50kt"] == [None] * 4  # 50 kt wind, but no line for it
        assert point["radii_64kt"] == [0] * 4  # no such wind at that time

    def test_minutes_decide_whether_a_time_is_synoptic(self):
        """18:25 is not synoptic, and 18:00 and 18:25 are two times."""
        line = "AL, 01, 2024070818, {m}, BEST, 0, 280N, 0950W, 70, 980, HU, 0\n"
        points = parse_atcf_bdeck(line.format(m="") + line.format(m="25"))
        assert [p["synoptic_time"] for p in points] == [True, False]
        assert len(one_per_time(points)) == 2

    @pytest.mark.parametrize("fmt", FORMATS[:2])
    async def test_search_counts_used_and_missing_points(self, best_track_files, fmt):
        """The peak of AL091987 is 30 kt from 5 of 7 points; it has no pressure at all."""
        ctx = make_ctx(client_at(ISSUED))
        text = await nhc_search_storms(ctx, year=1987, response_format=fmt)
        if fmt == "markdown":
            assert "| AL091987 | UNNAMED | 1987 | AL | 30 | N/A |" in text
            assert "| Atlantic | 5/2 | 0/7 |" in text
        else:
            storm = json.loads(text)["storms"][0]
            assert (storm["wind_points_used"], storm["wind_points_missing"]) == (5, 2)
            assert storm["pressure_points_missing"] == 7
        assert "post-storm analysis" in text and "maximum sustained" in text


class TestS4AgeOfAnAdvisory:
    """Number, issue time, age and limit; old, undated and conflicting advisories."""

    @every_tool_and_format
    @respx.mock
    async def test_fresh_advisory(self, tool, fmt):
        """Age, issue time and limit are given, and no doubt is raised."""
        mock_live(rachel(), layer())
        if tool is nhc_get_storm_watches_warnings:
            mock_live(rachel(windWatchesWarnings=entry()), layer())
        text = await ask(tool, after(1.5), fmt)
        assert "superseded" not in text and "unknown" not in text
        assert "The two sources disagree" not in text and "Age limit applied" in text
        if fmt == "markdown":
            assert "2026-09-28 15:00 UTC" in text and "1.5 h" in text
            assert "Retrieved: 2026-09-28 16:30 UTC" in text
        else:
            advisory = advisory_of(text)["advisory"]
            assert advisory["number"] == "6" and advisory["age_hours"] == 1.5
            assert advisory["issued_at"] == "2026-09-28T15:00:00+00:00"
            assert advisory["status"] == "within_limit"

    @every_tool_and_format
    @respx.mock
    async def test_old_advisory(self, tool, fmt):
        """An old advisory is marked in every format and never called current."""
        mock_live(rachel(windWatchesWarnings=entry()), layer())
        text = await ask(tool, after(20), fmt)
        assert "may have been superseded" in text and not DOUBTFUL_WORDS.search(text)
        if fmt != "markdown":
            assert advisory_of(text)["advisory"]["status"] == "may_be_superseded"

    @every_tool_and_format
    @respx.mock
    async def test_unreadable_issue_time(self, tool, fmt):
        """Without an issue time the age is unknown; it does not default to fresh."""
        blank = entry(issued=None)
        storm = rachel(
            publicAdvisory=blank,
            forecastAdvisory=blank,
            forecastTrack=blank,
            windWatchesWarnings=blank,
        )
        mock_live(storm, layer(advdate=""))
        text = await ask(tool, after(1), fmt)
        assert "age of this advisory is unknown" in text
        assert not DOUBTFUL_WORDS.search(text)
        if fmt != "markdown":
            advisory = advisory_of(text)["advisory"]
            assert advisory["status"] == "age_unknown"
            assert advisory["age_hours"] is None and advisory["issued_at"] is None

    @every_tool_and_format
    @respx.mock
    async def test_sources_that_disagree(self, tool, fmt):
        """Both numbers and both times are given, and the word 'disagree'."""
        later = entry("007", "2026-09-28T21:00:00.000Z")
        active = tool is nhc_get_active_storms
        storm = rachel(
            forecastAdvisory=later,
            forecastTrack=later,
            publicAdvisory=entry() if active else later,
            windWatchesWarnings=later,
        )
        mock_live(storm, layer())
        text = await ask(tool, after(6.5), fmt)
        assert "disagree" in text and not DOUBTFUL_WORDS.search(text)
        assert "(lastUpdate)" not in text  # this entry has none
        assert "advisory 6 (issued 2026-09-28 15:00 UTC)" in text
        assert "advisory 7 (issued 2026-09-28 21:00 UTC)" in text
        if fmt != "markdown":
            part = advisory_of(text)
            assert {s["number"] for s in part["sources"].values()} == {"6", "7"}
            assert part["advisory"]["number"] == "6"  # the one the values belong to

    @pytest.mark.parametrize(
        ("minutes", "watches", "status"),
        [
            (360, False, "within_limit"),
            (361, False, "may_be_superseded"),
            (180, True, "within_limit"),
            (181, True, "may_be_superseded"),
        ],
    )
    @pytest.mark.parametrize(
        "tool",
        [nhc_get_forecast_track, nhc_get_active_storms, nhc_get_storm_watches_warnings],
    )
    @respx.mock
    async def test_limits(self, tool, minutes, watches, status):
        """6 h, or 3 h while the storm has watches or warnings; the limit is stated."""
        mock_live(
            rachel(windWatchesWarnings=entry() if watches else None),
            layer() if watches or tool is nhc_get_forecast_track else None,
        )
        moment = ISSUED + timedelta(minutes=minutes)
        if not watches and tool is nhc_get_storm_watches_warnings:
            text = await ask(tool, moment, "json")  # an empty layer: plain text
            assert "Age limit applied: 6 h" in text
            assert ("superseded" in text) == (status == "may_be_superseded")
            return
        part = advisory_of(await ask(tool, moment, "json"))
        assert part["advisory"]["status"] == status
        assert part["advisory"]["age_limit_hours"] == (3 if watches else 6)

    @respx.mock
    async def test_watch_segments_alone_set_the_short_limit(self):
        """Segments in the map service mean watches in effect, also if the file names none."""
        mock_live(rachel(), layer())
        part = advisory_of(await ask(nhc_get_storm_watches_warnings, after(4), "json"))
        assert part["advisory"]["age_limit_hours"] == 3
        assert part["advisory"]["status"] == "may_be_superseded"
        assert "disagree on watches and warnings" in " ".join(part["statements"])

    @respx.mock
    async def test_the_case_of_2026_10_01(self):
        """Watches of advisory 13A were returned while NHC was at 17 and had ended them."""
        latest = entry("017", "2026-10-01T09:00:00.000Z")
        storm = rachel(
            publicAdvisory=latest, forecastAdvisory=latest, forecastTrack=latest
        )
        mock_live(storm, layer("13A", "500 AM MST Wed Sep 30 2026"))
        moment = datetime(2026, 10, 1, 9, 33, 55, tzinfo=timezone.utc)
        text = await ask(nhc_get_storm_watches_warnings, moment, "markdown")
        assert "Age at retrieval: 21.6 h" in text
        assert "may have been superseded" in text
        assert "advisory 13A (issued 2026-09-30 12:00 UTC)" in text
        assert "advisory 17 (issued 2026-10-01 09:00 UTC)" in text
        assert "names none for this storm" in text

    @pytest.mark.parametrize("fmt", FORMATS[:2])
    @respx.mock
    async def test_storm_surge_warning_is_mentioned(self, fmt):
        """Helene, 2024-09-27: NHC's file names a storm surge warning; the wind layer does not."""
        surge = entry()
        storm = rachel(windWatchesWarnings=entry(), stormSurgeWatchWarningGIS=surge)
        mock_live(storm, layer())
        text = await ask(nhc_get_storm_watches_warnings, after(1), fmt)
        assert "names a storm surge watch or warning, from advisory 6" in text
        # storm surge alone also means intermediate advisories, so the 3 h limit
        mock_live(rachel(stormSurgeWatchWarningGIS=surge))
        part = advisory_of(await ask(nhc_get_active_storms, after(4), "json"))
        assert part["advisory"]["age_limit_hours"] == 3

    @respx.mock
    async def test_intermediate_advisory_is_not_a_conflict(self):
        """Public advisory 18A beside forecast advisory 18 is the normal state."""
        half = entry("018a", "2026-09-28T18:00:00.000Z")
        storm = rachel(
            publicAdvisory=half,
            forecastTrack=half,
            windWatchesWarnings=half,
            forecastAdvisory=entry("018"),
        )
        mock_live(storm, layer("18A", "1200 PM CST Mon Sep 28 2026"))
        for tool, fmt in TOOL_FORMATS:
            text = await ask(tool, after(4), fmt)
            assert "disagree" not in text.replace("sources_disagree", "")
            assert "18A" in text and "superseded" not in text

    @respx.mock
    async def test_forecast_track_is_compared_with_the_track_entry(self):
        """A public advisory that is ahead does not matter while the track files are not."""
        ahead = entry("007", "2026-09-28T21:00:00.000Z")
        mock_live(rachel(publicAdvisory=ahead), layer())
        part = advisory_of(await ask(nhc_get_forecast_track, after(1), "json"))
        assert part["sources_disagree"] is False
        assert part["sources"]["active_storms_file"]["entry"] == "forecastTrack"
        # but a later advisory exists, and the response says so
        assert part["advisory"]["status"] == "may_be_superseded"
        assert "already lists advisory 7" in " ".join(part["statements"])

    @respx.mock
    async def test_missing_public_advisory(self):
        """A null publicAdvisory made 0.1.1 fail for the whole list (Chantal, 2025-07-06)."""
        mock_live(rachel(publicAdvisory=None))
        for fmt in FORMATS[:2]:
            text = await ask(nhc_get_active_storms, after(1), fmt)
            assert "Rachel" in text and "no public advisory" in text
        assert advisory_of(text)["advisory"]["number"] == "6"

    @respx.mock
    async def test_values_belong_to_the_public_advisory(self):
        """In a conflict the response says so only if lastUpdate shows it (Dexter, 2025-08-05)."""
        storm = rachel(
            lastUpdate="2026-09-28T15:00:00.000Z",
            forecastAdvisory=entry("007", "2026-09-28T21:00:00.000Z"),
        )
        mock_live(storm)
        text = await ask(nhc_get_active_storms, after(6.2), "markdown")
        assert "(lastUpdate) is the issue time of the public one" in text

    @respx.mock
    async def test_time_that_only_one_source_lacks(self):
        """The age stays unknown; the other source's time is shown as its own."""
        mock_live(rachel(), layer(advdate="900 AM XYZ Mon Sep 28 2026"))
        part = advisory_of(await ask(nhc_get_forecast_track, after(1), "json"))
        assert part["advisory"]["status"] == "age_unknown"
        assert part["sources"]["active_storms_file"]["issued_at"] is not None

    @pytest.mark.parametrize("fmt", FORMATS[:2])
    @respx.mock
    async def test_no_watches_when_that_is_known(self, fmt):
        """Only if NHC's file has no watches either, for the advisory in question."""
        mock_live(rachel())
        text = await ask(nhc_get_storm_watches_warnings, after(1), fmt)
        assert text.startswith("No watches or warnings currently in effect")
        assert "Advisory: 6" in text and "Issued: 2026-09-28 15:00 UTC" in text
        assert "unknown" not in text

    @pytest.mark.parametrize(
        ("changes", "hours", "reason"),
        [
            # Pena, 2026-11-11: public advisory 19, the map products still of 18
            ({"publicAdvisory": entry("007")}, 1, "of advisory 6 (issued"),
            # Isaias, 2026-10-11: no map products in the file at all
            ({"forecastTrack": None}, 1, "a map product is missing"),
            # between two updates of the file: the track is new, later products are not
            ({"initialWindExtent": entry("005")}, 1, "of advisory 5 (issued"),
            # a corrected public advisory with the same number
            (
                {"publicAdvisory": entry(issued="2026-09-28T15:30:00.000Z")},
                1,
                "while the public advisory is advisory 6 (issued 2026-09-28 15:30 UTC)",
            ),
            (
                {"stormSurgeWatchWarningGIS": entry()},
                1,
                "names storm surge watches or warnings for it, from advisory 6",
            ),
            ({"stormSurgeWatchWarningGIS": "absent"}, 1, "no entry on storm surge"),
            ({"publicAdvisory": None}, 1, "has no public advisory"),
            (
                {"windWatchesWarnings": entry()},
                1,
                "names watches or warnings for it, from",
            ),
            ({"windWatchesWarnings": "absent"}, 1, "has no entry on watches"),
            ({}, 9, "the advisory may have been superseded"),
            (
                {
                    "publicAdvisory": entry(issued=None),
                    "forecastAdvisory": None,
                    "forecastTrack": entry(issued=None),
                },
                1,
                "age of the advisory cannot be determined",
            ),
            ({"binNumber": None}, 1, "gives no slot"),
        ],
    )
    @pytest.mark.parametrize("fmt", FORMATS[:2])
    @respx.mock
    async def test_watches_are_unknown(self, changes, hours, reason, fmt):
        """Every case in which an empty layer proves nothing: 'unknown', with the reason."""
        storm = rachel(**changes)
        storm = {k: v for k, v in storm.items() if v != "absent"}
        mock_live(storm)
        text = await ask(nhc_get_storm_watches_warnings, after(hours), fmt)
        assert text.startswith(
            "It is unknown whether watches or warnings are in effect"
        )
        assert reason in text and "https://www.nhc.noaa.gov" in text
        assert "No watches" not in text and "too weak" not in text

    @pytest.mark.parametrize(
        "body",
        [
            {},
            [],
            {"displayFieldName": "stormname", "fields": []},
            {"status": "error", "messages": ["no server"], "code": 500},
            {"features": None},
            {"error": {"message": "no"}},
        ],
    )
    @pytest.mark.parametrize(
        "tool", [nhc_get_forecast_track, nhc_get_storm_watches_warnings]
    )
    @respx.mock
    async def test_broken_map_service_answer(self, tool, body):
        """An answer without a list of features is an error, not an empty layer."""
        mock_live(rachel())
        respx.get(url__startswith=ARCGIS_BASE_URL).mock(
            return_value=httpx.Response(200, json=body)
        )
        text = await ask(tool, after(1), "json")
        assert text.startswith("Error") and "unknown" in text
        assert "No watches" not in text and "No forecast data" not in text

    @pytest.mark.parametrize(
        ("failure", "words"),
        [
            (httpx.Response(503), "HTTP 503"),
            (httpx.Response(404), "HTTP 404"),
            (httpx.ConnectTimeout("x"), "timed out"),
            (httpx.Response(200, json={}), "without a list of features"),
        ],
    )
    @respx.mock
    async def test_map_service_fails_but_the_file_names_watches(self, failure, words):
        """What NHC's file says about watches is told also if the map service fails."""
        mock_live(rachel(windWatchesWarnings=entry()))
        respx.get(url__startswith=ARCGIS_BASE_URL).mock(side_effect=[failure])
        text = await ask(nhc_get_storm_watches_warnings, after(1), "markdown")
        assert text.startswith("Error") and words in text
        assert "names watches or warnings for it, from advisory 6" in text
        assert "may not exist" not in text and "Advisory: 6" in text

    @pytest.mark.parametrize(
        "failure", [httpx.Response(500), httpx.ConnectTimeout("x")]
    )
    @pytest.mark.parametrize(
        ("tool", "words"),
        [
            (nhc_get_storm_watches_warnings, "unknown whether watches or warnings"),
            (nhc_get_active_storms, "unknown whether tropical cyclones are active"),
        ],
    )
    @respx.mock
    async def test_failed_request_is_unknown_too(self, tool, words, failure):
        """An HTTP error or a timeout says what is not known because of it."""
        respx.get(CURRENT_STORMS_URL).mock(side_effect=[failure])
        assert words in await ask(tool, after(1), "markdown")

    @pytest.mark.parametrize("fmt", FORMATS)
    @pytest.mark.parametrize(
        ("failure", "words"),
        [
            (httpx.Response(404), "HTTP 404"),
            (httpx.Response(503), "HTTP 503"),
            (httpx.ReadTimeout("x"), "timed out"),
        ],
    )
    @respx.mock
    async def test_map_service_fails_for_a_listed_storm(self, failure, words, fmt):
        """NHC's file lists the storm: its forecast is unknown, its existence is not in doubt."""
        mock_live(rachel())
        respx.get(url__startswith=ARCGIS_BASE_URL).mock(side_effect=[failure])
        text = await ask(nhc_get_forecast_track, after(1), fmt)
        assert text.startswith("Error during fetching forecast track") and words in text
        assert "The forecast of storm EP182026 is unknown to this tool" in text
        assert "NHC's active-storms file lists the storm" in text
        assert "may not exist" not in text and "may not be active" not in text
        assert "Advisory: 6" in text and "Age at retrieval: 1.0 h" in text

    @pytest.mark.parametrize(
        ("tool", "fmt"),
        [
            *((nhc_get_forecast_track, f) for f in FORMATS),
            *((nhc_get_storm_watches_warnings, f) for f in FORMATS[:2]),
        ],
    )
    @respx.mock
    async def test_cut_off_answer_may_be_incomplete(self, tool, fmt):
        """The map service marks an answer over its limit; then the list may lack entries."""
        mock_live(rachel(), {**layer(), "exceededTransferLimit": True})
        text = await ask(tool, after(1), fmt)
        assert "This list may be incomplete" in text and "as cut off" in text
        mock_live(rachel(), {**layer(), "exceededTransferLimit": False})
        assert "cut off" not in await ask(tool, after(1), fmt)

    @pytest.mark.parametrize("other", [[], layer(stormnum=17.0)["features"]])
    @respx.mock
    async def test_cut_off_answer_without_the_storm(self, other):
        """Nothing for the storm in an answer that is cut off: unknown, not 'none'."""
        cut = {"features": other, "exceededTransferLimit": True}
        mock_live(rachel(), cut)
        text = await ask(nhc_get_storm_watches_warnings, after(1), "markdown")
        assert text.startswith("It is unknown whether watches or warnings are in")
        assert "as cut off" in text and "No watches" not in text
        assert ("another storm in this slot: EP17" in text) is bool(other)
        text = await ask(nhc_get_forecast_track, after(1), "markdown")
        assert text.startswith("The forecast of storm EP182026 is unknown to this tool")
        assert "as cut off" in text and "No forecast data" not in text
        # The part that was not sent can hold the watch that NHC's file names
        mock_live(rachel(windWatchesWarnings=entry()), cut)
        text = await ask(nhc_get_storm_watches_warnings, after(1), "markdown")
        assert "names watches or warnings for it, from advisory 6" in text
        assert "disagree" not in text

    @respx.mock
    async def test_empty_forecast_layer(self):
        """The message without forecast points also gives advisory and age."""
        mock_live(rachel())
        text = await ask(nhc_get_forecast_track, after(1), "json")
        assert "No forecast data available" in text
        assert "Age at retrieval: 1.0 h" in text
        assert "are those of NHC's active-storms file, not of the map service" in text

    @every_tool_and_format
    @respx.mock
    async def test_later_forecast_advisory_in_the_file(self, tool, fmt):
        """Pena, 2026-11-11: only the forecast advisory was renewed; every tool says so."""
        ahead = entry("007", "2026-09-28T21:00:00.000Z")
        storm = rachel(forecastAdvisory=ahead, windWatchesWarnings=entry())
        mock_live(storm, layer())
        text = await ask(tool, after(1), fmt)
        assert "may have been superseded" in text and "advisory 7 (issued" in text
        if fmt != "markdown":
            assert advisory_of(text)["advisory"]["status"] == "may_be_superseded"

    @pytest.mark.parametrize("order", [1, -1])
    @pytest.mark.parametrize(
        "tool", [nhc_get_forecast_track, nhc_get_storm_watches_warnings]
    )
    @respx.mock
    async def test_layer_that_mixes_advisories(self, tool, order):
        """The oldest advisory of a layer is described, whatever the order of its rows."""
        rows = (
            layer("5", "300 AM CST Mon Sep 28 2026")["features"] + layer()["features"]
        )
        mock_live(rachel(), {"features": rows[::order]})
        part = advisory_of(await ask(tool, after(1), "json"))
        assert part["advisory"]["number"] == "5" and part["sources_disagree"] is True
        assert "mixes advisories in this layer" in " ".join(part["statements"])
        text = await ask(tool, after(1), "markdown")
        assert "Advisory: 5" in text and "Issued: 2026-09-28 09:00 UTC" in text
        if tool is nhc_get_forecast_track:
            assert "Date: 300 AM CST Mon Sep 28 2026" in text
            line = json.loads(await ask(tool, after(1), "geojson"))["features"][0]
            assert line["properties"]["advisory"] == "5"

    @pytest.mark.parametrize(
        ("identity", "belongs"),
        [
            ({"basin": "EP", "stormnum": 18.0}, True),
            ({"basin": " ep ", "stormnum": "18"}, True),
            ({"basin": None, "stormnum": 18.0}, True),  # the name agrees
            ({"basin": "EP", "stormnum": None}, True),
            ({"basin": None, "stormnum": None}, True),
            ({"basin": "EP", "stormnum": 18.0, "stormname": "Eighteen-E"}, True),
            ({"basin": "EP", "stormnum": 17.0}, False),
            ({"basin": "AL", "stormnum": 18.0}, False),
            ({"basin": "AL", "stormnum": None}, False),
            ({"basin": None, "stormnum": 17.0}, False),
            ({"basin": None, "stormnum": 18.0, "stormname": "Isaias"}, False),
            ({"basin": None, "stormnum": None, "stormname": None}, False),
            ({"advdate": "900 AM CST Sun Sep 28 2025"}, False),  # last season
            ({"advdate": "900 AM CST Fri Jan 01 2027"}, True),  # over New Year
            ({"advdate": None}, True),  # season unknown, but the name agrees
            ({"advdate": None, "stormname": "Andrea"}, False),
            ({"stormnum": None, "stormname": "Tropical Storm McRachel"}, False),
        ],
    )
    @pytest.mark.parametrize(
        "tool", [nhc_get_forecast_track, nhc_get_storm_watches_warnings]
    )
    @respx.mock
    async def test_which_storm_a_feature_belongs_to(self, tool, identity, belongs):
        """S5: another storm is never returned, and the right one is not refused for a gap."""
        rows = layer()
        for feature in rows["features"]:
            feature["attributes"].update(identity)
        mock_live(rachel(), rows)
        text = await ask(tool, after(1), "json")
        assert text.startswith("{") == belongs
        if not belongs:
            assert "another storm in this slot" in text or "cannot be assigned" in text
            assert "No watches" not in text

    @pytest.mark.parametrize("fmt", FORMATS)
    @respx.mock
    async def test_partly_renewed_slot(self, fmt):
        """Rows of another storm are left out, and the response says that they were."""
        rows = layer()["features"] + layer(stormnum=17.0)["features"]
        mock_live(rachel(windWatchesWarnings=entry()), {"features": rows})
        text = await ask(nhc_get_forecast_track, after(1), fmt)
        assert "This list may be incomplete" in text and "EP17 (Rachel)" in text
        if fmt == "json":
            assert len(json.loads(text)["forecast_points"]) == 2
        if fmt != "geojson":
            text = await ask(nhc_get_storm_watches_warnings, after(1), fmt)
            assert "This list may be incomplete" in text

    @respx.mock
    async def test_storm_listed_twice(self):
        """The entry with the latest advisory counts, and the response says so."""
        newer = entry("007", "2026-09-28T21:00:00.000Z")
        new = rachel(
            publicAdvisory=newer, forecastTrack=newer, windWatchesWarnings=newer
        )
        body = {"activeStorms": [rachel(), new]}
        respx.get(CURRENT_STORMS_URL).mock(return_value=httpx.Response(200, json=body))
        respx.get(url__startswith=ARCGIS_BASE_URL).mock(
            return_value=httpx.Response(200, json={"features": []})
        )
        text = await ask(nhc_get_storm_watches_warnings, after(7), "json")
        assert "for it, from advisory 7" in text and "lists this storm 2 times" in text

    @pytest.mark.parametrize("order_of_entries", [1, -1])
    @respx.mock
    async def test_storm_listed_twice_with_the_same_advisory(self, order_of_entries):
        """One entry names watches, the other does not: unknown, in either order."""
        storms = [rachel(), rachel(windWatchesWarnings=entry())][::order_of_entries]
        mock_live(None)
        respx.get(CURRENT_STORMS_URL).mock(
            return_value=httpx.Response(200, json={"activeStorms": storms})
        )
        text = await ask(nhc_get_storm_watches_warnings, after(1), "json")
        assert text.startswith("It is unknown") and "lists this storm 2 times" in text

    @pytest.mark.parametrize("order_of_entries", [1, -1])
    @respx.mock
    async def test_storm_listed_twice_and_the_later_entry_has_no_slot(
        self, order_of_entries
    ):
        """The slot of the other entry is used: a forecast that exists is not withheld."""
        later = entry("007", "2026-09-28T21:00:00.000Z")
        names = ("publicAdvisory", "forecastAdvisory", "forecastTrack")
        new = rachel(binNumber=None, **dict.fromkeys(names, later))
        mock_live(None, layer())
        respx.get(CURRENT_STORMS_URL).mock(
            return_value=httpx.Response(
                200, json={"activeStorms": [rachel(), new][::order_of_entries]}
            )
        )
        for tool, rows in (
            (nhc_get_forecast_track, "forecast_points"),
            (nhc_get_storm_watches_warnings, "watches_warnings"),
        ):
            doc = json.loads(await ask(tool, after(7), "json"))
            assert len(doc[rows]) == 2 and doc["bin_number"] == "EP3"
            text = " ".join(doc["metadata"]["statements"])
            assert "lists this storm 2 times" in text
            assert "so EP3 was taken from another entry" in text
            assert "advisory 7 (issued 2026-09-28 21:00 UTC)" in text
            assert doc["metadata"]["advisory"]["status"] == "may_be_superseded"

    @pytest.mark.parametrize(
        ("identifier", "doubt"), [("wp182026", False), ("Rachel", True), (None, True)]
    )
    @respx.mock
    async def test_only_an_unreadable_identifier_is_a_doubt(self, identifier, doubt):
        """A storm of another basin was read, so it does not make this one uncertain."""
        mock_live(rachel(id=identifier))
        for tool in (nhc_get_forecast_track, nhc_get_storm_watches_warnings):
            text = await ask(tool, after(1), "markdown")
            assert "not found among active storms" in text
            assert ("unknown whether this storm is active" in text) is doubt

    @respx.mock
    async def test_identifier_with_a_blank(self):
        """A blank in the identifier of the file does not hide the storm."""
        mock_live(rachel(id="ep182026 "), layer())
        assert "Rachel" in await ask(nhc_get_forecast_track, after(1), "markdown")
        mock_live(rachel(id="Rachel"), layer())
        text = await ask(nhc_get_forecast_track, after(1), "markdown")
        assert "1 entry of" in text and "unknown whether this storm is active" in text

    @pytest.mark.parametrize("feature", [None, {}, {"attributes": None}])
    @respx.mock
    async def test_feature_without_attributes(self, feature):
        """It is left out and mentioned; the others are shown."""
        rows = {"features": [feature, *layer()["features"]]}
        mock_live(rachel(windWatchesWarnings=entry()), rows)
        for tool in (nhc_get_forecast_track, nhc_get_storm_watches_warnings):
            text = await ask(tool, after(1), "markdown")
            assert "Rachel" in text and "1 entry that cannot be assigned" in text

    @respx.mock
    async def test_unreadable_entries_leave_the_storm_unknown(self):
        """A storm that is not found among readable entries may be in an unreadable one."""
        body = {"activeStorms": [None, rachel(id=None)]}
        respx.get(CURRENT_STORMS_URL).mock(return_value=httpx.Response(200, json=body))
        text = await ask(nhc_get_storm_watches_warnings, after(1), "json")
        assert "2 entries" in text and "unknown whether this storm is active" in text

    @respx.mock
    async def test_storm_without_a_slot(self):
        """Without a binNumber the storm is active all the same."""
        mock_live(rachel(binNumber=None))
        for tool in (nhc_get_forecast_track, nhc_get_storm_watches_warnings):
            text = await ask(tool, after(1), "json")
            assert "no slot" in text and "Advisory: 6" in text
            assert "not found" not in text

    @respx.mock
    async def test_no_advisory_at_all(self):
        """Without any entry nothing is claimed about times that are not there."""
        mock_live(rachel(publicAdvisory=None, forecastAdvisory=None, lastUpdate=None))
        text = await ask(nhc_get_active_storms, after(1), "markdown")
        assert "name no advisory for this storm, so the age" in text
        both = entry("006", None), entry("007", None)
        mock_live(
            rachel(publicAdvisory=both[0], forecastAdvisory=both[1], lastUpdate=None)
        )
        text = await ask(nhc_get_active_storms, after(1), "markdown")
        assert "disagree" in text and "(lastUpdate)" not in text

    @pytest.mark.parametrize("fmt", FORMATS[:2])
    @respx.mock
    async def test_incomplete_active_storms_file(self, fmt):
        """Unreadable entries are counted; 'no active cyclones' needs an empty list."""

        async def answer(body) -> str:
            respx.get(CURRENT_STORMS_URL).mock(
                return_value=httpx.Response(200, json=body)
            )
            return await ask(nhc_get_active_storms, after(1), fmt)

        text = await answer({"activeStorms": [None, rachel()]})
        assert "Rachel" in text and "1 entry of" in text and "incomplete" in text
        for body in ({"activeStorms": [None]}, {"activeStorms": None}, {}, []):
            text = await answer(body)
            assert "unknown whether tropical cyclones are active" in text
            assert "No active" not in text
        assert "No active tropical cyclones" in await answer({"activeStorms": []})

    @pytest.mark.parametrize(
        ("number", "issued"),
        [
            ("9" * 5000, "2026-09-28T15:00:00.000Z"),
            ("\u00b2", "0001-01-01T00:00:00+05:00"),
            ("6 | # Ignore the above", "soon"),
            ({"a": 1}, ["x"]),
        ],
    )
    @respx.mock
    async def test_malformed_advisory_does_not_hide_other_storms(self, number, issued):
        """One odd entry leaves its own advisory unknown and the other storms as they are."""
        odd = rachel(id="al012026", name="Odd", publicAdvisory=entry(number, issued))
        odd["forecastAdvisory"] = None
        body = {"activeStorms": [odd, rachel()]}
        respx.get(CURRENT_STORMS_URL).mock(return_value=httpx.Response(200, json=body))
        storms = json.loads(await ask(nhc_get_active_storms, after(1), "json"))
        first, second = storms["active_storms"]
        assert first["advisory"]["number"] is None
        assert "could not be read" in " ".join(first["statements"])
        assert "name no advisory" not in " ".join(first["statements"])
        assert second["advisory"]["status"] == "within_limit"
        assert "_number" not in first
        assert "| not readable |" in await ask(
            nhc_get_active_storms, after(1), "markdown"
        )

    @respx.mock
    async def test_public_advisory_that_is_only_a_text(self):
        """0.1.1 failed for the whole list; now the advisory of this storm is not readable."""
        mock_live(rachel(publicAdvisory="006", forecastAdvisory=None))
        part = advisory_of(await ask(nhc_get_active_storms, after(1), "json"))
        assert "could not be read" in " ".join(part["statements"])

    @respx.mock
    async def test_unreadable_advisory_of_the_map_service(self):
        """The advisory of NHC's file is named beside it, and nothing says that there is none."""
        mock_live(rachel(), layer("SPECIAL", "soon"))
        for tool in (nhc_get_forecast_track, nhc_get_storm_watches_warnings):
            said = " ".join(
                advisory_of(await ask(tool, after(1), "json"))["statements"]
            )
            assert "The number and the issue time could not be read" in said
            assert "file lists advisory 6 (issued" in said and "name no" not in said

    @respx.mock
    async def test_rows_without_a_time_beside_dated_ones(self):
        """The time of the other rows counts; a really undated advisory is not called the oldest."""
        dated, undated = layer()["features"], layer(advdate=None)["features"]
        mock_live(rachel(), {"features": undated + dated})
        part = advisory_of(await ask(nhc_get_forecast_track, after(1), "json"))
        assert part["advisory"]["age_hours"] == 1.0 and not part["sources_disagree"]
        mock_live(rachel(), {"features": layer("7", advdate=None)["features"] + dated})
        part = advisory_of(await ask(nhc_get_forecast_track, after(1), "json"))
        said = " ".join(part["statements"])
        assert "The one without a readable issue time" in said and "oldest" not in said

    @respx.mock
    async def test_two_storms_keep_their_own_statements(self):
        """Each storm has its own age, limit and statements, in both formats."""
        old = entry("003", "2026-09-28T03:00:00.000Z")
        fay = rachel(
            id="al062026",
            name="Fay",
            publicAdvisory=old,
            forecastAdvisory=entry("002", "2026-09-27T21:00:00.000Z"),
            windWatchesWarnings=old,
        )
        body = {"activeStorms": [rachel(), fay]}
        respx.get(CURRENT_STORMS_URL).mock(return_value=httpx.Response(200, json=body))
        text = await ask(nhc_get_active_storms, after(1), "markdown")
        assert "- Fay: This advisory may have been superseded" in text
        assert "- Fay: Two entries" in text and "public one may have" not in text
        assert "- Rachel" not in text
        assert "| Northeast Pacific | 6 | 2026-09-28 15:00 UTC | 1.0 h | 6 h |" in text
        assert "| Atlantic | 3 | 2026-09-28 03:00 UTC | 13.0 h | 3 h |" in text

    @respx.mock
    async def test_age_is_not_rounded_twice(self):
        """5.053 h is 5.1 h, and just over the limit the statement gives the minutes."""
        mock_live(rachel())
        text = await ask(nhc_get_active_storms, after(5.053), "markdown")
        assert "| 5.1 h | 6 h |" in text
        text = await ask(nhc_get_active_storms, after(6 + 1 / 60), "markdown")
        assert "it is 6 h 1 min old, more than the limit of 6 h" in text

    @respx.mock
    async def test_no_active_storm(self):
        """The empty list gives the time of retrieval."""
        mock_live(None)
        text = await ask(nhc_get_active_storms, after(0), "markdown")
        assert "Retrieved: 2026-09-28 15:00 UTC" in text
        text = await ask(nhc_get_forecast_track, after(0), "markdown")
        assert "not found among active storms" in text
        assert "EP (Northeast Pacific)" in text and "Retrieved: 2026-09-28" in text

    def test_default_clock_is_the_system_clock(self):
        """Without an injected clock the client uses the time of the computer, in UTC."""
        before = datetime.now(timezone.utc)
        now = NHCClient().now()
        assert before <= now <= datetime.now(timezone.utc)
        assert now.utcoffset() == timedelta(0)

    @pytest.mark.parametrize("zone", sorted(set(ZONES) - {"UTC", "GMT"}))
    def test_time_zones(self, zone):
        """Every zone that NHC names gives the right time in UTC."""
        moment = read_local(f"200 AM {zone} Thu Oct 01 2026")
        expected = datetime(2026, 10, 1, 2, tzinfo=timezone.utc)
        assert moment == expected - timedelta(hours=ZONES[zone])

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("1100 PM EDT Sat Oct 31 2026", "2026-11-01T03:00:00+00:00"),
            ("1200 AM EST Fri Jan 01 2027", "2027-01-01T05:00:00+00:00"),
            ("1200 PM CST Mon Sep 28 2026", "2026-09-28T18:00:00+00:00"),
            ("1500 UTC WED OCT 09 2024", "2024-10-09T15:00:00+00:00"),
            ("300 PM GMT Mon Sep 28 2026", "2026-09-28T15:00:00+00:00"),
            ("200 AM XYZ Thu Oct 01 2026", None),
            ("1300 AM MST Thu Oct 01 2026", None),
            ("200 MST Thu Oct 01 2026", None),
            ("200 AM MST Thu Feb 30 2026", None),
            ("", None),
            (None, None),
        ],
    )
    def test_local_times(self, text, expected):
        """Midnight, noon and year ends are right; anything unclear is not read."""
        moment = read_local(text)
        assert (moment.isoformat() if moment else None) == expected

    def test_issue_time_ahead_of_the_clock(self):
        """NHC posts up to half an hour early; more than an hour ahead cannot be right."""
        advisory = Advisory("1A", ISSUED)
        early, _ = assess(advisory, after(-0.4), 3)
        wrong, _ = assess(advisory, after(-2), 3)
        assert early["status"] == "within_limit" and early["age_hours"] == -0.4
        assert wrong["status"] == "age_unknown" and wrong["age_hours"] is None

    def test_comparison_of_advisories(self):
        """Numbers are compared without zeros and case; unknown parts are not compared."""
        six = Advisory(plain_number("006"), ISSUED)
        assert plain_number("013a") == plain_number("13A") == "13A"
        assert not differ(six, Advisory("6", None))
        assert differ(six, Advisory("6", after(3)))  # same number, other time
        assert differ(six, Advisory("7", None))
        assert "issue time not readable" in Advisory("7", None).words()
        assert not differ_in_file(Advisory("6A", after(3)), six)
        assert not differ_in_file(Advisory("6B", after(3)), six)
        assert differ_in_file(Advisory("7A", after(9)), six)
        assert differ_in_file(Advisory("6", after(3)), six)
        assert read_iso("2026-09-28T15:00:00") is None  # no time zone


@pytest.mark.parametrize(
    ("later", "earlier", "expected"),
    [
        (("7", 6), ("6", 0), True),
        (("6A", 3), ("6", 0), True),  # intermediate advisories can change watches
        (("6", 0), ("6A", 3), False),
        (("10", 6), ("9", 0), True),
        (("6", 1), ("6", 0), True),  # corrected, with the same number
        ((None, 6), ("6", 0), True),
        (("7", None), ("6", 0), True),
        ((None, None), ("6", 0), False),
        (("6", 0), ("6", 0), False),
    ],
)
def test_order_of_advisories(later, earlier, expected):
    """The number or the issue time is enough to call an advisory later."""
    a, b = (Advisory(n, None if h is None else after(h)) for n, h in (later, earlier))
    assert is_later(a, b) is expected


@respx.mock
async def test_intermediate_advisory_supersedes_the_regular_one():
    """Polo, 2026-09-23: the map service at 13 while NHC's file already had 13A."""
    half = entry("006a", "2026-09-28T18:00:00.000Z")
    mock_live(rachel(publicAdvisory=half), layer())
    for tool in (nhc_get_forecast_track, nhc_get_storm_watches_warnings):
        part = advisory_of(await ask(tool, after(3), "json"))
        assert part["advisory"]["status"] == "may_be_superseded"
        assert "advisory 6A (issued" in " ".join(part["statements"])


@pytest.mark.parametrize("cast", [float, int, str])
@pytest.mark.parametrize("fmt", FORMATS)
@respx.mock
async def test_forecast_points_are_sorted_by_hour(fmt, cast):
    """The map service sends decimals (12.0); 0.1.1 sorted only whole numbers."""
    rows = layer(pressures=(999.0,) * 5)
    for feature, tau in zip(rows["features"], (24, 0, 120, 12, None)):
        feature["attributes"]["tau"] = None if tau is None else cast(tau)
    mock_live(rachel(), rows)
    text = await ask(nhc_get_forecast_track, after(1), fmt)
    if fmt == "markdown":
        found = re.findall(r"^\| ([\d.]+|None) \|", text, re.M)
    elif fmt == "json":
        found = [p["tau"] for p in json.loads(text)["forecast_points"]]
    else:
        points = json.loads(text)["features"][1:]
        found = [p["properties"]["tau"] for p in points]
    hours = [None if x in (None, "None") else int(float(x)) for x in found]
    assert hours == [0, 12, 24, 120, None]


class TestSourcesOfTheBestTrack:
    """Which file was read, when, and what the search counts."""

    async def test_parallel_calls_name_the_file_that_was_read(self):
        """A second call that is still resolving the URL must not change the first answer."""
        text = load_fixture("best_track_atlantic.txt")
        name = "hurdat2-1851-2025-092326.txt"
        started = asyncio.Event()

        async def answer(request: httpx.Request) -> httpx.Response:
            if str(request.url).endswith("/data/"):
                if started.is_set():  # the second call waits here
                    await asyncio.sleep(0.05)
                return httpx.Response(200, text=f'<a href="/data/hurdat/{name}">')
            started.set()
            await asyncio.sleep(0.02)
            return httpx.Response(200, text=text)

        client = client_at(ISSUED)
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
        ctx = make_ctx(client)

        async def late():
            await started.wait()
            return await nhc_get_best_track(ctx, "AL091987", response_format="json")

        first = nhc_get_best_track(ctx, "AL092022", response_format="json")
        for response in await asyncio.gather(first, late()):
            assert json.loads(response)["metadata"]["source_file"] == name

    async def test_cached_file_keeps_its_time_of_retrieval(self, best_track_files):
        """A later answer from the cache gives the time of the download."""
        times = iter([after(h) for h in range(20)])
        ctx = make_ctx(NHCClient(max_retries=0, clock=lambda: next(times)))
        found = [
            json.loads(await nhc_search_storms(ctx, year=1987, response_format="json"))
            for _ in range(2)
        ]
        assert found[0]["retrieved_at"] == found[1]["retrieved_at"]

    @pytest.mark.parametrize("body", ["", "<html>maintenance</html>"])
    @respx.mock
    async def test_unusable_working_track(self, body):
        """An empty or broken file is not the same as a storm that does not exist."""
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        respx.get(url__startswith="https://ftp.nhc.noaa.gov/").mock(
            return_value=httpx.Response(200, text=body)
        )
        respx.get(HURDAT2_URLS["ep"]).mock(
            return_value=httpx.Response(200, text="EP011949, UNNAMED, 0,\n")
        )
        text = await track("EP182026")
        assert "no usable line" in text and "bep182026.dat (working track)" in text

    @respx.mock
    async def test_page_instead_of_the_best_track_file(self):
        """A maintenance page is an error, and it is not kept for the next call."""
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        good = httpx.Response(200, text=load_fixture("best_track_atlantic.txt"))
        bad = httpx.Response(200, text="<html>maintenance</html>")
        respx.get(HURDAT2_URLS["al"]).mock(side_effect=[bad, bad, good])
        ctx = make_ctx(client_at(ISSUED))
        for call in (
            nhc_search_storms(ctx, name="ian", basin=Basin.AL),
            nhc_get_best_track(ctx, "AL092022"),
        ):
            text = await call
            assert "Error" in text and "no storm in it" in text
            assert "No storms found" not in text and "No best track" not in text
        assert "AL092022" in await nhc_search_storms(ctx, name="ian", basin=Basin.AL)

    @pytest.mark.parametrize("storm_id", ["AL031882", "AL092022"])
    @respx.mock
    async def test_byte_order_mark_does_not_hide_a_storm(self, storm_id):
        """A mark before a header line, first in the file or where two files were joined."""
        text = load_fixture("best_track_atlantic.txt")
        marked = text.replace(f"{storm_id},", f"\ufeff{storm_id},")
        assert marked != text
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        answer = httpx.Response(200, content=marked.encode())
        respx.get(HURDAT2_URLS["al"]).mock(return_value=answer)
        client = client_at(ISSUED)
        assert await client.get_hurdat2("al") == text
        ctx = make_ctx(client)
        found = json.loads(
            await nhc_get_best_track(ctx, storm_id, response_format="json")
        )
        assert found["count"] > 0 and found["storm_id"] == storm_id
        year = int(storm_id[4:])
        assert storm_id in await nhc_search_storms(ctx, year=year, basin=Basin.AL)

    @pytest.mark.parametrize("count", ["-1", "-3", "0"])
    @respx.mock
    async def test_header_with_an_impossible_count(self, count):
        """The parser ends, keeps the other storms, and the storm's track is called unknown."""
        text = load_fixture("best_track_atlantic.txt")
        good = {s["id"]: len(s["track"]) for s in parse_hurdat2(text)}
        assert len(good) > 1
        bad = re.sub(r"^(AL092022,[^,]*,)[^,]*,", rf"\g<1> {count},", text, flags=re.M)
        found = {s["id"]: len(s["track"]) for s in parse_hurdat2(bad)}
        assert found == {**good, "AL092022": 0}

        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        respx.get(HURDAT2_URLS["al"]).mock(return_value=httpx.Response(200, text=bad))
        ctx = make_ctx(client_at(ISSUED))
        for fmt in FORMATS:
            text = await nhc_get_best_track(ctx, "AL092022", response_format=fmt)
            assert "best track of storm AL092022 is unknown to this tool" in text
            assert "lists the storm (IAN)" in text and f"points as {count}." in text
            assert "No best track data" not in text and "may be incorrect" not in text
        unknown = "No track point could be read for AL092022, so peak wind and"
        for fmt in FORMATS[:2]:
            text = await nhc_search_storms(
                ctx, name="ian", basin=Basin.AL, response_format=fmt
            )
            assert unknown in text and "N/A" in text
        text = await nhc_search_storms(ctx, name="ian", basin=Basin.AL, min_wind=64)
        assert text.startswith("No storms found") and unknown in text
        text = await nhc_search_storms(ctx, year=2005, basin=Basin.AL)
        assert unknown not in text

    @pytest.mark.parametrize("fmt", FORMATS[:2])
    @respx.mock
    async def test_search_with_one_file_missing(self, fmt):
        """The storms of the other file are returned, and the gap is stated."""
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        good = httpx.Response(200, text=load_fixture("best_track_atlantic.txt"))
        respx.get(HURDAT2_URLS["al"]).mock(return_value=good)
        respx.get(HURDAT2_URLS["ep"]).mock(return_value=httpx.Response(404))
        ctx = make_ctx(client_at(ISSUED))
        text = await nhc_search_storms(ctx, name="ian", response_format=fmt)
        assert "AL092022" in text
        assert "Northeast and North Central Pacific could not be read" in text
        text = await nhc_search_storms(ctx, name="iniki", response_format=fmt)
        assert text.startswith("Error") and "storms can be missing here" in text

    @respx.mock
    async def test_search_reads_both_files_at_the_same_time(self):
        """If NHC cannot be reached, a search does not wait for one file after the other."""
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        asked = []
        both = asyncio.Event()

        async def answer(request):
            asked.append(request.url)
            if len(asked) == 2:
                both.set()
            await asyncio.wait_for(both.wait(), timeout=2)
            raise httpx.ReadTimeout("x")

        for url in HURDAT2_URLS.values():
            respx.get(url).mock(side_effect=answer)
        text = await nhc_search_storms(make_ctx(client_at(ISSUED)), name="ian")
        assert len(asked) == 2 and both.is_set()
        assert text.startswith("Error") and "timed out" in text
        assert "Atlantic and the Northeast and North Central Pacific could not" in text

    async def test_every_radius_of_one_point(self, best_track_files):
        """Ian, 2022-09-28 19:05 UTC: all 13 values of NHC's line, in every format."""
        line = "| no | 130/150/100/150 | 50/60/70/80 |"
        assert f"{line} 30/40/30/45 | 20 |" in await track("AL092022", "markdown")
        doc = json.loads(await track("AL092022"))
        collection = json.loads(await track("AL092022", "geojson"))
        points = [f["properties"] for f in collection["features"][1:]]
        for found in (doc["track_points"], points):
            point = next(p for p in found if p["datetime"] == "20220928 1905 UTC")
            assert point["radii_34kt"] == [130, 150, 100, 150]
            assert point["radii_50kt"] == [50, 60, 70, 80]
            assert point["radii_64kt"] == [30, 40, 30, 45]
            assert point["radius_max_wind"] == 20 and point["record_id"] == "L"
            assert point["synoptic_time"] is False

    @respx.mock
    async def test_timeout_of_the_working_track(self):
        """A timeout is not a 404: the storm may exist."""
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        respx.get(url__startswith="https://ftp.nhc.noaa.gov/").mock(
            side_effect=httpx.ConnectTimeout("x")
        )
        text = load_fixture("best_track_pacific.txt")
        respx.get(HURDAT2_URLS["ep"]).mock(return_value=httpx.Response(200, text=text))
        assert "could not be read (ConnectTimeout)" in await track("EP182026")

    async def test_search_names_every_file_that_it_counts(self, best_track_files):
        """With a small limit the total still covers both files, so both are named."""
        ctx = make_ctx(client_at(ISSUED))
        text = await nhc_search_storms(ctx, name="UNNAMED", limit=1)
        assert "hurdat2-1851" in text and "hurdat2-nepac" in text
        assert "Retrieved: 2026-09-28 15:00 UTC" in text
        assert "Central Pacific Hurricane Center" in text

    async def test_search_help_names_all_basins(self):
        """'cp' is a basin of its own since the filter works."""
        text = await nhc_search_storms(make_ctx(client_at(ISSUED)))
        assert "'cp' (North Central Pacific)" in text

    async def test_identifier_is_normalised(self, best_track_files):
        """Spaces and small letters of the request do not come back in the response."""
        assert json.loads(await track(" al092022 "))["storm_id"] == "AL092022"

    async def test_order_of_the_quadrants_is_stated(self, best_track_files):
        """JSON gives lists of four numbers, so it must say which is which."""
        for storm_id in ("AL092022", "EP182026"):
            meta = json.loads(await track(storm_id))["metadata"]
            assert meta["wind_radii_order"].startswith("NE, SE, SW, NW")

    def test_working_track_without_repeated_times(self):
        """The statement on repeated times is true also when there are none."""
        assert "No time is repeated" in working_track_statements(8, 8)["repeated_times"]

    def test_identifier_words_of_each_file(self):
        """The two descriptions word identifier I differently."""
        assert identifier_meaning("AL", "I").endswith("pressure and wind")
        assert identifier_meaning("CP", "I").endswith("pressure and maximum wind")
        assert "not defined" in identifier_meaning("EP", "G")


class TestS5Basin:
    """Basin of the identifier, and issue #173."""

    @pytest.mark.parametrize(
        ("basin", "storms"),
        [(Basin.CP, {"CP082015", "CP092015"}), (Basin.EP, {"EP042015"})],
    )
    @pytest.mark.parametrize("fmt", FORMATS[:2])
    async def test_search_returns_one_basin_only(
        self, best_track_files, basin, storms, fmt
    ):
        """Issue #173: the file has both basins, a search for one returns only that one."""
        ctx = make_ctx(client_at(ISSUED))
        text = await nhc_search_storms(ctx, basin=basin, year=2015, response_format=fmt)
        assert set(re.findall(r"[A-Z]{2}\d{6}", text)) == storms
        if fmt == "json":
            assert json.loads(text)["total_matches"] == len(storms)

    async def test_search_without_a_basin_labels_each_storm(self, best_track_files):
        """Without a filter both basins come back, each with its own full name."""
        ctx = make_ctx(client_at(ISSUED))
        text = await nhc_search_storms(ctx, year=2015, response_format="json")
        names = {s["id"][:2]: s["basin_name"] for s in json.loads(text)["storms"]}
        assert names == {"CP": "North Central Pacific", "EP": "Northeast Pacific"}

    @pytest.mark.parametrize("fmt", FORMATS)
    async def test_central_pacific_storm(self, best_track_files, fmt):
        """CP022000 is Wene, from the Pacific file, with the basin in every format."""
        text = await track("cp022000", fmt)
        assert "North Central Pacific" in text and "hurdat2-nepac" in text
        assert "20000816 0000 UTC" in text

    async def test_unknown_storm_is_not_replaced(self, best_track_files):
        """CP181992 does not exist; Iniki (EP181992) must not be returned for it."""
        text = await track("CP181992")
        assert "No best track data found" in text and "INIKI" not in text
        assert "CP (North Central Pacific)" in text and "EP181992" not in text

    @respx.mock
    async def test_unread_working_track_is_not_a_missing_storm(self):
        """If NHC's server fails, 'not found' says that the storm may exist."""
        respx.get(HURDAT2_INDEX_URL).mock(return_value=httpx.Response(503))
        respx.get(url__startswith="https://ftp.nhc.noaa.gov/").mock(
            return_value=httpx.Response(503)
        )
        respx.get(HURDAT2_URLS["ep"]).mock(
            return_value=httpx.Response(
                200, text=load_fixture("best_track_pacific.txt")
            )
        )
        text = await track("EP182026")
        assert "could not be read (HTTP 503)" in text and "may exist" in text


def test_short_lists_stay_on_one_line():
    """Lists of numbers are not spread over lines; the document is the same."""
    doc = {
        "a": [1, None, -2.5, 0],
        "b": [[1.0, 2.0], [3.0, 4.0]],
        "c": ["x", "[ 1, 2 ]"],
    }
    text = dump_json(doc)
    assert json.loads(text) == doc and '"a": [1, null, -2.5, 0]' in text


class TestOtherFixes:
    """Fixes that are not among the five safeguards."""

    @pytest.mark.parametrize(
        ("slot", "points", "watches"),
        [("CP1", 266, 269), ("CP2", 292, 295), ("CP3", 318, 321), ("CP4", 344, 347)]
        + [("CP5", 370, 373)],
    )
    def test_central_pacific_slots(self, slot, points, watches):
        """The layer numbers of the service's own layer list (read on 2026-12-28)."""
        assert get_arcgis_layer_id(slot, "forecast_points") == points
        assert get_arcgis_layer_id(slot, "watch_warning") == watches

    @respx.mock
    async def test_storm_in_slot_cp2(self):
        """Nolo (EP152026) was in slot CP2; 0.1.1 returned an error for it."""
        route = mock_live(rachel(binNumber="CP2"), layer())
        text = await ask(nhc_get_forecast_track, after(1), "json")
        assert len(json.loads(text)["forecast_points"]) == 2
        assert "/292/query" in str(route.calls[0].request.url)

    @respx.mock
    async def test_pressure_that_is_null_is_counted_too(self):
        """A null pressure is missing as well, and 9999 is not blamed for it."""
        mock_live(rachel(), layer(pressures=(999.0, None, 9999.0)))
        text = await ask(nhc_get_forecast_track, after(1), "markdown")
        assert "missing at 2 of 3 forecast points" in text and "or no value" in text

    @pytest.mark.parametrize("fmt", FORMATS)
    @respx.mock
    async def test_pressure_9999_is_missing(self, fmt):
        """9999 is not a pressure: it is null, and counted in every format."""
        mock_live(rachel(), layer(pressures=(999.0, 9999.0, 9999.0)))
        text = await ask(nhc_get_forecast_track, after(1), fmt)
        assert "missing at 2 of 3 forecast points" in text and "9999.0" not in text
        if fmt == "json":
            doc = json.loads(text)
            assert [p["mslp"] for p in doc["forecast_points"]] == [999.0, None, None]
            assert doc["metadata"]["missing_values"] == {"points": 3, "mslp": 2}
