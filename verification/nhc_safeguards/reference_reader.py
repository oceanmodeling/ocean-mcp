#!/usr/bin/env python3
"""Expected values of the best-track and search rows, read directly from the archived files.

Standard library only. This script does not import nhc_mcp and shares no code with it. It was
written from NHC's two format descriptions (documents/nhc_documents.json: HURDAT2-AL, HURDAT2-PAC)
and, for the working track, from NHC's README of the ATCF folders (ATCF-README) and the deck format
text that this README names (ABDECK).

Missing-value codes, as documented: wind -99, pressure -999, wind radii -999, radius of maximum wind
-999. Any other negative number stops the script. In the working track a blank field is missing, and
so is a wind outside 10-250 kt, a pressure outside 850-1050 mb or a radius of maximum wind of 0,
because the text gives these ranges. For wind radii it says "0 for no radius in quadrant, blank for
unknown". Two readings of mine: a radius of maximum wind of 0 is missing (the text gives both "0 - 999"
and "0 < MRD"), and a threshold above the wind of a time, for which the file has no line, counts as 0.
Values are counted per time, not per line.

Usage: python3 -I reference_reader.py            write references/expected.json for rows.json
       python3 -I reference_reader.py --all OUT  write the summary of every storm of both files
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARC = HERE / "data/archive/best_track"
FULL_NAME = {"AL": "Atlantic", "EP": "Northeast Pacific", "CP": "North Central Pacific"}
FILE_OF = {"AL": "hurdat2-1851-2025-092326.txt", "EP": "hurdat2-nepac-1949-2025-092926.txt"}
FILE_OF["CP"] = FILE_OF["EP"]
SYNOPTIC = {"0000", "0600", "1200", "1800"}
RADII = ("radii_34kt", "radii_50kt", "radii_64kt")


def archived(ending: str) -> str:
    """The text of the archived file whose URL ends with ``ending``."""
    index = json.loads((ARC / "index.json").read_text())
    entry = next(e for e in index["entries"] if e["url"].endswith(ending))
    return (ARC / entry["response"]["body_file"]).read_text()


def number(text: str, code: int) -> int | None:
    """A number of the file, or None for its missing-value code."""
    value = int(text)
    if value == code:
        return None
    if value < 0:
        raise ValueError(f"undocumented code {value}")
    return value


def degrees(text: str) -> float:
    sign = -1 if text[-1] in "SW" else 1
    return sign * float(text[:-1])


def read_best_track(ending: str) -> dict[str, dict]:
    """All storms of one best-track file, by identifier."""
    storms: dict[str, dict] = {}
    lines = archived(ending).splitlines()
    at = 0
    while at < len(lines):
        sid, name, count = (part.strip() for part in lines[at].split(",")[:3])
        assert len(sid) == 8 and sid[:2] in FULL_NAME and sid not in storms, lines[at]
        points = []
        for line in lines[at + 1 : at + 1 + int(count)]:
            f = [part.strip() for part in line.split(",")]
            assert len(f[0]) == 8 and len(f[1]) == 4, line
            radii = [number(v, -999) for v in f[8:20]]
            points.append(
                {
                    "time": f"{f[0]} {f[1]} UTC",
                    "record_id": f[2] or None,
                    "synoptic": f[1] in SYNOPTIC,
                    "status": f[3],
                    "lat": degrees(f[4]),
                    "lon": degrees(f[5]),
                    "max_wind": number(f[6], -99),
                    "min_pressure": number(f[7], -999),
                    "radii_34kt": radii[0:4],
                    "radii_50kt": radii[4:8],
                    "radii_64kt": radii[8:12],
                    "radius_max_wind": number(f[20], -999),
                }
            )
        storms[sid] = {"id": sid, "name": name, "points": points}
        at += 1 + int(count)
    return storms


def in_range(text: str, low: int, high: int) -> int | None:
    return int(text) if text and low <= int(text) <= high else None


def read_working_track(sid: str) -> dict:
    """One working track. A time has one line per wind-radii threshold; they are joined here."""
    lines, times = [], {}
    for line in archived(f"b{sid.lower()}.dat").splitlines():
        f = [part.strip() for part in line.split(",")]
        assert f[4] == "BEST" and int(f[5]) == 0, line
        minute = f[3] or "00"
        lat = int(f[6][:-1]) / 10 * (-1 if f[6][-1] == "S" else 1)
        lon = int(f[7][:-1]) / 10 * (-1 if f[7][-1] == "W" else 1)
        wind = in_range(f[8], 10, 250)
        point = {
            "time": f"{f[2][:4]}-{f[2][4:6]}-{f[2][6:8]} {f[2][8:]}:{minute} UTC",
            "record_id": None,
            "synoptic": f[2][8:] + minute in SYNOPTIC,
            "status": f[10],
            "lat": lat,
            "lon": lon,
            "max_wind": wind,
            "min_pressure": in_range(f[9], 850, 1050),
            "radius_max_wind": in_range(f[19], 1, 999),
        }
        lines.append(point)
        joined = times.setdefault(point["time"], dict(point))
        if f[11] in ("34", "50", "64"):
            values = [int(v) if v else None for v in f[13:17]]
            joined[f"radii_{f[11]}kt"] = [values[0]] * 4 if f[12] == "AAA" else values
    for point in times.values():
        for name in RADII:
            weaker = point["max_wind"] is not None and point["max_wind"] < int(name[6:8])
            point.setdefault(name, [0] * 4 if weaker else [None] * 4)
    lines = [times[line["time"]] for line in lines]
    return {"id": sid, "points": list(times.values()), "lines": lines}


def missing(points: list[dict]) -> dict:
    """Missing values per field; for the radii per quadrant (NE, SE, SW, NW)."""
    out: dict = {"points": len(points)}
    for name in ("max_wind", "min_pressure", "radius_max_wind"):
        out[name] = sum(p[name] is None for p in points)
    for name in RADII:
        out[name] = [sum(p[name][q] is None for p in points) for q in range(4)]
    return out


def landfall_coverage(sid: str) -> str:
    """What NHC's description says about landfall labels for the storm's basin and year.

    marked          landfalls are marked
    us_only         Atlantic to 1950: only those in the continental United States
    not_hawaii      Pacific from 1989: all but those in Hawaii
    not_listed      the period is not among those for which it says that landfalls are marked
    no_identifiers  the working track has no record identifiers at all (set in expected_for)
    """
    year = int(sid[4:])
    if sid[:2] == "AL":
        if year <= 1950:
            return "us_only"
        return "not_listed" if 1971 <= year <= 1990 else "marked"
    return "not_hawaii" if year >= 1989 else "not_listed"


def wind_precision(sid: str) -> str:
    """nearest 10 kt, nearest 5 kt, or crude (Pacific 1949 to 1969: 5 kt, "only crudely estimated")."""
    year = int(sid[4:])
    if sid[:2] == "AL":
        return "10 kt" if year <= 1885 else "5 kt"
    return "crude" if year <= 1969 else "5 kt"


def describe(storm: dict) -> dict:
    sid = storm["id"]
    return {
        "id": sid,
        "basin": sid[:2],
        "basin_name": FULL_NAME[sid[:2]],
        "missing": missing(storm["points"]),
        "landfall_coverage": landfall_coverage(sid),
        "wind_precision": wind_precision(sid),
    }


def search_result(storm: dict) -> dict:
    winds = [p["max_wind"] for p in storm["points"] if p["max_wind"] is not None]
    pressures = [p["min_pressure"] for p in storm["points"] if p["min_pressure"] is not None]
    count, basin = len(storm["points"]), storm["id"][:2]
    return {
        "id": storm["id"],
        "name": storm["name"],
        "basin": basin,
        "basin_name": FULL_NAME[basin],
        "peak_wind": max(winds, default=None),
        "wind_used": len(winds),
        "wind_missing": count - len(winds),
        "min_pressure": min(pressures, default=None),
        "pressure_used": len(pressures),
        "pressure_missing": count - len(pressures),
    }


def expected_for(row: dict, files: dict[str, dict]) -> dict:
    args = row["arguments"]
    if row["tool"] == "nhc_search_storms":
        wanted = [args["basin"].upper()] if args.get("basin") else list(FULL_NAME)
        found = [
            search_result(s)
            for storms in files.values()
            for sid, s in storms.items()
            if sid[:2] in wanted and int(sid[4:]) == args["year"]
        ]
        used = sorted({FILE_OF[r["basin"]] for r in found})
        return {"storms": sorted(found, key=lambda r: r["id"]), "source_files": used}
    sid = args["storm_id"]
    if sid.endswith("2026"):
        storm, source, status = read_working_track(sid), f"b{sid.lower()}.dat", "working"
    else:
        source, status = FILE_OF[sid[:2]], "archive"
        storm = files[source].get(sid)
    if storm is None:
        return {"exists": False, "basin": sid[:2], "basin_name": FULL_NAME[sid[:2]]}
    out = {"exists": True, "source_file": source, "source_kind": status, **describe(storm)}
    if status == "working":  # the file has no record identifiers, and no statement on precision
        out.update(landfall_coverage="no_identifiers", wind_precision=None)
    return {**out, "points": storm["points"], "lines": storm.get("lines", storm["points"])}


def main() -> None:
    files = {name: read_best_track(name) for name in sorted(set(FILE_OF.values()))}
    if sys.argv[1:2] == ["--all"]:
        summary = [
            {**describe(s), "record_ids": [p["record_id"] for p in s["points"]]}
            for storms in files.values()
            for s in storms.values()
        ]
        Path(sys.argv[2]).write_text(json.dumps(summary) + "\n")
        print(f"{len(summary)} storms")
        return
    rows = json.loads((HERE / "rows.json").read_text())
    expected = {r["id"]: expected_for(r, files) for r in rows if "expected" not in r}
    (HERE / "references").mkdir(exist_ok=True)
    (HERE / "references/expected.json").write_text(json.dumps(expected, indent=1) + "\n")
    print(f"expected values of {len(expected)} rows written")


if __name__ == "__main__":
    main()
