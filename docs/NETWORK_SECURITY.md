# Network Security and Production WSGI

## Why loopback-only is the default

The PiFrame web application exposes settings and Google Photos operations, not only read-only slideshow content. It includes routes to update configuration, start Google Picker sessions, import selections and initiate OAuth. Do not expose these endpoints to every device on a home LAN.

The supported default is:
- Gunicorn binds only to `127.0.0.1:5000` and `[::1]:5000`.
- The WSGI entry point rejects requests whose peer address is not loopback.
- The WSGI entry point validates Host and same-origin browser POSTs.
- The kiosk browser on the Pi uses `http://127.0.0.1:5000/`.
- Remote administration uses SSH or Raspberry Pi Connect.

Do not add `0.0.0.0` or a LAN address to the bind list as a convenience workaround. LAN access should be designed separately with authentication, TLS/reverse-proxy configuration, CSRF protection, rate limiting and explicit authorization.

## Production server

Use Gunicorn, not Flask's built-in development server. Raspberry Pi 3B+ has limited RAM, so the reference uses one worker with four threads. One worker is important because the application keeps expiring Google Picker media URLs in process memory.

Reference service:
- `systemd/piframe-gunicorn.service.template`
- WSGI target: `wsgi:app`
- Working directory: `/home/<user>/piframe/app`
- Bind: loopback IPv4 and IPv6 only

## OAuth localhost transport exception

The reference OAuth redirect URI is HTTP localhost. The OAuth library may require `OAUTHLIB_INSECURE_TRANSPORT=1` for this local callback. This bypass is acceptable only while the WSGI service is strictly loopback-bound and rejects non-loopback peers. Do not reuse this setting for a LAN-facing or public service. Prefer HTTPS and the currently supported OAuth flow for any remotely reachable deployment.

## Secret key and credentials

- Generate a random Flask session secret during installation and store it in `/etc/piframe/piframe.env` (root-owned, mode 0600).
- Do not put the secret in the public repo or a sample config.
- Keep `credentials.json` and `token.json` in the service user's private app directory with mode 0600.
- Do not log access tokens, OAuth authorization codes, Picker URLs or photo base URLs.

## HTTP response protections

The hardened WSGI layer adds:
- HttpOnly and SameSite=Lax session cookies.
- No-store cache policy for settings and API/OAuth routes.
- Content-Security-Policy restricting scripts, styles and connections to same-origin (QR image data URLs permitted).
- X-Content-Type-Options, X-Frame-Options, Referrer-Policy and Cross-Origin-Resource-Policy headers.
- Cross-origin POST rejection.

Review browser console output after security-header changes. If new legitimate integrations are added, update the policy narrowly rather than allowing all sources.
