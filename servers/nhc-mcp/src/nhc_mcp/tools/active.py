"""Tool: nhc_get_active_storms — currently active tropical cyclones."""

from datetime import datetime
from typing import Literal

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations

from ..advisory import (
    assess,
    differ_in_file,
    first_of,
    from_file,
    iso,
    later_in_file,
    limit_of,
    limit_reason,
    read_iso,
    show,
    shown_number,
    shown_values,
    supersede,
    watches_named,
)
from ..client import CURRENT_STORMS_URL, NHC_SITE, NHCClient
from ..server import mcp
from ..statements import BASIN_NAMES
from ..utils import dump_json, entries_of, format_tabular_data, handle_nhc_error


def _get_client(ctx: Context) -> NHCClient:
    return ctx.request_context.lifespan_context["nhc_client"]


def _advisory_fields(storm: dict, now: datetime) -> dict:
    """Basin, advisory, age and sources of one storm of the active-storms file.

    The advisory is the public one, because the values of the entry (wind, pressure, position)
    belong to it. The forecast advisory is used only if the file has no public one.
    """
    _, advisory = first_of(storm, "publicAdvisory", "forecastAdvisory")
    limit = limit_of(watches_named(storm))
    block, statements = assess(advisory, now, limit)
    public = from_file(storm.get("publicAdvisory"))
    forecast = from_file(storm.get("forecastAdvisory"))
    if public is None and forecast is not None:
        statements.append(
            "NHC's active-storms file has no public advisory for this storm; number and "
            "time are those of the forecast advisory."
        )
    if public and forecast and differ_in_file(public, forecast):
        text = (
            "Two entries of NHC's active-storms file disagree: the public "
            f"{public.words()}, the forecast {forecast.words()}."
        )
        if later_in_file(public, storm):
            text += " The public one may have been superseded."
            supersede(block)
        statements.append(text)
        if public.issued and read_iso(storm.get("lastUpdate")) == public.issued:
            statements.append(
                "The time of the values (lastUpdate) is the issue time of the public one."
            )
    entries = {"public_advisory": public, "forecast_advisory": forecast}
    return {
        "basin_name": BASIN_NAMES.get(str(storm.get("id", ""))[:2].upper()),
        "advisory": block,
        "sources": {name: a.as_dict() for name, a in entries.items() if a},
        "statements": statements,
        "_number": shown_number(advisory),  # for markdown only
    }


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
)
async def nhc_get_active_storms(
    ctx: Context,
    response_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """Get currently active tropical cyclones from the National Hurricane Center.

    Returns a list of all active storms with their current classification,
    location, and advisory information. Returns an empty list outside of
    hurricane season or when no storms are active.

    Each storm comes with its advisory number, issue time, and age at retrieval.
    Read the statements: an advisory older than the limit may have been superseded.

    Args:
        response_format: Output format — 'markdown' (default) or 'json'.
    """
    try:
        client = _get_client(ctx)
        storms, unreadable = await client.get_storms_file()
        now = client.now()
        incomplete = (
            f"{entries_of(unreadable)} of NHC's active-storms file could not be read, so this "
            f"list is incomplete. See {NHC_SITE}."
            if unreadable
            else ""
        )

        if not storms and unreadable:
            return (
                "## Active Tropical Cyclones\n\n"
                f"It is unknown whether tropical cyclones are active. {incomplete}\n\n"
                f"Retrieved: {show(now)} from {CURRENT_STORMS_URL}"
            )

        if not storms:
            return (
                "## Active Tropical Cyclones\n\n"
                "No active tropical cyclones at this time.\n\n"
                f"Retrieved: {show(now)} from {CURRENT_STORMS_URL}, which gives no issue "
                "time when no storm is active.\n\n"
                "*Tip: Use nhc_search_storms to search historical storms, or "
                "nhc_get_best_track to retrieve track data for past storms.*"
            )

        # Enrich storm data with classification
        rows = []
        for s in storms:
            row = {
                "name": s.get("name", "Unknown"),
                "classification": s.get("classification", ""),
                "id": s.get("id", ""),
                "binNumber": s.get("binNumber", ""),
                "movementDir": s.get("movementDir", ""),
                "movementSpeed": s.get("movementSpeed", ""),
                "pressure": s.get("pressure", ""),
                "wind": s.get("wind", ""),
                "lastUpdate": s.get("lastUpdate", ""),
                "advisory_url": public.get("url", "")
                if isinstance(public := s.get("publicAdvisory"), dict)
                else "",
                **_advisory_fields(s, now),
            }
            rows.append(row)

        limits = sorted({r["advisory"]["age_limit_hours"] for r in rows})
        reasons = [limit_reason(limit) for limit in limits]
        warnings = [incomplete] if incomplete else []

        if response_format == "json":
            for row in rows:
                del row["_number"]
            return dump_json(
                {
                    "active_storms": rows,
                    "count": len(rows),
                    "retrieved_at": iso(now),
                    "metadata": {
                        "source": CURRENT_STORMS_URL,
                        "age_limits": reasons,
                        "statements": warnings,
                    },
                }
            )

        notes = [
            f"- {row['name']}: {text}" for row in rows for text in row["statements"]
        ]
        for row in rows:
            row["_issued"], row["_age"] = shown_values(row["advisory"], now)
            row["_limit"] = f"{row['advisory']['age_limit_hours']} h"

        columns = [
            ("name", "Name"),
            ("classification", "Type"),
            ("id", "Storm ID"),
            ("wind", "Wind"),
            ("pressure", "Pressure"),
            ("movementDir", "Movement"),
            ("movementSpeed", "Speed"),
            ("lastUpdate", "Last Update"),
            ("basin_name", "Basin"),
            ("_number", "Advisory"),
            ("_issued", "Issued"),
            ("_age", "Age at retrieval"),
            ("_limit", "Age limit"),
        ]

        return format_tabular_data(
            data=rows,
            columns=columns,
            title="Active Tropical Cyclones",
            metadata_lines=[f"Retrieved: {show(now)}"],
            count_label="active storms",
            notes=[*(f"- {w}" for w in warnings), *notes, *(f"- {r}" for r in reasons)],
        )

    except Exception as e:
        return handle_nhc_error(
            e,
            "fetching active storms",
            f"It is unknown whether tropical cyclones are active. See {NHC_SITE}.",
        )
