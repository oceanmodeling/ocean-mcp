#!/usr/bin/env python3
"""Compare the files a run wrote with the committed ones: identical, or equal within a tolerance.

The last digits of a floating-point number can depend on the processor. A file that is not identical
to the committed one still passes if it differs only in decimal numbers, each within the tolerance:

- the relative difference is below 1e-12, or
- both values are smaller than 0.001 in size and the absolute difference is below 1e-12.

Everything else must match exactly: all other text, the order and number of lines, whole numbers
(counts, station numbers, dates) and checksums. A .gz file is compared by its content. Figures and
other binary files must be identical byte for byte. A run that passes only within the tolerance says
so in its last lines and names the files. A larger difference fails, and both values are shown.

Usage: python3 compare_results.py PACKAGE --count N [--outputs DIR]
       python3 compare_results.py PACKAGE --count N --save
  PACKAGE    folder beside this script; its results/SHA256SUMS lists the files
  --count    how many files the list must have, so that a shortened list is noticed
  --save     before a run: keep a copy of the committed files in PACKAGE/.committed/
  --outputs  compare the files of another copy of the package, for example an earlier run
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RELATIVE = 1e-12
ABSOLUTE = 1e-12
NEAR_ZERO = 1e-3
SHOWN = 10  # differences printed per file
# A decimal number: 0.5, -1.2e-07 or 5e-05, and not part of a word, a version or a checksum.
NUMBER = re.compile(
    r"(?<![\w.])[-+]?(?:\d+\.\d*|\.\d+|\d(?=[eE][-+]?\d))(?:[eE][-+]?\d+)?(?!\w|\.\d)"
)


def sha256(data: bytes) -> str:
    """SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


def close(a: float, b: float) -> bool:
    """Whether two numbers are equal within the tolerance."""
    size, difference = max(abs(a), abs(b)), abs(a - b)
    if difference == 0 or difference < RELATIVE * size:
        return True
    return size < NEAR_ZERO and difference < ABSOLUTE


def read_list(package: Path, count: int) -> dict[str, str]:
    """The listed files with their SHA-256; stops if the list is damaged."""
    listed = {}
    for n, line in enumerate(
        (package / "results/SHA256SUMS").read_text().splitlines(), 1
    ):
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](\S.*)", line)
        if not match or match[2] in listed:
            raise SystemExit(f"results/SHA256SUMS is damaged: line {n}")
        listed[match[2]] = match[1]
    if len(listed) != count:
        raise SystemExit(
            f"results/SHA256SUMS is damaged: {len(listed)} files, not {count}"
        )
    return listed


def committed(package: Path, name: str, sha: str) -> bytes | None:
    """The committed content of a file: saved before the run, in place, or in its committed .gz."""
    for path in (package / ".committed" / name, package / name):
        if path.is_file() and sha256(data := path.read_bytes()) == sha:
            return data
    for path in (package / ".committed" / f"{name}.gz", package / f"{name}.gz"):
        if path.is_file() and sha256(data := gzip.decompress(path.read_bytes())) == sha:
            return data
    return None


def save(package: Path, listed: dict[str, str]) -> int:
    """Keep the committed files, because the run overwrites them."""
    absent = []
    for name, sha in listed.items():
        dest = package / ".committed" / name
        if dest.is_file() and sha256(dest.read_bytes()) == sha:
            continue
        if (data := committed(package, name, sha)) is None:
            absent.append(name)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    if absent:
        print("Not the committed files; restore them from Git before a run:")
        print("\n".join(f"  {name}" for name in absent))
        return 1
    print(f"{len(listed)} committed files kept for the comparison")
    return 0


def compare(old: bytes, new: bytes, name: str) -> tuple[list[str], int, float]:
    """Problems, number of values that differ within the tolerance, largest relative difference."""
    if name.endswith(".gz"):
        old, new = gzip.decompress(old), gzip.decompress(new)
    if old == new:
        return [], 0, 0.0
    try:
        a, b = old.decode("utf-8"), new.decode("utf-8")
    except UnicodeDecodeError:
        return ["binary file, not identical"], 0, 0.0
    if "\0" in a or "\0" in b:
        return ["binary file, not identical"], 0, 0.0
    lines_a, lines_b = a.split("\n"), b.split("\n")
    if len(lines_a) != len(lines_b):
        return [f"{len(lines_a)} lines committed, {len(lines_b)} now"], 0, 0.0
    problems, values, largest = [], 0, 0.0
    for n, (x, y) in enumerate(zip(lines_a, lines_b), 1):
        if x == y:
            continue
        if NUMBER.split(x) != NUMBER.split(y):
            problems.append(
                f"line {n}: text differs\n      committed: {x[:200]}\n      now:       {y[:200]}"
            )
            continue
        for p, q in zip(NUMBER.findall(x), NUMBER.findall(y)):
            if p == q:
                continue
            u, v = float(p), float(q)
            relative = abs(u - v) / max(abs(u), abs(v), 1e-300)
            if close(u, v):
                values, largest = values + 1, max(largest, relative)
            else:
                problems.append(
                    f"line {n}: committed {p}, now {q} (difference {abs(u - v):.3g}, relative {relative:.3g})"
                )
    return problems, values, largest


def main(argv: list[str] | None = None, root: Path = HERE) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("package")
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--outputs", type=Path)
    args = ap.parse_args(argv)
    package = root / args.package
    listed = read_list(package, args.count)
    if args.save:
        return save(package, listed)
    outputs = args.outputs or package
    identical, near, failed = 0, [], []
    for name, sha in listed.items():
        path = outputs / name
        if not path.is_file():
            failed.append((name, ["missing"]))
            continue
        new = path.read_bytes()
        if sha256(new) == sha:
            identical += 1
            continue
        if (old := committed(package, name, sha)) is None:
            failed.append((name, ["not identical, and no committed copy to compare"]))
            continue
        problems, values, largest = compare(old, new, name)
        if problems:
            failed.append((name, problems))
        elif values:
            near.append(
                f"{name}: {values} values, largest relative difference {largest:.1e}"
            )
        else:
            near.append(f"{name}: same content, compressed differently")
    for name, problems in failed:
        print(f"DIFFERENT {name}")
        for problem in problems[:SHOWN]:
            print(f"    {problem}")
        if len(problems) > SHOWN:
            print(f"    ... and {len(problems) - SHOWN} more")
    print(f"{identical} of {len(listed)} files are identical to the committed ones")
    if near:
        print(
            f"{len(near)} files are NOT identical and pass only within the tolerance:"
        )
        for line in near:
            print(f"    {line}")
    if failed:
        print(f"FAILED: {len(failed)} files differ from the committed ones")
        return 1
    print("results reproduced" + (" WITHIN THE TOLERANCE" if near else ", identical"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
