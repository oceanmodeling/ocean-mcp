#!/usr/bin/env python3
"""Record the two supplementary archives (DESIGN.md 5.2) with the unchanged WP1 launcher.

For each archive and server, one MCP stdio session runs the listed calls in record mode; the
archive holds every HTTP request those calls make. CO-OPS water-level requests over the master
ranges are then marked as CO-OPS masters (the WP1 slice rule serves their sub-ranges) after a
byte-exact round-trip check. Writes data/archive/<name>/index.json, bodies/, record_calls.json.

Usage: python record_archives.py ENV_PYTHON RAW_DIR [supp2026|ian2022 ...]
(run with the environment's Python; it needs the mcp package)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

GAUGES_2026 = {
    "8443970": (42.3539, -71.0503),
    "9751381": (18.3181, -64.7242),
    "8571421": (38.2206, -76.0386),
}
GAUGES_IAN = {"8725520": (26.6478, -81.8711), "8726520": (27.7606, -82.6269)}
EXPAND = ["details", "datums"]


def supp2026() -> dict:
    coops = [("coops_list_stations", {})]
    coops += [
        ("coops_find_nearest_stations", {"latitude": la, "longitude": lo})
        for la, lo in GAUGES_2026.values()
    ]
    for st in GAUGES_2026:
        coops += [
            ("coops_get_station", {"station_id": st}),
            ("coops_get_station", {"station_id": st, "expand": EXPAND}),
            ("coops_get_datums", {"station_id": st, "units": "metric"}),
        ]
        for interval in (None, "6"):
            a = {
                "station_id": st,
                "begin_date": "20261029",
                "end_date": "20261102",
                "datum": "MLLW",
                "units": "metric",
                "time_zone": "gmt",
                "response_format": "json",
            }
            if interval:
                a["interval"] = interval
            coops.append(("coops_get_water_levels", a))
    stofs = [("stofs_get_system_info", {})]
    for m in ("2d_global", "3d_atlantic"):
        stofs += [
            ("stofs_list_cycles", {"model": m, "date": "20261030", "num_days": 2}),
            ("stofs_list_stations", {"model": m}),
        ]
        stofs += [
            ("stofs_list_stations", {"model": m, "near_lat": la, "near_lon": lo})
            for la, lo in GAUGES_2026.values()
        ]
    ndbc = [
        ("ndbc_get_station", {"station_id": "41009"}),
        ("ndbc_find_nearest_stations", {"latitude": 28.50, "longitude": -80.18}),
    ]
    ww3 = [("ww3_find_buoys", {"latitude": 28.50, "longitude": -80.18})]
    return {"coops": coops, "stofs": stofs, "ndbc": ndbc, "ww3": ww3}


def ian2022() -> dict:
    nhc = [
        ("nhc_get_best_track", {"storm_id": "AL092022"}),
        ("nhc_search_storms", {"name": "Ian", "year": 2022}),
    ]
    coops = [("coops_list_stations", {"state": "FL"})]
    coops += [
        ("coops_find_nearest_stations", {"latitude": la, "longitude": lo})
        for la, lo in GAUGES_IAN.values()
    ]
    for st in GAUGES_IAN:
        coops += [
            ("coops_get_station", {"station_id": st}),
            ("coops_get_station", {"station_id": st, "expand": EXPAND}),
            ("coops_get_datums", {"station_id": st, "units": "metric"}),
            ("coops_get_datums", {"station_id": st, "units": "english"}),
            ("coops_get_extreme_water_levels", {"station_id": st}),
            ("coops_get_peak_storm_events", {"station_id": st}),
        ]
        for tool, begin, end in (
            ("coops_get_water_levels", "20220923", "20221003"),
            ("coops_get_tide_predictions", "20220927", "20220929"),
        ):
            for datum in ("MLLW", "MHHW", "MSL", "NAVD"):
                for units in ("metric", "english"):
                    for interval in (None, "6"):
                        a = {
                            "station_id": st,
                            "begin_date": begin,
                            "end_date": end,
                            "datum": datum,
                            "units": units,
                            "time_zone": "gmt",
                            "response_format": "json",
                            "max_records": 5000,
                        }
                        if interval:
                            a["interval"] = interval
                        coops.append((tool, a))
    ndbc = [
        ("ndbc_get_station", {"station_id": "42097"}),
        ("ndbc_find_nearest_stations", {"latitude": 25.704, "longitude": -83.654}),
    ]
    ww3 = [
        (
            "ww3_get_buoy_history",
            {
                "station_id": "42097",
                "year": 2022,
                "response_format": "json",
                "max_records": 50,
            },
        ),
        ("ww3_find_buoys", {"latitude": 25.704, "longitude": -83.654}),
    ]
    return {"nhc": nhc, "coops": coops, "ndbc": ndbc, "ww3": ww3}


MASTER_RANGES = {
    "supp2026": ("20261029", "20261102"),
    "ian2022": ("20220923", "20221003"),
}


def mark_masters(name: str, wp1) -> int:
    root = common.ARCHIVES[name][0]
    arc = wp1.Archive(root, writable=True)
    lo, hi = MASTER_RANGES[name]
    n = 0
    for e in arc.doc["entries"]:
        k = e["key"]
        p = dict((a, b) for a, b in k["params"])
        if (
            (k["host"], k["path"])
            == ("api.tidesandcurrents.noaa.gov", "/api/prod/datagetter")
            and p.get("product") == "water_level"
            and (p.get("begin_date"), p.get("end_date")) == (lo, hi)
            and e["response"]["status"] == 200
        ):
            e["kind"] = "coops_master"
            arc.verified_master(e)  # raises unless the body round-trips byte-exactly
            n += 1
    arc.save()
    return n


def main() -> int:
    python, raw = sys.argv[1], Path(sys.argv[2])
    names = sys.argv[3:] or ["supp2026", "ian2022"]
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("wp1", common.WP1_LAUNCHER)
    wp1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wp1)
    for name in names:
        root = common.ARCHIVES[name][0]
        if (root / "index.json").exists():
            raise SystemExit(
                f"{root} already holds an archive; refusing to record over it"
            )
        root.mkdir(parents=True)
        plan = {"supp2026": supp2026, "ian2022": ian2022}[name]()
        record = {"archive": name, "started_at": common.utcnow(), "sessions": []}
        for server, calls in plan.items():
            logdir = raw / "record" / name
            logdir.mkdir(parents=True, exist_ok=True)
            args = [
                "-I",
                str(common.WP1_LAUNCHER),
                "--mode",
                "record",
                "--archive",
                str(root),
                "--log",
                str(logdir / f"{server}_http.jsonl"),
                "-m",
                common.SERVERS[server],
            ]
            res = common.run_calls(
                python,
                args,
                common.server_env(logdir),
                calls,
                logdir / f"{server}_stderr.txt",
                pause=1.0,
            )
            record["sessions"].append(
                {
                    "server": server,
                    "calls": [
                        {
                            k: r[k]
                            for k in (
                                "tool",
                                "arguments",
                                "sent_at",
                                "is_error",
                                "text_sha256",
                            )
                        }
                        | {"chars": len(r["text"])}
                        for r in res
                    ],
                }
            )
            errs = sum(r["is_error"] for r in res)
            print(f"{name} {server}: {len(res)} calls, {errs} tool errors")
        record["finished_at"] = common.utcnow()
        record["coops_masters"] = mark_masters(name, wp1)
        (root / "record_calls.json").write_text(json.dumps(record, indent=1) + "\n")
        idx = json.loads((root / "index.json").read_text())
        print(
            f"{name}: {len(idx['entries'])} archived responses, {record['coops_masters']} CO-OPS masters"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
