# Network Security and Production WSGI

PiFrame exposes settings and Google Photos operations as well as the slideshow. The app must not be exposed to arbitrary LAN clients.

The hardened release uses Gunicorn with one worker and four threads, bound only to 127.0.0.1:5000 and [::1]:5000. The one-worker configuration is intentional because temporary Google Picker media URLs are held in process memory.

The `app/wsgi.py` entry point rejects non-loopback peers, validates Host, rejects cross-origin browser POSTs, sets HttpOnly/SameSite session cookies and adds security headers. The app's direct development entry point has also been changed to bind only to 127.0.0.1.

The installer creates a random persistent session key in `/etc/piframe/piframe.env` (mode 0600). The OAuth library's localhost HTTP bypass is enabled only for the loopback callback. Do not expose the application beyond loopback while this setting is present.

Remote administration should use SSH or Raspberry Pi Connect. LAN/public access requires a separate authenticated HTTPS design and is intentionally not enabled here.
