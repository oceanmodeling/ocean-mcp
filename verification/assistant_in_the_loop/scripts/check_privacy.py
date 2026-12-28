#!/usr/bin/env python3
"""Fail if personal data or session identifiers survive anywhere in the package (DESIGN.md 8).

Checked in every file: the e-mail addresses of the person running it (read at run time, never
stored), the home path, the runtime directory, the temporary-directory prefix and the raw-output
directory. Checked in every file except verbatim archived public responses
(data/archive/*/bodies/): the login, account and Git names, and any e-mail address, UUID, and
msg_/toolu_/req_ identifier.

A name counts only as a whole word, so a short login does not match inside a longer word. Not
searched for: names in COMMON_WORDS, names shorter than four characters (scrub.py) and a home
path of one component. A login that is another word of the package gives a false alarm.

Usage: python3 check_privacy.py [RAW_DIR]      (tests: python3 scripts/test_check_privacy.py)
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scrub import EMAIL_RE, PREFIXED_RE, UUID_RE, personal_strings  # noqa: E402

PKG = Path(__file__).resolve().parent.parent
# Account and organization names, and (last line) names of people, that are also words in the
# package. As words they identify nobody. An entry turns the search for that name off, so keep the
# list to words that do occur. "nobody" is the login set below for an account without one.
COMMON_WORDS = frozenset(
    """
    root user nobody owner default local home data work test build runner sandbox agent node
    python noaa ocean anthropic claude
    king mark rich river rose will
    """.split()
)
NAME = "login or name"


def own_patterns(
    names: list[str], emails: list[str], home: Path, uid: int, raw: Path | None = None
) -> list[tuple[re.Pattern[str], str]]:
    """The strings of the person running the check, each with the label used in a failure."""
    alnum = r"[^\W_]"
    out = [
        (re.compile(rf"(?<!{alnum}){re.escape(n)}(?!{alnum})"), NAME)
        for n in names
        if n.lower() not in COMMON_WORDS
    ]
    literal = [(e, "own e-mail address") for e in emails]
    # A home of one component ("/", "/tmp", "/root") names nobody.
    if len(home.parts) > 2:
        literal.append((str(home), "home path"))
    literal.append((f"/run/user/{uid}", "runtime directory"))
    literal.append((f"/tmp/claude-{uid}", "temporary directory"))
    if raw is not None:
        literal.append((str(raw), "raw-output directory"))
    return out + [(re.compile(re.escape(s)), what) for s, what in literal]


def patterns_here(raw: Path | None = None) -> list[tuple[re.Pattern[str], str]]:
    """own_patterns() for the account that runs the check."""
    try:
        p = personal_strings()
    except (KeyError, OSError):
        # No login at all: a container started with a user id that has no account entry.
        os.environ["LOGNAME"] = "nobody"
        p = personal_strings()
    return own_patterns(p["names"], p["emails"], Path.home(), os.getuid(), raw)


def main() -> int:
    raw = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    own = patterns_here(raw)
    bad = []
    files = [
        f
        for f in PKG.rglob("*")
        if f.is_file() and "__pycache__" not in f.parts and ".ruff_cache" not in f.parts
    ]
    for f in files:
        data = f.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        public = "bodies" in f.parts
        bad.extend(
            (f, what)
            for rx, what in own
            if not (public and what == NAME) and rx.search(text)
        )
        if public or (
            f.parent.name in ("supp2026", "ian2022") and f.name == "index.json"
        ):
            continue
        for rx, what in (
            (EMAIL_RE, "e-mail address"),
            (UUID_RE, "UUID"),
            (PREFIXED_RE, "API identifier"),
        ):
            m = rx.search(text)
            if m:
                bad.append((f, what))
    for f, what in bad:
        print(f"PRIVACY FAIL: {f.relative_to(PKG)}: {what}")
    print(f"checked {len(files)} files: {'FAIL' if bad else 'clean'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
