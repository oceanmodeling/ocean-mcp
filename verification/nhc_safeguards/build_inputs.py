#!/usr/bin/env python3
"""Build the replay archives of the test rows from the files in data/sources/. No network.

One archive per situation, in the format of ocean_replay_launcher.py (index.json and bodies/):

  best_track         the two best-track files, the index page of NHC that names them, and one working
                     track. All are files as NHC served them.
  active_disagree    the active-storms file as NHC served it on 2025-08-05 (Wayback Machine). Its own
                     entries for Dexter disagree.
  live_fresh         the active-storms file as served on 2026-09-28, and a map-service response
                     CONSTRUCTED from NHC's own shapefile of the same advisory (Rachel, 6)
  live_disagree      the active-storms file as served on 2026-09-29 (Rachel at advisory 9), and a
                     map-service response CONSTRUCTED from the shapefile of advisory 8
  live_unreadable    live_fresh without any issue time of Rachel, and without the labels of the forecast
                     times, which contain it: CONSTRUCTED
  active_mixed       the file of 2026-09-25 (two storms have an intermediate advisory) with Fay's entry
                     of 2026-09-24 and without any time for Odalys: CONSTRUCTED
  session_2026_10_01 CONSTRUCTED from the values that nhc-mcp returned in a real session on
                     2026-10-01 (data/sources/session_2026-10-01.json)

Why the map-service responses are constructed: the service keeps only the current advisory, and no
archived response from a time with an active storm was found (DESIGN.md, section 3). The field names,
types and order come from an empty response of the same layer (2026-12-28). The values come from the
shapefile that NHC publishes for each advisory; all its fields exist in the layer. The layer has more:
objectid and binnumber are filled in here, idp_source, idp_filedate, idp_ingestdate and st_length(shape)
are null, and the line of a watch or warning is empty.

Usage: python3 -I build_inputs.py [--best-track-from FOLDER]
  FOLDER  has the two best-track files under their SHA-256 names; needed only if they are not in
          data/archive/best_track/bodies/ yet
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import struct
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "data/sources"
ARC = HERE / "data/archive"
INDEX_PAGE = (
    HERE.parent
    / "assistant_in_the_loop/data/archive/ian2022/bodies/9a6732e12f5443a414fcf9c179eec82e59ebb63b505e8126fa005801a7137619.html"
)
STORMS_URL = "https://www.nhc.noaa.gov/CurrentStorms.json"
MAP_URL = (
    "https://mapservices.weather.noaa.gov/tropical/rest/services/tropical/NHC_tropical_weather"
    "/MapServer/{layer}/query?where=1=1&outFields=*&f=json&returnGeometry=true"
)
EP3_FORECAST_POINTS, EP3_WATCH_WARNING = 188, 191
AL_SHA = "75202780ce56c8458f16fbef5fb8a026b99b00878dbb95c458211b3e6ef125b4"
PAC_SHA = "caece626f7038db64a803a73f5985b563693f0130f3ff16b4b0a0a93c7aa0507"
BEST_TRACK = [
    ("https://www.nhc.noaa.gov/data/", "2026-11-27T01:19:22+00:00", None),
    (
        "https://www.nhc.noaa.gov/data/hurdat/hurdat2-1851-2025-092326.txt",
        "2026-11-27T01:19:22+00:00",
        AL_SHA,
    ),
    (
        "https://www.nhc.noaa.gov/data/hurdat/hurdat2-nepac-1949-2025-092926.txt",
        "2026-11-27T01:19:24+00:00",
        PAC_SHA,
    ),
]


def key(url: str) -> dict:
    """The request key of the launcher (GET only)."""
    from urllib.parse import parse_qsl, urlsplit

    parts = urlsplit(url)
    params = sorted(parse_qsl(parts.query, keep_blank_values=True))
    return {
        "method": "GET",
        "scheme": parts.scheme,
        "host": parts.hostname,
        "port": None,
        "path": parts.path,
        "params": [list(p) for p in params],
    }


class Archive:
    """Writes one archive."""

    def __init__(self, name: str) -> None:
        self.root = ARC / name
        (self.root / "bodies").mkdir(parents=True, exist_ok=True)
        self.entries: list[dict] = []

    def add(self, url: str, body: bytes, suffix: str, ctype: str, origin: dict) -> None:
        sha = hashlib.sha256(body).hexdigest()
        name = f"bodies/{sha}{suffix}"
        if not (self.root / name).exists() or (self.root / name).read_bytes() != body:
            (self.root / name).write_bytes(body)
        self.entries.append(
            {
                "id": f"e{len(self.entries) + 1:04d}",
                "kind": "exact",
                "key": key(url),
                "url": url,
                "response": {
                    "status": 200,
                    "headers": [["content-type", ctype]],
                    "body_file": name,
                    "body_sha256": sha,
                    "bytes": len(body),
                },
                "provenance": origin,
            }
        )

    def save(self) -> None:
        doc = {"format": "ocean-replay-archive/1", "entries": self.entries, "dns": {}}
        (self.root / "index.json").write_text(json.dumps(doc, indent=1) + "\n")
        keep = {e["response"]["body_file"] for e in self.entries}
        extra = [p.name for p in (self.root / "bodies").iterdir() if f"bodies/{p.name}" not in keep]
        if extra:
            raise SystemExit(f"{self.root.name}: files not in the index: {extra}")


def read_dbf(data: bytes) -> list[dict]:
    """The rows of a dBASE III table, as text."""
    count, header, width = struct.unpack("<IHH", data[4:12])
    fields, at = [], 32
    while data[at] != 0x0D:
        fields.append((data[at : at + 11].split(b"\0")[0].decode(), data[at + 16]))
        at += 32
    rows = []
    for n in range(count):
        at, row = header + n * width + 1, {}
        for name, size in fields:
            row[name.lower()] = data[at : at + size].decode("latin-1").strip()
            at += size
        rows.append(row)
    return rows


def map_response(template: str, rows: list[dict], geometry) -> dict:
    """An empty response of the layer, filled with the given rows."""
    doc = json.loads((SRC / template).read_text())
    assert doc["features"] == []
    features = []
    for n, row in enumerate(rows, 1):
        attributes = {}
        for field in doc["fields"]:
            name, kind = field["name"], field["type"]
            value = row.get(name)
            if name == "objectid":
                value = n
            elif value in (None, ""):
                value = None
            elif kind == "esriFieldTypeDouble":
                value = float(value)
            attributes[name] = value
        features.append({"attributes": attributes, "geometry": geometry(row)})
    doc["features"] = features
    return doc


def shapefile_rows(advisory: str, table: str) -> list[dict]:
    """The table of one layer in NHC's shapefile archive of Rachel's advisory."""
    with zipfile.ZipFile(SRC / f"ep182026_5day_{advisory}.zip") as z:
        rows = read_dbf(z.read(f"ep182026-{advisory}_{table}.dbf"))
    return [{**r, "binnumber": "EP3"} for r in rows]


def points(row: dict) -> dict:
    return {"x": float(row["lon"]), "y": float(row["lat"])}


def no_line(row: dict) -> dict:
    """The tools do not read the line of a watch or warning, so it is left empty."""
    return {"paths": []}


def dump(doc: dict) -> bytes:
    return (json.dumps(doc, separators=(",", ":")) + "\n").encode()


def storms_file(stamp: str) -> tuple[bytes, dict]:
    body = (SRC / f"CurrentStorms_{stamp}.json").read_bytes()
    taken = f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[8:10]}:{stamp[10:12]}:{stamp[12:]}+00:00"
    return body, {
        "source": "archived",
        "retrieved_at": taken,
        "from": f"https://web.archive.org/web/{stamp}id_/{STORMS_URL}",
    }


def constructed(note: str) -> dict:
    return {"source": "constructed", "note": note}


def without_times(storm: dict) -> dict:
    """The same entry with every issue time removed. Advisory numbers stay."""
    storm = copy.deepcopy(storm)
    storm["lastUpdate"] = None
    for value in storm.values():
        if isinstance(value, dict) and "issuance" in value:
            value["issuance"] = None
            value["fileUpdateTime"] = None
    return storm


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--best-track-from", type=Path)
    args = ap.parse_args()

    # 1. Best-track files
    arc = Archive("best_track")
    for url, retrieved, sha in BEST_TRACK:
        if sha is None:
            body, suffix, ctype = INDEX_PAGE.read_bytes(), ".html", "text/html; charset=UTF-8"
        else:
            suffix, ctype = ".txt", "text/plain; charset=UTF-8"
            target = arc.root / f"bodies/{sha}.txt"
            if not target.exists() and args.best_track_from:
                shutil.copyfile(args.best_track_from / f"{sha}.txt", target)
            body = target.read_bytes()
            assert hashlib.sha256(body).hexdigest() == sha
        arc.add(url, body, suffix, ctype, {"source": "archived", "retrieved_at": retrieved})
    arc.add(
        "https://ftp.nhc.noaa.gov/atcf/btk/bep182026.dat",
        (SRC / "bep182026.dat").read_bytes(),
        ".dat",
        "text/plain",
        {"source": "archived", "retrieved_at": "2026-12-28T22:39:00+00:00"},
    )
    arc.save()

    def situation(name: str, storms: tuple[bytes, dict], *maps: tuple[int, dict, str]) -> None:
        archive = Archive(name)
        archive.add(STORMS_URL, storms[0], ".json", "application/json", storms[1])
        for layer, doc, note in maps:
            archive.add(
                MAP_URL.format(layer=layer), dump(doc), ".json", "application/json", constructed(note)
            )
        archive.save()

    def forecast(advisory: str, **change) -> dict:
        rows = [{**r, **change} for r in shapefile_rows(advisory, "5day_pts")]
        return map_response("map_layer_188_empty.json", rows, points)

    def watches(advisory: str, **change) -> dict:
        rows = [{**r, **change} for r in shapefile_rows(advisory, "ww_wwlin")]
        return map_response("map_layer_191_empty.json", rows, no_line)

    from_zip = "values of ep182026_5day_{}.zip from NHC's archive, in the layout of the map service; objectid and binnumber filled in, no line geometry"

    # 2. The real file in which the entries of one storm disagree
    situation("active_disagree", storms_file("20250805151409"))

    # 3. Both sources at advisory 6
    situation(
        "live_fresh",
        storms_file("20260928162550"),
        (EP3_FORECAST_POINTS, forecast("006"), from_zip.format("006")),
        (EP3_WATCH_WARNING, watches("006"), from_zip.format("006")),
    )

    # 4. The active-storms file is at advisory 9, the map service still at 8
    situation(
        "live_disagree",
        storms_file("20260929110202"),
        (EP3_FORECAST_POINTS, forecast("008"), from_zip.format("008")),
    )

    # 5. As 3, but no issue time can be read
    doc = json.loads((SRC / "CurrentStorms_20260928162550.json").read_text())
    doc["activeStorms"] = [without_times(s) if s["id"] == "ep182026" else s for s in doc["activeStorms"]]
    note = "; advdate and the labels of the forecast times removed"
    labels = {"advdate": "", "datelbl": "", "fldatelbl": "", "validtime": "", "timezone": ""}
    situation(
        "live_unreadable",
        (dump(doc), constructed("CurrentStorms of 2026-09-28T16:25:50Z; issue times of Rachel removed")),
        (EP3_FORECAST_POINTS, forecast("006", **labels), from_zip.format("006") + note),
        (EP3_WATCH_WARNING, watches("006", advdate=""), from_zip.format("006") + note),
    )

    # 6. One file with a fresh, an old and an unreadable entry
    doc = json.loads((SRC / "CurrentStorms_20260925055548.json").read_text())
    before = json.loads((SRC / "CurrentStorms_20260924002211.json").read_text())
    old_fay = next(s for s in before["activeStorms"] if s["id"] == "al062026")
    changed = []
    for storm in doc["activeStorms"]:
        if storm["id"] == "al062026":
            storm = old_fay
        elif storm["id"] == "ep162026":
            storm = without_times(storm)
        changed.append(storm)
    doc["activeStorms"] = changed
    situation(
        "active_mixed",
        (
            dump(doc),
            constructed(
                "CurrentStorms of 2026-09-25T05:55:48Z; Fay's entry replaced by the one of "
                "2026-09-24T00:22:11Z, issue times of Odalys removed"
            ),
        ),
    )

    # 7. The real case of 2026-10-01: the map service still gave the watches of advisory 13A
    session = json.loads((SRC / "session_2026-10-01.json").read_text())
    listed = json.loads(session["calls"][0]["output"])["active_storms"]
    rachel = next(s for s in listed if s["id"] == "ep182026")
    issued = {"advNum": "017", "issuance": "2026-10-01T09:00:00.000Z"}
    storm = {
        "id": rachel["id"],
        "binNumber": rachel["binNumber"],
        "name": rachel["name"],
        "classification": rachel["classification"],
        "intensity": "85",
        "pressure": rachel["pressure"],
        "movementDir": rachel["movementDir"],
        "movementSpeed": rachel["movementSpeed"],
        "lastUpdate": rachel["lastUpdate"],
        "publicAdvisory": {**issued, "url": rachel["advisory_url"]},
        "forecastAdvisory": dict(issued),
        "forecastTrack": dict(issued),
        "windWatchesWarnings": None,
    }
    rows = [
        {
            "stormname": "Rachel",
            "basin": "EP",
            "tcww": code,
            "advdate": "500 AM MST Wed Sep 30 2026",
            "advisnum": "13A",
            "stormnum": "18",
            "binnumber": "EP3",
        }
        for code in ("TWA", "TWR")
    ]
    note = "values returned by nhc-mcp in the session of 2026-10-01T09:33:55Z"
    situation(
        "session_2026_10_01",
        (
            dump({"activeStorms": [storm]}),
            constructed(
                note
                + "; advisory number, wind and the absence of watches from NHC's archived public advisory 17"
            ),
        ),
        (EP3_WATCH_WARNING, map_response("map_layer_191_empty.json", rows, no_line), note),
    )
    print("archives written:", ", ".join(sorted(p.name for p in ARC.iterdir())))


if __name__ == "__main__":
    main()
