#!/usr/bin/env python3
"""Is every field of the 0.1.1 responses still there, with an identical value?

Compares the responses of results/baseline_0.1.1 and results/final_0.2.0 row by row. JSON and GeoJSON: every
old path must exist in the new document with the same value. Markdown: every old line must be there, and
every old table row must be the beginning of the new row. Lists of storms are matched by identifier.

Differences are listed, not judged. Those that are intended are in REPORT.md.

Usage: python3 -I compare_versions.py      writes results/old_fields.json
"""

from __future__ import annotations

import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"


def walk(old, new, path: str = "") -> list[str]:
    """Paths of the old document that are missing or different in the new one."""
    if isinstance(old, dict):
        if not isinstance(new, dict):
            return [f"{path}: was an object"]
        out = []
        for key, value in old.items():
            where = f"{path}.{key}" if path else key
            out += walk(value, new[key], where) if key in new else [f"{where}: missing"]
        return out
    if isinstance(old, list):
        if old and all(isinstance(x, dict) and "id" in x for x in old):
            by_id = {x["id"]: x for x in new}
            gone = [x["id"] for x in old if x["id"] not in by_id]
            out = [f"{path}: no longer returned: {', '.join(gone)}"] if gone else []
            return out + [
                d for x in old if x["id"] in by_id for d in walk(x, by_id[x["id"]], f"{path}[{x['id']}]")
            ]
        if len(old) != len(new):
            return [f"{path}: {len(old)} items, now {len(new)}"]
        return [d for n, (a, b) in enumerate(zip(old, new)) for d in walk(a, b, f"{path}[{n}]")]
    return [] if old == new and type(old) is type(new) else [f"{path}: {old!r}, now {new!r}"]


def lines(old: str, new: str) -> list[str]:
    """Old markdown lines that are not in the new text, also not as the beginning of a longer line."""
    left = new.splitlines()
    out = []
    for line in filter(None, old.splitlines()):
        start = line.removesuffix("|").rstrip()
        match = next((n for n in left if n == line or n.startswith(start)), None)
        out += [] if match is not None else [line]
    return out


def main() -> None:
    report = {}
    for path in sorted((RESULTS / "baseline_0.1.1/responses").iterdir()):
        old, new = path.read_text(), (RESULTS / "final_0.2.0/responses" / path.name).read_text()
        try:
            report[path.stem] = walk(json.loads(old), json.loads(new))
        except ValueError:
            report[path.stem] = lines(old, new)
    (RESULTS / "old_fields.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    same = [k for k, v in report.items() if not v]
    print(f"{len(same)} of {len(report)} rows: every old field is there with an identical value")
    for row, found in report.items():
        for text in found[:4]:
            print(f"  {row}: {text[:200]}")
        if len(found) > 4:
            print(f"  {row}: ... {len(found) - 4} more")


if __name__ == "__main__":
    main()
