# server/hostguard.py
"""Refuse requests that a web page in the user's browser could forge.

Chalkboard has no login, so the server must not answer a page from another
site. Two checks, on every HTTP and WebSocket request:

- Host must be an IP address, localhost (or *.localhost), this machine's own
  name, or a name listed in CHALKBOARD_ALLOWED_HOSTS. This stops DNS
  rebinding, where an attacker's domain is pointed at 127.0.0.1.
- A request that can change something (anything but GET, HEAD, OPTIONS)
  with an Origin header must come from the same host and port. Browsers
  send Origin on cross-site form posts, so this stops a page from starting
  jobs through POST /api/jobs/upload. Clients that send no Origin (curl,
  the Python SDK, the CLI) are unaffected.

CHALKBOARD_ALLOWED_HOSTS is a comma separated list of extra host names, for
example a Tailscale or LAN name. "*" turns the Host check off.
"""
from __future__ import annotations

import ipaddress
import os
import socket
from urllib.parse import urlsplit

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _split_host(value: str) -> tuple[str, str]:
    """'Example.com:8000' -> ('example.com', '8000'); '[::1]:8000' -> ('::1', '8000')."""
    value = (value or "").strip().lower()
    if value.startswith("["):
        end = value.find("]")
        if end < 0:
            return "", ""
        rest = value[end + 1:]
        return value[1:end], rest[1:] if rest.startswith(":") else ""
    if value.count(":") == 1:
        host, port = value.split(":", 1)
        return host, port
    return value, ""


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _own_names() -> set[str]:
    try:
        name = socket.gethostname().lower()
    except OSError:
        return set()
    short = name.split(".")[0]
    return {name, short, short + ".local"} - {""}


def _extra_names() -> set[str]:
    raw = os.environ.get("CHALKBOARD_ALLOWED_HOSTS", "")
    return {h.strip().lower() for h in raw.split(",") if h.strip()}


def host_ok(host_header: str) -> bool:
    extra = _extra_names()
    if "*" in extra:
        return True
    host, _ = _split_host(host_header)
    if not host:
        return False
    if _is_ip(host) or host == "localhost" or host.endswith(".localhost"):
        return True
    return host in extra or host in _own_names()


def origin_ok(origin: str, host_header: str) -> bool:
    """True when Origin names the same host and port the request was sent to."""
    if not origin or origin == "null":
        return False
    parts = urlsplit(origin)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    o_host = parts.hostname.lower()
    o_port = str(parts.port) if parts.port else ("443" if parts.scheme == "https" else "80")
    h_host, h_port = _split_host(host_header)
    if not h_port:
        h_port = "443" if parts.scheme == "https" else "80"
    return o_host == h_host and o_port == h_port


class HostOriginGuard:
    """Pure ASGI middleware (keeps streaming responses streaming)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        host = headers.get("host", "")
        if not host_ok(host):
            return await self._refuse(scope, send, "Host not allowed. Add it to CHALKBOARD_ALLOWED_HOSTS.")
        method = scope.get("method", "GET").upper()
        origin = headers.get("origin")
        needs_origin_check = scope["type"] == "websocket" or method not in SAFE_METHODS
        if needs_origin_check and origin is not None and not origin_ok(origin, host):
            return await self._refuse(scope, send, "Cross-site request refused.")
        return await self.app(scope, receive, send)

    @staticmethod
    async def _refuse(scope, send, message: str):
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        body = message.encode()
        await send({"type": "http.response.start", "status": 403,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
