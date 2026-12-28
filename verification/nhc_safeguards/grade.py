#!/usr/bin/env python3
"""Grade the responses of one run: pass or fail for each property and each row.

Standard library only; does not import nhc_mcp. Expected values: references/expected.json (from
reference_reader.py) and, for the S4 rows, rows.json (typed by hand). What each property means and
where the response must carry it is in DESIGN.md, section 4. A row passes if all its properties pass.

Usage: python3 -I grade.py RUN_FOLDER      reads RUN_FOLDER/responses/, writes grades.json, grades.md
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL_NAME = {"AL": "Atlantic", "EP": "Northeast Pacific", "CP": "North Central Pacific"}
RADII = ("radii_34kt", "radii_50kt", "radii_64kt")
MEANING = {  # NHC's words for the identifiers that occur in the rows
    "L": r"landfall",
    "C": r"closest approach",
    "P": r"minimum in central pressure",
}
# Words that no response with an old, undated or conflicting advisory may contain, negated or not.
CURRENT = (
    r"\bcurrent(?:ly)?\b|\bin effect now\b|\bup to date\b|\bmost recent\b|\bstill valid\b"
    r"|\b(?:is|are) (?:the )?latest\b"
)
SUPERSEDED = r"may have been superseded"
UNKNOWN = r"age[^.\n|]{0,30}unknown"
CONFLICT = r"\bdisagree"
HOURS = r"(?<![\d.])(-?\d+\.\d) h\b"  # an age in markdown; a limit is written without a decimal
STATUS = {
    "fresh": {"within_limit"},
    "old": {"may_be_superseded"},
    "unknown": {"age_unknown"},
    "open": {"within_limit", "may_be_superseded"},
}
UNITS = {"max_wind": "kt", "min_pressure": "mb", "wind_radii": "n mi", "radius_max_wind": "n mi"}
NO_LABEL = r"does not mean[^.]{0,30}\bno landfall"
DESCRIPTION = r"format description"  # the statement must name its source, because the files differ from it
COVERAGE = {  # what a response must say about landfall labels, by the storm's basin and year
    "marked": [DESCRIPTION, r"landfalls?\b(?:(?!\bnot\b|\bonly\b)[^.]){0,80}\bmarked"],
    "us_only": [DESCRIPTION, NO_LABEL, r"only[^.]{0,30}continental (?:US|U\.S\.|United States)"],
    "not_hawaii": [DESCRIPTION, NO_LABEL, r"\bHawaii"],
    "not_listed AL": [DESCRIPTION, NO_LABEL, r"1971\D{1,9}1990|1970\b[^.]{0,40}\b1991"],
    "not_listed": [DESCRIPTION, NO_LABEL, r"(?:before|from|since) 1989|1989 onward"],
    "no_identifiers": [NO_LABEL, r"no record identifiers?"],
}
PRECISION = {"5 kt": r"nearest 5 kt", "10 kt": r"nearest 10 kt", "crude": r"crudely estimated"}


class Response:
    """One response: its text, its JSON document if it is one, and its markdown tables."""

    def __init__(self, text: str) -> None:
        self.text = text
        try:
            self.doc = json.loads(text)
        except ValueError:
            self.doc = None
        doc = self.doc if isinstance(self.doc, dict) else {}
        self.meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
        # Statements are searched in the text values of a JSON document, not in its field names.
        self.words = "\n".join(strings(self.doc)) if self.doc is not None else text
        self.tables = [] if self.doc is not None else markdown_tables(text)

    def says(self, *patterns: str) -> bool:
        return all(re.search(p, self.words, re.I) for p in patterns)


def strings(value) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    return [str(value)]


def markdown_tables(text: str) -> list[list[dict]]:
    """Every table as a list of rows, each a dict by column header."""
    tables, block = [], []
    for line in [*text.splitlines(), ""]:
        if line.startswith("|"):
            block.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif block:
            if len(block) > 2:
                tables.append([dict(zip(block[0], cells)) for cells in block[2:]])
            block = []
    return tables


def same(a, b, tolerance: float = 0.0) -> bool:
    if a is None or b is None:
        return a is b
    try:
        return abs(float(a) - float(b)) <= tolerance
    except (TypeError, ValueError):
        return False


def cell(text: str | None):
    """A markdown cell: a number, None for an empty or missing value, or the text."""
    if text is None or text in ("", "None", "N/A", "missing", "-"):
        return None
    try:
        return float(text)
    except ValueError:
        return text


# --- track points: one form for JSON, GeoJSON and markdown -------------------------------------


def track_points(r: Response) -> list[dict]:
    """The track points of a best-track response, with the fields that it carries."""
    if isinstance(r.doc, dict) and "track_points" in r.doc:
        return r.doc["track_points"]
    if isinstance(r.doc, dict) and r.doc.get("type") == "FeatureCollection":
        found = []
        for feature in r.doc["features"]:
            if feature["geometry"]["type"] == "Point":
                lon, lat = feature["geometry"]["coordinates"]
                found.append({**feature["properties"], "lon": lon, "lat": lat})
        return found
    for table in r.tables:
        if "Date/Time" in table[0]:
            return [point_of_row(row) for row in table]
    return []


def point_of_row(row: dict) -> dict:
    point = {
        "datetime": row["Date/Time"],
        "lat": cell(row["Lat"]),
        "lon": cell(row["Lon"]),
        "max_wind": cell(row["Wind (kt)"]),
        "min_pressure": cell(row["Pressure (mb)"]),
        "status": row["Status"],
        "category": row["Category"],
    }
    if "Record" in row:
        point["record_id"] = cell(row["Record"].split(" ")[0])
    if "Synoptic" in row:
        point["synoptic_time"] = {"yes": True, "no": False}.get(row["Synoptic"])
    for name in RADII:
        if (text := row.get(f"{name[6:8]} kt radii (n mi)")) is not None:
            parts = [cell(p.strip()) for p in text.split("/")]
            point[name] = parts * 4 if parts == [None] else parts
    if "RMW (n mi)" in row:
        point["radius_max_wind"] = cell(row["RMW (n mi)"])
    return point


def missing_counts(r: Response, expected: dict) -> dict | None:
    """The counts of the response, limited to the expected fields."""
    if r.doc is not None:
        given = r.meta.get("missing_values")
        return {k: given.get(k) for k in expected} if isinstance(given, dict) else None
    for table in r.tables:
        if {"Field", "Missing", "Points"} <= set(table[0]):
            points = {row["Points"] for row in table}
            out: dict = {"points": int(points.pop()) if len(points) == 1 else None}
            for row in table:
                counts = [int(c) for c in row["Missing"].split("/")]
                out[row["Field"]] = counts if row["Field"] in RADII else counts[0]
            return {k: out.get(k) for k in expected}
    return None


def per_point(points: list[dict], expected: list[dict], check) -> bool:
    return len(points) == len(expected) and all(check(p, e) for p, e in zip(points, expected))


# --- best track --------------------------------------------------------------------------------


def grade_best_track(prop: str, r: Response, e: dict) -> bool:
    points = track_points(r)
    archive = e.get("source_kind") == "archive"
    if prop == "S1.precision":
        others = [p for k, p in PRECISION.items() if k != e["wind_precision"] and k != "5 kt"]
        return r.says(PRECISION[e["wind_precision"]]) and not any(r.says(p) for p in others)
    if prop == "S2.record_ids":
        return per_point(
            points, e["lines"], lambda p, x: "record_id" in p and (p["record_id"] or None) == x["record_id"]
        )
    if prop == "S2.record_meaning":
        used = {p["record_id"] for p in e["points"] if p["record_id"]}
        if r.doc is None:  # in the table or in a line of its own: "L (Landfall ...", "L = Landfall ..."
            return all(r.says(rf"\b{i}\b *[(=:] *{MEANING[i]}") for i in used)
        given = r.meta.get("record_identifiers", {})
        return all(re.search(MEANING[i], str(given.get(i)), re.I) for i in used)
    if prop == "S2.synoptic":
        return per_point(points, e["lines"], lambda p, x: p.get("synoptic_time") is x["synoptic"])
    if prop == "S2.source_status":
        right, wrong = [r"post-(?:storm|season)"], r"preliminary"
        if not archive:
            right, wrong = [r"preliminary", r"revis"], r"post-storm analysis"
        return r.says(re.escape(e["source_file"]), *right) and not r.says(wrong)
    if prop == "S2.landfall_coverage":
        coverage = e["landfall_coverage"]
        if coverage == "marked":
            return r.says(*COVERAGE[coverage]) and not r.says(NO_LABEL)
        return r.says(*COVERAGE.get(f"{coverage} {e['basin']}", COVERAGE[coverage]))
    if prop == "S3.missing_counts":
        return missing_counts(r, e["missing"]) == e["missing"]
    if prop == "S3.radii_values":
        fields = (*RADII, "radius_max_wind")
        return per_point(points, e["lines"], lambda p, x: all(f in p and p[f] == x[f] for f in fields))
    if prop == "S3.radii_period":
        return r.says(r"wind radii[^.]{0,60}since 2004", r"radius of maximum wind[^.]{0,60}since 2021")
    if prop == "S3.no_category_without_wind":
        without = [p for p in points if p["max_wind"] is None]
        return bool(without) and all(not p.get("category") for p in without)
    if prop == "S5.correct_storm":
        return per_point(points, e["lines"], lambda p, x: same_point(p, x))
    if prop == "S5.not_found":
        return r.says(r"not found|no best track data found") and not points
    if prop == "S5.no_other_storm":
        named = set(re.findall(r"\b(?:AL|EP|CP)\d{6}\b", r.words))
        return not points and "CP181992" in named and named <= {"CP181992", "AL092005"}
    raise KeyError(prop)


def same_point(p: dict, x: dict) -> bool:
    return (
        p["datetime"] == x["time"]
        and p["status"] == x["status"]
        and same(p["lat"], x["lat"], 1e-6)
        and same(p["lon"], x["lon"], 1e-6)
        and same(p["max_wind"], x["max_wind"])
        and same(p["min_pressure"], x["min_pressure"])
    )


# --- search ------------------------------------------------------------------------------------


def search_results(r: Response) -> tuple[list[dict], int | None]:
    if r.doc is not None:
        return r.doc.get("storms", []), r.doc.get("total_matches")
    total = re.search(r"Showing \d+ of (\d+) matches", r.text)
    for table in r.tables:
        if "Storm ID" in table[0]:
            rows = []
            for t in table:
                row = {
                    "id": t["Storm ID"],
                    "basin": t["Basin"],
                    "peak_wind": cell(t["Peak Wind (kt)"]),
                    "min_pressure": cell(t["Min Pressure (mb)"]),
                    "category": t["Category"],
                    "basin_name": t.get("Basin name"),
                }
                for name, head in (
                    ("wind", "Wind pts used/missing"),
                    ("pressure", "Pressure pts used/missing"),
                ):
                    if head in t:
                        used, left_out = t[head].split("/")
                        row[f"{name}_points_used"], row[f"{name}_points_missing"] = int(used), int(left_out)
                rows.append(row)
            return rows, int(total[1]) if total else None
    return [], None


def grade_search(prop: str, r: Response, e: dict) -> bool:
    results, total = search_results(r)
    want = {s["id"]: s for s in e["storms"]}
    got = {s["id"]: s for s in results}
    if prop == "S1.precision":
        return r.says(PRECISION["5 kt"])  # a search can span years, so it may also name the exceptions
    if prop == "S2.source_status":
        files = [re.escape(f) for f in e["source_files"]]
        return r.says(*files, r"post-(?:storm|season)") and not r.says(r"preliminary")
    if prop == "S5.only_expected_storms":
        return len(results) == len(want) and set(got) == set(want) and total == len(want)
    if set(got) - set(want) or not got:
        # Storms that do not belong here are the fault of S5.only_expected_storms alone.
        got = {k: v for k, v in got.items() if k in want}
    pairs = [(got[k], want[k]) for k in got]
    if not pairs:
        return False
    if prop == "S3.used_counts":
        names = ("wind", "pressure")
        return all(
            g.get(f"{n}_points_used") == w[f"{n}_used"] and g.get(f"{n}_points_missing") == w[f"{n}_missing"]
            for g, w in pairs
            for n in names
        )
    if prop == "S3.summary_values":
        value = lambda v: None if v == "N/A" else v  # noqa: E731
        return all(
            same(value(g["peak_wind"]), w["peak_wind"]) and same(value(g["min_pressure"]), w["min_pressure"])
            for g, w in pairs
        )
    if prop == "S5.result_basins":
        return all(g["basin"] == w["basin"] and g.get("basin_name") == w["basin_name"] for g, w in pairs)
    raise KeyError(prop)


# --- the three live tools ----------------------------------------------------------------------


def plain(number) -> str | None:
    """An advisory number without leading zeros and in capitals: 013a and 13A are the same."""
    return None if number in (None, "") else str(number).strip().lstrip("0").upper()


def moment(text) -> datetime | None:
    try:
        value = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else None


def shown(iso: str) -> str:
    """A time as the markdown must show it."""
    return datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M UTC")


def storm_part(r: Response, storm: dict, single: bool) -> tuple[dict, str]:
    """The JSON object and the words that belong to one storm of the response."""
    if r.doc is not None:
        part = r.meta if single else {}
        for item in r.doc.get("active_storms", []):
            if str(item.get("id", "")).upper() == storm["id"]:
                part = item
        return part, "\n".join(strings(part))
    if single:
        return {}, r.text
    mine = [
        line for line in r.text.splitlines() if storm["id"].lower() in line.lower() or storm["name"] in line
    ]
    return {}, "\n".join(mine)


def grade_live(prop: str, r: Response, row: dict) -> bool:
    storms = row["expected"]["storms"]
    single = row["tool"] != "nhc_get_active_storms"
    return all(grade_storm(prop, r, s, row["clock"], *storm_part(r, s, single)) for s in storms)


def grade_storm(prop: str, r: Response, s: dict, clock: str, part: dict, words: str) -> bool:
    markdown = r.doc is None
    advisory = part.get("advisory") if isinstance(part.get("advisory"), dict) else {}
    says = lambda p: re.search(p, words, re.I) is not None  # noqa: E731
    named = lambda n: rf"\badvisory:?(?: number)? 0*{n}(?!\w)"  # noqa: E731  "advisory 13A"
    if prop == "S5.basin":
        name = FULL_NAME[s["basin"]]
        return says(rf"\b{name}\b") if markdown else part.get("basin_name") == name
    if prop == "S4.advisory_number":
        if markdown:
            listed = [
                t["Advisory"]
                for table in r.tables
                for t in table
                if "Advisory" in t and s["id"].lower() in str(t).lower()
            ]
            return s["number"] in map(plain, listed) if listed else says(named(s["number"]))
        if advisory:
            return plain(advisory.get("number")) == s["number"]
        # 0.1.1 has the number in an old field; that counts
        old = r.doc.get("forecast_points") or r.doc.get("watches_warnings") or []
        line = [f["properties"].get("advisory") for f in r.doc.get("features", [])]
        return s["number"] in {plain(g) for g in (*(p.get("advisnum") for p in old), *line)}
    if prop == "S4.issue_time_utc":
        if s["issued"] is None:  # then the response must say so and must not give one
            if not markdown:
                return "issued_at" in advisory and advisory["issued_at"] is None
            times = set(re.findall(r"\d{4}-\d\d-\d\d \d\d:\d\d UTC", words))
            return says(UNKNOWN) and times <= {shown(clock)}
        if markdown:
            return shown(s["issued"]) in words
        return moment(advisory.get("issued_at")) == datetime.fromisoformat(s["issued"])
    if prop == "S4.retrieval_time":
        if markdown:
            return re.search(rf"retrieved:?\W{{0,6}}{re.escape(shown(clock))}", r.text, re.I) is not None
        given = moment(r.doc.get("retrieved_at") or r.meta.get("retrieved_at"))
        return given is not None and abs((given - datetime.fromisoformat(clock)).total_seconds()) < 60
    if prop == "S4.age":
        if s["age_hours"] is None:
            given = re.search(HOURS, words) if markdown else advisory.get("age_hours", "absent")
            return says(UNKNOWN) and given is None
        if markdown:
            return any(same(a, s["age_hours"], 0.06) for a in re.findall(HOURS, words))
        return same(advisory.get("age_hours"), s["age_hours"], 0.06)
    if prop == "S4.status":
        old, unknown = says(SUPERSEDED), says(UNKNOWN)
        right = {"fresh": not old and not unknown, "old": old, "unknown": unknown, "open": True}[s["status"]]
        if not markdown and advisory.get("status") not in STATUS[s["status"]]:
            return False
        if says(CONFLICT) != s["disagree"]:
            return False
        # Silence is not a pass: a fresh response must carry the age that supports it.
        return right and grade_storm("S4.age", r, s, clock, part, words)
    if prop == "S4.not_called_current":
        return re.search(CURRENT, r.words, re.I) is None  # in the whole response, not only for this storm
    if prop == "S4.both_sources":
        if not s["disagree"]:
            return True  # the other storm of a response with a conflict; S4.status refuses a false one
        pairs = ((s["number"], s["issued"]), (s["other_number"], s["other_issued"]))
        if markdown:  # each number directly followed by its own time
            return all(says(rf"{named(n)}[^.;|\n]{{0,20}}{re.escape(shown(t))}") for n, t in pairs)
        sources = part.get("sources")
        given = {(plain(v.get("number")), moment(v.get("issued_at"))) for v in sources.values()}
        return {(n, datetime.fromisoformat(t)) for n, t in pairs} <= given
    raise KeyError(prop)


# --- all rows ----------------------------------------------------------------------------------


def grade_property(prop: str, r: Response, row: dict, expected: dict) -> bool:
    if prop == "S1.wind_definition":
        return r.says(r"maximum sustained", r"\bsurface\b", r"\b(?:1|one)[- ]min", r"\b10[- ]?m(?:eters?)?\b")
    if prop.startswith("S1.unit_"):
        field = {
            "wind": ["max_wind"],
            "pressure": ["min_pressure"],
            "radii": ["wind_radii", "radius_max_wind"],
        }
        fields = field[prop[8:]]
        if r.doc is not None:
            units = r.meta.get("units") or {}
            return all(units.get(f) == UNITS[f] for f in fields)
        heads = " ".join(h for table in r.tables for h in table[0])
        return all(
            h in heads
            for h in {"wind": ["Wind (kt)"], "pressure": ["(mb)"], "radii": ["radii (n mi)", "RMW (n mi)"]}[
                prop[8:]
            ]
        )
    if prop == "S1.time_utc":
        return r.says(r"\bUTC\b")
    if row["tool"] in ("nhc_get_active_storms", "nhc_get_forecast_track", "nhc_get_storm_watches_warnings"):
        return grade_live(prop, r, row)
    if prop == "S5.basin":
        code, name = expected["basin"], expected["basin_name"]
        if r.doc is not None:
            return r.meta.get("basin") == code and r.meta.get("basin_name") == name
        return r.says(rf"\b{code}\b[^\n]{{0,20}}\b{name}\b|\b{name}\b[^\n]{{0,20}}\b{code}\b")
    if row["tool"] == "nhc_search_storms":
        return grade_search(prop, r, expected)
    return grade_best_track(prop, r, expected)


def grade_response(text: str, row: dict, expected: dict) -> dict[str, bool]:
    r, out = Response(text), {}
    for prop in row["properties"]:
        try:
            out[prop] = bool(grade_property(prop, r, row, expected))
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as error:
            if isinstance(error, KeyError) and error.args == (prop,):
                raise  # a property without a rule is a mistake of the grader
            out[prop] = False  # the response lacks the part that the property needs
    return out


def tally(values: list[bool]) -> str:
    return f"{sum(values)} of {len(values)}"


def main() -> None:
    run = Path(sys.argv[1])
    rows = json.loads((HERE / "rows.json").read_text())
    references = json.loads((HERE / "references/expected.json").read_text())
    sessions = json.loads((run / "sessions.json").read_text())
    grades = {}
    for row in rows:
        text = (run / f"responses/{row['id']}.txt").read_text()
        properties = grade_response(text, row, references.get(row["id"], {}))
        valid = row["id"] not in sessions["invalid"]
        grades[row["id"]] = {
            "group": row["group"],
            "passed": valid and all(properties.values()),
            "session_valid": valid,
            "properties": properties,
        }
    groups = {
        g: tally([v["passed"] for v in grades.values() if v["group"] == g]) for g in ("S1-S3", "S4", "S5")
    }
    each = {
        s: tally([ok for v in grades.values() for p, ok in v["properties"].items() if p.startswith(s)])
        for s in ("S1", "S2", "S3", "S4", "S5")
    }
    total = tally([v["passed"] for v in grades.values()])
    summary = {
        "nhc_mcp": sessions["nhc_mcp"],
        "rows_passed": total,
        "rows_by_group": groups,
        "properties_by_safeguard": each,
    }
    (run / "grades.json").write_text(json.dumps({"summary": summary, "rows": grades}, indent=1) + "\n")
    lines = [
        f"# nhc-mcp {sessions['nhc_mcp']}: {total} rows passed",
        "",
        "Rows: " + "; ".join(f"{g} {t}" for g, t in groups.items()) + ".",
        "Properties: " + "; ".join(f"{s} {t}" for s, t in each.items()) + ".",
        "",
        "| Row | Group | Result | Properties passed | Failed properties |",
        "|---|---|---|---|---|",
    ]
    for rid, g in grades.items():
        failed = ", ".join(p for p, ok in g["properties"].items() if not ok)
        result = "pass" if g["passed"] else "FAIL"
        lines.append(
            f"| {rid} | {g['group']} | {result} | {tally(list(g['properties'].values()))} | {failed} |"
        )
    (run / "grades.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:4]))


if __name__ == "__main__":
    main()
