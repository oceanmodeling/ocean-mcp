#!/usr/bin/env python3
"""Start an unmodified nhc-mcp server in replay mode with a fixed clock.

This is a small wrapper around ../../safeguards_comparison/replay/ocean_replay_launcher.py, which
answers every HTTP request from an archive and blocks the network. The wrapper adds one thing: a
fixed value for ``datetime.now()``, ``utcnow()`` and ``today()``.

The replacement is made after httpx, pydantic and the MCP SDK are imported and before nhc_mcp is
imported. Only nhc_mcp (and the launcher's own log) sees the fixed time. No package file is changed,
so the same method works for every version of nhc-mcp that reads the time through ``datetime``, as
CONVENTIONS.md asks. ``time.time()`` is not fixed; a server that used it for the time of retrieval would
fail every S4 row.

Usage: python -I clock_launcher.py ISO_TIME LAUNCHER_ARGUMENTS...
"""

from __future__ import annotations

import datetime as dt
import runpy
import sys
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[2] / "safeguards_comparison/replay/ocean_replay_launcher.py"


def freeze(moment: dt.datetime) -> None:
    """Replace datetime.datetime by a subclass whose current time is ``moment`` (UTC)."""
    real = dt.datetime

    class FixedDatetime(real):
        @classmethod
        def now(cls, tz=None):
            value = moment if tz is None else moment.astimezone(tz)
            value = value.replace(tzinfo=None) if tz is None else value
            return cls.combine(value.date(), value.timetz())

        @classmethod
        def utcnow(cls):
            return cls.now()

        @classmethod
        def today(cls):
            return cls.now()

        @classmethod
        def __get_pydantic_core_schema__(cls, source, handler):
            """Let a pydantic model of the server use the class as it would use datetime."""
            from pydantic_core import core_schema

            return core_schema.datetime_schema()

    dt.datetime = FixedDatetime


def main() -> None:
    moment = dt.datetime.fromisoformat(sys.argv[1]).astimezone(dt.timezone.utc)
    # Everything that must keep the real datetime class is imported first.
    import httpx  # noqa: F401
    import mcp.client.stdio  # noqa: F401
    import mcp.server.fastmcp  # noqa: F401
    import pydantic  # noqa: F401

    freeze(moment)
    sys.argv = [str(LAUNCHER), *sys.argv[2:]]
    runpy.run_path(str(LAUNCHER), run_name="__main__")


if __name__ == "__main__":
    main()
