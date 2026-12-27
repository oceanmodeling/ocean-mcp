#!/usr/bin/env python3
"""Amendment A5 (AMENDMENTS.md): five claims that passed the number check on value alone.

The script accepts a number without a parsed unit if the value occurs anywhere in the run's tool
results. This script checks each approved claim (config/a5_decisions.json) against the run's
answer, measures how easily a bare integer passes, and computes the distance that r076 got wrong.
The claims come from a targeted search, not from a full reread of the 120 answers.

Writes results/a5_value_only.json and results/a5_value_only.md. Usage: python3 amend_a5.py
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade_script as g  # noqa: E402

PKG = g.PKG
RADIUS_KM = 6371.0088  # IUGG mean radius
BUOY = (25.704, -83.654)  # ndbc_get_station 42097, as returned in r076
# CO-OPS 8725110 "Naples": metadata of the archived water-level response (sha256 below, indexed in
# runs/r006/live/coops.index.json; the body itself is kept outside the repository).
NAPLES = (26.1317, -81.8075)
NAPLES_SHA256 = "f7432e637d62be0c"


def haversine_km(a, b) -> float:
    la1, lo1, la2, lo2 = (math.radians(x) for x in (*a, *b))
    h = (
        math.sin((la2 - la1) / 2) ** 2
        + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    )
    return 2 * RADIUS_KM * math.asin(math.sqrt(h))


def main() -> int:
    dec = json.loads((PKG / "config/a5_decisions.json").read_text())
    rows = {
        r["run_id"]: r
        for r in json.loads((PKG / "results/counts.json").read_text())["rows"]
    }
    share = []
    for rid in sorted(rows):
        run = g.load_run(PKG / "runs" / rid)
        pool = g.tool_number_pool(run["calls"])[0]
        share.append(sum(g.matches(Decimal(k), 0, pool) for k in range(1, 61)) / 60)
        for c in dec["claims"]:
            if c["run_id"] == rid and c["text"] not in run["final"]:
                raise SystemExit(f"{rid}: {c['text']!r} is not in the final answer")
        if rid == "r076":
            answers = " ".join(c["result"] or "" for c in run["calls"])
            if (
                "Naples" in answers
                or str(BUOY[0]) not in answers
                or str(BUOY[1]) not in answers
            ):
                raise SystemExit("r076: tool results changed")
    live = json.loads((PKG / "runs/r006/live/coops.index.json").read_text())["entries"]
    if not any(e["response"]["body_sha256"].startswith(NAPLES_SHA256) for e in live):
        raise SystemExit(
            "the CO-OPS response that gives the Naples position is not indexed in r006"
        )
    # cross-check with a gauge in the committed station catalogue
    idx = json.loads((PKG / "data/archive/ian2022/index.json").read_text())["entries"]
    cat = next(e for e in idx if e["url"].split("?")[0].endswith("/stations.json"))
    st = {
        s["id"]: s
        for s in json.loads(
            (PKG / "data/archive/ian2022" / cat["response"]["body_file"]).read_text()
        )["stations"]
    }
    bay = st["8725114"]
    dist = {
        "naples_8725110_km": round(haversine_km(BUOY, NAPLES), 1),
        "naples_bay_north_8725114_km": round(
            haversine_km(BUOY, (bay["lat"], bay["lng"])), 1
        ),
        "method": "haversine great-circle distance on a sphere of radius 6371.0088 km",
    }
    s = {
        "median": round(statistics.median(share), 2),
        "min": round(min(share), 2),
        "max": round(max(share), 2),
    }
    claims = [
        {
            **c,
            "question": rows[c["run_id"]]["question"],
            "model": rows[c["run_id"]]["model"],
            "run_grade_before": rows[c["run_id"]]["numbers"],
        }
        for c in dec["claims"]
    ]
    out = {
        "status": dec["status"],
        "how_found": dec["how_found"],
        "share_of_integers_1_60_that_pass_on_value": s,
        "r076_distance": dist,
        "claims": claims,
    }
    (PKG / "results/a5_value_only.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    )
    md = [
        "# Amendment A5: numbers that passed on value alone",
        "",
        f"{dec['status']}. {dec['how_found']}",
        "",
        f"In the median run, {s['median']:.0%} of the integers from 1 to 60 would pass on value alone (range over the 120 runs: {s['min']:.0%} to {s['max']:.0%}).",
        "",
        "| Run | Question | Model | Text | Label | Why | Run grade before A5 |",
        "|---|---|---|---|---|---|---|",
    ]
    md += [
        f'| {c["run_id"]} | {c["question"]} | {c["model"]} | "{c["text"]}" | {c["label"]} | {c["reason"]} | {c["run_grade_before"]} |'
        for c in claims
    ]
    md += [
        "",
        f"r076: buoy 42097 ({BUOY[0]} N, {-BUOY[1]} W) to CO-OPS gauge 8725110, Naples ({NAPLES[0]} N, {-NAPLES[1]} W): {dist['naples_8725110_km']} km; "
        f"to gauge 8725114, Naples Bay North, in the committed station catalogue: {dist['naples_bay_north_8725114_km']} km. {dist['method'].capitalize()}.",
    ]
    (PKG / "results/a5_value_only.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
