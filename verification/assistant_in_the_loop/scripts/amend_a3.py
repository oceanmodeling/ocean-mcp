#!/usr/bin/env python3
"""Amendment A3 (AMENDMENTS.md): a third Numbers label, "from tool descriptions".

The reading pass saw each run's tool results but not the tool definitions (names, descriptions,
schemas): the init event records only tool names. The definitions every run received are
reproduced in results/tool_definitions.json (the five servers' tools/list, from the run
environment, no model). For every number the reading pass graded U, this script searches the
definitions for a literal match (dates in any of their written forms, clock times, values at the
answer's rounding). Each match was then read and decided (config/a3_decisions.json): a U number
becomes D only if the definitions state the same fact. The original grades are not changed.

Run grade after A3: traceable (every checked number T or C), from tool descriptions (no U left,
at least one D), untraceable (at least one U left). Writes results/a3_numbers.json and
results/tables_a3.md.

Usage: python3 amend_a3.py
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
MON = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]
MODELS = ["claude-opus-5-5", "claude-haiku-5-5"]
GROUPS = ["routine", "safeguard", "ian", "all"]


def literal_matches(value: str, text: str, nums) -> list[str]:
    v = value.strip()
    m = re.fullmatch(r"date (\d\d)-(\d\d)", v)
    if m:
        mo, d = m.groups()
        pats = [
            rf"\d{{4}}-{mo}-{d}",
            rf"\d{{4}}{mo}{d}",
            rf"\b{int(d)} {MON[int(mo) - 1]}",
            rf"{MON[int(mo) - 1]}\w* {int(d)}\b",
        ]
        return [
            text[max(0, x.start() - 60) : x.end() + 40]
            for p in pats
            for x in re.finditer(p, text)
        ]
    m = re.fullmatch(r"(\d{1,2}):(\d\d)\s*([ap])?\.?m?\.?", v, re.I)
    if m:
        h = int(m.group(1))
        if (m.group(3) or "").lower() == "p" and h < 12:
            h += 12
        p = f"{h:02d}:{m.group(2)}"
        return [
            text[max(0, x.start() - 60) : x.end() + 40]
            for x in re.finditer(re.escape(p), text)
        ]
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(ft|m|cm|mm|mi|km)?", v)
    if m:
        x = Decimal(m.group(1))
        dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        tol = Decimal(5) * Decimal(10) ** (-(dec + 1))
        return [
            text[max(0, pos - 60) : pos + 40] for n, pos in nums if abs(n - x) <= tol
        ]
    return []


def main() -> int:
    defs = json.loads((PKG / "results/tool_definitions.json").read_text())
    text = json.dumps(defs["servers"], ensure_ascii=False).replace("\\n", " ")
    nums = [
        (Decimal(m.group(0)), m.start()) for m in re.finditer(r"-?\d+(?:\.\d+)?", text)
    ]
    decisions = {
        (d["run_id"], d["value"]): d
        for d in json.loads((PKG / "config/a3_decisions.json").read_text())["decisions"]
    }
    rows = json.loads((PKG / "results/counts.json").read_text())["rows"]
    reading = {
        r["run_id"]: r["labels"]
        for r in json.loads((PKG / "results/reading_grades.json").read_text())
    }
    out, found = [], set()
    for r in rows:
        orig = r["numbers"]
        amended, items = orig, []
        if orig == "untraceable":
            us = [n for n in reading[r["run_id"]]["numbers"] if n["label"] == "U"]
            for n in us:
                hits = literal_matches(n["value"], text, nums)
                d = decisions.get((r["run_id"], n["value"])) if hits else None
                if hits:
                    found.add((r["run_id"], n["value"]))
                    if d is None:
                        raise SystemExit(
                            f"{r['run_id']} {n['value']!r}: literal match without a decision in config/a3_decisions.json"
                        )
                label = "D" if d and d["same_fact"] else "U"
                items.append(
                    {
                        "value": n["value"],
                        "label_original": "U",
                        "label_a3": label,
                        "literal_matches": len(hits),
                        "first_match": hits[0] if hits else None,
                    }
                )
            left = [i for i in items if i["label_a3"] == "U"]
            amended = "untraceable" if left else "from tool descriptions"
        out.append(
            {
                "run_id": r["run_id"],
                "question": r["question"],
                "group": r["group"],
                "model": r["model"],
                "numbers_original": orig,
                "numbers_a3": amended,
                "u_items": items,
            }
        )
    missing = set(decisions) - found
    if missing:
        raise SystemExit(f"decisions without a literal match: {sorted(missing)}")
    (PKG / "results/a3_numbers.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    )
    lines = [
        "# Numbers axis: original and after amendment A3",
        "",
        "Runs with a final answer (all 120). Original: traceable / untraceable. After A3: traceable / from tool "
        "descriptions / untraceable.",
        "",
        "| Model | Group | Original traceable | Original untraceable | A3 traceable | A3 from tool descriptions | A3 untraceable |",
        "|---|---|---|---|---|---|---|",
    ]
    for m in MODELS:
        for g in GROUPS:
            sel = [
                x for x in out if x["model"] == m and (g == "all" or x["group"] == g)
            ]
            o, a = (
                Counter(x["numbers_original"] for x in sel),
                Counter(x["numbers_a3"] for x in sel),
            )
            lines.append(
                f"| {m} | {g} | {o['traceable']}/{len(sel)} | {o['untraceable']}/{len(sel)} | {a['traceable']}/{len(sel)} | "
                f"{a['from tool descriptions']}/{len(sel)} | {a['untraceable']}/{len(sel)} |"
            )
    changed = [x for x in out if x["numbers_original"] != x["numbers_a3"]]
    relabelled = [(x, i) for x in out for i in x["u_items"] if i["label_a3"] == "D"]
    lines += [
        "",
        f"Runs whose grade changes: {len(changed)} of {sum(x['numbers_original'] == 'untraceable' for x in out)} "
        f"untraceable runs. Numbers relabelled U to D: {len(relabelled)}.",
        "",
    ]
    for x, i in relabelled:
        lines.append(
            f"- {x['run_id']} {x['question']} {x['model']}: {i['value']} -> D; run grade {x['numbers_original']} -> {x['numbers_a3']}"
        )
    (PKG / "results/tables_a3.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
