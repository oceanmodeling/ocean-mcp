#!/usr/bin/env python3
"""Fail if personal data or session identifiers survive in the package (DESIGN.md 8, amended by A6).

Checked in every file: the e-mail addresses of the person running it (read at run time, never
stored), the home path, the runtime directory, the temporary-directory prefix and the raw-output
directory. Checked in every file except verbatim archived public responses
(data/archive/*/bodies/): the login, account and Git names, the part of each address before the @
and the names in it, and any e-mail address, UUID, and msg_/toolu_/req_ identifier.

Names are found in upper and lower case. A name of five or more characters is found anywhere, one
of four only as a whole word, because four letters also occur inside other words. Not searched
for: names made of COMMON_WORDS, names under four characters and a home such as "/" or "/tmp". The
last line of the output says how many names were searched for. Compressed files are not opened. A
login that is another word of the package gives a false alarm.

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
# Account and organization names, and (last two lines) names of people, that also occur in the words
# of the package ("peter" in Petersburg). They identify nobody there. An entry turns the search for
# that name off, so keep the list to what does occur. "nobody" is the login set below for an account
# without one.
COMMON_WORDS = frozenset(
    """
    root user nobody owner default local home data work test build runner sandbox agent node
    python noaa ocean anthropic claude code coastal hydro storm surge tide waves
    allen green john june king mark
    peter rich river rose will
    """.split()
)
NAME = "login or name"
# Escapes of JSON, URLs and terminal colours. In "\nlogin" the n would hide a short login.
ESCAPE = re.compile(
    r"(?:\\u001b|\x1b)\[[0-9;]*m|\\u[0-9a-fA-F]{4}|\\[abfnrtv]|%[0-9a-fA-F]{2}"
)


def own_patterns(
    names: list[str], emails: list[str], home: Path, uid: int, raw: Path | None = None
) -> list[tuple[re.Pattern[str], str]]:
    """The strings of the person running the check, each with the label used in a failure."""
    alnum = r"[^\W_]"
    emails = [e for e in emails if "@" in e]
    local = [e.split("@")[0] for e in emails]
    parts = [p for s in local for p in re.findall(r"[^\W\d_]+", s)]
    out = []
    for n in sorted({n.lower() for n in [*names, *local, *parts] if len(n) >= 4}):
        if set(n.split()) <= COMMON_WORDS:
            continue
        word = re.escape(n)
        if len(n) < 5:
            word = rf"(?<!{alnum}){word}(?!{alnum})"
        out.append((re.compile(word, re.IGNORECASE), NAME))
    literal = [(e, "own e-mail address") for e in emails]
    # A home of one component, as containers set it, names nobody and may match every path.
    if len(home.parts) > 2 or home.name == "root":
        literal.append((str(home), "home path"))
    literal.append((f"/run/user/{uid}", "runtime directory"))
    literal.append((f"/tmp/claude-{uid}", "temporary directory"))
    if raw is not None:
        literal.append((str(raw), "raw-output directory"))
    return out + [(re.compile(re.escape(s)), what) for s, what in literal]


def leaks(
    own: list[tuple[re.Pattern[str], str]], text: str, public: bool = False
) -> list[str]:
    """Labels of the patterns found in text; names are not searched for in a public response."""
    both = text + "\n" + ESCAPE.sub(" ", text)
    return [w for rx, w in own if not (public and w == NAME) and rx.search(both)]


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
        rel = f.relative_to(PKG).parts
        public = rel[:2] == ("data", "archive") and "bodies" in rel
        bad.extend((f, what) for what in leaks(own, text, public))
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
    n = sum(what == NAME for _, what in own)
    print(
        f"checked {len(files)} files (names searched for: {n}): {'FAIL' if bad else 'clean'}"
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
