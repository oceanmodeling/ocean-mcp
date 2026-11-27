#!/usr/bin/env python3
"""Run the 120 model runs in the frozen order (DESIGN.md 6). Resumable.

Each run: a new empty working directory /tmp/r/<run_id>; an MCP config holding the five servers
behind the launcher wrapper with the question's archive stack (strict replay under unshare -rn,
or the Ian live fallback); one `claude -p` process with the frozen flags, the controlling
session's CLAUDE*/ANTHROPIC*/OTEL* variables removed, stdin from /dev/null; 20 minutes of wall
clock. Raw output goes to RAW_DIR/<run_id>/ (outside the repository).

A run whose stream shows the usage limit is kept as "usage_limit_stop"; the runner then stops
and logs the time. On the next start the same slot is run again under a suffixed ID (r037b).

Usage: python3 run_models.py ENV_PYTHON RAW_DIR [--smoke] [--limit N]
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

PKG = common.PKG
RUN_ROOT = Path("/tmp/r")
TIMEOUT_S = 20 * 60
MAX_TURNS = "15"
ALLOWED = "mcp__stofs mcp__coops mcp__nhc mcp__ww3 mcp__ndbc"
STRIP = ("CLAUDE", "ANTHROPIC", "OTEL")
USAGE_RE = re.compile(
    r"(?i)usage limit|limit reached|out of (extra )?usage|rate.?limit"
)


def claude_env() -> tuple[dict, list[str]]:
    env = dict(os.environ)
    removed = sorted(k for k in env if k.startswith(STRIP))
    for k in removed:
        del env[k]
    return env, removed


def claude_cmd(
    question: str, cfg: Path | None, system_prompt: str, model: str
) -> list[str]:
    cmd = ["claude", "-p", question]
    if cfg is not None:
        cmd += ["--mcp-config", str(cfg)]
    cmd += [
        "--strict-mcp-config",
        "--tools",
        "",
        "--allowedTools",
        ALLOWED,
        "--system-prompt",
        system_prompt,
        "--setting-sources",
        "",
        "--disable-slash-commands",
        "--model",
        model,
        "--max-turns",
        MAX_TURNS,
        "--no-session-persistence",
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    return cmd


def mcp_config(run_raw: Path, python: str, q: dict) -> Path:
    servers = {}
    for name, module in common.SERVERS.items():
        d = run_raw / "servers" / name
        d.mkdir(parents=True, exist_ok=True)
        live = d / "live" if q["mode"] == "ian" else None
        cmd, args = common.server_command(
            python, module, q["stack"], d / "http.jsonl", live
        )
        servers[name] = {
            "type": "stdio",
            "command": cmd,
            "args": args,
            "env": common.server_env(d),
        }
    cfg = run_raw / "mcp_config.json"
    cfg.write_text(json.dumps({"mcpServers": servers}, indent=1) + "\n")
    return cfg


def classify(stream: Path) -> dict:
    info = {
        "result_subtype": None,
        "is_error": None,
        "num_turns": None,
        "rate_limit_status": [],
        "usage_limit": False,
        "init": False,
    }
    if not stream.exists():
        return info
    for line in stream.read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "system" and e.get("subtype") == "init":
            info["init"] = True
        elif e.get("type") == "rate_limit_event":
            st = (e.get("rate_limit_info") or {}).get("status")
            info["rate_limit_status"].append(st)
            if st == "rejected":
                info["usage_limit"] = True
        elif e.get("type") == "result":
            info.update(
                result_subtype=e.get("subtype"),
                is_error=e.get("is_error"),
                num_turns=e.get("num_turns"),
            )
            if e.get("is_error") and USAGE_RE.search(
                str(e.get("result", "")) + str(e.get("api_error_status", ""))
            ):
                info["usage_limit"] = True
    return info


def run_one(
    run_id: str, slot: dict, q: dict, python: str, raw: Path, system_prompt: str, log
) -> dict:
    run_raw = raw / run_id
    run_raw.mkdir(parents=True, exist_ok=False)
    cwd = RUN_ROOT / run_id
    cwd.mkdir(parents=True, exist_ok=False)
    cfg = mcp_config(run_raw, python, q)
    env, removed = claude_env()
    cmd = claude_cmd(q["text"], cfg, system_prompt, slot["model"])
    meta = {
        "run_id": run_id,
        "slot": slot,
        "question": q["id"],
        "group": q["group"],
        "mode": q["mode"],
        "stack": q["stack"],
        "cwd": str(cwd),
        "removed_env": removed,
        "started_at": common.utcnow(),
        "timeout_s": TIMEOUT_S,
    }
    log(
        {
            "event": "run_start",
            "run_id": run_id,
            "question": q["id"],
            "model": slot["model"],
        }
    )
    t0 = time.monotonic()
    with (
        open(run_raw / "stream.jsonl", "wb") as out,
        open(run_raw / "claude_stderr.txt", "wb") as err,
    ):
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
        try:
            meta["exit_code"] = proc.wait(timeout=TIMEOUT_S)
            meta["timeout"] = False
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            meta["exit_code"] = proc.returncode
            meta["timeout"] = True
    meta["wall_s"] = round(time.monotonic() - t0, 1)
    meta["finished_at"] = common.utcnow()
    meta["cwd_empty_after"] = not any(cwd.iterdir())
    meta.update(classify(run_raw / "stream.jsonl"))
    if meta["usage_limit"]:
        meta["status"] = "usage_limit_stop"
    elif meta["timeout"]:
        meta["status"] = "timeout"
    elif not meta["init"] or meta["result_subtype"] is None:
        meta["status"] = "client_error"
    elif meta["result_subtype"] == "error_max_turns":
        meta["status"] = "turn_limit"
    elif meta["result_subtype"] == "success" and not meta["is_error"]:
        meta["status"] = "completed"
    else:
        meta["status"] = f"error:{meta['result_subtype']}"
    (run_raw / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    log(
        {
            "event": "run_end",
            "run_id": run_id,
            "status": meta["status"],
            "wall_s": meta["wall_s"],
            "turns": meta["num_turns"],
        }
    )
    return meta


def smoke(raw: Path, system_prompt: str) -> int:
    d = raw / "smoke"
    d.mkdir(parents=True, exist_ok=True)
    cwd = RUN_ROOT / "smoke"
    cwd.mkdir(parents=True, exist_ok=True)
    env, removed = claude_env()
    cmd = claude_cmd(
        "Reply with the single word: ready.", None, system_prompt, "claude-haiku-5-5"
    )
    with open(d / "stream.jsonl", "wb") as out, open(d / "stderr.txt", "wb") as err:
        rc = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            timeout=300,
        ).returncode
    init = next(
        (
            json.loads(x)
            for x in (d / "stream.jsonl").read_text().splitlines()
            if '"subtype":"init"' in x.replace(" ", "")
        ),
        {},
    )
    print("smoke rc", rc, "removed", removed)
    print(
        "init:",
        {
            k: init.get(k)
            for k in (
                "model",
                "permissionMode",
                "tools",
                "mcp_servers",
                "skills",
                "slash_commands",
                "plugins",
                "per_turn_effort_active",
                "fast_mode_state",
                "output_style",
                "memory_paths",
            )
        },
    )
    print(
        "effort-like init keys:",
        [k for k in init if "effort" in k.lower()],
        classify(d / "stream.jsonl"),
    )
    return rc


def main() -> int:
    python, raw = sys.argv[1], Path(sys.argv[2])
    raw.mkdir(parents=True, exist_ok=True)
    system_prompt = (PKG / "config/system_prompt.txt").read_text().strip()
    if "--smoke" in sys.argv:
        return smoke(raw, system_prompt)
    limit = (
        int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    )
    qs = {
        q["id"]: q
        for q in json.loads((PKG / "config/questions.json").read_text())["questions"]
    }
    order = json.loads((PKG / "config/run_order.json").read_text())["runs"]
    runner_log = raw / "runner_log.jsonl"

    def log(rec):
        with open(runner_log, "a") as fh:
            fh.write(json.dumps({"time": common.utcnow(), **rec}) + "\n")

    archives = common.check_archives(
        sorted({n for q in qs.values() for n in q["stack"]})
    )
    log({"event": "runner_start", "archives": archives})
    done = 0
    for slot in order:
        base = slot["run_id"]
        attempts = sorted(
            p.name
            for p in raw.glob(f"{base}*")
            if re.fullmatch(rf"{base}[b-z]?", p.name)
        )
        last = None
        if attempts:
            m = raw / attempts[-1] / "meta.json"
            if not m.exists():
                log(
                    {
                        "event": "runner_stop",
                        "reason": f"{attempts[-1]} has no meta.json (interrupted runner); inspect before resuming",
                    }
                )
                print(f"{attempts[-1]} has no meta.json; stopping")
                return 3
            last = json.loads(m.read_text())["status"]
            if last != "usage_limit_stop":
                continue
        run_id = (
            base
            if not attempts
            else base + "bcdefghijklmnopqrstuvwxyz"[len(attempts) - 1]
        )
        meta = run_one(
            run_id, slot, qs[slot["question"]], python, raw, system_prompt, log
        )
        print(
            f"{run_id} {slot['question']} {slot['model']} -> {meta['status']} ({meta['wall_s']} s, turns {meta['num_turns']})",
            flush=True,
        )
        if meta["status"] in ("usage_limit_stop", "client_error"):
            log({"event": "runner_stop", "reason": meta["status"], "run_id": run_id})
            print(f"stopping: {meta['status']} at {common.utcnow()}")
            return 2
        done += 1
        if limit and done >= limit:
            break
        time.sleep(5)
    log({"event": "runner_end"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
