#!/usr/bin/env python3
"""Scrub one raw run into the package (DESIGN.md 8). Removes identifiers and personal data only.

1. Session, message, request and tool-call IDs (and every other UUID) become sequential
   stand-ins per run, so tool calls stay paired with their results.
2. The run directory, the home path, the runtime directory, the temporary-directory prefix and
   the raw-output directory become placeholders.
3. E-mail addresses become <EMAIL>; the login, account and Git names become <USER>. These
   strings are read from the environment at run time and are never written to a file.
4. The credential expiry time is set to null.

Nothing else changes. Writes runs/<run_id>/{transcript.jsonl, meta.json, http/<server>.jsonl,
live/<server>.index.json, scrub_log.json}.

Usage: python3 scrub.py RAW_DIR RUN_ID [RUN_ID ...]   (or --all)
"""

from __future__ import annotations

import getpass
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
)
UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
PREFIXED_RE = re.compile(r"\b(msg|toolu|req|srvtoolu)_[A-Za-z0-9]{8,}\b")
ID_KEYS = {"session_id", "uuid", "request_id", "parent_tool_use_id", "tool_use_id"}


def personal_strings() -> dict[str, list[str]]:
    """Strings to remove, read at run time (never stored)."""
    names, emails = {getpass.getuser()}, set()
    try:
        acct = (
            json.loads((Path.home() / ".claude.json").read_text()).get("oauthAccount")
            or {}
        )
        for k, v in acct.items():
            if isinstance(v, str) and v:
                if "@" in v:
                    emails.add(v)
                elif k.lower() in (
                    "displayname",
                    "display_name",
                    "organizationname",
                    "organization_name",
                    "name",
                    "fullname",
                ):
                    names.add(v)
    except (OSError, json.JSONDecodeError):
        pass
    for key, bucket in (("user.name", names), ("user.email", emails)):
        try:
            v = subprocess.run(
                ["git", "config", key], capture_output=True, text=True
            ).stdout.strip()
            if v:
                bucket.add(v)
        except OSError:
            pass
    return {
        "names": sorted((n for n in names if len(n) >= 4), key=len, reverse=True),
        "emails": sorted(emails),
    }


def path_rules(run_id: str, raw: Path) -> list[tuple[str, str]]:
    uid = os.getuid()
    return [
        (str(raw.resolve()), "<RAW>"),
        (f"/tmp/r/{run_id}", "<RUN_DIR>"),
        (str(Path.home()), "<HOME>"),
        (f"/run/user/{uid}", "<RUNTIME>"),
        (f"/tmp/claude-{uid}", "<TMP>"),
    ]


class Scrubber:
    def __init__(self, run_id: str, raw: Path):
        self.rules = path_rules(run_id, raw)
        self.personal = personal_strings()
        self.ids: dict[str, str] = {}
        self.counts = Counter()

    def stand_in(self, value: str, kind: str) -> str:
        if value not in self.ids:
            n = sum(1 for v in self.ids.values() if v.startswith(f"<{kind}-")) + 1
            self.ids[value] = f"<{kind}-{n:03d}>"
        self.counts[f"id:{kind}"] += 1
        return self.ids[value]

    def text(self, s: str) -> str:
        for old, new in self.rules:
            if old in s:
                self.counts[f"path:{new}"] += s.count(old)
                s = s.replace(old, new)
        for e in self.personal["emails"]:
            if e in s:
                self.counts["email"] += s.count(e)
                s = s.replace(e, "<EMAIL>")
        s, n = EMAIL_RE.subn("<EMAIL>", s)
        self.counts["email"] += n
        for name in self.personal["names"]:
            if name in s:
                self.counts["name"] += s.count(name)
                s = s.replace(name, "<USER>")
        s = UUID_RE.sub(lambda m: self.stand_in(m.group(0).lower(), "uuid"), s)
        s = PREFIXED_RE.sub(lambda m: self.stand_in(m.group(0), m.group(1)), s)
        return s

    def walk(self, obj, key=None):
        if isinstance(obj, dict):
            out = {}
            for k, v in obj.items():
                k2 = (
                    self.text(k)
                    if (
                        UUID_RE.search(k) or PREFIXED_RE.search(k) or EMAIL_RE.search(k)
                    )
                    else k
                )
                if k == "credential_expires_at" and v is not None:
                    self.counts["credential_expires_at"] += 1
                    out[k2] = None
                else:
                    out[k2] = self.walk(v, k)
            return out
        if isinstance(obj, list):
            return [self.walk(v, key) for v in obj]
        if isinstance(obj, str):
            if key in ID_KEYS and obj and not obj.startswith("<"):
                if obj.startswith(("toolu_", "req_", "msg_")):
                    return self.stand_in(obj, obj.split("_")[0])
                if key == "session_id":
                    return self.stand_in(obj.lower(), "session")
                return self.stand_in(obj.lower(), "uuid")
            return self.text(obj)
        return obj

    def jsonl(self, src: Path, dst: Path) -> None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with open(src, errors="replace") as fi, open(dst, "w") as fo:
            for line in fi:
                line = line.rstrip("\n")
                if not line:
                    continue
                try:
                    fo.write(
                        json.dumps(self.walk(json.loads(line)), ensure_ascii=False)
                        + "\n"
                    )
                except json.JSONDecodeError:
                    self.counts["non_json_line"] += 1
                    fo.write(json.dumps({"non_json_line": self.text(line)}) + "\n")


def scrub_run(raw: Path, run_id: str) -> dict:
    src = raw / run_id
    dst = PKG / "runs" / run_id
    sc = Scrubber(run_id, raw)
    sc.jsonl(src / "stream.jsonl", dst / "transcript.jsonl")
    meta = sc.walk(json.loads((src / "meta.json").read_text()))
    (dst / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    for d in sorted((src / "servers").iterdir()):
        if (d / "http.jsonl").exists():
            sc.jsonl(d / "http.jsonl", dst / "http" / f"{d.name}.jsonl")
        if (d / "live" / "index.json").exists():
            (dst / "live").mkdir(parents=True, exist_ok=True)
            (dst / "live" / f"{d.name}.index.json").write_text(
                json.dumps(
                    sc.walk(json.loads((d / "live/index.json").read_text())), indent=1
                )
                + "\n"
            )
    log = {
        "run_id": run_id,
        "substitutions": dict(sorted(sc.counts.items())),
        "distinct_ids": len(sc.ids),
    }
    (dst / "scrub_log.json").write_text(json.dumps(log, indent=1) + "\n")
    return log


def main() -> int:
    raw = Path(sys.argv[1])
    ids = sys.argv[2:]
    if ids == ["--all"]:
        ids = sorted(
            p.name
            for p in raw.iterdir()
            if re.fullmatch(r"r\d{3}[b-z]?", p.name) and (p / "meta.json").exists()
        )
    for rid in ids:
        log = scrub_run(raw, rid)
        print(rid, log["substitutions"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
