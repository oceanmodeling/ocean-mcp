#!/usr/bin/env python3
"""Tests of check_privacy.py: real leaks are found, and common accounts give no false alarm.

Standard library only. Usage: python3 scripts/test_check_privacy.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import check_privacy  # noqa: E402

# Invented. The address and the paths are assembled so that this file passes the check itself.
LOGIN = "qzlogin"
FULL_NAME = "Qz Fullname"
ADDRESS = "@".join((LOGIN, "example.org"))
HOME = Path("/home") / LOGIN
UID = 4242


def labels(text: str, names=(LOGIN, FULL_NAME), home: Path = HOME) -> set[str]:
    """Labels of the patterns that match text for the invented account."""
    own = check_privacy.own_patterns(list(names), [ADDRESS], home, UID)
    return {what for rx, what in own if rx.search(text)}


class TestLeaksAreFound(unittest.TestCase):
    """The strings of the person running the check are found wherever they stand."""

    def test_login(self):
        """The login is found alone, in paths, and next to punctuation."""
        for text in ("by {} on", "/x/{}/y", "-home-{}-src", "_{}_", '"{}"'):
            with self.subTest(text=text):
                self.assertIn("login or name", labels(text.format(LOGIN)))

    def test_full_name(self):
        """A name of two words is found."""
        self.assertIn("login or name", labels(f"graded by {FULL_NAME}."))

    def test_address_and_local_paths(self):
        """The e-mail address, home path, runtime and temporary directories are found."""
        for text, what in (
            (ADDRESS, "own e-mail address"),
            (f"{HOME}/x", "home path"),
            (f"/run/user/{UID}/bus", "runtime directory"),
            (f"/tmp/claude-{UID}/x", "temporary directory"),
        ):
            with self.subTest(what=what):
                self.assertIn(what, labels(text))

    def test_home_path_of_a_common_account(self):
        """A common login is not searched for as a word, but its home path is."""
        home = Path("/home") / "runner"
        self.assertEqual(labels("the runner", ["runner"], home), set())
        self.assertEqual(labels(f"{home}/x", ["runner"], home), {"home path"})


class TestNoFalseAlarm(unittest.TestCase):
    """Strings that identify nobody do not fail the package."""

    def test_login_inside_a_longer_word(self):
        """A short login inside a longer word or an encoded string is not a match."""
        self.assertEqual(labels("water levels, Av8ater9Su", ["ater", "wate"]), set())

    def test_container_home(self):
        """A home of "/" or "/tmp" does not match every path."""
        for home in ("/", "/tmp"):
            with self.subTest(home=home):
                self.assertEqual(labels("/tmp/r/x", home=Path(home)), set())

    @mock.patch.dict("os.environ")
    @mock.patch("scrub.getpass.getuser", side_effect=[KeyError("uid"), "nobody"])
    def test_no_login(self, _getuser):
        """A user id without an account entry does not stop the check."""
        self.assertTrue(check_privacy.patterns_here())


class TestScript(unittest.TestCase):
    """The script as run_all.sh starts it."""

    def run_script(self, script: Path, login: str) -> subprocess.CompletedProcess:
        """Run a copy of the script as the given login, with a container-style home."""
        env = {**os.environ, "LOGNAME": login, "HOME": "/"}
        return subprocess.run(
            [sys.executable, str(script)], env=env, capture_output=True, text=True
        )

    def test_package_passes_for_common_accounts(self):
        """The package is clean for accounts whose names are words in it."""
        for login in ("root", "runner", "user"):
            with self.subTest(login=login):
                r = self.run_script(SCRIPTS / "check_privacy.py", login)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_planted_login_fails(self):
        """A file with the login fails the check and is named; a public response is not."""
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "scripts"
            scripts.mkdir()
            for name in ("check_privacy.py", "scrub.py"):
                shutil.copy(SCRIPTS / name, scripts)
            self.assertEqual(
                self.run_script(scripts / "check_privacy.py", LOGIN).returncode, 0
            )
            for name in ("note.md", "bodies/page.html"):
                (Path(tmp) / name).parent.mkdir(exist_ok=True)
                (Path(tmp) / name).write_text(f"by {LOGIN}\n")
            r = self.run_script(scripts / "check_privacy.py", LOGIN)
            self.assertEqual(r.returncode, 1)
            self.assertIn("note.md: login or name", r.stdout)
            self.assertNotIn("page.html", r.stdout)


if __name__ == "__main__":
    unittest.main()
