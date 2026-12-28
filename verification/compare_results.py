#!/usr/bin/env python3
"""Compare the files a run wrote with the committed ones: identical, or equal within a tolerance.

The last digits of a floating-point number can depend on the processor. A file that is not identical
to the committed one still passes if it differs only in decimal numbers, each within the tolerance:
the relative difference is below 1e-12, or the absolute difference is below 1e-12.

Everything else must match exactly: all other text, the order and number of lines, whole numbers
(counts, station numbers, dates) and checksums. A .gz file is compared by its content. Figures and
other binary files must be identical byte for byte. A run that passes only within the tolerance says
so in its last lines and names the files. A larger difference fails, and both values are shown.

A listed file must also have been written after --save, so that the committed file of a step that
did nothing does not count as its result.

Known limits: a value smaller than about 1e-9 can change by more than 0.1 percent within the absolute
limit, and text that looks like a decimal number ("section 1.3") is treated as one.

Usage: python3 compare_results.py PACKAGE --count N [--outputs DIR]
       python3 compare_results.py PACKAGE --count N --save
  PACKAGE    folder beside this script; its results/SHA256SUMS lists the files
  --count    how many files the list must have, so that a shortened list is noticed
  --save     before a run: keep a copy of the committed files in PACKAGE/.committed/
  --outputs  compare the files of another copy of the package, for example an earlier run; whether
             that run wrote them is then not checked
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
RELATIVE = 1e-12
ABSOLUTE = 1e-12
SHOWN = 10  # differences printed per file
DAMAGED = (OSError, EOFError, zlib.error)  # what gzip raises for a damaged file
# A decimal number: 0.5, -1.2e-07 or 5e-05, and not part of a word, a version or a checksum.
NUMBER = re.compile(
    r"(?<![\w.])[-+]?(?:\d+\.\d*|\.\d+|\d(?=[eE][-+]?\d))(?:[eE][-+]?\d+)?(?!\w|\.\d)"
)
STARTED = ".committed/.started"
# Only for the messages: a word, a number or a single other character.
WORD = re.compile(r"[-+]?[\w.]+(?:[-+:][\w.]+)*|[^\w]")


def sha256(data: bytes) -> str:
    """SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


def close(a: float, b: float) -> bool:
    """Whether two numbers are equal within the tolerance."""
    difference = abs(a - b)
    return difference < RELATIVE * max(abs(a), abs(b)) or difference < ABSOLUTE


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
        try:
            if sha256(data := gzip.decompress(path.read_bytes())) == sha:
                return data
        except DAMAGED:
            continue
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
    (package / ".committed").mkdir(exist_ok=True)
    (package / STARTED).write_text("The run started when this file was written.\n")
    if absent:
        print("Not the committed files; restore them from Git before a run:")
        print("\n".join(f"  {name}" for name in absent))
        return 1
    print(f"{len(listed)} committed files kept for the comparison")
    return 0


def excerpts(x: str, y: str) -> list[str]:
    """The differing words of two lines, each with the text before it."""
    a, b = WORD.findall(x), WORD.findall(y)
    if len(a) == len(b):
        out, at = [], 0
        for p, q in zip(a, b):
            if p != q:
                out.append(
                    f"after {x[max(0, at - 40) : at]!r}: committed {p!r}, now {q!r}"
                )
            at += len(p)
        return out
    start = next(
        (n for n, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y))
    )
    end = next(
        (n for n, (p, q) in enumerate(zip(x[:start:-1], y[:start:-1])) if p != q), 0
    )
    parts = [t[max(0, start - 40) : len(t) - end + 20] for t in (x, y)]
    parts = [t if len(t) <= 400 else f"{t[:200]} [...] {t[-200:]}" for t in parts]
    return [
        f"text differs\n      committed: {parts[0]!r}\n      now:       {parts[1]!r}"
    ]


def compare(old: bytes, new: bytes, name: str) -> tuple[list[str], int, float]:
    """Problems, number of values that differ within the tolerance, largest relative difference."""
    if name.endswith(".gz"):
        try:
            old, new = gzip.decompress(old), gzip.decompress(new)
        except DAMAGED as error:
            return [f"damaged .gz file: {error}"], 0, 0.0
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
            problems += [f"line {n}: {text}" for text in excerpts(x, y)]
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
    outputs, started = args.outputs or package, None
    if not args.outputs:
        if not (package / STARTED).is_file():
            raise SystemExit(
                "no run to compare: call this script with --save before a run"
            )
        started = (package / STARTED).stat().st_mtime_ns
    identical, repacked, near, failed = 0, [], [], []
    for name, sha in listed.items():
        path = outputs / name
        if not path.is_file():
            failed.append((name, ["missing"]))
            continue
        if started and path.stat().st_mtime_ns < started:
            failed.append((name, ["not written by this run"]))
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
            repacked.append(name)
    for name, problems in failed:
        print(f"DIFFERENT {name}")
        for problem in problems[:SHOWN]:
            print(f"    {problem}")
        if len(problems) > SHOWN:
            print(f"    ... and {len(problems) - SHOWN} more")
    if args.outputs:
        print("not checked with --outputs: whether that run wrote these files")
    elif not failed:
        print(f"all {len(listed)} files were written by this run")
    print(f"{identical} of {len(listed)} files are identical to the committed ones")
    if repacked:
        print(
            f"{len(repacked)} .gz files have identical content but were compressed differently:"
        )
        for name in repacked:
            print(f"    {name}")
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
