#!/usr/bin/env python3
"""Tests of compare_results.py. Standard library only. Usage: python3 test_compare_results.py"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import re
import subprocess
import sys
import tempfile
import time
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

    def test_equal_numbers_in_text_that_is_not_a_number(self):
        """Versions, times and words are text: another way to write the same number fails there."""
        for old, new in (
            ("1.30.0", "1.30.00"),
            ("1.30.0", "1.300.0"),
            ("12:00:00.5Z", "12:00:00.50Z"),
            ("w24.8", "w24.80"),
            ("x 0.5", "X 0.5"),
            ("x 0.5", "x  0.5"),
            ("0.5\n", "0.5"),
            ("0.5\n", "0.5\r\n"),
        ):
            with self.subTest(old=old, new=new):
                self.assertTrue(cr.compare(old.encode(), new.encode(), "x")[0])

    def test_every_number_and_every_sign_counts(self):
        """The second number of a line and the sign are compared too."""
        for old, new in (("0.5,0.6", "0.5,0.7"), ("0.5", "-0.5"), ("[-0.5]", "[0.5]")):
            with self.subTest(old=old, new=new):
                self.assertTrue(cr.compare(old.encode(), new.encode(), "x")[0])

    def test_long_line_shows_each_difference(self):
        """Every changed value of a long line is shown, with the text before it."""
        filler = '"k": "' + "a" * 900 + '", '
        old = f'{{{filler}"n_tool": 497, {filler}"rmse": 0.12, "ok": true}}'
        new = old.replace("497", "496").replace("0.12", "0.5").replace("true", "false")
        text = "\n".join(cr.compare(old.encode(), new.encode(), "x")[0])
        for part in (
            "n_tool",
            "'497'",
            "'496'",
            "'0.12'",
            "'0.5'",
            "'true'",
            "'false'",
        ):
            self.assertIn(part, text)

    def test_long_line_with_other_structure(self):
        """An added word on a long line is shown."""
        old = "a " * 500 + "end"
        new = "a " * 500 + "new end"
        (text,) = cr.compare(old.encode(), new.encode(), "x")[0]
        self.assertIn("new end", text)

    def test_damaged_gz_and_nul(self):
        """A damaged .gz file and text with a NUL byte are problems, not crashes or passes."""
        good = gzip.compress(TEXT.encode())
        for bad in (good[:-9], b"no gzip", good[:20] + b"xx" + good[22:]):
            with self.subTest(size=len(bad)):
                self.assertIn("damaged", cr.compare(good, bad, "x.gz")[0][0])
        self.assertTrue(cr.compare(b"a\0 0.5", b"a\0 0.6", "x")[0])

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
        time.sleep(0.02)  # these files are older than the run

    def run_script(self, *args: str) -> tuple[int | str, str]:
        """Exit code, or the message of a stop, and the output."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = cr.main(["p", "--count", "2", *args], self.root)
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue()

    def run_package(self, a: str = TEXT, b: str = TEXT, skip: str = "") -> tuple:
        """--save, then a run that writes both files (except one to skip), then the comparison."""
        self.assertEqual(self.run_script("--save")[0], 0)
        time.sleep(0.02)
        for name, text in (("a.json", a), ("b.csv", b)):
            if name != skip:
                (self.results / name).write_text(text)
        return self.run_script()

    def test_identical(self):
        """An identical run passes and does not mention the tolerance."""
        code, out = self.run_package()
        self.assertEqual(code, 0)
        self.assertNotIn("TOLERANCE", out)
        self.assertIn("all 2 files were written by this run", out)

    def test_tolerance_is_said_at_the_end(self):
        """A pass within the tolerance names the file and says so in the last line."""
        near = TEXT.replace("751178", "751175")
        for _ in range(2):  # a second run still compares with the committed file
            code, out = self.run_package(a=near)
            self.assertEqual(code, 0)
            self.assertIn("results/a.json: 1 values", out)
            self.assertIn("WITHIN THE TOLERANCE", out.splitlines()[-1])

    def test_real_difference_fails(self):
        """A larger difference in the second file fails, also beside one within the tolerance."""
        far = TEXT.replace("0.123", "0.124").replace("751178", "751175")
        code, out = self.run_package(b=far)
        self.assertEqual(code, 1)
        self.assertIn("committed 0.123, now 0.124", out)
        self.assertNotIn("reproduced", out)

    def test_file_that_the_run_did_not_write(self):
        """A step that wrote nothing fails, and a comparison without a run stops."""
        self.assertIn("no run to compare", str(self.run_script()[0]))
        code, out = self.run_package(skip="b.csv")
        self.assertEqual(code, 1)
        self.assertIn("not written by this run", out)

    def test_missing_file_fails(self):
        """A listed file that is gone fails."""
        self.run_script("--save")
        (self.results / "a.json").unlink()
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("missing", out)

    def test_save_needs_the_committed_files(self):
        """--save stops if a file was already changed."""
        (self.results / "a.json").write_text(TEXT.replace("0.123", "0.124"))
        self.assertEqual(self.run_script("--save")[0], 1)

    def test_outputs_of_another_copy(self):
        """--outputs compares that copy, and says what it cannot know."""
        other = self.root / "o/results"
        other.mkdir(parents=True)
        for text, expected in ((TEXT, 0), (TEXT.replace("0.123", "0.124"), 1)):
            (other / "a.json").write_text(TEXT)
            (other / "b.csv").write_text(text)
            code, out = self.run_script("--outputs", str(self.root / "o"))
            self.assertEqual(code, expected)
            self.assertIn("not checked with --outputs", out)

    def test_no_committed_copy(self):
        """A difference that cannot be compared with a committed file fails."""
        other = self.root / "o/results"
        other.mkdir(parents=True)
        for name in ("a.json", "b.csv"):
            (other / name).write_text(TEXT.replace("751178", "751175"))
            (self.results / name).write_text("changed")
        code, out = self.run_script("--outputs", str(self.root / "o"))
        self.assertEqual(code, 1)
        self.assertIn("no committed copy", out)

    def test_committed_copy_only_as_gz(self):
        """A listed file that Git holds only as .gz is compared with its content."""
        path = self.results / "a.json"
        path.unlink()
        gz = self.results / "a.json.gz"
        gz.write_bytes(gzip.compress(TEXT.replace("0.123", "0.124").encode()))
        self.assertEqual(self.run_script("--save")[0], 1)
        gz.write_bytes(gzip.compress(TEXT.encode()))
        self.assertEqual(self.run_package()[0], 0)
        self.assertEqual(self.run_package(a=TEXT.replace("0.123", "0.124"))[0], 1)

    def test_gz_compressed_differently(self):
        """Other compression of the same content passes and is not called a tolerance."""
        a, b = (gzip.compress(TEXT.encode(), n, mtime=n) for n in (1, 9))
        (self.results / "a.json").rename(self.results / "a.gz")
        (self.results / "a.gz").write_bytes(a)
        lines = self.sums.read_text().splitlines()
        self.sums.write_text(
            f"{hashlib.sha256(a).hexdigest()}  results/a.gz\n{lines[1]}\n"
        )
        self.run_script("--save")
        time.sleep(0.02)
        (self.results / "a.gz").write_bytes(b)
        (self.results / "b.csv").write_text(TEXT)
        code, out = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn("compressed differently", out)
        self.assertNotIn("TOLERANCE", out)

    def test_exit_code_of_the_script(self):
        """The script itself returns 1 for a failed comparison."""
        script = self.root / "compare_results.py"
        script.write_text(Path(cr.__file__).read_text())
        self.run_package(b=TEXT.replace("0.123", "0.124"))
        command = [sys.executable, str(script), "p", "--count", "2"]
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)

    def test_damaged_list(self):
        """A shortened or malformed list stops the script."""
        lines = self.sums.read_text().splitlines()
        for text in (
            lines[0],
            "\n".join([lines[0], "x  results/b.csv"]),
            "\n".join([*lines, "x  results/c.csv"]),
            "\n".join([*lines, lines[0]]),
        ):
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
