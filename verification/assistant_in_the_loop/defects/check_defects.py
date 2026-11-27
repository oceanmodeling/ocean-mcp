#!/usr/bin/env python3
"""Evidence for defects D1 and D2 (DESIGN.md 10): one replay and one live check each, no model.

D1  erddap-mcp 0.1.3, erddap_get_griddap_data, WP1 N4 request (MUR SST): markdown output.
D2  stofs-mcp 0.3.0, stofs_get_station_forecast, WP1 R2 request (8571421): markdown vs JSON.

Replay: the unchanged WP1 launcher in replay mode on the WP1 base archive, under unshare -rn.
Live: the same launcher in record mode into a scratch archive, so the live bytes are kept and
their SHA-256 can be compared with the archived ones. Writes defects/evidence/.

Usage: python check_defects.py ENV_PYTHON WP1_BASE_ARCHIVE_DIR RAW_DIR
(ENV_PYTHON must hold erddap-mcp 0.1.3 and stofs-mcp 0.3.0 and the mcp package)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import common  # noqa: E402

N4 = {
    "server_url": "https://coastwatch.pfeg.noaa.gov/erddap",
    "dataset_id": "jplMURSST41",
    "variables": ["analysed_sst"],
    "time_range": ["2024-07-15T09:00:00Z", "2024-07-15T09:00:00Z"],
    "latitude_range": [40.8, 42.0],
    "longitude_range": [-72.2, -70.8],
    "stride": 1,
}
R2 = {
    "station_id": "8571421",
    "model": "2d_global",
    "product": "cwl",
    "cycle_date": "2026-10-30",
    "cycle_hour": "12",
}
CHECKS = {
    "D1": (
        "erddap_mcp",
        [
            ("erddap_get_griddap_data", {**N4, "response_format": "markdown"}),
            (
                "erddap_get_griddap_data",
                {**N4, "response_format": "json", "max_records": 30000},
            ),
        ],
    ),
    "D2": (
        "stofs_mcp",
        [
            ("stofs_get_station_forecast", {**R2, "response_format": "markdown"}),
            ("stofs_get_station_forecast", {**R2, "response_format": "json"}),
        ],
    ),
}


def summarise(defect: str, texts: list[str]) -> dict:
    md, js = texts
    if defect == "D1":
        rows = [ln for ln in md.splitlines() if ln.startswith("|")][2:]
        empty = [ln for ln in rows if re.fullmatch(r"\|(\s*\|)+", ln.strip())]
        d = json.loads(js)
        vals = [r.get("analysed_sst") for r in d.get("data", [])]
        finite = [v for v in vals if isinstance(v, (int, float))]
        return {
            "markdown_table_rows": len(rows),
            "markdown_rows_all_cells_empty": len(empty),
            "markdown_footer": md.strip().splitlines()[-1],
            "json_record_count": d.get("record_count"),
            "json_finite_values": len(finite),
            "json_min": min(finite) if finite else None,
            "json_max": max(finite) if finite else None,
            "json_chars": len(js),
        }
    d = json.loads(js)
    vals = [v for v in d["values"] if v is not None]
    return {
        "markdown_mentions_exclusion": bool(
            re.search(r"(?i)exclu|sentinel|no-data|no data|\b47 (records|values)", md)
        ),
        "markdown_summary_line": next(
            (ln for ln in md.splitlines() if ln.startswith("**Min**")), None
        ),
        "markdown_total_points": re.search(r"Total points\*\*: (\d+)", md).group(1)
        if "Total points" in md
        else None,
        "json_excluded_model_records": d.get("excluded_model_records"),
        "json_values": len(d["values"]),
        "json_min": min(vals),
        "json_max": max(vals),
    }


def run(
    defect: str, python: str, mode: str, archive: Path, log: Path, errlog: Path
) -> tuple[list[str], list[dict]]:
    module, calls = CHECKS[defect]
    args = [
        "-I",
        str(common.WP1_LAUNCHER),
        "--mode",
        mode,
        "--archive",
        str(archive),
        "--log",
        str(log),
        "-m",
        module,
    ]
    cmd = ("unshare", ["-rn", python, *args]) if mode == "replay" else (python, args)
    log.unlink(missing_ok=True)
    res = common.run_calls(cmd[0], cmd[1], common.server_env(log.parent), calls, errlog)
    events = [
        {
            k: e.get(k)
            for k in (
                "event",
                "method",
                "url",
                "status",
                "bytes",
                "body_sha256",
                "rule",
                "entry_id",
            )
        }
        for e in common.read_log(log)
        if e["event"] in ("served", "recorded", "replay_miss")
    ]
    return [r["text"] for r in res], events


def main() -> int:
    python, base, raw = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    out_dir = HERE / "evidence"
    out_dir.mkdir(exist_ok=True)
    report = {"checked_at": common.utcnow()}
    for defect in CHECKS:
        d = raw / "defects" / defect
        d.mkdir(parents=True, exist_ok=True)
        r_texts, r_events = run(
            defect,
            python,
            "replay",
            base,
            d / "replay_http.jsonl",
            d / "replay_stderr.txt",
        )
        live_arc = d / "live_archive"
        if (live_arc / "index.json").exists():
            raise SystemExit(f"{live_arc} exists; the live check is run once")
        l_texts, l_events = run(
            defect,
            python,
            "record",
            live_arc,
            d / "live_http.jsonl",
            d / "live_stderr.txt",
        )
        report[defect] = {
            "calls": CHECKS[defect][1],
            "replay": {"http": r_events, "summary": summarise(defect, r_texts)},
            "live": {"http": l_events, "summary": summarise(defect, l_texts)},
            "same_bytes_live_vs_archive": sorted(
                e["body_sha256"] for e in r_events if e["body_sha256"]
            )
            == sorted(e["body_sha256"] for e in l_events if e["body_sha256"]),
        }
        for kind, texts in (("replay", r_texts), ("live", l_texts)):
            (out_dir / f"{defect}_{kind}_markdown_head.txt").write_text(
                "\n".join(texts[0].splitlines()[:25]) + "\n"
            )
        print(
            defect,
            json.dumps({k: report[defect][k] for k in ("same_bytes_live_vs_archive",)}),
            json.dumps(report[defect]["replay"]["summary"])[:300],
            "|",
            json.dumps(report[defect]["live"]["summary"])[:300],
        )
    (out_dir / "check_defects.json").write_text(json.dumps(report, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
