# PiFrame application package

This directory contains the application implementation used by the installer:

- `server.py` — Flask routes and Google Photos Picker integration.
- `wsgi.py` — production request filtering and security headers.
- `templates/` — dashboard and settings pages.
- `static/` — browser-side JavaScript and stylesheets.

Runtime configuration and OAuth state are created on the device and must not be committed. In particular, keep `credentials.json`, `token.json`, `config.json`, and the contents of `cache/` private. The Picker session file and selected-photo metadata are runtime data, not source files.

The web service is intended to run through the production WSGI entry point on loopback only.
