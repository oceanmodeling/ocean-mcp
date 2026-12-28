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
SHORT = "qzlo"
FULL_NAME = "Qz Fullname"
SURNAME = "Qzsur"
ADDRESS = "@".join((f"{SURNAME.lower()}.qzfirst7", "example.org"))
HOME = Path("/home") / LOGIN
UID = 4242
BODIES = "data/archive/x/bodies"


def labels(text: str, names=(LOGIN, FULL_NAME), home: Path = HOME) -> set[str]:
    """Labels of the patterns that match text for the invented account."""
    own = check_privacy.own_patterns(list(names), [ADDRESS], home, UID)
    return set(check_privacy.leaks(own, text))


class TestLeaksAreFound(unittest.TestCase):
    """The strings of the person running the check are found wherever they stand."""

    def test_login(self):
        """A login is found alone, in paths, next to punctuation and after an escape."""
        for text in (
            *("by {} on", "/x/{}/y", "-home-{}-src", "_{}_", '"{}"'),
            *(r"\n{} 4096", r"\t{}", r"\u001b[32m{}", r"\u2014{}", "%2Fx%2F{}%2F"),
        ):
            for login in (LOGIN, SHORT):
                with self.subTest(text=text, login=login):
                    found = labels(text.replace("{}", login), [login])
                    self.assertIn("login or name", found)

    def test_name_inside_a_longer_string(self):
        """The login, the names of the address and the part before the @ are found in any case."""
        for name in (LOGIN, SURNAME, "qzfirst", f"{SURNAME}.qzfirst7"):
            for case in (str, str.lower, str.upper):
                for text in ("/x/{}/y", "{}2", "x{}PC", "{}-ORG", "{}@host", "a/{}b/c"):
                    with self.subTest(name=case(name), text=text):
                        found = labels(text.replace("{}", case(name)), [LOGIN])
                        self.assertIn("login or name", found)

    def test_address_without_a_name(self):
        """The part before the @ is found also when it holds no word of four letters."""
        address = "@".join(("q1z2x3", "example.org"))
        own = check_privacy.own_patterns([], [address], Path("/"), UID)
        self.assertEqual(check_privacy.leaks(own, "/x/q1z2x3/y"), ["login or name"])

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
        home = Path("/") / "root"
        self.assertEqual(labels(f"{home}/x", ["root"], home), {"home path"})


class TestNoFalseAlarm(unittest.TestCase):
    """Strings that identify nobody do not fail the package."""

    def test_git_identity_that_names_nobody(self):
        """A Git name made of common words and an address without @ are not searched for."""
        own = check_privacy.own_patterns(["Claude Code"], ["none"], Path("/"), UID)
        self.assertEqual(check_privacy.leaks(own, "Claude Code, none"), [])

    def test_login_inside_a_longer_word(self):
        """A short login inside a longer word or an encoded string is not a match."""
        self.assertEqual(labels("water levels, Av8ater9Su", ["ater", "wate"]), set())

    def test_container_home(self):
        """A home of "/" or "/tmp" does not match every path."""
        for home in ("/", "/tmp"):
            with self.subTest(home=home):
                self.assertEqual(labels("/tmp/r/x", home=Path(home)), set())

    @mock.patch("pwd.getpwuid", side_effect=KeyError("uid"))
    def test_no_login(self, _getpwuid):
        """A user id without an account entry does not stop the check."""
        env = {"HOME": "/", "PATH": os.environ["PATH"]}
        with mock.patch.dict("os.environ", env, clear=True):
            self.assertTrue(check_privacy.patterns_here())


class TestScript(unittest.TestCase):
    """The script as run_all.sh starts it."""

    def run_script(self, script: Path, *args: str, **env: str):
        """Run the script as the invented account, away from this machine's Git settings."""
        git = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd="/",
            env={**os.environ, **git, "LOGNAME": LOGIN, "HOME": "/", **env},
            capture_output=True,
            text=True,
        )

    def small_package(self) -> Path:
        """A temporary package that holds only the two scripts and two empty folders."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pkg = Path(tmp.name).resolve() / "pkg"
        for folder in ("scripts", BODIES, "runs/bodies"):
            (pkg / folder).mkdir(parents=True)
        for name in ("check_privacy.py", "scrub.py"):
            shutil.copy(SCRIPTS / name, pkg / "scripts")
        return pkg

    def test_package_passes_for_common_accounts(self):
        """The package is clean for accounts whose names are words in it."""
        for login in ("root", "runner", "user"):
            with self.subTest(login=login):
                r = self.run_script(SCRIPTS / "check_privacy.py", LOGNAME=login)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_planted_login_fails(self):
        """A file with the login fails the check and is named; a public response is not."""
        pkg = self.small_package()
        script = pkg / "scripts/check_privacy.py"
        self.assertEqual(self.run_script(script).returncode, 0)
        for name in ("note.md", "runs/bodies/log.txt", f"{BODIES}/page.html"):
            (pkg / name).write_text(f"by {LOGIN}\n")
        r = self.run_script(script)
        self.assertEqual(r.returncode, 1)
        self.assertIn("note.md: login or name", r.stdout)
        self.assertIn("log.txt: login or name", r.stdout)
        self.assertNotIn("page.html", r.stdout)
        self.assertIn("names searched for: 1", r.stdout)

    def test_other_strings_fail_in_a_public_response(self):
        """The address and the four paths are reported wherever they stand."""
        pkg = self.small_package()
        raw, uid = pkg.parent / "raw", os.getuid()
        (pkg / BODIES / "page.html").write_text(
            f"{ADDRESS} {HOME}/x /run/user/{uid} /tmp/claude-{uid} {raw}/r001"
        )
        git = {"KEY_0": "user.email", "VALUE_0": ADDRESS, "COUNT": "1"}
        r = self.run_script(
            pkg / "scripts/check_privacy.py",
            str(raw),
            HOME=str(HOME),
            **{f"GIT_CONFIG_{k}": v for k, v in git.items()},
        )
        for what in (
            "own e-mail address",
            "home path",
            "runtime directory",
            "temporary directory",
            "raw-output directory",
        ):
            with self.subTest(what=what):
                self.assertIn(f"page.html: {what}", r.stdout)


if __name__ == "__main__":
    unittest.main()
