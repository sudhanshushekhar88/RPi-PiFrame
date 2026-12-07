"""Production WSGI entry point for PiFrame.

The kiosk is a local application. Keep this service on loopback only; remote
administration should use SSH/Raspberry Pi Connect rather than exposing the
settings, Google Picker and media endpoints to the LAN.
"""
from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlsplit

from flask import abort, request

from server import app

# Persist the Flask session key outside the public repository. The installer
# generates PIFRAME_SECRET_KEY in /etc/piframe/piframe.env.
app.secret_key = os.environ.get("PIFRAME_SECRET_KEY") or app.secret_key
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("PIFRAME_COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

_ALLOWED_HOSTS = {
    host.strip().lower()
    for host in os.environ.get("PIFRAME_ALLOWED_HOSTS", "localhost,127.0.0.1,::1").split(",")
    if host.strip()
}
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _is_loopback(address: str | None) -> bool:
    if not address:
        return False
    try:
        parsed = ipaddress.ip_address(address)
        if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped:
            parsed = parsed.ipv4_mapped
        return parsed.is_loopback
    except ValueError:
        return False


@app.before_request
def enforce_local_only_and_same_origin_posts():
    """Fail closed unless requests are local and unsafe requests are same-origin."""
    if not _is_loopback(request.remote_addr):
        abort(403)

    request_host = urlsplit("//" + request.host).hostname
    if not request_host or request_host.lower() not in _ALLOWED_HOSTS:
        abort(400)

    # Require Origin on every state-changing request. Browser cross-origin
    # POSTs carry Origin; rejecting an absent header also closes the curl/API
    # bypass. This app is intentionally a browser UI, not a public API.
    if request.method not in _SAFE_METHODS:
        origin = request.headers.get("Origin")
        if not origin:
            abort(403)

        parsed_origin = urlsplit(origin)
        try:
            origin_port = parsed_origin.port
        except ValueError:
            abort(403)

        if (
            parsed_origin.scheme not in {"http", "https"}
            or not parsed_origin.hostname
            or parsed_origin.username is not None
            or parsed_origin.password is not None
            or parsed_origin.path not in {"", "/"}
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.hostname.lower() not in _ALLOWED_HOSTS
            or parsed_origin.hostname.lower() != request_host.lower()
        ):
            abort(403)

        origin_port = origin_port or (443 if parsed_origin.scheme == "https" else 80)
        try:
            current_port = int(request.environ.get("SERVER_PORT", ""))
        except (TypeError, ValueError):
            current_port = 80 if request.scheme == "http" else 443

        if parsed_origin.scheme != request.scheme or origin_port != current_port:
            abort(403)


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
    )
    if request.path.startswith("/api/") or request.path in {"/settings", "/google/connect", "/oauth2callback"}:
        response.headers["Cache-Control"] = "no-store"
    return response
