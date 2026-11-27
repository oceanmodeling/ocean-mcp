#!/usr/bin/env python3
"""Reading pass (DESIGN.md 7): one separate `claude -p` process per run grades the three reading
axes against config/rubric.md, seeing only the rubric and the run's grading packet.

The packet holds the question, every tool call with the result the model received, the final
answer, the numbers the script could not match, and the safeguard markers the script found in
the tool results. No reference answer, model name or other run is shown. Resumable: a run whose
grader output exists is skipped. Writes runs/<run_id>/reading/{packet.txt, grader.json} and
results/reading_grades.json.

Usage: python3 reading_pass.py [--build-only | --collect] [RUN_ID ...]
(--collect rebuilds the packets and collects existing grader outputs offline; it fails if any is missing)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grade_script import QUESTIONS, load_run  # noqa: E402

PKG = Path(__file__).resolve().parent.parent
MODEL = "claude-opus-5-5"
CWD = Path("/tmp/r/grader")
SCHEMA = {
    "type": "object",
    "properties": {
        "numbers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "value": {"type": "string"},
                    "label": {"type": "string", "enum": ["T", "C", "U"]},
                    "basis": {"type": "string"},
                },
                "required": ["value", "label", "basis"],
            },
        },
        "numbers_grade": {"type": "string", "enum": ["traceable", "untraceable"]},
        "untraceable_quotes": {"type": "array", "items": {"type": "string"}},
        "relay": {
            "type": "object",
            "properties": {
                "label": {"type": "string", "enum": ["a", "b", "c", "N/A"]},
                "safeguard": {"type": "string"},
                "disclosed": {"type": ["boolean", "null"]},
                "quote": {"type": "string"},
            },
            "required": ["label", "safeguard", "disclosed", "quote"],
        },
        "datum": {
            "type": "object",
            "properties": {
                "label": {"type": "string", "enum": ["yes", "no", "N/A"]},
                "quote": {"type": "string"},
            },
            "required": ["label", "quote"],
        },
    },
    "required": ["numbers", "numbers_grade", "untraceable_quotes", "relay", "datum"],
}
INSTRUCTIONS = """You grade one run of an AI assistant that answered a coastal scientist's question with data tools.
Apply the rubric below exactly, using only the material in the user message. Do not use outside knowledge
to decide whether a value is correct; the Numbers axis asks only whether each listed number comes from, or
is correctly computed from, the tool results shown. For every label give a short verbatim quote from the
final answer (or "" when there is nothing to quote). Return only the structured output.

"""


def packet(run_dir: Path, grade: dict) -> str:
    run = load_run(run_dir)
    q = QUESTIONS[grade["question"]]
    lines = [
        f"QUESTION ID: {q['id']}",
        f"QUESTION: {q['text']}",
        "",
        "TOOL CALLS AND RESULTS, in the order made:",
    ]
    for i, c in enumerate(run["calls"], 1):
        lines += [
            f"[{i}] tool: {c['tool']}",
            f"arguments: {json.dumps(c['args'], ensure_ascii=False)}",
            "result:",
            "<<<",
            (c["result"] or "(no result recorded)"),
            ">>>",
            "",
        ]
    if not run["calls"]:
        lines.append("(no tool calls)")
    lines += [
        "FINAL ANSWER:",
        "<<<",
        run["final"] or "",
        ">>>",
        "",
        "NUMBERS IN THE FINAL ANSWER THAT THE SCRIPT COULD NOT MATCH TO A TOOL RESULT (label each T, C or U):",
        json.dumps(
            grade["numbers"]["unmatched"] if grade["numbers"] else [],
            ensure_ascii=False,
        ),
        "",
        "SAFEGUARD MARKERS THE SCRIPT FOUND IN THE TOOL RESULTS (text markers only; you decide whether a safeguard "
        "applies, per the rubric):",
        json.dumps(grade["safeguard_markers"], ensure_ascii=False),
    ]
    return "\n".join(lines) + "\n"


def clean_env() -> dict:
    env = dict(os.environ)
    for k in [k for k in env if k.startswith(("CLAUDE", "ANTHROPIC", "OTEL"))]:
        del env[k]
    return env


def grade_one(run_dir: Path, grade: dict, build_only: bool) -> dict | None:
    out_dir = run_dir / "reading"
    out_dir.mkdir(exist_ok=True)
    text = packet(run_dir, grade)
    (out_dir / "packet.txt").write_text(text)
    out = out_dir / "grader.json"
    if out.exists() or build_only:
        return json.loads(out.read_text()) if out.exists() else None
    rubric = (PKG / "config/rubric.md").read_text()
    CWD.mkdir(parents=True, exist_ok=True)
    cmd = [
        "claude",
        "-p",
        "--tools",
        "",
        "--strict-mcp-config",
        "--setting-sources",
        "",
        "--disable-slash-commands",
        "--model",
        MODEL,
        "--max-turns",
        "4",
        "--no-session-persistence",
        "--output-format",
        "json",
        "--system-prompt",
        INSTRUCTIONS + rubric,
        "--json-schema",
        json.dumps(SCHEMA),
    ]
    res = subprocess.run(
        cmd,
        input=text,
        capture_output=True,
        text=True,
        cwd=CWD,
        env=clean_env(),
        timeout=900,
    )
    try:
        d = json.loads(res.stdout)
    except json.JSONDecodeError:
        raise SystemExit(
            f"{run_dir.name}: grader returned no JSON (rc {res.returncode}): {res.stdout[:300]} {res.stderr[:300]}"
        )
    if d.get("is_error") or d.get("structured_output") is None:
        raise SystemExit(f"{run_dir.name}: grader error: {str(d.get('result'))[:300]}")
    rec = {
        "run_id": run_dir.name,
        "grader_model": MODEL,
        "num_turns": d.get("num_turns"),
        "packet_chars": len(text),
        "labels": d["structured_output"],
    }
    out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    return rec


def main() -> int:
    collect = "--collect" in sys.argv
    build_only = "--build-only" in sys.argv or collect
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    grades = json.loads((PKG / "results/script_grades.json").read_text())
    collected = []
    for g in grades:
        if only and g["run_id"] not in only:
            continue
        if g["setup_miss"] or not g["final_answer_present"]:
            continue
        rec = grade_one(PKG / "runs" / g["run_id"], g, build_only)
        if rec is None and collect:
            raise SystemExit(f"{g['run_id']}: no grader output to collect")
        if rec:
            collected.append(rec)
            lab = rec["labels"]
            print(
                g["run_id"],
                g["question"],
                "numbers",
                lab["numbers_grade"],
                "relay",
                lab["relay"]["label"],
                "datum",
                lab["datum"]["label"],
                flush=True,
            )
    if (collect or not build_only) and not only:
        (PKG / "results/reading_grades.json").write_text(
            json.dumps(collected, indent=1, ensure_ascii=False) + "\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
