"""Production WSGI entry point for PiFrame.

This is a local kiosk application. Bind only to loopback. Use SSH or
Raspberry Pi Connect for remote administration, not direct LAN exposure.
"""
from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlsplit

from flask import abort, request

from server import app

# The installer creates this stable key under /etc/piframe/piframe.env.
# It must never be committed to Git.
app.secret_key = os.environ.get("PIFRAME_SECRET_KEY") or app.secret_key
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("PIFRAME_COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

ALLOWED_HOSTS = {
    item.strip().lower()
    for item in os.environ.get(
        "PIFRAME_ALLOWED_HOSTS", "localhost,127.0.0.1,::1"
    ).split(",")
    if item.strip()
}


def is_loopback(address: str | None) -> bool:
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
    # Defence in depth: even if somebody changes the Gunicorn bind address,
    # the app rejects requests not arriving from a loopback client.
    if not is_loopback(request.remote_addr):
        abort(403)

    hostname = urlsplit("//" + request.host).hostname
    if not hostname or hostname.lower() not in ALLOWED_HOSTS:
        abort(400)

    # Settings and Google Picker POSTs are browser-originated. Reject a
    # cross-origin POST to reduce CSRF risk. Local command-line clients without
    # an Origin header remain usable on loopback.
    if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        origin = request.headers.get("Origin")
        if origin:
            parsed = urlsplit(origin)
            origin_port = parsed.port or (443 if parsed.scheme == "https" else 80)
            try:
                server_port = int(request.environ.get("SERVER_PORT", "80"))
            except ValueError:
                server_port = 80 if request.scheme == "http" else 443
            if (
                parsed.scheme != request.scheme
                or not parsed.hostname
                or parsed.hostname.lower() != hostname.lower()
                or parsed.hostname.lower() not in ALLOWED_HOSTS
                or origin_port != server_port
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
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
    )
    if request.path.startswith("/api/") or request.path in {
        "/settings", "/google/connect", "/oauth2callback"
    }:
        response.headers["Cache-Control"] = "no-store"
    return response
