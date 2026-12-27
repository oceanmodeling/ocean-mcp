#!/usr/bin/env python3
"""Amendment A4 (AMENDMENTS.md): both days of a date range.

The original extraction reads one day of a month-once date range ("9-11 October", "Sept 28-29")
as a date and the other as a bare integer, which then passes if that value occurs anywhere in the
run's tool results. This script reruns the number check on all runs with the corrected extraction
(grade_script.extract(..., ranges=True)), checks that the original extraction still reproduces the
original grades, lists every day it had not read as a date and attaches the label the author
approved (config/a4_decisions.json).

Writes results/a4_date_ranges.json and results/a4_date_ranges.md. Usage: python3 amend_a4.py
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade_script as g  # noqa: E402

PKG = g.PKG


def full_dates(calls) -> set[str]:
    """yyyy-mm-dd dates that occur in the run's tool results."""
    out = set()
    for c in calls:
        r = c["result"] or ""
        out |= {"-".join(m) for m in re.findall(r"\b(20\d\d)-(\d\d)-(\d\d)", r)}
        out |= {"-".join(m) for m in re.findall(r"\b(20\d\d)(\d\d)(\d\d)\b", r)}
    return out


def main() -> int:
    dec = json.loads((PKG / "config/a4_decisions.json").read_text())
    todo = {(d["run_id"], d["range"], d["day"]): d for d in dec["lost_days"]}
    rows = {
        r["run_id"]: r
        for r in json.loads((PKG / "results/counts.json").read_text())["rows"]
    }
    script = {
        s["run_id"]: s
        for s in json.loads((PKG / "results/script_grades.json").read_text())
    }
    found = []
    for rid in sorted(rows):
        run = g.load_run(PKG / "runs" / rid)
        q = g.QUESTIONS[run["meta"]["question"]]
        if g.number_check(run["final"], run["calls"], q) != script[rid]["numbers"]:
            raise SystemExit(
                f"{rid}: the original extraction no longer reproduces the original grade"
            )
        norm = (
            run["final"]
            .replace("\u2212", "-")
            .replace("\u2013", " - ")
            .replace("\u2014", " - ")
        )
        have = full_dates(run["calls"])
        for r in g.date_ranges(norm)[0]:
            text = r["text"].rstrip(".")
            first_form = (
                text[0].isdigit()
            )  # "9 - 11 October" loses its first day, "Sept 28 - 29" its second
            day = r["ends"][0] if first_form else r["ends"][1]
            d = todo.pop((rid, text, day), None)
            if d is None:
                raise SystemExit(
                    f"{rid} {text} {day}: no proposed label in config/a4_decisions.json"
                )
            in_tool = sorted(x for x in have if x[5:] == day)
            if d["label"] == "T" and not in_tool:
                raise SystemExit(
                    f"{rid} {day}: labelled T but no tool result has the date"
                )
            found.append(
                {
                    "run_id": rid,
                    "question": q["id"],
                    "model": rows[rid]["model"],
                    "group": rows[rid]["group"],
                    "range": text,
                    "day": day,
                    "full_date_in_tool_result": in_tool,
                    "label": d["label"],
                    "reason": d["reason"],
                    "run_grade_now": rows[rid]["numbers"],
                }
            )
        # the corrected check on the whole answer must differ from the original only by these days
        new = g.number_check(run["final"], run["calls"], q, ranges=True)["unmatched"]
        extra = Counter(new) - Counter(script[rid]["numbers"]["unmatched"])
        mine = Counter(
            f"date {f['day']}"
            for f in found
            if f["run_id"] == rid and not f["full_date_in_tool_result"]
        )
        if extra != mine:
            raise SystemExit(
                f"{rid}: the corrected check adds {dict(extra)}, the list has {dict(mine)}"
            )
    if todo:
        raise SystemExit(f"labels without a range: {sorted(todo)}")

    out = {
        "status": dec["status"],
        "newly_found": found,
        "runs_with_an_untraceable_day": sorted(
            {f["run_id"] for f in found if f["label"] == "U"}
        ),
    }
    (PKG / "results/a4_date_ranges.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    )
    md = [
        "# Amendment A4: both days of a date range",
        "",
        f"{dec['status']}.",
        "",
        "T = the full date is in a tool result; W = suggested window for a follow-up request, not a data claim; U = untraceable.",
        "",
        "| Run | Question | Model | Range in the answer | Day not read before | Full date in a tool result | Label | Why | Run grade before A4 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    md += [
        f"| {f['run_id']} | {f['question']} | {f['model']} | {f['range']} | {f['day']} | {', '.join(f['full_date_in_tool_result']) or 'no'} | {f['label']} | {f['reason']} | {f['run_grade_now']} |"
        for f in found
    ]
    (PKG / "results/a4_date_ranges.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
