"""Tools: nhc_get_forecast_track, nhc_get_storm_watches_warnings."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations

from ..advisory import (
    Advisory,
    advisory_lines,
    assess,
    differ,
    first_of,
    from_file,
    iso,
    later_in_file,
    limit_of,
    limit_reason,
    plain_number,
    read_local,
    show,
    supersede,
)
from ..client import NHCClient
from ..server import mcp
from ..statements import BASIN_NAMES
from ..utils import (
    basin_words,
    build_track_geojson,
    dump_json,
    format_tabular_data,
    get_arcgis_layer_id,
    handle_nhc_error,
    parse_storm_id,
)


# Entries of the active-storms file that name the advisory of each product. An intermediate
# advisory (13A) renews the track files, but not the forecast advisory (13).
_TRACK_ENTRIES = ("forecastTrack", "publicAdvisory", "forecastAdvisory")
_WATCH_ENTRIES = ("publicAdvisory", "forecastAdvisory")


def _get_client(ctx: Context) -> NHCClient:
    return ctx.request_context.lifespan_context["nhc_client"]


def _pressure(value: object) -> object:
    """A pressure of the map service. It has 9999 where it has no pressure; that is missing."""
    try:
        return None if float(value) == 9999 else value
    except (TypeError, ValueError):
        return value


async def _find_active(client: NHCClient, storm_id: str) -> dict | None:
    """The entry of the active-storms file for a storm ID (e.g. 'AL052024')."""
    for storm in await client.get_active_storms():
        # NHC CurrentStorms.json uses "id" field like "al052024"
        if str(storm.get("id") or "").upper() == storm_id.strip().upper():
            return storm
    return None


def _attributes_of(data: dict, storm_id: str) -> tuple[list[dict], str]:
    """The features of a layer that belong to the storm, and the name of another storm in it.

    The map service reuses its slots. A slot can still hold an earlier storm, which must not
    be returned for the one that was asked for. Each feature names its storm by basin and number.
    """
    basin, number, _ = parse_storm_id(storm_id)
    mine, other = [], ""
    for feature in data.get("features", []):
        attrs = feature.get("attributes") or {}
        try:
            named = (str(attrs["basin"]).lower(), int(float(attrs["stormnum"])))
        except (KeyError, TypeError, ValueError):
            named = (basin, number)  # not named: nothing speaks against it
        if named == (basin, number):
            mine.append(feature)
        else:
            other = f"{named[0].upper()}{named[1]:02d} ({attrs.get('stormname')})"
    return mine, other


def _shown_advisories(rows: list[dict]) -> list[Advisory]:
    """The different advisories of the rows of a layer, the doubtful and the oldest first."""
    found = {
        Advisory(plain_number(r["advisnum"]), read_local(r["advdate"])) for r in rows
    }
    start = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(found, key=lambda a: (a.issued or start, a.number or ""))


def _not_active(client: NHCClient, storm_id: str, advice: str) -> str:
    basin = basin_words(storm_id)
    return (
        f"Storm '{storm_id}' not found among active storms.\n\n"
        f"{f'Basin of the identifier: {basin}. ' if basin else ''}"
        f"Retrieved: {show(client.now())}.\n\n{advice}"
    )


def _live_metadata(
    storm_id: str,
    storm: dict,
    shown_all: list[Advisory],
    now: datetime,
    entries: tuple[str, ...],
    watches: int | None = None,
) -> dict:
    """Advisory, age and sources of a map-service response about one storm.

    Args:
        storm_id: The identifier that was asked for.
        storm: Its entry in the active-storms file.
        shown_all: The advisories of the map service's values, the oldest first. Normally one;
            none if the layer is empty. Then the advisory of the active-storms file is
            described instead.
        now: Time of retrieval.
        entries: The entries of the active-storms file to compare with, in order of
            preference. NHC names the advisory of each product in its own entry.
        watches: Number of watch/warning segments, for the watches tool only.
    """
    named = storm.get("windWatchesWarnings") is not None
    limit = limit_of(named or bool(watches))
    entry, listed = first_of(storm, *entries)
    shown = shown_all[0] if shown_all else None
    described = shown or listed or Advisory(None, None)
    block, statements = assess(described, now, limit)
    if shown is None and listed is not None:
        statements.insert(
            0,
            "Number and issue time are those of NHC's active-storms file; the map service "
            "has no data for this storm.",
        )
    if watches and block["status"] == "may_be_superseded":
        statements.append("Watches and warnings may have changed or ended since then.")
    conflict = bool(shown and listed and differ(shown, listed))
    if conflict:
        statements.append(
            f"The two sources disagree: the map service has {shown.words()}, NHC's "
            f"active-storms file has {listed.words()}."
        )
    if len(shown_all) > 1:
        conflict = True
        statements.append(
            "The map service mixes advisories in this layer: "
            f"{', '.join(a.words() for a in shown_all)}. The oldest is described here."
        )
    later = later_in_file(described, storm)
    if later and block["status"] != "age_unknown":
        if block["status"] == "within_limit" or later != listed:
            statements.append(
                f"NHC's active-storms file already lists {later.words()}, so this one may "
                "have been superseded."
            )
        supersede(block)
    if watches is not None and bool(watches) != named:
        conflict = True
        statements.append(
            "The two sources disagree on watches and warnings: the map service gives "
            f"{watches or 'none'}, NHC's active-storms file names "
            f"{_watch_entry(storm) if named else 'none'} for this storm."
        )
    sources = {}
    if shown:
        sources["map_service"] = shown.as_dict()
    if listed:
        sources["active_storms_file"] = {**listed.as_dict(), "entry": entry}
    code = storm_id.strip().upper()[:2]
    return {
        "basin": code,
        "basin_name": BASIN_NAMES.get(code),
        "retrieved_at": iso(now),
        "advisory": block,
        "sources": sources,
        "sources_disagree": conflict,
        "statements": statements,
        "age_limit": limit_reason(limit),
    }


def _watch_entry(storm: dict) -> str:
    """How the active-storms file names the watches, with the advisory that they belong to."""
    found = from_file(storm.get("windWatchesWarnings"))
    return f"some, from {found.words()}," if found else "some"


def _live_lines(meta: dict, now: datetime) -> tuple[list[str], list[str]]:
    """The metadata of a live response for markdown: header lines and statements."""
    head = [
        *advisory_lines(meta["advisory"], now),
        f"Retrieved: {show(now)}",
        f"Basin: {meta['basin']} ({meta['basin_name']})",
    ]
    return head, [f"- {s}" for s in (*meta["statements"], meta["age_limit"])]


def _no_slot(storm_id: str) -> str:
    return (
        f"Storm {storm_id} is in NHC's active-storms file, but the file gives no slot "
        "(binNumber) of the map service for it, so the map service cannot be asked."
    )


def _other_storm(other: str) -> str:
    return f"The map service still has another storm in this slot: {other}."


def _empty_layer(meta: dict, now: datetime, text: str) -> str:
    """A response without map-service data: the text, and what the active-storms file says."""
    head, notes = _live_lines(meta, now)
    number = meta["advisory"]["number"] or "not given"
    lines = " | ".join(f"**{x}**" for x in (f"Advisory: {number}", *head))
    return "\n".join([text, "", lines, "", *notes])


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
)
async def nhc_get_forecast_track(
    ctx: Context,
    storm_id: str,
    response_format: Literal["markdown", "json", "geojson"] = "markdown",
) -> str:
    """Get the official NHC 5-day forecast track positions for an active storm.

    Retrieves forecast point data from the NHC ArcGIS MapServer including
    position (lat/lon), forecast time, maximum winds, development type,
    and Saffir-Simpson category for each forecast period (12h, 24h, etc.).

    Note: This only works for currently active storms. Use nhc_get_active_storms
    first to see available storms and their IDs.

    The response gives the advisory number, issue time, and age at retrieval. Read its
    statements: they say when the advisory may have been superseded, when its age is
    unknown, and when NHC's two sources disagree.

    Args:
        storm_id: NHC storm identifier (e.g., 'AL052024', 'EP042023').
        response_format: Output format — 'markdown' (default), 'json', or
            'geojson' (a FeatureCollection: a LineString for the forecast
            track plus a Point per forecast period, coordinates [lon, lat]).
    """
    try:
        client = _get_client(ctx)

        # Resolve storm_id to binNumber via active storms
        storm = await _find_active(client, storm_id)
        if storm is None:
            return _not_active(
                client,
                storm_id,
                "Use nhc_get_active_storms to see currently active cyclones. "
                "For historical storms, use nhc_get_best_track instead.",
            )
        bin_number = storm.get("binNumber")
        if not bin_number:
            now = client.now()
            meta = _live_metadata(storm_id, storm, [], now, _TRACK_ENTRIES)
            return _empty_layer(meta, now, _no_slot(storm_id))

        # Query Forecast Points layer
        layer_id = get_arcgis_layer_id(bin_number, "forecast_points")
        data = await client.query_arcgis_layer(layer_id)
        now = client.now()

        features, other = _attributes_of(data, storm_id)
        if not features:
            meta = _live_metadata(storm_id, storm, [], now, _TRACK_ENTRIES)
            return _empty_layer(
                meta,
                now,
                f"No forecast data available for storm {storm_id} (bin {bin_number}). "
                + (_other_storm(other) if other else "It may be in preparation."),
            )

        rows = []
        for feat in features:
            attrs = feat.get("attributes", {})
            geom = feat.get("geometry") or {}
            row = {
                "stormname": attrs.get("stormname", ""),
                "tau": attrs.get("tau", ""),
                "datelbl": attrs.get("datelbl", ""),
                "lat": geom.get("y", attrs.get("lat", "")),
                "lon": geom.get("x", attrs.get("lon", "")),
                "maxwind": attrs.get("maxwind", ""),
                "gust": attrs.get("gust", ""),
                "mslp": _pressure(attrs.get("mslp", "")),
                "tcdvlp": attrs.get("tcdvlp", ""),
                "ssnum": attrs.get("ssnum", ""),
                "dvlbl": attrs.get("dvlbl", ""),
                "advdate": attrs.get("advdate", ""),
                "advisnum": attrs.get("advisnum", ""),
            }
            rows.append(row)

        # Sort by forecast tau (hour)
        rows.sort(key=lambda r: int(r["tau"]) if str(r["tau"]).isdigit() else 0)

        meta = _live_metadata(
            storm_id, storm, _shown_advisories(rows), now, _TRACK_ENTRIES
        )
        absent = sum(r["mslp"] in (None, "") for r in rows)
        meta["missing_values"] = {"points": len(rows), "mslp": absent}
        if absent:
            meta["statements"].append(
                f"Pressure (mslp) is missing at {absent} of {len(rows)} forecast points: "
                "the map service has 9999, which cannot be a pressure in mb, or no value there."
            )

        if response_format == "json":
            return dump_json(
                {
                    "storm_id": storm_id,
                    "bin_number": bin_number,
                    "forecast_points": rows,
                    "retrieved_at": iso(now),
                    "metadata": meta,
                }
            )

        if response_format == "geojson":
            collection = build_track_geojson(
                rows,
                line_properties={
                    "storm_id": storm_id,
                    "stormname": rows[0].get("stormname", ""),
                    "track_type": "forecast_track",
                    "advisory": rows[0].get("advisnum", ""),
                },
                point_property_keys=[
                    "tau",
                    "datelbl",
                    "maxwind",
                    "gust",
                    "mslp",
                    "tcdvlp",
                    "ssnum",
                ],
            )
            return dump_json({**collection, "metadata": meta})

        head, notes = _live_lines(meta, now)

        metadata = [
            f"Storm: {storm_id}",
            f"Advisory: {rows[0].get('advisnum', 'N/A')}",
            f"Date: {rows[0].get('advdate', 'N/A')}",
            *head,
        ]

        columns = [
            ("tau", "Tau (hr)"),
            ("datelbl", "Valid Time"),
            ("lat", "Lat"),
            ("lon", "Lon"),
            ("maxwind", "Max Wind (kt)"),
            ("gust", "Gust (kt)"),
            ("tcdvlp", "Type"),
            ("ssnum", "SS Cat"),
        ]

        return format_tabular_data(
            data=rows,
            columns=columns,
            title=f"Forecast Track — {rows[0].get('stormname', storm_id)}",
            metadata_lines=metadata,
            count_label="forecast points",
            notes=notes,
        )

    except Exception as e:
        return handle_nhc_error(e, "fetching forecast track")


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
)
async def nhc_get_storm_watches_warnings(
    ctx: Context,
    storm_id: str,
    response_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """Get active watches and warnings for an active tropical cyclone.

    Returns coastal watch/warning segments (Hurricane Warning, Tropical Storm
    Watch, etc.) from the NHC ArcGIS MapServer.

    Note: This only works for currently active storms with watches/warnings in
    effect. Use nhc_get_active_storms first to see available storms.

    The response gives the advisory number, issue time, and age at retrieval. Read its
    statements before using a watch or warning: the map service can lag behind NHC.

    Args:
        storm_id: NHC storm identifier (e.g., 'AL052024').
        response_format: Output format — 'markdown' (default) or 'json'.
    """
    try:
        client = _get_client(ctx)

        storm = await _find_active(client, storm_id)
        if storm is None:
            return _not_active(
                client,
                storm_id,
                "Use nhc_get_active_storms to see currently active cyclones.",
            )
        bin_number = storm.get("binNumber")
        if not bin_number:
            now = client.now()
            meta = _live_metadata(storm_id, storm, [], now, _WATCH_ENTRIES)
            return _empty_layer(meta, now, _no_slot(storm_id))

        layer_id = get_arcgis_layer_id(bin_number, "watch_warning")
        data = await client.query_arcgis_layer(layer_id)
        now = client.now()

        features, other = _attributes_of(data, storm_id)
        if not features:
            meta = _live_metadata(storm_id, storm, [], now, _WATCH_ENTRIES, watches=0)
            sure = meta["advisory"]["status"] == "within_limit"
            if sure and not meta["sources_disagree"] and not other:
                text = (
                    f"No watches or warnings currently in effect for storm {storm_id}."
                    "\n\nWatches/warnings may not yet be issued, or the storm may be "
                    "too weak or too far from land."
                )
            else:  # the empty layer says nothing certain then, and no reason is guessed
                text = (
                    f"No watches or warnings in the map service for storm {storm_id}. "
                    "This does not mean that there are none: read NHC's public advisory."
                )
                if other:
                    text += f" {_other_storm(other)}"
            return _empty_layer(meta, now, text)

        rows = []
        for feat in features:
            attrs = feat.get("attributes", {})
            row = {
                "stormname": attrs.get("stormname", ""),
                "tcww": attrs.get("tcww", ""),
                "basin": attrs.get("basin", ""),
                "advdate": attrs.get("advdate", ""),
                "advisnum": attrs.get("advisnum", ""),
            }
            rows.append(row)

        meta = _live_metadata(
            storm_id,
            storm,
            _shown_advisories(rows),
            now,
            _WATCH_ENTRIES,
            watches=len(rows),
        )

        if response_format == "json":
            return dump_json(
                {
                    "storm_id": storm_id,
                    "bin_number": bin_number,
                    "watches_warnings": rows,
                    "retrieved_at": iso(now),
                    "metadata": meta,
                }
            )

        storm_name = rows[0].get("stormname", storm_id) if rows else storm_id
        head, notes = _live_lines(meta, now)
        metadata = [
            f"Storm: {storm_id}",
            f"Advisory: {rows[0].get('advisnum', 'N/A')}",
            *head,
        ]

        columns = [
            ("tcww", "Watch/Warning Type"),
            ("stormname", "Storm"),
            ("basin", "Basin"),
            ("advdate", "Advisory Date"),
            ("advisnum", "Advisory #"),
        ]

        return format_tabular_data(
            data=rows,
            columns=columns,
            title=f"Watches & Warnings — {storm_name}",
            metadata_lines=metadata,
            count_label="watch/warning segments",
            notes=notes,
        )

    except Exception as e:
        return handle_nhc_error(e, "fetching watches/warnings")
