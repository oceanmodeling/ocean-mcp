"""Tools: nhc_get_best_track, nhc_search_storms."""

from __future__ import annotations

import asyncio
from typing import Literal

import httpx

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations

from ..advisory import iso, show
from ..client import ATCF_BDECK_URL, NHCClient
from ..models import Basin, classify_wind_speed
from ..server import mcp
from ..statements import (
    ATCF_NOTICE,
    ATCF_README,
    BASIN_NAMES,
    DATA_PAGE,
    DECK_FORMAT,
    FORMAT_DESCRIPTION,
    GLOSSARY,
    RADII_FIELDS,
    UNITS,
    WIND_DEFINITION,
    archive_statements,
    archive_status,
    identifier_meaning,
    wind_precision_of_files,
    working_track_statements,
)
from ..utils import (
    SYNOPTIC_TIMES,
    basin_words,
    build_track_geojson,
    dump_json,
    format_tabular_data,
    handle_nhc_error,
    missing_values,
    one_per_time,
    parse_atcf_bdeck,
    parse_hurdat2,
    parse_storm_id,
)


def _get_client(ctx: Context) -> NHCClient:
    return ctx.request_context.lifespan_context["nhc_client"]


_FILE_OF = {
    "al": "Atlantic",
    "ep": "Northeast and North Central Pacific",
    "cp": "Northeast and North Central Pacific",
}


def _markdown_cells(point: dict, basin: str) -> dict:
    """The cells of a track point that are not simply one of its values."""

    def shown(value: int | None) -> str:
        return "missing" if value is None else str(value)

    def quadrants(values: list[int | None]) -> str:
        if all(v is None for v in values):
            return "missing"
        return "/".join(shown(v) for v in values)

    identifier = point["record_id"]
    return {
        "_record": f"{identifier} ({identifier_meaning(basin, identifier)})"
        if identifier
        else "",
        "_synoptic": "yes" if point["synoptic_time"] else "no",
        **{f"_{f[6:8]}": quadrants(point[f]) for f in RADII_FIELDS},
        "_rmw": shown(point["radius_max_wind"]),
    }


def _missing_table(missing: dict) -> list[str]:
    """The counts of missing values as a markdown table."""
    lines = ["| Field | Missing | Points |", "| --- | --- | --- |"]
    for field, count in missing.items():
        if field != "points":
            text = "/".join(map(str, count)) if isinstance(count, list) else count
            lines.append(f"| {field} | {text} | {missing['points']} |")
    return lines


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
)
async def nhc_get_best_track(
    ctx: Context,
    storm_id: str,
    response_format: Literal["markdown", "json", "geojson"] = "markdown",
) -> str:
    """Get best track (observed path) data for a tropical cyclone.

    For recent storms (current/previous year), retrieves from ATCF B-deck files.
    For historical storms, retrieves from the HURDAT2 archive (Atlantic from 1851,
    Northeast and North Central Pacific from 1949).

    The response states the units, the definition of the wind, the source file and its
    status, the number of missing values, and what a missing landfall label means.

    Args:
        storm_id: NHC storm identifier (e.g., 'AL092005' for Katrina, 'AL042024').
        response_format: Output format — 'markdown' (default), 'json', or
            'geojson' (a FeatureCollection: a LineString for the track plus a
            Point per fix, coordinates [lon, lat], for mapping).
    """
    try:
        client = _get_client(ctx)
        basin, number, year = parse_storm_id(storm_id)
        storm_id = storm_id.strip().upper()

        current_year = client.now().year
        track_points: list[dict] = []
        source = ""
        source_url = ""
        retrieved = None
        unread = ""  # why the working track could not be read, if so
        trackless = (
            None  # entry of the best-track file for this storm, if it has no points
        )

        # Try ATCF B-deck for recent storms
        if year >= current_year - 1:
            try:
                text = await client.get_best_track_atcf(basin, number, year)
                track_points = parse_atcf_bdeck(text)
                if not track_points:
                    unread = "the file has no usable line"
                source = "ATCF B-deck"
                source_url = ATCF_BDECK_URL.format(
                    basin=basin, number=number, year=year
                )
                retrieved = client.now()
            except httpx.HTTPStatusError as e1:
                # Fall through to HURDAT2. 404 means that there is no working track.
                if e1.response.status_code != 404:
                    unread = f"HTTP {e1.response.status_code}"
            except Exception as e1:
                unread = type(e1).__name__

        # Fall back to HURDAT2 for historical storms or if ATCF failed
        if not track_points:
            try:
                text = await client.get_hurdat2(basin)
                all_storms = parse_hurdat2(text)
                for storm in all_storms:
                    if storm["id"] == storm_id:
                        # Convert HURDAT2 track points to common format
                        for pt in storm["track"]:
                            track_points.append(
                                {
                                    "datetime": f"{pt['date']} {pt['time']} UTC",
                                    "lat": pt["lat"],
                                    "lon": pt["lon"],
                                    "max_wind": pt["max_wind"],
                                    "min_pressure": pt["min_pressure"],
                                    "status": pt["status"],
                                    "record_id": pt["record_id"] or None,
                                    "synoptic_time": pt["time"] in SYNOPTIC_TIMES,
                                    **{f: pt[f] for f in RADII_FIELDS},
                                    "radius_max_wind": pt["radius_max_wind"],
                                }
                            )
                        source = "HURDAT2"
                        source_url, retrieved = client.hurdat2_source(basin)
                        trackless = None if track_points else storm
                        break
            except Exception as e2:
                return handle_nhc_error(
                    e2,
                    f"fetching best track for {storm_id}",
                )

        if not track_points:
            searched = client.hurdat2_source(basin)[0].rsplit("/", 1)[1]
            if year >= current_year - 1:
                searched = f"b{storm_id.lower()}.dat (working track), {searched}"
            doubt = (
                f"The working track of this storm could not be read ({unread}), so it may "
                "exist all the same. Please try again.\n\n"
                if unread
                else ""
            )
            if trackless:
                return (
                    f"The best track of storm {storm_id} is unknown to this tool.\n\n"
                    f"{doubt}"
                    f"NHC's best-track file lists the storm ({trackless['name']}), but no track "
                    "point could be read. Its header line gives the number of points as "
                    f"{trackless['num_entries']}. Basin of the identifier: "
                    f"{basin_words(storm_id)}. Searched: {searched}. "
                    f"See {source_url}."
                )
            return (
                f"No best track data found for storm {storm_id}.\n\n"
                f"{doubt}"
                f"Basin of the identifier: {basin_words(storm_id)}. Searched: {searched}.\n\n"
                "Possible reasons:\n"
                "- The storm ID may be incorrect (format: AL092005)\n"
                "- ATCF B-deck files are only available for recent storms\n"
                "- HURDAT2 covers the Atlantic from 1851 and the Northeast and North "
                "Central Pacific from 1949\n\n"
                "Use nhc_search_storms to find valid storm IDs."
            )

        # Enrich with classification
        for pt in track_points:
            wind = pt.get("max_wind")
            if wind is not None:
                pt["category"] = classify_wind_speed(wind)
            else:
                pt["category"] = ""

        code = basin.upper()
        if source == "HURDAT2":
            missing = missing_values(track_points)
            statements = archive_statements(code, year, missing)
            documents = {
                "format_description": FORMAT_DESCRIPTION[code],
                "data_page": DATA_PAGE,
            }
        else:
            distinct = one_per_time(track_points)
            missing = missing_values(distinct)
            statements = working_track_statements(len(track_points), len(distinct))
            documents = {
                "readme": ATCF_README,
                "notice": ATCF_NOTICE,
                "glossary": GLOSSARY,
                "format_text": DECK_FORMAT,
            }
        used = sorted({p["record_id"] for p in track_points if p["record_id"]})
        meta = {
            "basin": code,
            "basin_name": BASIN_NAMES[code],
            "source_file": source_url.rsplit("/", 1)[1],
            "source_url": source_url,
            "retrieved_at": iso(retrieved),
            "units": UNITS,
            "wind_radii_order": "NE, SE, SW, NW; also in missing_values",
            **statements,
            "record_identifiers": {i: identifier_meaning(code, i) for i in used},
            "missing_values": missing,
            "documents": documents,
        }

        if response_format == "json":
            return dump_json(
                {
                    "storm_id": storm_id,
                    "source": source,
                    "track_points": track_points,
                    "count": len(track_points),
                    "retrieved_at": iso(retrieved),
                    "metadata": meta,
                }
            )

        if response_format == "geojson":
            collection = build_track_geojson(
                track_points,
                line_properties={
                    "storm_id": storm_id,
                    "source": source,
                    "track_type": "best_track",
                },
                point_property_keys=[
                    "datetime",
                    "max_wind",
                    "min_pressure",
                    "status",
                    "category",
                    "record_id",
                    "synoptic_time",
                    *RADII_FIELDS,
                    "radius_max_wind",
                ],
            )
            return dump_json({**collection, "metadata": meta})

        columns = [
            ("datetime", "Date/Time"),
            ("lat", "Lat"),
            ("lon", "Lon"),
            ("max_wind", "Wind (kt)"),
            ("min_pressure", "Pressure (mb)"),
            ("status", "Status"),
            ("category", "Category"),
            ("_record", "Record"),
            ("_synoptic", "Synoptic"),
            ("_34", "34 kt radii (n mi)"),
            ("_50", "50 kt radii (n mi)"),
            ("_64", "64 kt radii (n mi)"),
            ("_rmw", "RMW (n mi)"),
        ]
        rows = [{**pt, **_markdown_cells(pt, code)} for pt in track_points]

        return format_tabular_data(
            data=rows,
            columns=columns,
            title=f"Best Track — {storm_id}",
            metadata_lines=[
                f"Source: {source}",
                f"Points: {len(track_points)}",
                f"Basin: {code} ({BASIN_NAMES[code]})",
                f"File: {meta['source_file']}",
                f"Retrieved: {show(retrieved)}",
            ],
            count_label="track points",
            notes=[
                *(f"- {text}" for text in statements.values()),
                "- Times are UTC. Synoptic: 00, 06, 12 or 18 UTC. Wind radii: NE/SE/SW/NW, "
                "or one word if all four are missing.",
                *(f"- {name}: {url}" for name, url in documents.items()),
                "",
                *_missing_table(missing),
            ],
        )

    except ValueError as e:
        return handle_nhc_error(e, "parsing storm ID")
    except Exception as e:
        return handle_nhc_error(e, f"fetching best track for {storm_id}")


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
)
async def nhc_search_storms(
    ctx: Context,
    name: str | None = None,
    year: int | None = None,
    basin: Basin | None = None,
    min_wind: int | None = None,
    limit: int = 50,
    response_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """Search historical tropical cyclones in the HURDAT2 database.

    Searches the Atlantic (from 1851) and the Northeast and North Central Pacific
    (from 1949) hurricane databases. Filter by storm name, year, basin, and/or minimum
    wind speed. The basin is that of the storm's identifier. Peak wind and minimum
    pressure come with the number of track points used and left out as missing.

    Args:
        name: Storm name to search for (case-insensitive, partial match). E.g., 'katrina'.
        year: Filter by year (e.g., 2005).
        basin: Filter by basin — 'al' (Atlantic), 'ep' (East Pacific), 'cp' (Central Pacific).
        min_wind: Minimum peak wind speed in knots (e.g., 64 for hurricanes, 96 for major).
        limit: Maximum number of results to return (default 50).
        response_format: Output format — 'markdown' (default) or 'json'.
    """
    try:
        client = _get_client(ctx)

        if not any([name, year, basin, min_wind]):
            return (
                "Please provide at least one search filter:\n"
                "- `name`: Storm name (e.g., 'katrina')\n"
                "- `year`: Season year (e.g., 2005)\n"
                "- `basin`: 'al' (Atlantic), 'ep' (Northeast Pacific) or "
                "'cp' (North Central Pacific)\n"
                "- `min_wind`: Minimum peak wind in knots (64 = hurricane)\n\n"
                "Example: nhc_search_storms(name='katrina', basin='al')"
            )

        # Determine which basins to search
        if basin:
            basins_to_search = [basin.value]
        else:
            basins_to_search = ["al", "ep"]  # the "ep" file also has the CP storms

        all_results: list[dict] = []
        unread: dict[str, BaseException] = {}  # best-track files that could not be read
        trackless: list[
            str
        ] = []  # matching storms of which no track point could be read

        # At the same time: if NHC cannot be reached, the wait is that of one file, not of two
        texts = await asyncio.gather(
            *(client.get_hurdat2(b) for b in basins_to_search), return_exceptions=True
        )
        for b, text in zip(basins_to_search, texts):
            if isinstance(text, BaseException):
                unread[_FILE_OF[b]] = text
                continue
            storms = parse_hurdat2(text)

            for storm in storms:
                # One file holds the storms of both Pacific basins
                if basin and storm["id"][:2].lower() != basin.value:
                    continue

                # Filter by year
                if year is not None:
                    storm_year = int(storm["id"][4:8])
                    if storm_year != year:
                        continue

                # Filter by name
                if name is not None:
                    if name.upper() not in storm["name"].upper():
                        continue

                if not storm["track"]:
                    trackless.append(storm["id"])

                # Compute peak wind
                peak_wind = 0
                min_pres = 9999
                winds = pressures = 0  # points with a value
                for pt in storm["track"]:
                    w = pt.get("max_wind")
                    p = pt.get("min_pressure")
                    winds += w is not None
                    pressures += p is not None
                    if w is not None and w > peak_wind:
                        peak_wind = w
                    if p is not None and 0 < p < min_pres:
                        min_pres = p

                # Filter by min_wind
                if min_wind is not None and peak_wind < min_wind:
                    continue

                storm_year = int(storm["id"][4:8])
                all_results.append(
                    {
                        "id": storm["id"],
                        "name": storm["name"],
                        "year": storm_year,
                        "basin": storm["id"][:2],
                        "peak_wind": peak_wind if peak_wind > 0 else "N/A",
                        "min_pressure": min_pres if min_pres < 9999 else "N/A",
                        "category": classify_wind_speed(peak_wind)
                        if peak_wind > 0
                        else "N/A",
                        "track_points": len(storm["track"]),
                        "basin_name": BASIN_NAMES.get(storm["id"][:2]),
                        "wind_points_used": winds,
                        "wind_points_missing": len(storm["track"]) - winds,
                        "pressure_points_used": pressures,
                        "pressure_points_missing": len(storm["track"]) - pressures,
                    }
                )

        # Sort by year descending, then peak wind descending
        all_results.sort(
            key=lambda r: (
                -(r["year"]),
                -(r["peak_wind"] if isinstance(r["peak_wind"], int) else 0),
            )
        )

        total = len(all_results)
        results = all_results[:limit]
        missing_file = (
            f"NHC's best-track file for the {' and the '.join(unread)} could not be read, so "
            "storms can be missing here."
            if unread
            else ""
        )
        unknown_track = (
            f"No track point could be read for {', '.join(trackless[:5])}"
            f"{f' and {len(trackless) - 5} more' if len(trackless) > 5 else ''}, so peak wind and "
            "minimum pressure are unknown. A search with min_wind leaves such storms out."
            if trackless
            else ""
        )
        if unread and not results:
            return handle_nhc_error(
                next(iter(unread.values())),
                "searching storms",
                " ".join(filter(None, (missing_file, unknown_track))),
            )

        if not results:
            filters = []
            if name:
                filters.append(f"name='{name}'")
            if year:
                filters.append(f"year={year}")
            if basin:
                filters.append(f"basin='{basin.value}'")
            if min_wind:
                filters.append(f"min_wind={min_wind}")
            gap = f"{unknown_track}\n\n" if trackless else ""
            return (
                f"No storms found matching filters: {', '.join(filters)}.\n\n"
                f"{gap}"
                "Try broadening your search. HURDAT2 covers:\n"
                "- Atlantic: from 1851\n"
                "- Northeast and North Central Pacific: from 1949"
            )

        found = {r["basin"] for r in all_results}  # also those beyond the limit
        files = {client.hurdat2_source(b.lower()) for b in found}
        retrieved = min(moment for _, moment in files)
        meta = {
            "source_files": sorted(url.rsplit("/", 1)[1] for url, _ in files),
            **({"incomplete": missing_file} if unread else {}),
            **({"unknown_tracks": unknown_track} if trackless else {}),
            "source_status": archive_status(found),
            "retrieved_at": iso(retrieved),
            "units": {k: UNITS[k] for k in ("max_wind", "min_pressure")},
            "max_wind_definition": WIND_DEFINITION.format(
                source="NHC's format descriptions"
            ),
            "wind_precision": wind_precision_of_files(found),
            "missing_values": "Peak wind and minimum pressure use only track points that "
            "have a value. Used and missing points are counted for each storm.",
        }

        if response_format == "json":
            return dump_json(
                {
                    "storms": results,
                    "total_matches": total,
                    "showing": len(results),
                    "retrieved_at": meta["retrieved_at"],
                    "metadata": meta,
                }
            )

        # Build filter description
        filter_parts = []
        if name:
            filter_parts.append(f"Name: {name}")
        if year:
            filter_parts.append(f"Year: {year}")
        if basin:
            filter_parts.append(f"Basin: {basin.value.upper()}")
        if min_wind:
            filter_parts.append(f"Min wind: {min_wind} kt")

        metadata = filter_parts + [f"Showing {len(results)} of {total} matches"]

        columns = [
            ("id", "Storm ID"),
            ("name", "Name"),
            ("year", "Year"),
            ("basin", "Basin"),
            ("peak_wind", "Peak Wind (kt)"),
            ("min_pressure", "Min Pressure (mb)"),
            ("category", "Category"),
            ("track_points", "Track Pts"),
            ("basin_name", "Basin name"),
            ("_wind", "Wind pts used/missing"),
            ("_pressure", "Pressure pts used/missing"),
        ]
        rows = [
            {
                **r,
                "_wind": f"{r['wind_points_used']}/{r['wind_points_missing']}",
                "_pressure": f"{r['pressure_points_used']}/{r['pressure_points_missing']}",
            }
            for r in results
        ]

        return format_tabular_data(
            data=rows,
            columns=columns,
            title="Storm Search Results",
            metadata_lines=metadata,
            count_label="storms",
            notes=[
                *([f"- {missing_file}"] if unread else []),
                *([f"- {unknown_track}"] if trackless else []),
                f"- Source: {', '.join(meta['source_files'])}. {meta['source_status']}",
                f"- Retrieved: {show(retrieved)}",
                f"- {meta['max_wind_definition']}",
                *(f"- {text}" for text in meta["wind_precision"]),
                f"- {meta['missing_values']}",
            ],
        )

    except Exception as e:
        return handle_nhc_error(e, "searching storms")
