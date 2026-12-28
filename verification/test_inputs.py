#!/usr/bin/env python3
"""Tests of inputs.py. Standard library only. Usage: python3 verification/test_inputs.py"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inputs  # noqa: E402

COLUMNS = ["package", "needed", "path", "deposit_path", "index", "bytes", "sha256"]


class TestInputs(unittest.TestCase):
    """A small package with one plain file, one archive read under two names, and one record."""

    def setUp(self):
        """Write a list, an index and a deposit that holds every file."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.deposit = Path(tmp.name) / "repo", Path(tmp.name) / "deposit"
        self.files = {
            "p/one.bin": b"one",
            "p/arc/bodies/a.nc": b"aa",
            "p/log.txt": b"log",
        }
        for name, data in self.files.items():
            (self.deposit / name).parent.mkdir(parents=True, exist_ok=True)
            (self.deposit / name).write_bytes(data)
        sha = {n: hashlib.sha256(d).hexdigest() for n, d in self.files.items()}
        (self.root / "p/arc").mkdir(parents=True)
        body = {"body_file": "bodies/a.nc", "body_sha256": sha["p/arc/bodies/a.nc"]}
        (self.root / "p/arc/index.json").write_text(
            json.dumps({"entries": [{"response": body}, {"response": body}]})
        )
        rows = [
            ["p", "run_all", "p/one.bin", "", "", 3, sha["p/one.bin"]],
            ["p", "run_all", "p/arc/bodies/", "", "p/arc/index.json", "", ""],
            ["p", "run_all", "p/raw/", "p/arc/bodies/", "p/arc/index.json", "", ""],
            ["p", "record", "p/log.txt", "", "", 3, sha["p/log.txt"]],
            ["q", "run_all", "q/x.bin", "p/one.bin", "", 3, sha["p/one.bin"]],
            ["r", "record", "r/log.txt", "p/log.txt", "", 3, sha["p/log.txt"]],
        ]
        for package in "qr":
            (self.root / package).mkdir()
        with open(self.root / "INPUTS.tsv", "w", newline="") as fh:
            csv.writer(fh, delimiter="\t").writerows([COLUMNS, *rows])

    def run_inputs(self, *args: str, deposit: Path | None = None) -> tuple[int, str]:
        """Exit code and output of one call, with or without the variable."""
        env = {inputs.VARIABLE: str(deposit)} if deposit else {}
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, env),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(out),
        ):
            if not deposit:
                os.environ.pop(inputs.VARIABLE, None)
            return inputs.main(list(args), self.root), out.getvalue()

    def test_everything_missing_is_listed_at_once(self):
        """Without a deposit all missing files are named and nothing is created."""
        code, out = self.run_inputs("p")
        self.assertEqual(code, 1)
        for name in ("p/one.bin", "p/arc/bodies/a.nc", "p/raw/a.nc", inputs.VARIABLE):
            self.assertIn(name, out)
        self.assertFalse((self.root / "p/one.bin").exists())

    def test_files_are_copied_from_the_deposit(self):
        """Missing files are put in place; a second call needs no deposit."""
        self.assertEqual(self.run_inputs("p", deposit=self.deposit)[0], 0)
        self.assertEqual((self.root / "p/raw/a.nc").read_bytes(), b"aa")
        self.assertFalse((self.root / "p/log.txt").exists())
        self.assertEqual(self.run_inputs("p")[0], 0)

    def test_writing_to_a_copy_leaves_the_deposit_alone(self):
        """Files are copied, not linked, so a script cannot change the deposit."""
        self.run_inputs("p", deposit=self.deposit)
        (self.root / "p/one.bin").write_bytes(b"new")
        self.assertEqual((self.deposit / "p/one.bin").read_bytes(), b"one")

    def test_deposit_path_may_differ(self):
        """A row can name a file that the deposit holds under another package."""
        self.assertEqual(self.run_inputs("q", deposit=self.deposit)[0], 0)
        self.assertEqual((self.root / "q/x.bin").read_bytes(), b"one")

    def test_interrupted_copy_leaves_nothing(self):
        """A copy that stops half way leaves no file under the final name."""

        def broken(source, dest):
            Path(dest).write_bytes(b"o")
            raise OSError("disk full")

        with mock.patch.object(inputs.shutil, "copyfile", broken):
            with self.assertRaises(OSError):
                self.run_inputs("p", deposit=self.deposit)
        self.assertEqual([f.name for f in (self.root / "p").glob("one*")], [])

    def test_file_system_without_hard_links(self):
        """The second name of a file is copied and checked if it cannot be linked."""
        real = shutil.copyfile
        with mock.patch.object(inputs.os, "link", side_effect=OSError):
            self.assertEqual(self.run_inputs("p", deposit=self.deposit)[0], 0)
            (self.root / "p/raw/a.nc").unlink()

            def broken(source, dest):
                real(source, dest)
                raise OSError("disk full")

            with mock.patch.object(inputs.shutil, "copyfile", broken):
                with self.assertRaises(OSError):
                    self.run_inputs("p")
        self.assertEqual(list((self.root / "p/raw").iterdir()), [])

    def test_variable_that_names_no_folder(self):
        """A wrong variable is named if a file is missing, and ignored if none is."""
        gone = self.deposit / "gone"
        code, out = self.run_inputs("p", deposit=gone)
        self.assertEqual(code, 1)
        self.assertIn(f"{inputs.VARIABLE} is not a folder", out)
        self.run_inputs("p", deposit=self.deposit)
        self.assertEqual(self.run_inputs("p", deposit=gone)[0], 0)

    def test_package_with_records_only(self):
        """Files that run_all.sh does not read are mentioned, not hidden."""
        code, out = self.run_inputs("r")
        self.assertEqual(code, 0)
        self.assertIn("--all covers 1 files", out)

    def test_all_adds_the_records(self):
        """--all also places the files that run_all.sh does not read."""
        self.assertEqual(self.run_inputs("p", "--all", deposit=self.deposit)[0], 0)
        self.assertTrue((self.root / "p/log.txt").exists())

    def test_wrong_file_in_the_repository_is_reported_and_kept(self):
        """A file with other content fails the check and is not replaced."""
        (self.root / "p/one.bin").write_bytes(b"two")
        code, out = self.run_inputs("p", deposit=self.deposit)
        self.assertEqual(code, 1)
        self.assertIn("WRONG p/one.bin", out)
        self.assertEqual((self.root / "p/one.bin").read_bytes(), b"two")

    def test_wrong_file_in_the_deposit_is_not_used(self):
        """A damaged deposit file is reported and leaves nothing behind."""
        (self.deposit / "p/one.bin").write_bytes(b"two")
        code, out = self.run_inputs("p", deposit=self.deposit)
        self.assertEqual(code, 1)
        self.assertIn("WRONG p/one.bin (in the deposit)", out)
        self.assertEqual([f.name for f in (self.root / "p").glob("one*")], [])

    def test_package_without_inputs(self):
        """A package with no listed file passes; a misspelled name does not."""
        (self.root / "other").mkdir()
        self.assertEqual(self.run_inputs("other")[0], 0)
        self.assertEqual(self.run_inputs("othre")[0], 1)


class TestList(unittest.TestCase):
    """The committed INPUTS.tsv."""

    def test_every_row_is_complete(self):
        """Each row names a file with size and SHA-256, or an index that exists."""
        with open(inputs.HERE / "INPUTS.tsv", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                with self.subTest(path=row["path"]):
                    self.assertTrue((inputs.HERE / row["package"]).is_dir())
                    self.assertTrue(row["source"] and row["licence"])
                    self.assertIn(row["needed"], {"run_all", "other", "record"})
                    if row["path"].endswith("/"):
                        self.assertTrue((inputs.HERE / row["index"]).is_file())
                    else:
                        self.assertRegex(row["sha256"], "^[0-9a-f]{64}$")
                        self.assertGreater(int(row["bytes"]), 0)

    def test_wheels_agree_with_the_scripts(self):
        """Each run_all.sh installs exactly the wheels listed for its package."""
        for package in ("safeguards_comparison", "sampled_evaluation"):
            script = (inputs.HERE / package / "run_all.sh").read_text()
            used = set(re.findall(r"\$WHEELS/(\S+?\.whl)", script))
            paths = {i.path for i in inputs.read_items(inputs.HERE, package, False)}
            listed = {
                p.removeprefix("wheels/") for p in paths if p.startswith("wheels/")
            }
            with self.subTest(package=package):
                self.assertEqual(used, listed)


if __name__ == "__main__":
    unittest.main()
