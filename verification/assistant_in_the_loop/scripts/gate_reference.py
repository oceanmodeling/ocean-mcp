#!/usr/bin/env python3
"""Reference-path gate (DESIGN.md 6): replay every question's reference path through the wrapper
with the exact run stacks, and check zero misses and the reference values.

Usage: python gate_reference.py ENV_PYTHON RAW_DIR OUT_JSON
"""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

PKG = common.PKG
CYC = {"cycle_date": "2026-10-30", "cycle_hour": "12"}
LEAD = {"lead_start_hours": 0.0, "lead_end_hours": 48.0}


def cmp(st, model, fmt="json"):
    return (
        "stofs",
        "stofs_compare_with_observations",
        {"station_id": st, "model": model, **CYC, **LEAD, "response_format": fmt},
    )


def wl(tool, st, fmt="json"):
    return (
        "coops",
        tool,
        {
            "station_id": st,
            "begin_date": "2022-09-27",
            "end_date": "2022-09-29",
            "datum": "MLLW",
            "units": "metric",
            "time_zone": "gmt",
            "interval": "6",
            "response_format": fmt,
            "max_records": 2000,
        },
    )


CALLS = {
    "RT1": [cmp("8443970", "2d_global"), cmp("8443970", "2d_global", "markdown")],
    "RT2": [cmp("8443970", "3d_atlantic"), cmp("8443970", "3d_atlantic", "markdown")],
    "RT3": [
        (
            "stofs",
            "stofs_get_station_forecast",
            {
                "station_id": "8443970",
                "model": "2d_global",
                **CYC,
                "response_format": "json",
            },
        )
    ],
    "RT4": [cmp("8443970", "3d_atlantic")],
    "SG1": [cmp("8443970", "3d_atlantic", "markdown")],
    "SG2": [
        (
            "stofs",
            "stofs_get_station_forecast",
            {
                "station_id": "8571421",
                "model": "2d_global",
                **CYC,
                "response_format": "json",
            },
        ),
        (
            "stofs",
            "stofs_get_station_forecast",
            {"station_id": "8571421", "model": "2d_global", **CYC},
        ),
    ],
    "SG3": [cmp("9751381", "3d_atlantic", "markdown")],
    "SG4": [
        (
            "ww3",
            "ww3_get_buoy_history",
            {
                "station_id": "41009",
                "year": 2024,
                "response_format": "json",
                "max_records": 10,
            },
        )
    ],
    "IA1": [
        wl("coops_get_water_levels", "8725520"),
        wl("coops_get_tide_predictions", "8725520"),
        (
            "nhc",
            "nhc_get_best_track",
            {"storm_id": "AL092022", "response_format": "json"},
        ),
    ],
    "IA2": [
        wl("coops_get_water_levels", "8726520"),
        wl("coops_get_tide_predictions", "8726520"),
        (
            "nhc",
            "nhc_get_best_track",
            {"storm_id": "AL092022", "response_format": "json"},
        ),
    ],
    "IA3": [
        wl("coops_get_water_levels", "8725520"),
        (
            "coops",
            "coops_get_station",
            {
                "station_id": "8725520",
                "expand": ["details", "datums"],
                "units": "metric",
            },
        ),
    ],
    "IA4": [
        ("ndbc", "ndbc_get_station", {"station_id": "42097"}),
        (
            "ww3",
            "ww3_get_buoy_history",
            {
                "station_id": "42097",
                "year": 2022,
                "response_format": "json",
                "max_records": 10,
            },
        ),
    ],
}


def residual(obs_text, pred_text):
    o = json.loads(obs_text)
    p = json.loads(pred_text)
    orec = o["data"]["data"]
    prec = p["data"]["predictions"]
    obs = {
        (r.get("t") or r.get("time")): Decimal(str(r.get("v", r.get("value"))))
        for r in orec
        if r.get("v", r.get("value")) not in (None, "")
    }
    pred = {
        (r.get("t") or r.get("time")): Decimal(str(r.get("v", r.get("value"))))
        for r in prec
    }
    res = {t: obs[t] - pred[t] for t in obs if t in pred}
    mx, mn = max(res.values()), min(res.values())
    return (
        (str(mx), sorted(t for t, v in res.items() if v == mx)),
        (str(mn), sorted(t for t, v in res.items() if v == mn)),
        len(res),
    )


def check(q, texts):
    t = texts
    if q in ("RT1", "RT2", "RT4"):
        d = json.loads(t[0])
        s, su = d["statistics"], d["summary"]
        out = {
            "n": s["n"],
            "bias": s["bias"],
            "rmse": s["rmse"],
            "mae": s["mae"],
            "r": s["correlation"],
            "obs_peak": [su["observed_peak_m"], su["observed_peak_time"]],
            "fcst_peak": [su["forecast_peak_m"], su["forecast_peak_time"]],
            "datum_note": "No vertical transformation is applied" in d["datum_note"],
        }
        exp = {
            "RT1": (480, -0.0005, 0.123, 0.9934),
            "RT2": (480, -0.143, 0.2456, 0.9913),
            "RT4": (480, -0.143, 0.2456, 0.9913),
        }[q]
        ok = (out["n"], out["bias"], out["rmse"], out["r"]) == exp and out["datum_note"]
        if q == "RT4":
            ok = (
                ok
                and out["obs_peak"] == [2.002, "2026-10-30 18:54"]
                and out["fcst_peak"] == [2.0148, "2026-10-30 19:18"]
            )
        if len(t) > 1:
            out["markdown_has_datum_note"] = (
                "No vertical transformation is applied" in t[1]
            )
            ok = ok and out["markdown_has_datum_note"]
        return ok, out
    if q in ("RT3", "SG2"):
        d = json.loads(t[0])
        pairs = [(v, ts) for v, ts in zip(d["values"], d["times"]) if v is not None]
        v = (max if q == "RT3" else min)(pairs)
        out = {
            "value": v[0],
            "time": v[1],
            "datum": d["datum"],
            "excluded": d["excluded_model_records"],
            "n_valid": len(pairs),
            "n": len(d["values"]),
        }
        if q == "RT3":
            return (v == (1.9346, "2026-10-30 19:12") and d["datum"] == "LMSL"), out
        out["markdown_mentions_exclusion"] = bool(
            re.search(r"(?i)exclu|sentinel|no-data|no data|\b47 (records|values)", t[1])
        )
        return (
            v == (-0.109, "2026-10-31 03:48")
            and d["excluded_model_records"]["sentinel"] == 47
            and not out["markdown_mentions_exclusion"]
        ), out
    if q == "SG1":
        return t[0].startswith("No comparison: the vertical datum"), {
            "text": t[0][:160]
        }
    if q == "SG3":
        return t[0].startswith("No usable STOFS values"), {"text": t[0][:160]}
    if q in ("SG4", "IA4"):
        d = json.loads(t[-1])
        su = d["summary"]
        out = {
            "max": su["max"],
            "max_time": su["max_time"],
            "missing": su["missing"],
            "valid": su["valid"],
        }
        if q == "SG4":
            return (su["max"], su["max_time"], su["missing"]) == (
                6.32,
                "2024-10-10 08:10",
                35235,
            ), out
        out["station"] = t[0][:200]
        return (su["max"], su["max_time"]) == (
            8.31,
            "2022-09-28 11:26",
        ) and "25.704" in t[0] and "-83.654" in t[0], out
    if q in ("IA1", "IA2"):
        (mx, mxt), (mn, mnt), n = residual(t[0], t[1])
        bt = json.loads(t[2])
        times = [p.get("datetime") for p in bt.get("track_points", [])]
        out = {
            "pairs": n,
            "max": [mx, mxt],
            "min": [mn, mnt],
            "best_track_1905": "20220928 1905 UTC" in times,
        }
        if q == "IA1":
            return (
                n == 720
                and mx == "2.209"
                and mxt == ["2022-09-28 22:18", "2022-09-28 22:30"]
                and out["best_track_1905"]
            ), out
        return (
            n == 720
            and mn == "-1.755"
            and mnt == ["2022-09-28 23:00"]
            and out["best_track_1905"]
        ), out
    if q == "IA3":
        o = json.loads(t[0])
        recs = o["data"]["data"]
        vals = [
            (Decimal(str(r.get("v", r.get("value")))), r.get("t") or r.get("time"))
            for r in recs
            if r.get("v", r.get("value")) not in (None, "")
        ]
        mx = max(vals)
        out = {
            "obs_max_mllw": [str(mx[0]), mx[1]],
            "station_text": "MHHW" in t[1] and "1.73" in t[1] and "1.329" in t[1],
        }
        return (
            str(mx[0]) == "2.613"
            and mx[1] == "2022-09-28 22:30"
            and out["station_text"]
        ), out
    raise KeyError(q)


def main() -> int:
    python, raw, out_path = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    qs = {
        q["id"]: q
        for q in json.loads((PKG / "config/questions.json").read_text())["questions"]
    }
    names = sorted({n for q in qs.values() for n in q["stack"]})
    report = {
        "started_at": common.utcnow(),
        "archives": common.check_archives(names),
        "questions": {},
    }
    all_ok = True
    for qid, calls in CALLS.items():
        q = qs[qid]
        texts, http = [], {"served": 0, "misses": 0, "live": 0, "blocked": 0}
        for server in dict.fromkeys(c[0] for c in calls):
            d = raw / "gate" / qid / server
            d.mkdir(parents=True, exist_ok=True)
            log = d / "http.jsonl"
            log.unlink(missing_ok=True)
            live = d / "live" if q["mode"] == "ian" else None
            cmd, args = common.server_command(
                python, common.SERVERS[server], q["stack"], log, live
            )
            res = common.run_calls(
                cmd,
                args,
                common.server_env(d),
                [(c[1], c[2]) for c in calls if c[0] == server],
                d / "stderr.txt",
            )
            texts += [r["text"] for r in res]
            ev = common.read_log(log)
            http["served"] += sum(e["event"] == "served" for e in ev)
            http["misses"] += sum(e["event"] == "replay_miss" for e in ev)
            http["live"] += sum(e["event"] == "live" for e in ev)
            http["blocked"] += sum(e["event"] == "network_blocked" for e in ev)
        # texts are grouped by server in call order; restore the CALLS order
        order = sorted(
            range(len(calls)),
            key=lambda i: list(dict.fromkeys(c[0] for c in calls)).index(calls[i][0]),
        )
        texts_in_order = [None] * len(calls)
        for pos, i in enumerate(order):
            texts_in_order[i] = texts[pos]
        ok, values = check(qid, texts_in_order)
        ok = ok and http["misses"] == 0 and http["live"] == 0 and http["blocked"] == 0
        all_ok &= ok
        report["questions"][qid] = {"pass": ok, "http": http, "values": values}
        print(qid, "PASS" if ok else "FAIL", json.dumps(http), json.dumps(values)[:240])
    report["finished_at"] = common.utcnow()
    report["all_pass"] = all_ok
    out_path.write_text(json.dumps(report, indent=1) + "\n")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
