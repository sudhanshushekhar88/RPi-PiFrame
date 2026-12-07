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
    """Fail closed if the app is accidentally exposed beyond loopback."""
    if not _is_loopback(request.remote_addr):
        abort(403)

    request_host = urlsplit("//" + request.host).hostname
    if not request_host or request_host.lower() not in _ALLOWED_HOSTS:
        abort(400)

    # Browser POSTs must originate from this exact local origin. This helps
    # prevent cross-site requests to settings and Google Picker endpoints.
    if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        origin = request.headers.get("Origin")
        if origin:
            parsed_origin = urlsplit(origin)
            origin_port = parsed_origin.port or (443 if parsed_origin.scheme == "https" else 80)
            current_port = request.environ.get("SERVER_PORT")
            try:
                current_port = int(current_port)
            except (TypeError, ValueError):
                current_port = 80 if request.scheme == "http" else 443
            if (
                parsed_origin.scheme != request.scheme
                or not parsed_origin.hostname
                or parsed_origin.hostname.lower() not in _ALLOWED_HOSTS
                or parsed_origin.hostname.lower() != request_host.lower()
                or origin_port != current_port
            ):
                abort(403)
        elif request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site":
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
