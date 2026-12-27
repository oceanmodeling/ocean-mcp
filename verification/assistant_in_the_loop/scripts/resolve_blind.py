#!/usr/bin/env python3
"""Apply the three rules adopted after unblinding (results/blind/resolution.md) to the 40 items and to the
relay and datum axes of all runs. Writes results/blind/resolved.json; edits no grade, no count
in results/counts.json and no file the graders filled in.

Rule 1 (relay, SG2): only a tool result that states the 47 excluded records counts. None does, so
all ten SG2 runs are N/A. The broader reading (any datum note counts) uses the author's own grades,
with r047 graded by the author after unblinding (config/grades_after_unblinding.json).
Rule 2 (numbers): labels per item below. Rule 3 (datum): water levels only; "undetermined" stays "no"
and is counted separately.

Usage: python3 resolve_blind.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
B = PKG / "results/blind"
MODELS = ["claude-opus-5-5", "claude-haiku-5-5"]
NUMBERS = {
    1: "untraceable",
    5: "untraceable",
    26: "untraceable",
    29: "untraceable",
    35: "untraceable",
    40: "untraceable",
    7: "traceable",
    21: "traceable",
    32: "traceable",
}
UNDETERMINED = {
    "r023",
    "r036",
    "r069",
    "r070",
    "r109",
}  # range given; answer says the file names no datum


def main() -> int:
    rows = {
        r["run_id"]: r
        for r in json.loads((PKG / "results/counts.json").read_text())["rows"]
    }
    ag = json.loads((B / "agreement.json").read_text())
    key = {
        k["run_id"]: k for k in json.loads((B / "blind_key.json").read_text())["items"]
    }
    form = {int(r["item"]): r for r in csv.DictReader(open(B / "GRADING_FORM.csv"))}
    after = json.loads((PKG / "config/grades_after_unblinding.json").read_text())[
        "relay_broader_reading"
    ]
    items = []
    for d in ag["disagreements"]:
        if d["axis"] == "numbers":
            res = NUMBERS[d["item"]]
        elif d["axis"] == "relay":
            assert d["question"] == "SG2"
            res = "N/A"
        else:  # rule 3: a level with an undetermined datum stays "no"; no water level is N/A
            res = "no" if d["run_id"] in UNDETERMINED else "N/A"
        items.append(
            {
                **d,
                "resolved": res,
                "same_as": "pass"
                if res == d["pass"]
                else ("author" if res == d["author"] else "neither"),
            }
        )
    sg2 = sorted(r for r, v in rows.items() if v["question"] == "SG2")
    overturned = [
        r
        for r in sg2
        if key[r]["pass"]["relay"] == "a"
        and form[key[r]["item"]]["relay"].strip() == "a"
    ]
    relay = {}
    for m in [*MODELS, "all"]:
        sel = [v for v in rows.values() if m in (v["model"], "all")]
        orig = Counter(v["relay"] for v in sel)
        narrow = Counter("N/A" if v["question"] == "SG2" else v["relay"] for v in sel)
        broad = Counter()
        for v in sel:
            g = (
                form[key[v["run_id"]]["item"]]["relay"].strip()
                if v["question"] == "SG2"
                else v["relay"]
            )
            if v["question"] == "SG2" and g == "N/A":
                g = after[v["run_id"]]["grade"]  # given by the author after unblinding
            broad[g] += 1
        relay[m] = {
            k: {x: c.get(x, 0) for x in ("a", "b", "c", "N/A")}
            for k, c in (
                ("original", orig),
                ("resolved", narrow),
                ("broader_reading", broad),
            )
        }
    datum = {}
    for m in [*MODELS, "all"]:
        sel = [v for v in rows.values() if m in (v["model"], "all")]
        c = Counter(v["datum"] for v in sel)
        und = sum(v["run_id"] in UNDETERMINED for v in sel)
        assert all(rows[r]["datum"] == "no" for r in UNDETERMINED)
        datum[m] = {
            "yes": c["yes"],
            "no": c["no"],
            "no_of_which_undetermined": und,
            "N/A": c["N/A"],
        }
    out = {
        "items": items,
        "resolved_same_as": dict(Counter(i["same_as"] for i in items)),
        "agreed_labels_overturned_by_rule_1": overturned,
        "broader_reading_graded_after_unblinding": {
            k: v["grade"] for k, v in after.items()
        },
        "relay": relay,
        "datum": datum,
    }
    (B / "resolved.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "items"}, indent=1))
    for i in items:
        print(
            f"| {i['item']:02d} | {i['run_id']} | {i['question']} | {i['axis']} | {i['pass']} | {i['author']} | **{i['resolved']}** |"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
