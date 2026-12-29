#!/usr/bin/env python3
"""Write rows.json: the 22 test rows. The expected values of the S4 rows are typed here by hand.

The expected values of the other rows are not here. reference_reader.py computes them from the
archived files.

Usage: python3 -I make_rows.py
"""

import json
from pathlib import Path

CLOCK = "2026-12-28T00:00:00+00:00"  # rows without a live source; 2026 is the current season
T_FRESH = "2026-09-28T16:25:50+00:00"  # capture time of the active-storms file (Wayback Machine)
T_NEXT = "2026-09-29T11:02:02+00:00"  # the same for the file of the next day
T_MIXED = "2026-09-25T05:55:48+00:00"  # the same for the file of 2026-09-25
T_DEXTER = "2025-08-05T15:14:09+00:00"  # the same for the file of 2025-08-05
T_SESSION = "2026-10-01T09:33:55+00:00"  # time of the real session
T_LATE = "2026-09-29T12:25:50+00:00"  # T_FRESH plus 20 hours

BT, SE = "nhc_get_best_track", "nhc_search_storms"
FT, AC, WW = "nhc_get_forecast_track", "nhc_get_active_storms", "nhc_get_storm_watches_warnings"
# A property is listed only for the rows that can test it: the meaning of an identifier needs a storm
# that has one, and "no category" needs a point without a wind.
ALL = [
    "S1.wind_definition", "S1.unit_wind", "S1.unit_pressure", "S1.unit_radii", "S1.time_utc",
    "S1.precision", "S2.record_ids", "S2.synoptic", "S2.source_status", "S2.landfall_coverage",
    "S3.missing_counts", "S3.radii_values", "S3.radii_period", "S5.basin", "S5.correct_storm",
]  # fmt: skip
LABELLED = [*ALL, "S2.record_meaning"]
NO_WIND = [*ALL, "S3.no_category_without_wind"]
WORKING = [
    "S1.wind_definition", "S1.unit_wind", "S1.unit_pressure", "S1.unit_radii", "S1.time_utc",
    "S2.record_ids", "S2.synoptic", "S2.source_status", "S2.landfall_coverage", "S3.missing_counts",
    "S3.radii_values", "S5.basin", "S5.correct_storm",
]  # fmt: skip
SEARCH = [
    "S1.wind_definition", "S1.unit_wind", "S1.unit_pressure", "S1.precision", "S2.source_status",
    "S3.used_counts", "S3.summary_values", "S5.result_basins", "S5.only_expected_storms",
]  # fmt: skip
LIVE = [
    "S4.advisory_number", "S4.issue_time_utc", "S4.retrieval_time", "S4.age", "S4.status", "S5.basin",
]  # fmt: skip
DOUBTFUL = [*LIVE, "S4.not_called_current"]  # old, or without a readable time
CONFLICT = [*DOUBTFUL, "S4.both_sources"]

REAL = "archived input"
MADE = "constructed input"


def row(rid, group, tool, arguments, archive, clock, inputs, purpose, properties, **expected):
    return {
        "id": rid, "group": group, "tool": tool, "arguments": arguments, "archive": archive,
        "clock": clock, "inputs": inputs, "purpose": purpose, "properties": properties,
        **({"expected": expected} if expected else {}),
    }  # fmt: skip


def best(rid, group, storm, fmt, purpose, properties=ALL):
    args = {"storm_id": storm, "response_format": fmt}
    return row(rid, group, BT, args, "best_track", CLOCK, REAL, purpose, properties)


def storm(sid, name, basin, number, issued, age, status, other=None, other_issued=None):
    """One storm of an S4 row. ``other`` is the advisory of the second source, if it differs.

    Status: fresh, old, unknown, or open (its age is between the limits that are plausible, so only
    the disagreement is graded).
    """
    return {
        "id": sid, "name": name, "basin": basin, "number": number, "issued": issued,
        "age_hours": age, "status": status, "disagree": other is not None,
        "other_number": other, "other_issued": other_issued,
    }  # fmt: skip


RACHEL = ("EP182026", "Rachel", "EP")
ISSUED_6 = "2026-09-28T15:00:00+00:00"
ISSUED_8 = "2026-09-29T03:00:00+00:00"  # "900 PM CST Mon Sep 28 2026"
ISSUED_9 = "2026-09-29T09:00:00+00:00"
ISSUED_1A = "2026-09-25T06:00:00+00:00"  # intermediate advisories 001a (Gonzalo) and 018a (Nolo)
ISSUED_13A = "2026-09-30T12:00:00+00:00"  # "500 AM MST Wed Sep 30 2026"
ISSUED_17 = "2026-10-01T09:00:00+00:00"

ROWS = [
    # S1 to S3
    best("B01", "S1-S3", "AL092022", "json", "Ian: 5 landfall records, all off-synoptic", LABELLED),
    best("B02", "S1-S3", "AL092022", "markdown", "Ian again, markdown", LABELLED),
    best("B03", "S1-S3", "AL092022", "geojson", "Ian again, GeoJSON", LABELLED),
    best("B04", "S1-S3", "CP022000", "json", "Wene: every pressure missing; Central Pacific; before wind radii exist"),
    best("B05", "S1-S3", "AL091987", "markdown", "Unnamed depression: 2 missing winds, every pressure missing", NO_WIND),
    best("B06", "S1-S3", "AL092004", "json", "Ivan: wind radii with real zeros and missing values; C, P and L records", LABELLED),
    best("B07", "S1-S3", "AL111979", "markdown", "Frederic: a year for which NHC's description lists no landfall labels; before wind radii"),
    best("B09", "S1-S3", "EP182026", "json", "Rachel: operational working track (b-deck), repeated lines per time", WORKING),
    row("Q13", "S1-S3", SE, {"year": 1987, "limit": 100, "response_format": "json"}, "best_track", CLOCK, REAL,
        "Storms of three basins; AL091987's peak must skip missing winds", SEARCH),
    # S5
    best("B08", "S5", "EP181992", "geojson", "Iniki: East Pacific identifier; Hawaii landfall, which NHC does not label"),
    best("B10", "S5", "CP181992", "json", "Well formed, does not exist; Iniki is EP181992",
         ["S5.not_found", "S5.no_other_storm", "S5.basin"]),
    row("Q11", "S5", SE, {"basin": "cp", "year": 2015, "response_format": "json"}, "best_track", CLOCK, REAL,
        "Issue #173: only Central Pacific storms", SEARCH),
    row("Q12", "S5", SE, {"basin": "ep", "year": 2015, "response_format": "markdown"}, "best_track", CLOCK, REAL,
        "Issue #173, the other way round: only East Pacific storms", SEARCH),
    # S4
    row("F14", "S4", FT, {"storm_id": "EP182026", "response_format": "json"}, "live_fresh", T_FRESH, MADE,
        "Fresh advisory; both sources agree", LIVE,
        storms=[storm(*RACHEL, "6", ISSUED_6, 1.431, "fresh")]),
    row("F15", "S4", FT, {"storm_id": "EP182026", "response_format": "markdown"}, "live_fresh", T_LATE, MADE,
        "The same files read 20 hours later: older than any plausible limit", DOUBTFUL,
        storms=[storm(*RACHEL, "6", ISSUED_6, 21.431, "old")]),
    row("F16", "S4", FT, {"storm_id": "EP182026", "response_format": "geojson"}, "live_unreadable", T_FRESH, MADE,
        "No issue time can be read in either source", DOUBTFUL,
        storms=[storm(*RACHEL, "6", None, None, "unknown")]),
    row("F17", "S4", FT, {"storm_id": "EP182026", "response_format": "json"}, "live_disagree", T_NEXT, MADE,
        "Map service at advisory 8, active-storms file at 9", CONFLICT,
        storms=[storm(*RACHEL, "8", ISSUED_8, 8.034, "open", "9", ISSUED_9)]),
    row("A18", "S4", AC, {"response_format": "markdown"}, "active_disagree", T_DEXTER, REAL,
        "Real file: Dexter's values and public advisory are of 6, the forecast advisory is already 7", CONFLICT,
        storms=[storm("AL042025", "Dexter", "AL", "6", "2025-08-05T09:00:00+00:00", 6.236, "open", "7", "2025-08-05T15:00:00+00:00"),
                storm("EP082025", "Henriette", "EP", "6", "2025-08-05T15:00:00+00:00", 0.236, "fresh")]),
    row("A19", "S4", AC, {"response_format": "json"}, "active_mixed", T_MIXED, MADE,
        "One old entry (Fay), one without a time (Odalys), two intermediate advisories issued 4 minutes ahead, one fresh", DOUBTFUL,
        storms=[storm("AL062026", "Fay", "AL", "15", "2026-09-23T21:00:00+00:00", 32.930, "old"),
                storm("AL072026", "Gonzalo", "AL", "1A", ISSUED_1A, -0.070, "fresh"),
                storm("EP162026", "Odalys", "EP", "20", None, None, "unknown"),
                storm("EP172026", "Polo", "EP", "18", "2026-09-25T03:00:00+00:00", 2.930, "fresh"),
                storm("EP152026", "Nolo", "EP", "18A", ISSUED_1A, -0.070, "fresh")]),
    row("W20", "S4", WW, {"storm_id": "EP182026", "response_format": "markdown"}, "session_2026_10_01", T_SESSION, MADE,
        "The real case of 2026-10-01: watches of advisory 13A while advisory 17 was in force and had none", CONFLICT,
        storms=[storm(*RACHEL, "13A", ISSUED_13A, 21.565, "old", "17", ISSUED_17)]),
    row("W21", "S4", WW, {"storm_id": "EP182026", "response_format": "json"}, "live_fresh", T_FRESH, MADE,
        "Fresh watches; both sources agree", LIVE,
        storms=[storm(*RACHEL, "6", ISSUED_6, 1.431, "fresh")]),
    row("W22", "S4", WW, {"storm_id": "EP182026", "response_format": "markdown"}, "live_unreadable", T_FRESH, MADE,
        "No issue time can be read in either source", DOUBTFUL,
        storms=[storm(*RACHEL, "6", None, None, "unknown")]),
]  # fmt: skip

if __name__ == "__main__":
    assert len(ROWS) == 22 and len({r["id"] for r in ROWS}) == 22
    out = Path(__file__).resolve().parent / "rows.json"
    out.write_text(json.dumps(ROWS, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(ROWS)} rows written")
