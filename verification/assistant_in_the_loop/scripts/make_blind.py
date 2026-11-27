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


def agree(key_path: Path, form: Path) -> int:
    data = key_path.read_text()
    sealed = (OUT / "SEALED_key.sha256").read_text().split()[0]
    if hashlib.sha256(data.encode()).hexdigest() != sealed:
        raise SystemExit("key does not match the sealed SHA-256")
    key = {k["item"]: k for k in json.loads(data)["items"]}
    author = {int(r["item"]): r for r in csv.DictReader(open(form))}
    out = {"items": len(key), "axes": {}}
    for axis, labels in AXES:
        pairs = [
            (str(key[i]["pass"][axis]), author[i][axis].strip())
            for i in key
            if author.get(i, {}).get(axis, "").strip()
            and key[i]["pass"][axis] in labels
        ]
        out["axes"][axis] = {
            "n": len(pairs),
            "agree": sum(a == b for a, b in pairs),
            "percent": round(100 * sum(a == b for a, b in pairs) / len(pairs), 1)
            if pairs
            else None,
            "kappa": kappa(pairs, labels),
            "disagreements": [
                {
                    "item": i,
                    "pass": key[i]["pass"][axis],
                    "author": author[i][axis].strip(),
                }
                for i in key
                if author.get(i, {}).get(axis, "").strip()
                and key[i]["pass"][axis] in labels
                and str(key[i]["pass"][axis]) != author[i][axis].strip()
            ],
        }
    (OUT / "agreement.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "make":
        sys.exit(make(Path(sys.argv[2])))
    sys.exit(agree(Path(sys.argv[2]), Path(sys.argv[3])))
