"""How old an advisory is, and whether two sources give the same one.

An advisory is described by its number and its issue time. NHC issues regular advisories
every 6 hours. While coastal watches or warnings are in effect it issues intermediate public
advisories every 3 hours, and updates the track graphic with them (NHC's user's guide,
https://www.nhc.noaa.gov/pdf/NHC_Product_Description.pdf). An advisory that is older than
that interval may have been superseded.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

REGULAR_LIMIT_H = 6
WATCH_LIMIT_H = 3
WATCH_ENTRIES = ("windWatchesWarnings", "stormSurgeWatchWarningGIS")
# NHC puts files online up to about half an hour before the nominal issue time. An issue time
# further ahead than this cannot be right, so no age is computed from it.
MAX_AHEAD = timedelta(hours=1)

# The time zones that NHC names for its advisories, in hours from UTC.
ZONES = {
    "UTC": 0,
    "GMT": 0,
    "CVT": -1,
    "AST": -4,
    "EDT": -4,
    "EST": -5,
    "CDT": -5,
    "CST": -6,
    "MDT": -6,
    "MST": -7,
    "PDT": -7,
    "PST": -8,
    "HST": -10,
}
_LOCAL = re.compile(
    r"(\d{1,2})(\d{2}) (?:(AM|PM) )?([A-Z]{3}) [A-Z]{3} ([A-Z]{3}) (\d{1,2}) (\d{4})"
)


@dataclass(frozen=True)
class Advisory:
    """Number and issue time of an advisory; None for what cannot be read."""

    number: str | None
    issued: datetime | None

    def as_dict(self) -> dict:
        return {"number": self.number, "issued_at": iso(self.issued)}

    def words(self) -> str:
        when = (
            f"issued {show(self.issued)}" if self.issued else "issue time not readable"
        )
        return f"advisory {self.number or '(number not readable)'} ({when})"


def iso(moment: datetime | None) -> str | None:
    """ISO 8601 with offset, as in CONVENTIONS.md."""
    return moment.isoformat(timespec="seconds") if moment else None


def show(moment: datetime) -> str:
    """A time for markdown."""
    return moment.strftime("%Y-%m-%d %H:%M UTC")


_NUMBER = re.compile(r"0*([1-9][0-9]{0,2}[A-Z]?)(?:\.0)?")


def plain_number(value: object) -> str | None:
    """An advisory number without leading zeros: '013a' and '13A' are the same.

    None for anything that is not one to three digits with an optional letter, the form that NHC
    documents. Such a text is not repeated as a number and does not stop the whole response.
    """
    match = _NUMBER.fullmatch(str(value if value is not None else "").strip().upper())
    return match[1] if match else None


def read_iso(value: object) -> datetime | None:
    """An issue time of the active-storms file, e.g. '2026-09-28T15:00:00.000Z'."""
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return moment.astimezone(timezone.utc) if moment.tzinfo else None
    except (ValueError, OverflowError):
        return None


def read_local(value: object) -> datetime | None:
    """An issue time of the map service, e.g. '200 AM MST Thu Oct 01 2026'.

    Also reads '1500 UTC WED OCT 09 2024', the form of the forecast/advisory text. Returns None
    for anything else, including an unknown time zone: a guess could make an old advisory look new.
    """
    match = _LOCAL.fullmatch(" ".join(str(value).upper().split()))
    if not match:
        return None
    hour, minute, half, zone, month, day, year = match.groups()
    if zone not in ZONES or (half is None and zone not in ("UTC", "GMT")):
        return None
    hours = int(hour)
    if half:
        if not 1 <= hours <= 12:
            return None
        hours = hours % 12 + (12 if half == "PM" else 0)
    try:
        local = datetime.strptime(f"{year} {month} {day}", "%Y %b %d")
        local = local.replace(hour=hours, minute=int(minute), tzinfo=timezone.utc)
        return local - timedelta(hours=ZONES[zone])
    except (ValueError, OverflowError):
        return None


def from_file(entry: dict | None) -> Advisory | None:
    """One entry of the active-storms file, e.g. ``publicAdvisory``; None if it is null."""
    if entry is None:
        return None
    if not isinstance(entry, dict):
        return Advisory(None, None)  # there is something, but it cannot be read
    return Advisory(plain_number(entry.get("advNum")), read_iso(entry.get("issuance")))


def first_of(storm: dict, *names: str) -> tuple[str, Advisory] | tuple[None, None]:
    """The first of the named entries that the active-storms file has for this storm."""
    for name in names:
        if (found := from_file(storm.get(name))) is not None:
            return name, found
    return None, None


def differ(a: Advisory, b: Advisory) -> bool:
    """Whether two sources give different numbers or issue times. Unknown parts are not compared."""
    numbers = a.number and b.number and a.number != b.number
    times = a.issued and b.issued and a.issued != b.issued
    return bool(numbers or times)


def order(advisory: Advisory) -> tuple[int, str] | None:
    """Number and letter, so that 13 < 13A < 14; None if the number cannot be read."""
    if not advisory.number:
        return None
    digits = advisory.number.rstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    return int(digits), advisory.number[len(digits) :]


def is_later(a: Advisory, b: Advisory) -> bool:
    """Whether ``a`` came after ``b``, by its number or by its issue time.

    Either is enough: a number can be unreadable, and a corrected advisory can keep its number.
    """
    by_number = bool(order(a) and order(b) and order(a) > order(b))
    by_time = bool(a.issued and b.issued and a.issued > b.issued)
    return by_number or by_time


def differ_in_file(public: Advisory, forecast: Advisory) -> bool:
    """Whether the public and the forecast advisory of one storm do not belong together.

    An intermediate public advisory (18A) beside the forecast advisory 18 is normal, because
    intermediate advisories do not renew the forecast advisory.
    """
    a, b = order(public), order(forecast)
    if a and b and a != b and a[0] == b[0]:
        return False
    return differ(public, forecast)


def later_in_file(shown: Advisory, storm: dict) -> Advisory | None:
    """The latest advisory of the active-storms file that came after the one shown, if any.

    NHC does not renew all products in the same minute.
    """
    entries = (from_file(storm.get(n)) for n in ("publicAdvisory", "forecastAdvisory"))
    later = [a for a in entries if a and is_later(a, shown)]
    start = datetime.min.replace(tzinfo=timezone.utc)
    return max(
        later, key=lambda a: (a.issued or start, order(a) or (0, "")), default=None
    )


def watches_named(storm: dict) -> bool:
    """Whether NHC's active-storms file names watches or warnings: wind or storm surge."""
    return any(storm.get(name) is not None for name in WATCH_ENTRIES)


def limit_of(watches_in_effect: bool) -> int:
    """The age limit in hours."""
    return WATCH_LIMIT_H if watches_in_effect else REGULAR_LIMIT_H


def limit_reason(limit: int) -> str:
    if limit == WATCH_LIMIT_H:
        return (
            f"Age limit applied: {limit} h. While coastal watches or warnings are in effect, "
            "NHC issues intermediate advisories every 3 hours and updates the track graphic "
            "with them (NHC's user's guide)."
        )
    return (
        f"Age limit applied: {limit} h. NHC issues regular advisories every 6 hours "
        "(NHC's user's guide)."
    )


def assess(
    advisory: Advisory | None, now: datetime, limit: int
) -> tuple[dict, list[str]]:
    """The ``advisory`` object of a response, and the statements that belong to it.

    ``advisory`` is None if NHC's files name none for the storm. An advisory without a number or
    time is one that they name, but that could not be read.
    """
    known = advisory or Advisory(None, None)
    out = {**known.as_dict(), "age_hours": None, "age_limit_hours": limit}
    if known.issued is None:
        out["status"] = "age_unknown"
        if advisory is None:
            what = "NHC's files name no advisory for this storm"
        elif known.number:
            what = "The issue time could not be read"
        else:
            what = "The number and the issue time could not be read"
        return out, [
            f"{what}, so the age of this advisory is unknown. It may have been replaced."
        ]
    unread = [] if known.number else ["The advisory number could not be read."]
    age = now - known.issued
    if age < -MAX_AHEAD:
        out["status"] = "age_unknown"
        return out, unread + [
            "The issue time lies more than 1 h after the time of retrieval, so the age of "
            "this advisory is unknown."
        ]
    out["age_hours"] = round(age.total_seconds() / 3600, 2)
    if age > timedelta(hours=limit):
        out["status"] = "may_be_superseded"
        hours, seconds = divmod(int(age.total_seconds()), 3600)
        return out, unread + [
            f"This advisory may have been superseded: it is {hours} h {seconds // 60} min "
            f"old, more than the limit of {limit} h."
        ]
    out["status"] = "within_limit"
    return out, unread


def supersede(block: dict) -> None:
    """Mark an advisory as possibly superseded, unless its age is unknown."""
    if block["status"] == "within_limit":
        block["status"] = "may_be_superseded"


def shown_number(advisory: Advisory | None) -> str:
    """The number for a table: 'not given' if there is no advisory, 'not readable' if it is odd."""
    if advisory is None:
        return "not given"
    return advisory.number or "not readable"


def shown_values(block: dict, now: datetime) -> tuple[str, str]:
    """Issue time and age of an advisory as text."""
    issued = read_iso(block["issued_at"]) if block["issued_at"] else None
    age = "unknown"
    if issued and block["age_hours"] is not None:
        # From the times, not from the rounded value. Adding 0 turns -0.0 into 0.0.
        age = f"{round((now - issued).total_seconds() / 3600, 1) + 0:.1f} h"
    return show(issued) if issued else "not readable", age


def advisory_lines(block: dict, now: datetime) -> list[str]:
    """Issue time and age of an advisory for markdown."""
    issued, age = shown_values(block, now)
    return [
        f"Issued: {issued}",
        f"Age at retrieval: {age}",
    ]
