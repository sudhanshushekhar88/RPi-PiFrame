# Network Security and Production WSGI

PiFrame exposes settings and Google Photos operations as well as the slideshow. The app must not be exposed to arbitrary LAN clients.

The hardened release uses Gunicorn with one worker and four threads, bound only to IPv4 loopback at 127.0.0.1:5000. IPv6 binding is intentionally omitted: the service also starts on systems booted with IPv6 disabled. No IPv6 loopback interface or socket is required. The one-worker configuration is intentional because temporary Google Picker media URLs are held in process memory.

The `app/wsgi.py` entry point rejects non-loopback peers and invalid Host values. Every state-changing request (including POST, PUT, PATCH and DELETE) must include an `Origin` header matching the current scheme, host and port. Requests with a missing, malformed or cross-origin Origin are rejected with HTTP 403. This deliberately rejects command-line/API clients that omit Origin; PiFrame is designed as a local browser application, not a general-purpose API. Safe read methods do not require Origin.

The WSGI layer also sets HttpOnly/SameSite session cookies and security headers. The app's direct development entry point is bound only to 127.0.0.1; production use should be through Gunicorn and `app/wsgi.py`. There is no IPv6 socket, so IPv6 loopback support is not a prerequisite for PiFrame.

The installer creates a random persistent session key in `/etc/piframe/piframe.env` (mode 0600). The OAuth library's localhost HTTP bypass is enabled only for the loopback callback. Do not expose the application beyond loopback while this setting is present.

Remote administration should use SSH or Raspberry Pi Connect. LAN/public access requires a separate authenticated HTTPS design and is intentionally not enabled here.
