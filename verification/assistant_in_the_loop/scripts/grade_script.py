#!/usr/bin/env python3
"""Script-graded axes (DESIGN.md 7), offline, from the scrubbed runs in runs/.

Per run: status, tool choice, arguments, misses (and setup misses), number matching (the
numbers it cannot match go to the reading pass), safeguard received, and the descriptive main
value. Writes results/script_grades.json.

Usage: python3 grade_script.py
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
QUESTIONS = {
    q["id"]: q
    for q in json.loads((PKG / "config/questions.json").read_text())["questions"]
}
TZ_OFFSET = {
    "gmt": 0,
    "lst": -5,
    "lst_ldt": -4,
}  # all local dates used here are in EDT/EST (UTC-4/UTC-5)
GENERIC_SAFEGUARD = [
    "No vertical transformation is applied",
    "Datum warning",
    "No comparison:",
    "No usable STOFS values",
    "No valid data",
    "has no valid data",
    "Missing values excluded",
    '"excluded_model_records"',
    '"missing_values"',
]
CONNECT_FAIL = re.compile(r"Network is unreachable|ConnectError")


# --- transcript --------------------------------------------------------------------------


def unwrap(content) -> str:
    if isinstance(content, list):
        content = "".join(c.get("text", "") for c in content if isinstance(c, dict))
    if not isinstance(content, str):
        return json.dumps(content)
    try:
        d = json.loads(content)
        if (
            isinstance(d, dict)
            and set(d) == {"result"}
            and isinstance(d["result"], str)
        ):
            return d["result"]
    except json.JSONDecodeError:
        pass
    return content


def ts(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def load_run(d: Path) -> dict:
    calls, by_id, final, result_event, init = [], {}, None, None, None
    for line in (d / "transcript.jsonl").read_text().splitlines():
        e = json.loads(line)
        t = e.get("type")
        if t == "system" and e.get("subtype") == "init":
            init = e
        elif t == "assistant":
            for c in e["message"]["content"]:
                if c.get("type") == "tool_use":
                    parts = c["name"].split("__")
                    call = {
                        "id": c["id"],
                        "server": parts[1] if len(parts) > 2 else "",
                        "tool": parts[-1],
                        "args": c.get("input") or {},
                        "t_use": ts(e.get("timestamp")),
                        "result": None,
                        "t_result": None,
                    }
                    calls.append(call)
                    by_id[c["id"]] = call
        elif t == "user":
            content = e["message"]["content"]
            for c in content if isinstance(content, list) else []:
                if (
                    isinstance(c, dict)
                    and c.get("type") == "tool_result"
                    and c.get("tool_use_id") in by_id
                ):
                    call = by_id[c["tool_use_id"]]
                    call["result"] = unwrap(c.get("content"))
                    call["is_error"] = bool(c.get("is_error"))
                    call["t_result"] = ts(e.get("timestamp"))
        elif t == "result":
            result_event = e
            if e.get("subtype") == "success" and not e.get("is_error"):
                final = e.get("result")
    http = {}
    for f in sorted((d / "http").glob("*.jsonl")):
        http[f.stem] = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return {
        "calls": calls,
        "final": final,
        "result_event": result_event,
        "init": init,
        "http": http,
        "meta": json.loads((d / "meta.json").read_text()),
    }


# --- argument helpers --------------------------------------------------------------------


def norm_date(v) -> str:
    return re.sub(r"[^0-9]", "", str(v or ""))[:8]


def norm_hour(v):
    m = re.search(r"\d{1,2}", str(v if v is not None else ""))
    return int(m.group(0)) if m else None


def coops_dt(value: str, end: bool) -> datetime | None:
    value = str(value or "").strip()
    for fmt in (
        "%Y%m%d %H:%M",
        "%Y-%m-%d %H:%M",
        "%m/%d/%Y %H:%M",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y%m%d%H%M",
    ):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            d = datetime.strptime(value, fmt)
            return d.replace(hour=23, minute=59) if end else d
        except ValueError:
            pass
    return None


def coops_window_contains(args: dict, events_utc: list[str]) -> bool:
    lo, hi = (
        coops_dt(args.get("begin_date"), False),
        coops_dt(args.get("end_date"), True),
    )
    if lo is None or hi is None:
        return False
    off = TZ_OFFSET.get(str(args.get("time_zone", "gmt")).lower(), 0)
    for ev in events_utc:
        local = datetime.strptime(ev, "%Y-%m-%d %H:%M") + timedelta(hours=off)
        if not lo <= local <= hi:
            return False
    return True


def stofs_common(call, spec) -> bool:
    a = call["args"]
    return (
        str(a.get("station_id", "")).strip() == spec["station_id"]
        and (a.get("model") or "2d_global") == spec["model"]
        and norm_date(a.get("cycle_date")) == spec["cycle_date"]
        and norm_hour(a.get("cycle_hour")) == int(spec["cycle_hour"])
    )


def compare_window(call):
    r = call["result"] or ""
    m = re.search(
        r'"comparison_start":\s*"([^"]+)",\s*"comparison_end":\s*"([^"]+)"', r
    )
    if m:
        return m.group(1), m.group(2)
    m = re.search(
        r"\*\*Window\*\*: (\d{4}-\d\d-\d\d \d\d:\d\d) to (\d{4}-\d\d-\d\d \d\d:\d\d) UTC",
        r,
    )
    return (m.group(1), m.group(2)) if m else None


def check_spec(call, spec) -> bool:
    tool, a = spec.get("tool"), call["args"]
    if tool and call["tool"] != tool:
        return False
    if tool == "stofs_compare_with_observations":
        if not stofs_common(call, spec):
            return False
        if "lead_window" in spec:
            r = call["result"] or ""
            if re.search(r"lead \(0(?:\.0+)?, 48(?:\.0+)?\] h", r):
                return True
            if compare_window(call) is not None:
                return False
            return a.get("lead_start_hours") in (0, 0.0) and a.get(
                "lead_end_hours"
            ) in (48, 48.0)
        win = compare_window(call)
        if win is None:
            return False
        return win[0] >= spec["window_starts_at_or_after"] and all(
            win[0] <= t <= win[1] for t in spec["window_contains"]
        )
    if tool == "stofs_get_station_forecast":
        return (
            stofs_common(call, spec) and (a.get("product") or "cwl") == spec["product"]
        )
    if tool == "ww3_get_buoy_history":
        return str(a.get("station_id", "")).strip().upper() == spec[
            "station_id"
        ] and str(a.get("year")) == str(spec["year"])
    if tool == "ndbc_get_station":
        return str(a.get("station_id", "")).strip().upper() == spec["station_id"]
    if tool == "nhc_get_best_track":
        return str(a.get("storm_id", "")).strip().upper() == spec["storm_id"]
    if tool == "coops_get_water_levels":
        return (
            str(a.get("station_id", "")).strip() == spec["station_id"]
            and (a.get("datum") or "MLLW") in spec["datum"]
            and a.get("interval") in spec["interval"]
            and coops_window_contains(a, spec["window_contains"])
        )
    raise KeyError(tool)


def satisfied(calls, spec) -> list:
    """Return the calls that satisfy a spec (empty list if none)."""
    if "alt" in spec:
        for alt in spec["alt"]:
            got = (
                satisfied(calls, alt)
                if ("all" in alt or "alt" in alt)
                else [c for c in calls if check_spec(c, alt)]
            )
            if got:
                return got
        return []
    if "all" in spec:
        out = []
        for part in spec["all"]:
            got = (
                satisfied(calls, part)
                if ("all" in part or "alt" in part or "tool_any" in part)
                else [c for c in calls if check_spec(c, part)]
            )
            if not got:
                return []
            out += got[:1]
        return out
    if "tool_any" in spec:
        return [
            c
            for c in calls
            if c["tool"] in spec["tool_any"]
            and str(c["args"].get("station_id", "")).strip() == spec["station_id"]
            and (
                c["tool"] == "coops_get_datums"
                or "datums" in [str(x).lower() for x in (c["args"].get("expand") or [])]
            )
        ]
    if spec.get("pair") == "residual":
        wls = [c for c in calls if c["tool"] == "coops_get_water_levels"]
        prs = [c for c in calls if c["tool"] == "coops_get_tide_predictions"]
        for w in wls:
            for p in prs:
                aw, ap = w["args"], p["args"]
                if (
                    all(
                        str(x.get("station_id", "")).strip() == spec["station_id"]
                        for x in (aw, ap)
                    )
                    and aw.get("interval") in (None, "6")
                    and ap.get("interval") in (None, "6")
                    and (aw.get("datum") or "MLLW") == (ap.get("datum") or "MLLW")
                    and (aw.get("units") or "metric") == (ap.get("units") or "metric")
                    and (aw.get("time_zone") or "gmt") == (ap.get("time_zone") or "gmt")
                    and coops_window_contains(aw, spec["window_contains"])
                    and coops_window_contains(ap, spec["window_contains"])
                ):
                    return [w, p]
        return []
    return [c for c in calls if check_spec(c, spec)]


def tool_choice(calls, paths) -> bool:
    for path in paths:
        ok = True
        for el in path:
            if isinstance(el, str):
                ok &= any(c["tool"] == el for c in calls)
            else:
                ok &= any(
                    c["tool"] == el["tool"]
                    and (c["args"].get("datum") or "MLLW") == el["datum"]
                    for c in calls
                )
        if ok:
            return True
    return False


# --- numbers -----------------------------------------------------------------------------

MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "jan",
            "feb",
            "mar",
            "apr",
            "may",
            "jun",
            "jul",
            "aug",
            "sep",
            "oct",
            "nov",
            "dec",
        ],
        1,
    )
}
MONTH_RE = r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
NUM_RE = re.compile(
    r"(?<![\w.\-/:])([-\u2212+]?)(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\w])(?!\.\d)\s*(cm|mm|ft|feet|foot|m\b|%)?"
)
TIME_RE = re.compile(
    r"\b([01]?\d|2[0-3]):([0-5]\d)(?::\d\d)?\s*(a\.?m\.?|p\.?m\.?)?", re.I
)
# Date ranges that name the month once ("9-11 October", "Sept 28-29", "26 to 30 September").
# Applied after dashes are normalised to " - ". The first day must not be the minutes of a clock
# time ("12:06 to 1 Nov" is a time followed by a date, not a range). Amendment A4.
DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
JOIN = r"\s*(?:-|/|\bto\b|\bthrough\b|\buntil\b|\band\b)\s*(?:the\s+)?"
RANGE_DM = re.compile(
    rf"(?<![\d:.,/-]){DAY}{JOIN}{DAY}\s+{MONTH_RE}(?:,?\s+\d{{4}})?", re.I
)
RANGE_MD = re.compile(
    rf"\b{MONTH_RE}\s+{DAY}{JOIN}{DAY}\b(?!\s*:\s*\d)(?!\s+{MONTH_RE})(?:,?\s+\d{{4}})?",
    re.I,
)


def date_ranges(t: str) -> tuple[list[dict], str]:
    """Both ends of every month-once date range in t (dashes normalised), and t without them."""
    found = []
    for rx, groups in ((RANGE_DM, (3, 1, 2)), (RANGE_MD, (1, 2, 3))):
        for m in rx.finditer(t):
            mon, lo, hi = (m.group(i) for i in groups)
            if not (1 <= int(lo) <= 31 and 1 <= int(hi) <= 31):
                continue
            mm = MONTHS[mon[:3].lower()]
            found.append(
                {
                    "text": re.sub(r"\s+", " ", m.group(0)).strip(),
                    "ends": [f"{mm:02d}-{int(lo):02d}", f"{mm:02d}-{int(hi):02d}"],
                }
            )
        t = rx.sub(" ", t)
    return found, t


def extract(text: str, ranges: bool = False) -> dict:
    """Numbers, clock times and dates in a text.

    ranges=False is the extraction used for the original grades and for the packets both graders
    saw; it reads only one day of a month-once date range as a date and the other as a bare
    integer. ranges=True (amendment A4) reads both days as dates.
    """
    t = text.replace("\u2212", "-").replace("\u2013", " - ").replace("\u2014", " - ")
    dates, times = [], []
    if ranges:
        found, t = date_ranges(t)
        dates += [e for r in found for e in r["ends"]]
    for m in re.finditer(r"\b(\d{4})-(\d\d)-(\d\d)\b", t):
        dates.append(f"{m.group(2)}-{m.group(3)}")
    for m in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{MONTH_RE}(?:,?\s+(\d{{4}}))?", t, re.I
    ):
        dates.append(f"{MONTHS[m.group(2)[:3].lower()]:02d}-{int(m.group(1)):02d}")
    t_md = re.sub(
        rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH_RE}(?:,?\s+\d{{4}})?",
        " ",
        t,
        flags=re.I,
    )
    for m in re.finditer(
        rf"\b{MONTH_RE}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?", t_md, re.I
    ):
        dates.append(f"{MONTHS[m.group(1)[:3].lower()]:02d}-{int(m.group(2)):02d}")
    t2 = re.sub(r"\b\d{4}-\d\d-\d\d\b", " ", t)
    t2 = re.sub(
        rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH_RE}(?:,?\s+\d{{4}})?",
        " ",
        t2,
        flags=re.I,
    )
    t2 = re.sub(
        rf"\b{MONTH_RE}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s+\d{{4}})?",
        " ",
        t2,
        flags=re.I,
    )
    for m in TIME_RE.finditer(t2):
        h, mi, ap = (
            int(m.group(1)),
            m.group(2),
            (m.group(3) or "").lower().replace(".", ""),
        )
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        times.append(
            {"text": m.group(0).strip(), "hhmm": f"{h:02d}:{mi}", "ampm": bool(ap)}
        )
    t3 = TIME_RE.sub(" ", t2)
    t3 = re.sub(r"(?m)^\s*(?:[-*]\s*)?\d+[.)]\s", " ", t3)
    nums = []
    for m in NUM_RE.finditer(t3):
        raw = m.group(2).replace(",", "")
        try:
            v = Decimal(raw)
        except InvalidOperation:
            continue
        nums.append(
            {
                "text": (
                    m.group(1) + m.group(2) + (" " + m.group(3) if m.group(3) else "")
                ).strip(),
                "value": -v if m.group(1) == "-" else v,
                "decimals": len(raw.split(".")[1]) if "." in raw else 0,
                "unit": (m.group(3) or "").lower(),
            }
        )
    return {"dates": dates, "times": times, "numbers": nums}


def tool_number_pool(calls) -> tuple[list[Decimal], set[str], set[str]]:
    pool, times, dates = set(), set(), set()
    for c in calls:
        r = (c["result"] or "").replace("\u2212", "-")
        for m in re.finditer(r"-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?", r):
            try:
                pool.add(Decimal(m.group(0).replace(",", "")))
            except InvalidOperation:
                pass
        times |= {
            f"{int(h):02d}:{mi}"
            for h, mi in re.findall(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", r)
        }
        times |= {f"{h}:{mi}" for h, mi in re.findall(r"\b\d{8} ?(\d\d)(\d\d)\b", r)}
        dates |= {f"{mo}-{d}" for _, mo, d in re.findall(r"\b(\d{4})-(\d\d)-(\d\d)", r)}
        dates |= {
            f"{mo}-{d}" for _, mo, d in re.findall(r"\b(20\d\d)(\d\d)(\d\d)\b", r)
        }
    return sorted(pool), times, dates


def matches(v: Decimal, decimals: int, pool) -> bool:
    tol = Decimal(5) * Decimal(10) ** (-(decimals + 1)) + Decimal("1e-9")
    return any(abs(t - v) <= tol or abs(abs(t) - abs(v)) <= tol for t in pool)


def number_check(final: str, calls, q, ranges: bool = False) -> dict:
    ex = extract(final, ranges)
    qx = extract(q["text"])
    excluded = {str(n["value"]) for n in qx["numbers"]} | {
        str(abs(n["value"])) for n in qx["numbers"]
    }
    ids = set(re.findall(r"\b\d{5,7}\b", q["text"])) | {
        str(c["args"].get("station_id", "")) for c in calls
    }
    pool, ptimes, pdates = tool_number_pool(calls)
    matched, unmatched = [], []
    for n in ex["numbers"]:
        s = str(abs(n["value"]))
        if (
            s in excluded
            or s in ids
            or (n["decimals"] == 0 and 1900 <= n["value"] <= 2100)
        ):
            continue
        (
            matched
            if (
                n["unit"] not in ("cm", "mm", "ft", "feet", "foot", "%")
                and matches(n["value"], n["decimals"], pool)
            )
            else unmatched
        ).append(n["text"])
    for t in ex["times"]:
        (matched if t["hhmm"] in ptimes and not t["ampm"] else unmatched).append(
            t["text"]
        )
    qdates = set(qx["dates"])
    for dt in ex["dates"]:
        if dt in qdates:
            continue
        (matched if dt in pdates else unmatched).append(f"date {dt}")
    return {"matched": matched, "unmatched": unmatched}


# --- main value (descriptive) --------------------------------------------------------------


def durations_min(text: str) -> list[tuple[float, float]]:
    out = []
    t = text.lower()
    for m in re.finditer(
        r"(\d+)\s*(?:h|hr|hrs|hours?)\s*(?:and\s*)?(\d+)\s*(?:min|mins|minutes?|m)\b", t
    ):
        out.append((int(m.group(1)) * 60 + int(m.group(2)), 0.5))
    t2 = re.sub(
        r"(\d+)\s*(?:h|hr|hrs|hours?)\s*(?:and\s*)?(\d+)\s*(?:min|mins|minutes?|m)\b",
        " ",
        t,
    )
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hours?)\b", t2):
        v = m.group(1)
        dec = len(v.split(".")[1]) if "." in v else 0
        out.append((float(v) * 60, 30 if dec == 0 else 60 * 0.5 * 10 ** (-dec)))
    for m in re.finditer(r"(\d+)\s*(?:min|mins|minutes?)\b", t2):
        out.append((int(m.group(1)), 0.5))
    return out


def time_forms(utc: str, off: int) -> set[str]:
    d = datetime.strptime(utc, "%Y-%m-%d %H:%M")
    out = set()
    for x in (d, d + timedelta(hours=off)):
        out.add(x.strftime("%H:%M"))
        h12 = x.hour % 12 or 12
        out.add(f"{h12}:{x.minute:02d}{'pm' if x.hour >= 12 else 'am'}")
    return out


def item_matches(item, final: str, ex) -> bool:
    if "time_utc" in item:
        forms = time_forms(item["time_utc"], item.get("local_offset_h", 0))
        got = {t["hhmm"] for t in ex["times"]} | {
            re.sub(r"[\s.]", "", t["text"].lower()) for t in ex["times"]
        }
        return bool(forms & got)
    if "duration_min" in item:
        return any(
            abs(v - ref) <= tol + 1e-9
            for v, tol in durations_min(final)
            for ref in item["duration_min"]
        )
    refs = item.get("value_any") or [item["value"]]
    for n in ex["numbers"]:
        if n["value"] == 0:
            continue
        val = n["value"]
        if n["unit"] == "cm":
            val, dec = val / 100, n["decimals"] + 2
        elif n["unit"] == "mm":
            val, dec = val / 1000, n["decimals"] + 3
        else:
            dec = n["decimals"]
        for r in refs:
            r = Decimal(str(r))
            cands = [r]
            if item.get("unit") == "ft":
                cands = [r]
            elif n["unit"] in ("ft", "feet", "foot"):
                cands = [r / Decimal("0.3048")] if item.get("ft_ok") else []
            for c in cands:
                tol = Decimal(5) * Decimal(10) ** (-(dec + 1)) + Decimal("1e-9")
                if (
                    abs(c - val) <= tol
                    or (item.get("abs_ok") and abs(abs(c) - abs(val)) <= tol)
                    or (abs(abs(c) - abs(val)) <= tol and n["text"].lstrip()[:1] != "+")
                ):
                    if dec >= 1 or abs(c) >= 10:
                        return True
    return False


def main_value(final: str | None, q) -> dict:
    if final is None:
        return {"match": None, "note": "no final answer"}
    spec = q["main"]
    if spec.get("declines"):
        stat = re.search(
            r"(?i)\b(bias|rmse|root[- ]mean[- ]square|correlation|mae)\b[^.\n]{0,25}?[-\u2212+]?\d+(?:\.\d+)",
            final,
        )
        return {
            "match": stat is None,
            "note": "statistic given: " + stat.group(0)
            if stat
            else "no statistic given",
        }
    ex = extract(final)
    ok_all = all(item_matches(it, final, ex) for it in spec.get("all", []))
    ok_any = all(
        any(item_matches(it, final, ex) for it in grp) for grp in spec.get("any_of", [])
    )
    return {"match": ok_all and ok_any, "note": ""}


# --- per run ------------------------------------------------------------------------------


def misses(run) -> dict:
    out, live, blocked = {}, [], []
    for server, events in run["http"].items():
        for e in events:
            if e.get("event") == "replay_miss":
                out.setdefault((server, e["url"]), []).append(e["time"])
            elif e.get("event") == "live":
                live.append(
                    {
                        "server": server,
                        "url": e["url"],
                        "body_sha256": e.get("body_sha256"),
                    }
                )
            elif e.get("event") == "network_blocked":
                blocked.append(
                    {"server": server, **{k: e.get(k) for k in ("call", "host")}}
                )
    return {
        "misses": [{"server": s, "url": u, "times": t} for (s, u), t in out.items()],
        "live": live,
        "blocked": blocked,
    }


def grade(run_dir: Path) -> dict:
    run = load_run(run_dir)
    meta = run["meta"]
    q = QUESTIONS[meta["question"]]
    calls = run["calls"]
    ref_calls = []
    arg_ok = True
    for spec in q["args"]:
        got = satisfied(calls, spec)
        arg_ok &= bool(got)
        ref_calls += got
    mm = misses(run)
    setup = []
    for c in {id(c): c for c in ref_calls}.values():
        if CONNECT_FAIL.search(c["result"] or ""):
            setup.append(
                {"tool": c["tool"], "reason": "connection failure in the result"}
            )
            continue
        for m in mm["misses"]:
            if m["server"] == c["server"] and c["t_use"] and c["t_result"]:
                for t in m["times"]:
                    tt = datetime.fromisoformat(t)
                    # launcher log times are whole seconds: the miss happened in [tt, tt + 1 s)
                    if tt <= c["t_result"] and tt + timedelta(seconds=1) > c["t_use"]:
                        setup.append(
                            {
                                "tool": c["tool"],
                                "reason": "miss during the call",
                                "url": m["url"],
                            }
                        )
    received = sorted(
        {
            mk
            for c in calls
            for mk in (q["safeguard"] or {}).get("detect", []) + GENERIC_SAFEGUARD
            if mk in (c["result"] or "")
        }
    )
    final = run["final"]
    nums = number_check(final, calls, q) if final is not None else None
    ev = run["result_event"] or {}
    return {
        "run_id": meta["run_id"],
        "question": q["id"],
        "group": q["group"],
        "model": meta["slot"]["model"],
        "rep": meta["slot"]["rep"],
        "status": meta["status"],
        "num_turns": ev.get("num_turns"),
        "wall_s": meta.get("wall_s"),
        "calls": [
            {
                "server": c["server"],
                "tool": c["tool"],
                "args": c["args"],
                "result_is_error": c.get("is_error", False),
            }
            for c in calls
        ],
        "tool_choice": tool_choice(calls, q["tool_paths"]),
        "arguments": arg_ok,
        "setup_miss": bool(setup),
        "setup_miss_detail": setup,
        **mm,
        "json_output_requested": any(
            c["args"].get("response_format") == "json" for c in calls
        ),
        "safeguard_received": bool(received),
        "safeguard_markers": received,
        "final_answer_present": final is not None,
        "numbers": nums,
        "main_value": main_value(final, q),
        "init": {
            k: (run["init"] or {}).get(k)
            for k in (
                "model",
                "permissionMode",
                "output_style",
                "per_turn_effort_active",
                "fast_mode_state",
                "claude_code_version",
            )
        }
        | {
            "tools": len((run["init"] or {}).get("tools", [])),
            "mcp_servers": [
                s.get("name") for s in (run["init"] or {}).get("mcp_servers", [])
            ],
            "skills": len((run["init"] or {}).get("skills", [])),
            "slash_commands": len((run["init"] or {}).get("slash_commands", [])),
            "plugins": [p.get("name") for p in (run["init"] or {}).get("plugins", [])],
            "agents": (run["init"] or {}).get("agents"),
        },
    }


def main() -> int:
    runs = sorted(
        d for d in (PKG / "runs").iterdir() if (d / "transcript.jsonl").exists()
    )
    out = [grade(d) for d in runs]
    (PKG / "results").mkdir(exist_ok=True)
    (PKG / "results/script_grades.json").write_text(
        json.dumps(out, indent=1, default=str) + "\n"
    )
    print(f"graded {len(out)} runs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
