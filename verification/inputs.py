#!/usr/bin/env python3
"""Put the input files that Git does not hold in place, and check them before anything runs.

INPUTS.tsv lists every such file. For one package this script checks each listed file by size and
SHA-256. A missing file is copied from the data deposit if the variable OCEAN_MCP_DEPOSIT names the
folder it was unpacked into. If anything is still missing or different, the script lists every such
file and exits with an error. It never uses the network, and it never changes the deposit.

Usage: python3 inputs.py PACKAGE [--all]     e.g. python3 inputs.py sampled_evaluation
  --all   also the files that only scripts outside run_all.sh read, or that are kept as records
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIABLE = "OCEAN_MCP_DEPOSIT"


@dataclass(frozen=True)
class Item:
    """One input: where the scripts read it, where the deposit has it, and what it must be."""

    path: str
    deposit_path: str
    sha256: str
    size: int | None = None


def read_items(root: Path, package: str, everything: bool) -> list[Item]:
    """The items of one package. A row whose path ends in "/" stands for an archive's bodies."""
    items = []
    with open(root / "INPUTS.tsv", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["package"] != package or not (
                everything or row["needed"] == "run_all"
            ):
                continue
            path, source = row["path"], row["deposit_path"] or row["path"]
            if not path.endswith("/"):
                items.append(Item(path, source, row["sha256"], int(row["bytes"])))
                continue
            entries = json.loads((root / row["index"]).read_text())["entries"]
            bodies = {
                e["response"]["body_file"]: e["response"]["body_sha256"]
                for e in entries
            }
            for body, sha in sorted(bodies.items()):
                name = Path(body).name
                items.append(Item(path + name, source + name, sha))
    return items


def digest(path: Path) -> str:
    """SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def good(path: Path, item: Item) -> bool:
    """Whether the file has the listed size and SHA-256."""
    return item.size in (None, path.stat().st_size) and digest(path) == item.sha256


def place(source: Path, dest: Path, item: Item) -> bool:
    """Copy source to dest if it is the listed file; dest appears only when it is complete."""
    part = dest.with_name(f"{dest.name}.{os.getpid()}.part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(source, part)
        if not good(part, item):
            return False
        os.replace(part, dest)
        return True
    finally:
        part.unlink(missing_ok=True)


def main(argv: list[str] | None = None, root: Path = HERE) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("package")
    ap.add_argument("--all", action="store_true", dest="everything")
    args = ap.parse_args(argv)
    if not (root / args.package).is_dir():
        print(f"no such package: {args.package}", file=sys.stderr)
        return 1
    items = read_items(root, args.package, args.everything)
    if not items:
        others = 0 if args.everything else len(read_items(root, args.package, True))
        more = f"; --all covers {others} files that it does not read" if others else ""
        print(f"{args.package}: run_all.sh needs no input outside Git{more}")
        return 0
    deposit = Path(os.environ[VARIABLE]) if os.environ.get(VARIABLE) else None
    present, copied, missing, wrong = 0, 0, [], []
    placed: dict[str, Path] = {}  # SHA-256 -> a checked file of this package
    for item in items:
        dest = root / item.path
        if dest.exists():
            if good(dest, item):
                present += 1
                placed.setdefault(item.sha256, dest)
            else:
                wrong.append(item.path)
        elif (
            item.sha256 in placed
        ):  # the same bytes under a second name: link, do not copy
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(placed[item.sha256], dest)
            except OSError:  # no hard links here, or another process was faster
                place(placed[item.sha256], dest, item)
            copied += 1
        elif deposit and (deposit / item.deposit_path).is_file():
            if place(deposit / item.deposit_path, dest, item):
                copied += 1
                placed[item.sha256] = dest
            else:
                wrong.append(f"{item.deposit_path} (in the deposit)")
        else:
            missing.append(item.path)
    print(
        f"{args.package}: {len(items)} inputs outside Git; {present} present, {copied} put in place, "
        f"{len(missing)} missing, {len(wrong)} with a wrong size or SHA-256"
    )
    for label, paths in (("missing", missing), ("WRONG", wrong)):
        for p in paths:
            print(f"  {label} {p}")
    if missing and deposit and not deposit.is_dir():
        print(f"{VARIABLE} is not a folder: {deposit}")
    elif missing:
        print(
            f"Unpack the data deposit and set {VARIABLE} to its folder (verification/README.md, "
            '"Inputs outside Git").'
        )
    return 1 if missing or wrong else 0


if __name__ == "__main__":
    sys.exit(main())
