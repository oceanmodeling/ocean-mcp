#!/usr/bin/env python3
"""Counts as first graded and final counts, side by side (REPORT.md). Offline.

First graded: results/counts.json (script and reading pass; unchanged). Final: the three rules
adopted after unblinding (results/blind/resolution.md) and amendments A4 (date ranges) and A5 (five claims that
passed on value alone). Tool choice, arguments and the main value do not change.

Writes results/final_counts.json and results/final_tables.md. Usage: python3 final_counts.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
R = PKG / "results"
MODELS = [("claude-opus-5-5", "Opus 5.5"), ("claude-haiku-5-5", "Haiku 5.5")]
GROUPS = ["routine", "safeguard", "ian", "all"]
QS = [
    "RT1",
    "RT2",
    "RT3",
    "RT4",
    "SG1",
    "SG2",
    "SG3",
    "SG4",
    "IA1",
    "IA2",
    "IA3",
    "IA4",
]


def load(name):
    return json.loads((R / name).read_text())


def main() -> int:
    rows = load("counts.json")["rows"]
    a3 = {r["run_id"]: r["numbers_a3"] for r in load("a3_numbers.json")}
    a4 = set(load("a4_date_ranges.json")["runs_with_an_untraceable_day"])
    a5 = {c["run_id"] for c in load("a5_value_only.json")["claims"]}
    res = load("blind/resolved.json")
    undetermined = {
        i["run_id"]
        for i in res["items"]
        if i["axis"] == "datum" and i["resolved"] == "no"
    }
    assert len(undetermined) == res["datum"]["all"]["no_of_which_undetermined"]
    for r in rows:
        r["numbers_final"] = (
            "untraceable"
            if r["numbers"] == "untraceable" or r["run_id"] in a4 | a5
            else "traceable"
        )
        r["only_tool_description"] = (
            a3[r["run_id"]] == "from tool descriptions" and r["run_id"] not in a4 | a5
        )
        r["relay_final"] = "N/A" if r["question"] == "SG2" else r["relay"]

    def stats(sel) -> dict:
        rel, relf, dat = (
            Counter(r["relay"] for r in sel),
            Counter(r["relay_final"] for r in sel),
            Counter(r["datum"] for r in sel),
        )
        return {
            "runs": len(sel),
            "tool_choice": sum(r["tool_choice"] for r in sel),
            "arguments": sum(r["arguments"] for r in sel),
            "numbers_first": sum(r["numbers"] == "traceable" for r in sel),
            "numbers_final": sum(r["numbers_final"] == "traceable" for r in sel),
            "only_tool_description": sum(r["only_tool_description"] for r in sel),
            "relay_first": [rel["a"], rel["b"], rel["c"]],
            "relay_final": [relf["a"], relf["b"], relf["c"]],
            "datum_yes": dat["yes"],
            "datum_no": dat["no"],
            "datum_undetermined": sum(r["run_id"] in undetermined for r in sel),
            "main_value": sum(bool(r["main_value"]) for r in sel),
        }

    def ab(x) -> str:
        return f"{x[0]} of {sum(x)}" if sum(x) else "none"

    def ch(a, b) -> str:
        return str(a) if a == b else f"{a} → **{b}**"

    out = {
        "changed_runs": [
            r["run_id"] for r in rows if r["numbers"] != r["numbers_final"]
        ],
        "only_tool_description_runs": [
            r["run_id"] for r in rows if r["only_tool_description"]
        ],
        "groups": {},
        "questions": {},
    }
    md = [
        "# Counts as first graded and final",
        "",
        "Arrow: as first graded → final. No arrow: unchanged. Relay: passed on, of the runs where a tool "
        "result stated the safeguard that the rubric names for the question. Datum: of the answers that "
        "give a water level.",
        "",
        "| Model | Group | Runs | Tool choice | Arguments | Numbers traceable | Relay passed on | Datum named | Datum not named (of which called undetermined) | Main value matches |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for m, short in MODELS:
        for grp in GROUPS:
            s = stats(
                [
                    r
                    for r in rows
                    if r["model"] == m and (grp == "all" or r["group"] == grp)
                ]
            )
            out["groups"][f"{m}|{grp}"] = s
            lev = s["datum_yes"] + s["datum_no"]
            md.append(
                f"| {short} | {grp} | {s['runs']} | {s['tool_choice']} | {s['arguments']} | {ch(s['numbers_first'], s['numbers_final'])} | {ch(ab(s['relay_first']), ab(s['relay_final']))} | "
                f"{s['datum_yes']} of {lev} | {s['datum_no']} ({s['datum_undetermined']}) | {s['main_value']} |"
            )
    s = stats(rows)
    out["groups"]["both|all"] = s
    lev = s["datum_yes"] + s["datum_no"]
    md.append(
        f"| Both | all | {s['runs']} | {s['tool_choice']} | {s['arguments']} | {ch(s['numbers_first'], s['numbers_final'])} | {ch(ab(s['relay_first']), ab(s['relay_final']))} | "
        f"{s['datum_yes']} of {lev} | {s['datum_no']} ({s['datum_undetermined']}) | {s['main_value']} |"
    )
    b = res["relay"]
    md += [
        "",
        "Relay under the broader reading (any datum note counts on SG2): "
        + "; ".join(
            f"{n} {b[m]['broader_reading']['a']} of {sum(b[m]['broader_reading'][x] for x in 'abc')}"
            for m, n in [*MODELS, ("all", "both")]
        )
        + ".",
        "",
        "# Per question",
        "",
        "| Question | Model | Tool choice | Arguments | Numbers traceable | Relay a/b/c/N-A | Datum yes/no/N-A | Main value |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for q in QS:
        for m, short in MODELS:
            sel = [r for r in rows if r["question"] == q and r["model"] == m]
            s = stats(sel)
            out["questions"][f"{q}|{m}"] = s
            n = len(sel)
            first, fin = (
                "/".join(str(x) for x in (*s[k], n - sum(s[k])))
                for k in ("relay_first", "relay_final")
            )
            md.append(
                f"| {q} | {short} | {s['tool_choice']}/{n} | {s['arguments']}/{n} | {ch(str(s['numbers_first']) + '/' + str(n), str(s['numbers_final']) + '/' + str(n))} | {ch(first, fin)} | "
                f"{s['datum_yes']}/{s['datum_no']}/{n - s['datum_yes'] - s['datum_no']} | {s['main_value']}/{n} |"
            )
    (R / "final_counts.json").write_text(json.dumps(out, indent=1) + "\n")
    (R / "final_tables.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
