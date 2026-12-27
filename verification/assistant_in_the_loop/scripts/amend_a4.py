#!/usr/bin/env python3
"""Amendment A4 (AMENDMENTS.md): both days of a date range. PROPOSED labels; changes no count.

The original extraction reads one day of a month-once date range ("9-11 October", "Sept 28-29")
as a date and the other as a bare integer, which then passes if that value occurs anywhere in the
run's tool results. This script reruns the number check on all runs with the corrected extraction
(grade_script.extract(..., ranges=True)), lists every day the original had not read as a date,
attaches the proposed label (config/a4_decisions.json) and shows what the counts would become.

It also lists, separately, five claims that are not date ranges but passed for the same reason
(a value-only match). They are outside A4 and need their own decision.

Writes results/a4_proposed.json and results/a4_proposed.md. Usage: python3 amend_a4.py
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade_script as g  # noqa: E402

PKG = g.PKG
MODELS = ["claude-opus-5-5", "claude-haiku-5-5"]
GROUPS = ["routine", "safeguard", "ian", "all"]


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
    a3 = {
        r["run_id"]: r["numbers_a3"]
        for r in json.loads((PKG / "results/a3_numbers.json").read_text())
    }
    script = {
        s["run_id"]: s
        for s in json.loads((PKG / "results/script_grades.json").read_text())
    }
    found, coverage = [], []
    for rid in sorted(rows):
        run = g.load_run(PKG / "runs" / rid)
        q = g.QUESTIONS[run["meta"]["question"]]
        if g.number_check(run["final"], run["calls"], q) != script[rid]["numbers"]:
            raise SystemExit(
                f"{rid}: the original extraction no longer reproduces the original grade"
            )
        pool = g.tool_number_pool(run["calls"])[0]
        coverage.append(sum(g.matches(Decimal(k), 0, pool) for k in range(1, 61)) / 60)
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
    if todo:
        raise SystemExit(f"labels without a range: {sorted(todo)}")

    def grade(rid, extra_u) -> str:
        return (
            "untraceable"
            if rows[rid]["numbers"] == "untraceable" or rid in extra_u
            else "traceable"
        )

    u_a = {f["run_id"] for f in found if f["label"] == "U"}
    u_b = u_a | {v["run_id"] for v in dec["value_only_matches"]}
    tables = {}
    for name, extra in (("now", set()), ("a4", u_a), ("a4_plus", u_b)):
        for m in MODELS:
            for grp in GROUPS:
                sel = [
                    rid
                    for rid, r in rows.items()
                    if r["model"] == m and (grp == "all" or r["group"] == grp)
                ]
                tr = sum(grade(rid, extra) == "traceable" for rid in sel)
                # fully traceable if tool descriptions counted: A3's runs with no other untraceable number
                desc = sum(
                    a3[rid] == "from tool descriptions" and rid not in extra
                    for rid in sel
                )
                tables[f"{name}|{m}|{grp}"] = {
                    "runs": len(sel),
                    "traceable": tr,
                    "untraceable": len(sel) - tr,
                    "would_be_traceable_with_descriptions": desc,
                }
    out = {
        "status": dec["status"],
        "newly_found": found,
        "value_only_matches": dec["value_only_matches"],
        "share_of_integers_1_60_matching_by_value": {
            "median": round(statistics.median(coverage), 2),
            "min": round(min(coverage), 2),
            "max": round(max(coverage), 2),
        },
        "counts": tables,
    }
    (PKG / "results/a4_proposed.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    )
    md = [
        "# Amendment A4: both days of a date range (proposed)",
        "",
        f"**{dec['status']}.**",
        "",
        "T = the full date is in a tool result; W = suggested window for a follow-up request, not a data claim; U = untraceable.",
        "",
        "| Run | Question | Model | Range in the answer | Day not read before | Full date in a tool result | Proposed | Why | Run grade now |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    md += [
        f"| {f['run_id']} | {f['question']} | {f['model']} | {f['range']} | {f['day']} | {', '.join(f['full_date_in_tool_result']) or 'no'} | {f['label']} | {f['reason']} | {f['run_grade_now']} |"
        for f in found
    ]
    c = out["share_of_integers_1_60_matching_by_value"]
    md += [
        "",
        "## Outside A4: other numbers that passed on value alone",
        "",
        "The script accepts a number without a parsed unit if the value occurs anywhere in the run's tool results. "
        f"In the median run {c['median']:.0%} of the integers 1 to 60 would pass that way (range {c['min']:.0%} to {c['max']:.0%}). A targeted "
        "search (time and distance units, and claim types already ruled on) found five such claims. It was not a full re-read, so "
        '"traceable" remains an upper bound.',
        "",
        "| Run | Text | Proposed | Why | Run grade now |",
        "|---|---|---|---|---|",
    ]
    md += [
        f'| {v["run_id"]} | "{v["text"]}" | {v["label"]} | {v["reason"]} | {rows[v["run_id"]]["numbers"]} |'
        for v in dec["value_only_matches"]
    ]
    md += [
        "",
        "## What the Numbers counts would become",
        "",
        "Runs with every number traceable to a tool result; in brackets, further runs that would be fully traceable if tool descriptions counted.",
        "",
        "| Model | Group | Now | With A4 | With A4 and the five claims above |",
        "|---|---|---|---|---|",
    ]
    for m in MODELS:
        for grp in GROUPS:
            cells = [tables[f"{n}|{m}|{grp}"] for n in ("now", "a4", "a4_plus")]
            md.append(
                f"| {m} | {grp} | "
                + " | ".join(
                    f"{x['traceable']}/{x['runs']} (+{x['would_be_traceable_with_descriptions']})"
                    for x in cells
                )
                + " |"
            )
    (PKG / "results/a4_proposed.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
