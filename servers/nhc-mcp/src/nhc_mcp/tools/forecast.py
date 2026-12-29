"""Tools: nhc_get_forecast_track, nhc_get_storm_watches_warnings."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

import httpx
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
    order,
    plain_number,
    read_local,
    show,
    shown_number,
    supersede,
    watches_named,
)
from ..client import NHC_SITE, NHCAPIError, NHCClient
from ..server import mcp
from ..statements import BASIN_NAMES
from ..utils import (
    basin_words,
    build_track_geojson,
    dump_json,
    entries_of,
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


def _hour(row: dict) -> float:
    """The forecast hour of a row; the map service sends it as a decimal number (12.0)."""
    try:
        return float(row["tau"])
    except (TypeError, ValueError):
        return math.inf  # unreadable: last


async def _find_active(
    client: NHCClient, storm_id: str
) -> tuple[dict | None, list[str]]:
    """The entry of the active-storms file for a storm ID (e.g. 'AL052024'), and doubts about it."""
    storms, unreadable = await client.get_storms_file()
    wanted = storm_id.strip().upper()
    # NHC CurrentStorms.json uses "id" field like "al052024"
    ids = [str(s.get("id") or "").strip().upper() for s in storms]
    found = [s for s, sid in zip(storms, ids) if sid == wanted]
    if not found:
        unreadable += sum(not re.fullmatch(r"[A-Z]{2}\d{6}", sid) for sid in ids)
        doubt = (
            f"{entries_of(unreadable)} of NHC's active-storms file could not be read, so it is "
            "unknown whether this storm is active."
        )
        return None, [doubt] if unreadable else []
    if len(found) == 1:
        return found[0], []
    start = datetime.min.replace(tzinfo=timezone.utc)
    latest = max(
        found,
        key=lambda s: (
            max((a.issued or start, order(a) or (0, "")) for a in _advisories(s))
            if _advisories(s)
            else (start, (0, "")),
            bool(s.get("binNumber")),
        ),
    )
    doubt = (
        f"NHC's active-storms file lists this storm {len(found)} times, and only one of the "
        "entries is used here."
    )
    slot = next((s["binNumber"] for s in found if s.get("binNumber")), None)
    if slot and not latest.get("binNumber"):
        latest = {**latest, "binNumber": slot}
        doubt += f" It has no slot of the map service, so {slot} was taken from another entry."
    return latest, [doubt]


def _advisories(storm: dict) -> list[Advisory]:
    found = (from_file(storm.get(n)) for n in ("publicAdvisory", "forecastAdvisory"))
    return [a for a in found if a]


@dataclass(frozen=True)
class _Layer:
    """The features of a map-service layer, sorted by the storm that they belong to."""

    mine: list[dict]  # attributes and geometry of the storm that was asked for
    others: tuple[str, ...]  # names of other storms in the slot
    unclear: list[str]  # names in features that cannot be assigned with certainty
    cut_off: bool = False  # the map service says that it did not send all features

    @property
    def left_out(self) -> str:
        """What was not returned, and why; '' if nothing."""
        parts = []
        if self.others:
            parts.append(
                f"the map service still has another storm in this slot: {', '.join(self.others)}"
            )
        if self.unclear:
            names = ", ".join(dict.fromkeys(self.unclear))
            parts.append(
                f"the map service has {entries_of(len(self.unclear))} that cannot be assigned "
                f"to a storm with certainty (name: {names})"
            )
        return "; ".join(parts)


def _layer_of(data: dict, storm_id: str, name: object) -> _Layer:
    """Take only the features that belong to the storm.

    The map service reuses its slots. A slot can still hold an earlier storm, which must not be
    returned for the one that was asked for. A feature names its storm by basin, number and name,
    and its advisory date gives the season. A basin, number or season that contradicts is enough to
    reject it. If one of the three is missing, the name must agree, as whole words.

    An answer that exceeds the limit of the map service has "exceededTransferLimit": true.
    """
    basin, number, year = parse_storm_id(storm_id)
    wanted = str(name or "").upper().split()
    mine, others, unclear = [], [], []
    for feature in data["features"]:
        attrs = feature.get("attributes") if isinstance(feature, dict) else None
        if not isinstance(attrs, dict):
            unclear.append("none")
            continue
        code = str(attrs.get("basin") or "").strip().upper()
        code = code if code in BASIN_NAMES else ""
        try:
            count = int(float(attrs.get("stormnum")))
        except (TypeError, ValueError, OverflowError):
            count = None
        issued = read_local(attrs.get("advdate"))
        seasons = (year, year + 1)  # a storm can cross New Year
        label = str(attrs.get("stormname") or "").strip()
        if (
            (code and code != basin.upper())
            or (count is not None and count != number)
            or (issued and issued.year not in seasons)
        ):
            which = f"{code or '??'}{'??' if count is None else f'{count:02d}'}"
            when = f", {issued.year}" if issued and issued.year not in seasons else ""
            others.append(f"{which} ({label or 'no name'}{when})")
        elif (code and count is not None and issued) or (
            # 'Hurricane Rachel' ends with 'Rachel', but 'Theta' does not end with the word 'Eta'
            wanted and label.upper().split()[-len(wanted) :] == wanted
        ):
            mine.append({"attributes": attrs, "geometry": feature.get("geometry")})
        else:
            unclear.append(label or "none")
    cut_off = bool(data.get("exceededTransferLimit"))
    return _Layer(mine, tuple(dict.fromkeys(others)), unclear, cut_off)


def _advisory_of(row: dict) -> Advisory:
    return Advisory(plain_number(row["advisnum"]), read_local(row["advdate"]))


def _shown_advisories(rows: list[dict]) -> list[Advisory]:
    """The different advisories of the rows of a layer, the doubtful and the oldest first."""
    found = {_advisory_of(r) for r in rows}
    dated = {a.number for a in found if a.issued}
    # A row without a readable time belongs to the advisory that other rows give a time for
    found = {a for a in found if a.issued or a.number not in dated}
    start = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(found, key=lambda a: (a.issued or start, order(a) or (0, "")))


_CUT_OFF = "the map service marked its answer as cut off, so entries can be missing"


def _incomplete(layer: _Layer) -> list[str]:
    """The statements that go with a response in which entries are or can be missing."""
    found = []
    if layer.cut_off:
        found.append(f"This list may be incomplete: {_CUT_OFF}.")
    if layer.left_out:
        found.append(
            f"This list may be incomplete: {layer.left_out}. These entries are not shown."
        )
    return found


def _not_active(
    client: NHCClient, storm_id: str, doubts: list[str], advice: str
) -> str:
    basin = basin_words(storm_id)
    return (
        f"Storm '{storm_id}' not found among active storms.\n\n"
        f"{''.join(f'{d} ' for d in doubts)}"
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
    unclear: bool = False,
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
        unclear: Whether the layer has segments that could not be assigned to a storm, or was
            cut off. Then no segment for this storm does not contradict NHC's file.
    """
    named = storm.get("windWatchesWarnings") is not None
    limit = limit_of(watches_named(storm) or bool(watches))
    entry, listed = first_of(storm, *entries)
    shown = shown_all[0] if shown_all else None
    described = shown or listed
    block, statements = assess(described, now, limit)
    if shown is None and listed is not None:
        statements.insert(
            0,
            "Number and issue time are those of NHC's active-storms file, not of the map "
            "service.",
        )
    if shown and shown == Advisory(None, None) and listed is not None:
        statements.append(f"NHC's active-storms file lists {listed.words()}.")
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
            f"{', '.join(a.words() for a in shown_all)}. "
            + (
                "The oldest"
                if shown.issued
                else "The one without a readable issue time"
            )
            + " is described here."
        )
    later = later_in_file(described, storm) if described else None
    if later:
        if block["status"] != "may_be_superseded" or later != listed:
            statements.append(
                f"NHC's active-storms file already lists {later.words()}, so this one may "
                "have been superseded."
            )
        supersede(block)
    if watches is not None and storm.get("stormSurgeWatchWarningGIS") is not None:
        surge = from_file(storm["stormSurgeWatchWarningGIS"])
        statements.append(
            "NHC's active-storms file names a storm surge watch or warning, from "
            f"{surge.words()}. This tool does not read it: see NHC's public advisory, "
            f"{NHC_SITE}."
        )
    if watches is not None and not unclear and bool(watches) != named:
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
        "_number": shown_number(described),  # for the text of an empty layer only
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
        "(binNumber) of the map service for it, so the map service was not asked."
    )


# NHC writes the last two of these entries of the active-storms file after the watches of the same
# advisory, and the track just before them or at the same time. If all belong to the public advisory,
# a null watch entry does too.
_MAP_PRODUCTS = ("forecastTrack", "initialWindExtent", "forecastWindRadiiGIS")


def _why_watches_are_unknown(
    storm: dict, meta: dict, layer: _Layer | None, doubts: list[str], failure: str = ""
) -> list[str]:
    """The reasons why an empty watch layer does not mean that there are no watches.

    An empty list if there is none: then NHC's file says so too, for the advisory in question.
    """
    reasons = [d.rstrip(".") for d in doubts]
    if failure:
        reasons.append(f"the map service could not be read ({failure})")
    elif layer is None:
        reasons.append(
            "NHC's active-storms file gives no slot of the map service for it"
        )
    else:
        reasons += [_CUT_OFF] if layer.cut_off else []
        reasons += [layer.left_out] if layer.left_out else []
    for entry, kind in (
        ("windWatchesWarnings", ""),
        ("stormSurgeWatchWarningGIS", "storm surge "),
    ):
        if entry not in storm:
            reasons.append(f"NHC's active-storms file has no entry on {kind}watches")
        elif storm[entry] is not None:
            found = from_file(storm[entry])
            reasons.append(
                f"NHC's active-storms file names {kind}watches or warnings for it, from "
                f"{found.words()}"
            )
    public = from_file(storm.get("publicAdvisory"))
    if public is None:
        reasons.append("NHC's active-storms file has no public advisory for it")
    else:
        products = [from_file(storm.get(name)) for name in _MAP_PRODUCTS]
        late = next((p for p in products if p != public or not p.number), public)
        if late is None:
            reasons.append(
                "a map product is missing in NHC's active-storms file, so its watch entry may "
                f"not be of the public advisory yet, which is {public.words()}"
            )
        elif late != public or not public.number:
            reasons.append(
                f"the map products in NHC's active-storms file are of {late.words()}, while "
                f"the public advisory is {public.words()}"
            )
    status = meta["advisory"]["status"]
    if status == "age_unknown":
        reasons.append("the age of the advisory cannot be determined")
    elif status == "may_be_superseded":
        reasons.append("the advisory may have been superseded")
    return reasons


def _failure(error: Exception) -> str:
    """A failed request to the map service in a few words."""
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    if isinstance(error, httpx.TimeoutException):
        return "the request timed out"
    if isinstance(error, (NHCAPIError, ValueError)):
        return str(error).rstrip(".")
    return type(error).__name__


def _forecast_unknown(storm_id: str) -> str:
    return f"The forecast of storm {storm_id} is unknown to this tool"


def _watches_unknown(storm_id: str, reasons: list[str]) -> str:
    return (
        f"It is unknown whether watches or warnings are in effect for storm {storm_id}, "
        f"because {'; '.join(reasons)}. Read NHC's public advisory: {NHC_SITE}."
    )


def _empty_layer(meta: dict, now: datetime, text: str) -> str:
    """A response without map-service data: the text, and what the active-storms file says."""
    head, notes = _live_lines(meta, now)
    lines = " | ".join(f"**{x}**" for x in (f"Advisory: {meta['_number']}", *head))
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
        storm, doubts = await _find_active(client, storm_id)
        if storm is None:
            return _not_active(
                client,
                storm_id,
                doubts,
                "Use nhc_get_active_storms to see currently active cyclones. "
                "For historical storms, use nhc_get_best_track instead.",
            )
        bin_number = storm.get("binNumber")
        if not bin_number:
            now = client.now()
            meta = _live_metadata(storm_id, storm, [], now, _TRACK_ENTRIES)
            meta["statements"] = doubts + meta["statements"]
            return _empty_layer(meta, now, _no_slot(storm_id))

        # Query Forecast Points layer
        layer_id = get_arcgis_layer_id(bin_number, "forecast_points")
        try:
            data = await client.query_arcgis_layer(layer_id)
        except Exception as error:  # NHC's file lists the storm, whatever the error is
            now = client.now()
            meta = _live_metadata(storm_id, storm, [], now, _TRACK_ENTRIES)
            meta["statements"] = doubts + meta["statements"]
            return _empty_layer(
                meta,
                now,
                "Error during fetching forecast track: the map service could not be read "
                f"({_failure(error)}). Please try again.\n\n{_forecast_unknown(storm_id)}. "
                f"NHC's active-storms file lists the storm. See {NHC_SITE}.",
            )
        now = client.now()

        layer = _layer_of(data, storm_id, storm.get("name"))
        if not layer.mine:
            meta = _live_metadata(storm_id, storm, [], now, _TRACK_ENTRIES)
            meta["statements"] = doubts + meta["statements"]
            why = layer.left_out or "the map service has none, it may be in preparation"
            text = f"No forecast data available for storm {storm_id} (bin {bin_number}): {why}."
            if layer.cut_off:
                why = "; ".join(filter(None, (_CUT_OFF, layer.left_out)))
                text = f"{_forecast_unknown(storm_id)}, because {why}. See {NHC_SITE}."
            return _empty_layer(meta, now, text)

        rows = []
        for feat in layer.mine:
            attrs = feat["attributes"]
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
        rows.sort(key=_hour)

        advisories = _shown_advisories(rows)
        # The row of the advisory that is described, so that number, date and age belong together
        first = next(r for r in rows if _advisory_of(r) == advisories[0])
        meta = _live_metadata(storm_id, storm, advisories, now, _TRACK_ENTRIES)
        meta["statements"] += doubts + _incomplete(layer)
        absent = sum(r["mslp"] in (None, "") for r in rows)
        meta["missing_values"] = {"points": len(rows), "mslp": absent}
        if absent:
            meta["statements"].append(
                f"Pressure (mslp) is missing at {absent} of {len(rows)} forecast points: "
                "the map service has 9999, which cannot be a pressure in mb, or no value there."
            )

        del meta["_number"]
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
                    "advisory": first["advisnum"],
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
            f"Advisory: {first['advisnum']}",
            f"Date: {first['advdate']}",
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
        return handle_nhc_error(
            e,
            "fetching forecast track",
            f"{_forecast_unknown(storm_id)}. See {NHC_SITE}.",
        )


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

        storm, doubts = await _find_active(client, storm_id)
        if storm is None:
            return _not_active(
                client,
                storm_id,
                doubts,
                "Use nhc_get_active_storms to see currently active cyclones.",
            )
        bin_number = storm.get("binNumber")
        if not bin_number:
            now = client.now()
            meta = _live_metadata(storm_id, storm, [], now, _WATCH_ENTRIES)
            meta["statements"] = doubts + meta["statements"]
            reasons = _why_watches_are_unknown(storm, meta, None, doubts)
            return _empty_layer(meta, now, _watches_unknown(storm_id, reasons))

        layer_id = get_arcgis_layer_id(bin_number, "watch_warning")
        try:
            data = await client.query_arcgis_layer(layer_id)
        except (
            Exception
        ) as error:  # what NHC's file says about watches is still worth telling
            now = client.now()
            meta = _live_metadata(storm_id, storm, [], now, _WATCH_ENTRIES)
            reasons = _why_watches_are_unknown(
                storm, meta, None, doubts, _failure(error)
            )
            return _empty_layer(
                meta,
                now,
                "Error during fetching watches/warnings: the map service could not be read. "
                f"Please try again.\n\n{_watches_unknown(storm_id, reasons)}",
            )
        now = client.now()

        layer = _layer_of(data, storm_id, storm.get("name"))
        if not layer.mine:
            meta = _live_metadata(
                storm_id,
                storm,
                [],
                now,
                _WATCH_ENTRIES,
                watches=0,
                unclear=bool(layer.unclear) or layer.cut_off,
            )
            meta["statements"] = doubts + meta["statements"]
            reasons = _why_watches_are_unknown(storm, meta, layer, doubts)
            if reasons:
                text = _watches_unknown(storm_id, reasons)
            else:
                text = (
                    f"No watches or warnings currently in effect for storm {storm_id}."
                    "\n\nWatches/warnings may not yet be issued, or the storm may be "
                    "too weak or too far from land."
                )
            return _empty_layer(meta, now, text)

        rows = []
        for feat in layer.mine:
            attrs = feat["attributes"]
            row = {
                "stormname": attrs.get("stormname", ""),
                "tcww": attrs.get("tcww", ""),
                "basin": attrs.get("basin", ""),
                "advdate": attrs.get("advdate", ""),
                "advisnum": attrs.get("advisnum", ""),
            }
            rows.append(row)

        advisories = _shown_advisories(rows)
        first = next(r for r in rows if _advisory_of(r) == advisories[0])
        meta = _live_metadata(
            storm_id, storm, advisories, now, _WATCH_ENTRIES, watches=len(rows)
        )
        meta["statements"] += doubts + _incomplete(layer)

        del meta["_number"]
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
            f"Advisory: {first['advisnum']}",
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
        return handle_nhc_error(
            e,
            "fetching watches/warnings",
            f"It is unknown whether watches or warnings are in effect for storm {storm_id}. "
            f"Read NHC's public advisory: {NHC_SITE}.",
        )
