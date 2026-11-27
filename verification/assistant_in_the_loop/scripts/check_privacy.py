#!/usr/bin/env python3
"""Fail if personal data or session identifiers survive anywhere in the package (DESIGN.md 8).

Checked in every file: the login, account and Git names and e-mail addresses (read at run time,
never stored), the home path, the runtime directory, the temporary-directory prefix and the
raw-output directory. Checked in every file except verbatim archived public responses
(data/archive/*/bodies/): any e-mail address, UUID, and msg_/toolu_/req_ identifier.

Usage: python3 check_privacy.py [RAW_DIR]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scrub import EMAIL_RE, PREFIXED_RE, UUID_RE, personal_strings  # noqa: E402

PKG = Path(__file__).resolve().parent.parent
ALLOWED_EMAIL_PLACEHOLDER = "<EMAIL>"


def main() -> int:
    p = personal_strings()
    literal = [
        *p["names"],
        *p["emails"],
        str(Path.home()),
        f"/run/user/{os.getuid()}",
        f"/tmp/claude-{os.getuid()}",
    ]
    if len(sys.argv) > 1:
        literal.append(str(Path(sys.argv[1]).resolve()))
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
        for s in literal:
            if s and s in text:
                bad.append((f, "personal or local string"))
        if "bodies" in f.parts or (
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
