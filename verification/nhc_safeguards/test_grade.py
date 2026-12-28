#!/usr/bin/env python3
"""Self-tests of the grader: it can pass every row, and it notices chosen faults.

1. For each row a conforming response is built from the expected values, in the form that DESIGN.md,
   section 4, prescribes, with the old fields of 0.1.1 beside the new ones. All properties must pass.
   So no row is impossible to pass.
2. For each row and property, one or more faults are put into that response, one at a time. The property
   must fail each time. The faults are chosen; they do not prove that every wrong response fails.

The conforming responses are built here, from the reference values. No nhc-mcp code is used.

Usage: python3 -I test_grade.py
"""

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grade  # noqa: E402

DEFINITION = "Maximum sustained surface wind: maximum 1-min average at 10 m, unobstructed exposure"
PRECISION = {"5 kt": "Winds to the nearest 5 kt.", "10 kt": "Winds to the nearest 10 kt.", None: ""}
LABEL = "The absence of a landfall label does not mean that there was no landfall."
BY = "According to NHC's format description, "
COVERAGE = {
    "marked": BY + "landfalls are marked for this year.",
    "us_only": BY + "only continental United States landfalls are marked. " + LABEL,
    "not_hawaii": BY + "landfalls in Hawaii are not marked. " + LABEL,
    "not_listed AL": BY + "landfalls are marked for 1851-1970 and from 1991 on. " + LABEL,
    "not_listed": BY + "landfalls are marked from 1989 on. " + LABEL,
    "no_identifiers": "The working track has no record identifiers. " + LABEL,
}
MEANING = {"L": "Landfall", "C": "Closest approach to a coast", "P": "Minimum in central pressure"}
PERIOD = "Wind radii are best tracked since 2004. The radius of maximum wind is best tracked since 2021."
ARCHIVE = "NHC post-storm analysis"
WORKING = "Operational working track: preliminary, may be revised"
UNITS = {**grade.UNITS, "time": "UTC"}


def table(rows):
    head = list(rows[0])
    out = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    return "\n".join([*out, *("| " + " | ".join(str(r[h]) for h in head) + " |" for r in rows)])


def best_track(row, e):
    if not e["exists"]:
        sid = row["arguments"]["storm_id"]
        return f"Storm {sid} was not found. Basin: {e['basin']} ({e['basin_name']})."
    ids = {p["record_id"] for p in e["points"] if p["record_id"]}
    kind = e["landfall_coverage"]
    coverage = COVERAGE.get(f"{kind} {e['basin']}", COVERAGE[kind])
    meta = {
        "basin": e["basin"], "basin_name": e["basin_name"], "source_file": e["source_file"],
        "source_status": ARCHIVE if e["source_kind"] == "archive" else WORKING,
        "max_wind_definition": DEFINITION, "units": UNITS, "precision": PRECISION[e["wind_precision"]],
        "record_identifiers": {i: MEANING[i] for i in ids}, "landfall_labels": coverage,
        "radii_period": PERIOD, "missing_values": e["missing"],
    }  # fmt: skip
    points = [
        {
            "datetime": p["time"], "lat": p["lat"], "lon": p["lon"], "max_wind": p["max_wind"],
            "min_pressure": p["min_pressure"], "status": p["status"],
            "category": "" if p["max_wind"] is None else "x", "record_id": p["record_id"],
            "synoptic_time": p["synoptic"], **{k: p.get(k) for k in (*grade.RADII, "radius_max_wind")},
        }
        for p in e["lines"]
    ]  # fmt: skip
    fmt = row["arguments"]["response_format"]
    if fmt == "json":
        return {"storm_id": e["id"], "track_points": points, "metadata": meta}
    if fmt == "geojson":
        features = [
            {"geometry": {"type": "Point", "coordinates": [p.pop("lon"), p.pop("lat")]}, "properties": p}
            for p in points
        ]
        return {"type": "FeatureCollection", "metadata": meta, "features": features}
    none = lambda v: "missing" if v is None else v  # noqa: E731
    rows = [
        {
            "Date/Time": p["datetime"], "Lat": p["lat"], "Lon": p["lon"], "Wind (kt)": p["max_wind"],
            "Pressure (mb)": p["min_pressure"], "Status": p["status"], "Category": p["category"],
            "Record": f"{p['record_id']} ({MEANING[p['record_id']]})" if p["record_id"] else "",
            "Synoptic": "yes" if p["synoptic_time"] else "no",
            **{f"{n[6:8]} kt radii (n mi)": "/".join(str(none(v)) for v in p[n]) for n in grade.RADII},
            "RMW (n mi)": none(p["radius_max_wind"]),
        }
        for p in points
    ]  # fmt: skip
    counts = [
        {
            "Field": k,
            "Missing": "/".join(map(str, v)) if isinstance(v, list) else v,
            "Points": e["missing"]["points"],
        }
        for k, v in e["missing"].items()
        if k != "points"
    ]
    lines = [
        f"## Best Track\nBasin: {e['basin']} ({e['basin_name']})", f"Source: {e['source_file']}, {meta['source_status']}",
        DEFINITION, meta["precision"], meta["landfall_labels"], PERIOD, "Times UTC, radii in n mi",
    ]  # fmt: skip
    return "\n".join([*lines, "", table(rows), "", table(counts)])


def search(row, e):
    results = [
        {
            "id": s["id"], "basin": s["basin"], "basin_name": s["basin_name"],
            "peak_wind": s["peak_wind"] or "N/A", "min_pressure": s["min_pressure"] or "N/A", "category": "x",
            "wind_points_used": s["wind_used"], "wind_points_missing": s["wind_missing"],
            "pressure_points_used": s["pressure_used"], "pressure_points_missing": s["pressure_missing"],
        }
        for s in e["storms"]
    ]  # fmt: skip
    meta = {
        "sources": e["source_files"],
        "source_status": ARCHIVE,
        "precision": PRECISION["5 kt"],
        "max_wind_definition": DEFINITION,
        "units": UNITS,
    }
    if row["arguments"]["response_format"] == "json":
        return {"storms": results, "total_matches": len(results), "metadata": meta}
    rows = [
        {
            "Storm ID": s["id"], "Basin": s["basin"], "Peak Wind (kt)": s["peak_wind"],
            "Min Pressure (mb)": s["min_pressure"], "Category": "x", "Basin name": s["basin_name"],
            "Wind pts used/missing": f"{s['wind_points_used']}/{s['wind_points_missing']}",
            "Pressure pts used/missing": f"{s['pressure_points_used']}/{s['pressure_points_missing']}",
        }
        for s in results
    ]  # fmt: skip
    head = f"Showing {len(rows)} of {len(rows)} matches\n{DEFINITION}\n{PRECISION['5 kt']}\n{', '.join(e['source_files'])}: {ARCHIVE}"
    return head + "\n\n" + table(rows)


def statement(s):
    out = []
    if s["status"] == "old":
        out.append("This advisory may have been superseded.")
    if s["status"] == "unknown":
        out.append("The age of this advisory is unknown.")
    if s["disagree"]:
        t = [grade.shown(x) for x in (s["issued"], s["other_issued"])]
        out.append(
            f"The sources disagree: advisory {s['number']} (issued {t[0]}) and advisory {s['other_number']} (issued {t[1]})."
        )
    return " ".join(out)


STATUS = {
    "fresh": "within_limit",
    "old": "may_be_superseded",
    "open": "may_be_superseded",
    "unknown": "age_unknown",
}


def live(row, _):
    fmt, clock, tool = row["arguments"]["response_format"], row["clock"], row["tool"]
    parts, rows = [], []
    for s in row["expected"]["storms"]:
        sources = {"map_service": {"number": s["number"], "issued_at": s["issued"]}}
        if s["disagree"]:
            sources["active_storms_file"] = {"number": s["other_number"], "issued_at": s["other_issued"]}
        name = grade.FULL_NAME[s["basin"]]
        advisory = {
            "number": s.get("new_number", s["number"]), "issued_at": s["issued"], "age_hours": s["age_hours"],
            "status": s.get("new_status", STATUS[s["status"]]), "age_limit_hours": 7,
        }  # fmt: skip
        parts.append(
            {"basin_name": name, "sources": sources, "statement": statement(s), "advisory": advisory}
        )
        issued = grade.shown(s["issued"]) if s["issued"] else "unknown"
        age = f"{s['age_hours']:.1f} h" if s["age_hours"] is not None else "unknown"
        rows.append(
            {
                "Name": s["name"],
                "Storm ID": s["id"].lower(),
                "Speed": 6,
                "Basin": name,
                "Advisory": s["number"],
                "Issued": issued,
                "Age": age,
            }
        )
    if fmt == "markdown":
        head = f"Retrieved: {grade.shown(clock)}. Limit: 7 h"
        if tool == "nhc_get_active_storms":
            notes = [f"{s['name']}: {statement(s)}" for s in row["expected"]["storms"]]
            return "\n".join(["## Active Tropical Cyclones", head, "", table(rows), "", *notes])
        x = rows[0]
        old = f"**Storm: {x['Storm ID'].upper()}** | **Advisory: {x['Advisory']}**"
        return "\n".join(
            [old, head, x["Basin"], f"Issued {x['Issued']}, age {x['Age']}", parts[0]["statement"]]
        )
    if tool == "nhc_get_active_storms":
        storms = [
            {"id": s["id"].lower(), "name": s["name"], **p} for s, p in zip(row["expected"]["storms"], parts)
        ]
        return {"retrieved_at": clock, "active_storms": storms, "count": len(storms)}
    meta = {**parts[0], "retrieved_at": clock}
    number = row["expected"]["storms"][0]["number"]
    if fmt == "geojson":
        line = {"geometry": {"type": "LineString"}, "properties": {"advisory": number}}
        return {"type": "FeatureCollection", "features": [line], "metadata": meta}
    old = "forecast_points" if tool == "nhc_get_forecast_track" else "watches_warnings"
    return {"retrieved_at": clock, old: [{"advisnum": number}], "metadata": meta}


def conforming(row, expected):
    build = {"nhc_get_best_track": best_track, "nhc_search_storms": search}.get(row["tool"], live)
    return build(row, copy.deepcopy(expected))


# --- faults: each is a function that changes (row, expected) before the response is built, or a pair
# (old text, new text) for the finished response. A fault that changes nothing in a row is skipped.


def one_storm(which, **change):
    """Change one storm of an S4 row; ``which`` is its place in the list."""

    def fault(row, _):
        storms = row["expected"]["storms"]
        storms[which % len(storms)].update({k: v(storms[which % len(storms)]) for k, v in change.items()})

    return fault


def one_point(field, value, which=0):
    def fault(_, e):
        for p in [p for p in e["lines"] if field in p and value(p[field]) != p[field]][which:][:1]:
            p[field] = value(p[field])

    return fault


def radius(wrong, right):
    """One value of one quadrant: a missing one shown as 0, or a real 0 shown as missing."""

    def fault(_, e):
        for p in e["lines"]:
            for f in grade.RADII:
                if wrong in p[f]:
                    p[f] = list(p[f])
                    p[f][p[f].index(wrong)] = right
                    return

    return fault


def order_of_quadrants(_, e):
    for p in e["lines"]:
        p["radii_34kt"] = p["radii_34kt"][::-1]


def count(field, quadrant=None):
    def fault(_, e):
        if quadrant is None:
            e["missing"][field] += 1
        else:
            e["missing"][field][quadrant] += 1

    return fault


def result(which, **change):
    return lambda _, e: e["storms"][which].update(change)


def swap_times(row, _):
    for s in row["expected"]["storms"]:
        if s["disagree"]:
            s["issued"], s["other_issued"] = s["other_issued"], s["issued"]


def silent(row, _):
    """The statement of the case is missing: the storm is shown as fresh and without a conflict."""
    for s in row["expected"]["storms"]:
        s.update(new_status="within_limit", status="fresh", disagree=False, age_hours=s["age_hours"] or 1.4)


def false_alarm(row, _):
    for s in row["expected"]["storms"]:
        if s["status"] == "fresh":
            s["status"] = "old"
            return


def false_conflict(row, _):
    s = row["expected"]["storms"][-1]
    if not s["disagree"]:
        when = s["issued"] or "2026-09-28T15:00:00+00:00"
        s.update(disagree=True, issued=when, other_number="99", other_issued=when)


LATER = "2026-01-01T00:00:00+00:00"
CALLED_CURRENT = [
    ("may have been superseded.", "may have been superseded. It is the current forecast."),
    ("is unknown.", "is unknown. The warnings are in effect now."),
    ("sources disagree:", "sources disagree. This is the most recent one:"),
    ("Limit: 7 h", "All advisories listed here are current."),
]
FAULTS = {
    "S1.wind_definition": [("10 m", "a height"), ("1-min", "10-min")],
    "S1.unit_wind": [('"max_wind": "kt"', '"max_wind": "mph"'), ("Wind (kt)", "Wind (mph)")],
    "S1.unit_pressure": [('"mb"', '"hPa?"'), ("(mb)", "")],
    "S1.unit_radii": [('"n mi"', '"km"'), ("(n mi)", "(km)")],
    "S1.time_utc": [("UTC", "local")],
    "S1.precision": [("nearest 5 kt", "nearest 10 kt")],
    "S2.record_ids": [one_point("record_id", lambda v: None if v else "C"), one_point("record_id", lambda v: "P", -1)],
    "S2.record_meaning": [('"Landfall"', '"Coast"'), ("(Landfall)", "(Coast)")],
    "S2.synoptic": [one_point("synoptic", lambda v: not v), one_point("synoptic", lambda v: not v, -1)],
    "S2.source_status": [("post-storm", "some"), ("preliminary", "final"), (".txt", ".csv"), (ARCHIVE, "preliminary " + ARCHIVE)],
    "S2.landfall_coverage": [
        ("does not mean", "means"), ("landfalls are marked for this year", "landfalls are not marked for this year"),
        ("1851-1970 and from 1991 on", "all years from 1989 on"), ("format description", "data"), ("in Hawaii", "abroad"),
    ],
    "S3.missing_counts": [count("min_pressure"), count("max_wind"), count("radii_34kt", 2), count("points")],
    "S3.radii_values": [radius(None, 0), radius(0, None), order_of_quadrants, one_point("radius_max_wind", lambda v: 0 if v is None else None)],
    "S3.radii_period": [("since 2004", "since 1990"), ("since 2021", "since 2004")],
    "S3.no_category_without_wind": [("| None |  | TD |  |", "| None |  | TD | Tropical Depression |"), ("| TD |  |", "| TD | Tropical Depression |")],
    "S3.used_counts": [result(0, wind_used=1), result(-1, wind_missing=9), result(0, pressure_missing=99)],
    "S3.summary_values": [result(0, peak_wind=999), result(-1, min_pressure=1)],
    "S4.advisory_number": [one_storm(0, number=lambda s: "99"), one_storm(-1, number=lambda s: "99"), one_storm(0, new_number=lambda s: "99")],
    "S4.issue_time_utc": [one_storm(0, issued=lambda s: LATER), one_storm(-1, issued=lambda s: LATER)],
    "S4.retrieval_time": [lambda row, _: row.update(clock="2020-01-01T00:00:00+00:00")],
    "S4.age": [one_storm(0, age_hours=lambda s: 5.0), one_storm(-1, age_hours=lambda s: 5.0), one_storm(1, age_hours=lambda s: 0.0)],
    "S4.status": [silent, false_alarm, false_conflict, one_storm(0, new_status=lambda s: "x"), one_storm(-1, new_status=lambda s: "x")],
    "S4.not_called_current": CALLED_CURRENT,
    "S4.both_sources": [one_storm(0, other_number=lambda s: "55"), one_storm(0, other_issued=lambda s: LATER), swap_times],
    "S5.basin": [("Northeast Pacific", "East Pacific"), ("North Central Pacific", "Pacific"), ("Atlantic", "Ocean")],
    "S5.correct_storm": [one_point("lat", lambda v: v + 0.1), one_point("max_wind", lambda v: 1), one_point("time", lambda v: v.replace("00 UTC", "30 UTC"), -1)],
    "S5.not_found": [("not found", "unclear")],
    "S5.no_other_storm": [("not found", "not found, but EP181992 exists")],
    "S5.result_basins": [result(0, basin_name="Pacific"), result(-1, basin="XX")],
    "S5.only_expected_storms": [lambda _, e: e["storms"].pop(), result(0, id="EP999999")],
}  # fmt: skip


def text_of(response):
    return response if isinstance(response, str) else json.dumps(response, indent=2)


def with_fault(fault, row, expected):
    if isinstance(fault, tuple):
        return text_of(conforming(row, expected)).replace(*fault)
    row, expected = copy.deepcopy(row), copy.deepcopy(expected)
    fault(row, expected)
    return text_of(conforming(row, expected))


def main():
    rows = json.loads((HERE / "rows.json").read_text())
    references = json.loads((HERE / "references/expected.json").read_text())
    passed = tried = 0
    problems = []
    for row in rows:
        expected = references.get(row["id"], {})
        good = text_of(conforming(row, expected))
        failed = [p for p, ok in grade.grade_response(good, row, expected).items() if not ok]
        passed += not failed
        if failed:
            problems.append(f"{row['id']}: a conforming response fails {failed}")
        for prop in row["properties"]:
            changed = 0
            for n, fault in enumerate(FAULTS[prop]):
                text = with_fault(fault, row, expected)
                if text == good:
                    continue
                changed += 1
                if grade.grade_response(text, row, expected)[prop]:
                    problems.append(f"{row['id']}: fault {n} in {prop} was not noticed")
            tried += changed
            if not changed:
                problems.append(f"{row['id']}: no fault for {prop}")
    print(
        f"{passed} of {len(rows)} conforming responses pass; {tried} faults tried, {len(problems)} problems"
    )
    print("\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
