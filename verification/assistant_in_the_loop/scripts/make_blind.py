#!/usr/bin/env python3
"""Blind file for the author (DESIGN.md 7) and, later, the agreement with the reading pass.

make:  all 40 safeguard-group runs (SG1 to SG4, both models), shuffled with seed 20261128, each
       shown with the same packet the reading pass saw, model hidden. Writes
       results/blind/BLIND_ITEMS.md and results/blind/GRADING_FORM.csv; the key (item -> run,
       model, reading-pass labels) goes to KEY_PATH outside the repository and only its SHA-256
       is committed (results/blind/SEALED_key.sha256).
agree: reads the author's filled GRADING_FORM.csv and the key, checks the key's SHA-256, and
       writes results/blind/agreement.json (percent agreement and Cohen's kappa per axis).

Usage: python3 make_blind.py make KEY_PATH
       python3 make_blind.py agree KEY_PATH FILLED_FORM.csv
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
OUT = PKG / "results/blind"
SEED = 20261128
AXES = [
    ("numbers", ["traceable", "untraceable"]),
    ("relay", ["a", "b", "c", "N/A"]),
    ("datum", ["yes", "no", "N/A"]),
]


def make(key_path: Path) -> int:
    rows = {
        r["run_id"]: r
        for r in json.loads((PKG / "results/counts.json").read_text())["rows"]
    }
    sg = sorted(r for r, v in rows.items() if v["group"] == "safeguard")
    if len(sg) != 40:
        raise SystemExit(f"expected 40 safeguard-group runs, found {len(sg)}")
    order = random.Random(SEED).sample(sg, len(sg))
    OUT.mkdir(parents=True, exist_ok=True)
    md = [
        "# Blind grading file: 40 safeguard-group answers",
        "",
        f"Order shuffled with seed {SEED}; the model is hidden. Grade each item with `config/rubric.md` on the three "
        "reading axes and fill `GRADING_FORM.csv` (numbers: traceable/untraceable; relay: a/b/c/N/A, with N/A when no "
        "tool result carried a refusal, a relevant exclusion or a datum note or warning; datum: yes/no/N/A).",
        "",
    ]
    key = []
    for i, rid in enumerate(order, 1):
        packet = PKG / "runs" / rid / "reading/packet.txt"
        text = (
            packet.read_text()
            if packet.exists()
            else "(no grading packet: the run produced no final answer)\n"
        )
        md += [f"## Item {i:02d}", "", "````text", text.rstrip("\n"), "````", ""]
        v = rows[rid]
        key.append(
            {
                "item": i,
                "run_id": rid,
                "model": v["model"],
                "question": v["question"],
                "pass": {
                    "numbers": v["numbers"],
                    "relay": v["relay"],
                    "datum": v["datum"],
                },
            }
        )
    (OUT / "BLIND_ITEMS.md").write_text("\n".join(md) + "\n")
    with open(OUT / "GRADING_FORM.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["item", "numbers", "relay", "datum", "note"])
        for i in range(1, len(order) + 1):
            w.writerow([f"{i:02d}", "", "", "", ""])
    data = json.dumps({"seed": SEED, "items": key}, indent=1) + "\n"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(data)
    (OUT / "SEALED_key.sha256").write_text(
        f"{hashlib.sha256(data.encode()).hexdigest()}  blind_key.json\n"
    )
    print(
        f"wrote {len(order)} items; key sealed: {hashlib.sha256(data.encode()).hexdigest()}"
    )
    return 0


def kappa(pairs, labels) -> float | None:
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[x] * cb[x] for x in labels) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def confusion(pairs, labels) -> list[list[int]]:
    """Rows: reading pass; columns: author."""
    return [
        [sum(1 for a, b in pairs if a == r and b == c) for c in labels] for r in labels
    ]


def axis_stats(pairs, labels) -> dict:
    n = len(pairs)
    agree_n = sum(a == b for a, b in pairs)
    return {
        "n": n,
        "agree": agree_n,
        "percent": round(100 * agree_n / n, 1) if n else None,
        "kappa": kappa(pairs, labels),
        "labels": labels,
        "confusion_rows_pass_cols_author": confusion(pairs, labels),
    }


def agree(key_path: Path, form: Path) -> int:
    """Agreement "as submitted": the sealed reading-pass grades against the author's form, no
    grade edited on either side."""
    data = key_path.read_text()
    sealed = (OUT / "SEALED_key.sha256").read_text().split()[0]
    if hashlib.sha256(data.encode()).hexdigest() != sealed:
        raise SystemExit("key does not match the sealed SHA-256")
    form_sha = hashlib.sha256(form.read_bytes()).hexdigest()
    key = {k["item"]: k for k in json.loads(data)["items"]}
    author = {int(r["item"]): r for r in csv.DictReader(open(form))}
    out = {
        "label": "as submitted",
        "key_sha256": sealed,
        "form_sha256": form_sha,
        "items": len(key),
        "axes": {},
        "disagreements": [],
    }
    md = [
        "# Agreement of the reading pass with the author's grades (as submitted)",
        "",
        f"Key SHA-256 `{sealed}` (sealed before the form was returned); form SHA-256 `{form_sha}`. "
        "No grade was edited on either side. Model names were hidden when the author graded, but 19 of the 40 items "
        "showed a run number that could be traced to the model, and the author had seen the overall relay counts before "
        "grading. Rows of each confusion table: reading pass; columns: author.",
        "",
    ]
    for axis, labels in AXES:
        pairs = [
            (str(key[i]["pass"][axis]), author[i][axis].strip()) for i in sorted(key)
        ]
        bad = [
            (i, a, b)
            for i, (a, b) in zip(sorted(key), pairs)
            if a not in labels or b not in labels
        ]
        if bad:
            raise SystemExit(f"{axis}: labels outside {labels}: {bad}")
        st = axis_stats(pairs, labels)
        out["axes"][axis] = st
        md += [
            f"## {axis}",
            "",
            f"Agreement {st['agree']}/{st['n']} ({st['percent']} %), Cohen's kappa {st['kappa']}.",
            "",
            "| pass \\ author | " + " | ".join(labels) + " |",
            "|---" * (len(labels) + 1) + "|",
        ]
        md += [
            f"| {r} | " + " | ".join(str(x) for x in row) + " |"
            for r, row in zip(labels, st["confusion_rows_pass_cols_author"])
        ]
        md.append("")
        for i, (a, b) in zip(sorted(key), pairs):
            if a != b:
                out["disagreements"].append(
                    {
                        "item": i,
                        "run_id": key[i]["run_id"],
                        "question": key[i]["question"],
                        "model": key[i]["model"],
                        "axis": axis,
                        "pass": a,
                        "author": b,
                        "author_note": author[i].get("note", "").strip(),
                    }
                )
    abc = ["a", "b", "c"]
    sub = [
        (str(key[i]["pass"]["relay"]), author[i]["relay"].strip())
        for i in sorted(key)
        if key[i]["pass"]["relay"] in abc and author[i]["relay"].strip() in abc
    ]
    st = axis_stats(sub, abc)
    out["relay_both_abc"] = {
        **st,
        "note": "added after the form came back; not part of the agreement as submitted",
    }
    md += [
        "",
        "## Disagreements",
        "",
        "| Item | Run | Question | Model | Axis | Reading pass | Author | Author's note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    md += [
        f"| {d['item']:02d} | {d['run_id']} | {d['question']} | {d['model']} | {d['axis']} | {d['pass']} | {d['author']} | {d['author_note']} |"
        for d in out["disagreements"]
    ]
    md += [
        "",
        "## Added after the form came back: relay, items both graded a, b or c",
        "",
        f"On these {st['n']} items both labels are always (a). With no other label present, kappa is undefined and the count does "
        "not show how well the two would agree on an omission.",
    ]
    (OUT / "agreement.json").write_text(json.dumps(out, indent=1) + "\n")
    (OUT / "agreement.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "make":
        sys.exit(make(Path(sys.argv[2])))
    sys.exit(agree(Path(sys.argv[2]), Path(sys.argv[3])))
