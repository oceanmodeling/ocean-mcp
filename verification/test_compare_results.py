#!/usr/bin/env python3
"""Tests of compare_results.py. Standard library only. Usage: python3 test_compare_results.py"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_results as cr  # noqa: E402

TEXT = """{"r": 0.9933770698751178, "n": 480, "bias": -1e-17,
"id": 8443970, "time": "2026-10-30T12:00:00.5Z", "version": "1.30.0",
"sha": "12345678901234567890e1", "note": "rmse 0.123 m"}
"""


class TestRule(unittest.TestCase):
    """What may differ and what may not."""

    def problems(self, old: str, new: str, text: str = TEXT) -> list[str]:
        """Problems found after one replacement in the text."""
        self.assertIn(old, text)
        a, b = text.encode(), text.replace(old, new, 1).encode()
        return cr.compare(a, b, "x.json")[0]

    def test_last_digits_pass(self):
        """A relative difference below 1e-12 passes, also with fewer digits written."""
        for new in ("0.9933770698751175", "0.99337706987511", "9.933770698751175e-1"):
            with self.subTest(new=new):
                self.assertEqual(self.problems("0.9933770698751178", new), [])

    def test_values_near_zero_pass(self):
        """Rounding noise around zero passes, also when the sign changes."""
        for new in ("1e-17", "0.0", "-3.5e-16"):
            with self.subTest(new=new):
                self.assertEqual(self.problems("-1e-17", new), [])

    def test_limits(self):
        """One of the two limits, relative 1e-12 or absolute 1e-12, is enough for every value."""
        self.assertTrue(cr.close(5.0, 5.0 + 4.9e-12))
        self.assertFalse(cr.close(5.0, 5.0 + 5.1e-12))
        for value in (0.5, 1e-5, 0.0):
            self.assertTrue(cr.close(value, value + 9e-13))
            self.assertFalse(cr.close(value, value + 1.1e-12))

    def test_larger_difference_shows_both_values(self):
        """A rounding boundary fails, and the message has both values."""
        (problem,) = self.problems("0.123", "0.124")
        self.assertIn("committed 0.123, now 0.124", problem)

    def test_everything_else_must_match(self):
        """Counts, station numbers, times, versions, checksums, words and types are exact."""
        for old, new in (
            ("480", "481"),
            ("8443970", "8443971"),
            ("12:00:00.5Z", "12:00:01.5Z"),
            ("1.30.0", "1.30.1"),
            ("12345678901234567890e1", "12345678901234567891e1"),
            ("rmse", "bias"),
            ("480", "480.0"),
            ('"n": 480, ', ""),
            ("0.9933770698751178", "NaN"),
            ("}\n", "}\n\n"),
        ):
            with self.subTest(old=old, new=new):
                self.assertTrue(self.problems(old, new))

    def test_gz_by_content_and_binary_by_bytes(self):
        """A .gz file counts by its content; a figure must be identical."""
        a, b = (gzip.compress(TEXT.encode(), n, mtime=n) for n in (1, 9))
        self.assertNotEqual(a, b)
        self.assertEqual(cr.compare(a, b, "x.gz"), ([], 0, 0.0))
        self.assertTrue(cr.compare(b"\x89PNG\0\x01", b"\x89PNG\0\x02", "x.png")[0])


class TestRun(unittest.TestCase):
    """The script as run_all.sh uses it."""

    def setUp(self):
        """A package with two listed files."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.results = self.root / "p/results"
        self.results.mkdir(parents=True)
        for name in ("a.json", "b.csv"):
            (self.results / name).write_text(TEXT)
        sha = hashlib.sha256(TEXT.encode()).hexdigest()
        self.sums = self.results / "SHA256SUMS"
        self.sums.write_text(f"{sha}  results/a.json\n{sha}  results/b.csv\n")

    def run_script(self, *args: str) -> tuple[int | str, str]:
        """Exit code, or the message of a stop, and the output."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = cr.main(["p", "--count", "2", *args], self.root)
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue()

    def test_identical(self):
        """An unchanged package passes and does not mention the tolerance."""
        self.assertEqual(self.run_script("--save")[0], 0)
        code, out = self.run_script()
        self.assertEqual(code, 0)
        self.assertNotIn("TOLERANCE", out)

    def test_tolerance_is_said_at_the_end(self):
        """A pass within the tolerance names the file and says so in the last line."""
        self.run_script("--save")
        (self.results / "a.json").write_text(TEXT.replace("751178", "751175"))
        code, out = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn("results/a.json: 1 values", out)
        self.assertIn("WITHIN THE TOLERANCE", out.splitlines()[-1])
        self.assertEqual(self.run_script("--save")[0], 0)  # a second run still compares

    def test_failures(self):
        """A larger difference, a missing file and a file without a committed copy fail."""
        (self.results / "a.json").write_text(TEXT.replace("0.123", "0.124"))
        self.assertEqual(self.run_script("--save")[0], 1)
        self.assertEqual(self.run_script()[0], 1)
        (self.results / "a.json").unlink()
        self.assertIn("missing", self.run_script()[1])

    def test_damaged_list(self):
        """A shortened or malformed list stops the script."""
        lines = self.sums.read_text().splitlines()
        for text in (lines[0], "\n".join([lines[0], "x  results/b.csv"])):
            with self.subTest(text=text[-20:]):
                self.sums.write_text(text + "\n")
                self.assertIn("damaged", str(self.run_script()[0]))

    def test_committed_lists(self):
        """The count in each run_all.sh is the length of the committed list."""
        for package in ("safeguards_comparison", "sampled_evaluation"):
            script = (cr.HERE / package / "run_all.sh").read_text()
            counts = set(re.findall(rf"{package} --count (\d+)", script))
            lines = (cr.HERE / package / "results/SHA256SUMS").read_text().splitlines()
            with self.subTest(package=package):
                self.assertEqual(counts, {str(len(lines))})


if __name__ == "__main__":
    unittest.main()
