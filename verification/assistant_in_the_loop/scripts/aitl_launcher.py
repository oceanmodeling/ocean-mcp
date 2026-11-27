#!/usr/bin/env python3
"""Run an unmodified MCP server package against archived HTTP responses (DESIGN.md section 5).

This wrapper imports the WP1 launcher unchanged (its SHA-256 is checked first) and reuses its
archive, matching and CO-OPS slice rules. It changes two things only:

1. A request that no archive answers is logged as ``replay_miss`` (WP1 behaviour) and then
   reaches the server as an ordinary ``httpx.ConnectError`` ("Network is unreachable"), so the
   model is not told that it is working from an archive.
2. With ``--live-archive DIR`` (Ian questions only), a missed request that is eligible under
   DESIGN.md 5.4 (a ``.noaa.gov`` host and a 2022-dated record) is fetched live, written to DIR
   (a WP1 archive) and logged as ``live`` with the SHA-256 of the body. DNS lookups are allowed
   only for ``.noaa.gov`` hosts. Without ``--live-archive`` the WP1 replay-mode socket guards
   apply unchanged (and the runner adds ``unshare -rn``).

Usage: python -I aitl_launcher.py --archive A [--archive B ...] [--live-archive DIR]
                                  --log LOG.jsonl -m <module>
"""

from __future__ import annotations

import argparse
import atexit
import hashlib
import importlib.util
import runpy
import socket
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

WP1_SHA256 = "203398c3708a202b6240f5b00de9c0b2826f3534f43133d05631b810073aba87"
WP1_DEFAULT = (
    Path(__file__).resolve().parents[2]
    / "safeguards_comparison/replay/ocean_replay_launcher.py"
)


def load_wp1(path: Path):
    data = path.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != WP1_SHA256:
        raise SystemExit(f"WP1 launcher {path} has sha256 {got}, expected {WP1_SHA256}")
    spec = importlib.util.spec_from_file_location("ocean_replay_launcher", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def live_eligible(url: str, coops_time) -> bool:
    """DESIGN.md 5.4: a .noaa.gov host and a record dated 2022."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if not host.endswith(".noaa.gov"):
        return False
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    if host == "api.tidesandcurrents.noaa.gov" and parts.path == "/api/prod/datagetter":
        begin, end = query.get("begin_date"), query.get("end_date")
        if not begin or not end:
            return False
        try:
            lo, hi = coops_time(begin, end=False), coops_time(end, end=True)
        except ValueError:
            return False
        return lo.year == 2022 and hi.year == 2022
    if host == "www.ndbc.noaa.gov":
        return "h2022" in (query.get("filename", "") + " " + parts.path)
    if host.endswith("nhc.noaa.gov"):
        return "2022" in parts.path
    return False


def build_engine_class(wp1):
    class AitlEngine(wp1.Engine):
        def __init__(self, archives, log_path, live_archive):
            super().__init__("replay", archives, log_path)
            self.live_archive = live_archive
            self.counts["live"] = 0

        def _fail(self, httpx, request, method, url, error):
            self.violation(
                "replay_miss", {"method": method, "url": url, "error": error}
            )
            raise httpx.ConnectError(
                "[Errno 101] Network is unreachable", request=request
            )

        def _served(self, method, url, status, body, info):
            self.counts["served"] += 1
            self.log(
                {
                    "event": "served",
                    "method": method,
                    "url": url,
                    "status": status,
                    "bytes": len(body),
                    "body_sha256": wp1.sha256_bytes(body),
                    **info,
                }
            )

        def _store_live(self, method, url, status, headers, body, http_version):
            entry = self.live_archive.add(
                wp1.request_key(method, url),
                url,
                status,
                headers,
                body if method.upper() != "HEAD" else b"",
                {
                    "source": "live_fallback",
                    "retrieved_at": wp1.utcnow(),
                    "http_version": http_version,
                },
            )
            self.counts["live"] += 1
            self.log(
                {
                    "event": "live",
                    "method": method,
                    "url": url,
                    "status": status,
                    "bytes": len(body),
                    "body_sha256": entry["response"]["body_sha256"],
                    "entry_id": entry["id"],
                }
            )

        async def handle_async(self, httpx, request, original):
            url, method = str(request.url), request.method
            try:
                status, headers, body, info = self.replay(method, url)
            except wp1.ReplayMiss as exc:
                if self.live_archive is None or not live_eligible(url, wp1.coops_time):
                    self._fail(httpx, request, method, url, str(exc))
                try:
                    response = await original()
                    body = await response.aread()
                    await response.aclose()
                except Exception as live_exc:  # network failure of an eligible request
                    self._fail(
                        httpx,
                        request,
                        method,
                        url,
                        f"live fallback failed: {live_exc!r}",
                    )
                headers = [[k, v] for k, v in response.headers.multi_items()]
                self._store_live(
                    method,
                    url,
                    response.status_code,
                    headers,
                    body,
                    response.http_version,
                )
                return self.build_response(
                    httpx, request, response.status_code, headers, body
                )
            self._served(method, url, status, body, info)
            return self.build_response(httpx, request, status, headers, body)

        def handle_sync(self, httpx, request, original):
            url, method = str(request.url), request.method
            try:
                status, headers, body, info = self.replay(method, url)
            except wp1.ReplayMiss as exc:
                if self.live_archive is None or not live_eligible(url, wp1.coops_time):
                    self._fail(httpx, request, method, url, str(exc))
                try:
                    response = original()
                    body = response.read()
                    response.close()
                except Exception as live_exc:
                    self._fail(
                        httpx,
                        request,
                        method,
                        url,
                        f"live fallback failed: {live_exc!r}",
                    )
                headers = [[k, v] for k, v in response.headers.multi_items()]
                self._store_live(
                    method,
                    url,
                    response.status_code,
                    headers,
                    body,
                    response.http_version,
                )
                return self.build_response(
                    httpx, request, response.status_code, headers, body
                )
            self._served(method, url, status, body, info)
            return self.build_response(httpx, request, status, headers, body)

    return AitlEngine


def install(wp1, archive_dirs, live_dir, log_path):
    archives = [wp1.Archive(Path(d)) for d in archive_dirs]
    live = wp1.Archive(Path(live_dir), writable=True) if live_dir else None
    if live is not None:
        archives.append(
            live
        )  # a repeated live request is then served from the run's archive
    engine = build_engine_class(wp1)(
        archives, Path(log_path) if log_path else None, live
    )
    wp1.ENGINE = engine

    import httpx  # noqa: PLC0415  (imported after argument parsing on purpose)

    orig_async = httpx.AsyncHTTPTransport.handle_async_request
    orig_sync = httpx.HTTPTransport.handle_request

    async def patched_async(self, request):
        return await engine.handle_async(
            httpx, request, lambda: orig_async(self, request)
        )

    def patched_sync(self, request):
        return engine.handle_sync(httpx, request, lambda: orig_sync(self, request))

    httpx.AsyncHTTPTransport.handle_async_request = patched_async
    httpx.HTTPTransport.handle_request = patched_sync

    dns: dict[str, list[str]] = {}
    for arc in archives:
        for host, addrs in arc.doc.get("dns", {}).items():
            dns.setdefault(host, addrs)
    orig_getaddrinfo = socket.getaddrinfo

    def archived_dns(host, port, type_, proto):
        out = []
        for addr in dns[host]:
            fam = socket.AF_INET6 if ":" in addr else socket.AF_INET
            sockaddr = (
                (addr, port or 0, 0, 0) if fam == socket.AF_INET6 else (addr, port or 0)
            )
            out.append((fam, type_ or socket.SOCK_STREAM, proto or 6, "", sockaddr))
        return out

    def guarded_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        h = host.decode() if isinstance(host, bytes) else host
        if live is not None and h and h.lower().endswith(".noaa.gov"):
            engine.log({"event": "dns_live", "host": h})
            return orig_getaddrinfo(host, port, family, type, proto, flags)
        if h in dns:
            engine.log({"event": "dns_from_archive", "host": h, "addresses": dns[h]})
            return archived_dns(h, port, type, proto)
        engine.violation("network_blocked", {"call": "getaddrinfo", "host": h})
        raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    socket.getaddrinfo = guarded_getaddrinfo
    if live is None:

        def blocked(name):
            def _f(*args, **kwargs):
                engine.violation(
                    "network_blocked", {"call": name, "args": repr(args[1:3])}
                )
                raise OSError(101, "Network is unreachable")

            return _f

        socket.create_connection = blocked("create_connection")
        socket.socket.connect = blocked("socket.connect")
        socket.socket.connect_ex = blocked("socket.connect_ex")

    def summary():
        engine.log(
            {
                "event": "summary",
                "counts": engine.counts,
                "archives": [str(a.root) for a in archives],
            }
        )

    atexit.register(summary)
    engine.log(
        {
            "event": "start",
            "mode": "replay+live" if live is not None else "replay",
            "wp1_launcher_sha256": WP1_SHA256,
            "archives": [str(a.root) for a in archives],
            "python": sys.version.split()[0],
            "argv": sys.argv,
        }
    )
    return engine


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--archive", action="append", required=True)
    ap.add_argument("--live-archive")
    ap.add_argument("--log", required=True)
    ap.add_argument("--wp1", default=str(WP1_DEFAULT))
    ap.add_argument("-m", dest="module", required=True)
    args = ap.parse_args(argv)
    wp1 = load_wp1(Path(args.wp1))
    install(wp1, args.archive, args.live_archive, args.log)
    sys.argv = [args.module]
    runpy.run_module(args.module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
